"""P3 controlled query-level experiments; no persistent schema or setting changes."""
import argparse
import csv
import json
import re
import statistics
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def probes(folder):
    sql = (ROOT / 'database/scenarios' / folder / 'probe.sql').read_text(encoding='utf-8')
    return re.findall(r'EXPLAIN\s*\(ANALYZE,\s*BUFFERS,\s*FORMAT JSON\)\s*(SELECT\b.*?);', sql, re.I | re.S)


def build_cases():
    config, = probes('s05_poor_config')
    email, year = probes('s06_slow_seq_scan')
    cast, hashjoin = probes('s07_inefficient_joins')
    sort, window = probes('s08_sorting_temp_files')
    corrected = cast.replace('c.customer_id::TEXT = o.customer_id::TEXT', 'c.customer_id = o.customer_id')
    rewritten = year.replace('EXTRACT(YEAR FROM order_date) = 2024', "order_date >= TIMESTAMPTZ '2024-01-01 00:00:00+00' AND order_date < TIMESTAMPTZ '2025-01-01 00:00:00+00'")
    assert corrected != cast and rewritten != year
    mem = lambda v: f"SET LOCAL work_mem = '{v}';"
    # Each case changes one factor only. S05 is an isolated memory test, not a full server configuration experiment.
    return {
        'S05_memory': (config, config, mem('256kB'), mem('4MB')),
        'S05_planner_cost': (config, config, 'SET LOCAL random_page_cost = 4.0;', 'SET LOCAL random_page_cost = 1.1;'),
        'S06_email': (email, email, '', 'CREATE INDEX idx_p3_exp3_lower_email ON customers (LOWER(email));'),
        'S06_year': (year, rewritten, '', ''),
        'S07_cast_join': (cast, corrected, mem('512kB'), mem('512kB')),
        'S07_hash_memory': (hashjoin, hashjoin, mem('512kB'), mem('4MB')),
        'S08_sort': (sort, sort, mem('256kB'), mem('64MB')),
        'S08_window': (window, window, mem('256kB'), mem('64MB')),
    }


def psql(args, sql):
    command = ['docker', 'exec', '-i', args.container, 'psql', '-X', '-qAt', '-v', 'ON_ERROR_STOP=1', '-U', args.user, '-d', args.database]
    result = subprocess.run(command, input=sql, text=True, encoding='utf-8', capture_output=True, check=False, cwd=ROOT)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout.strip()


def decode_plans(text):
    decoder = json.JSONDecoder()
    plans = []
    while text.strip():
        obj, end = decoder.raw_decode(text.lstrip())
        plans.append(obj)
        text = text.lstrip()[end:]
    return plans


def measure(args, query, setup):
    explain = 'EXPLAIN (ANALYZE, BUFFERS, SETTINGS, FORMAT JSON) ' + query + ';'
    sql = "BEGIN;\nSET LOCAL TimeZone = 'UTC';\n" + setup + '\n' + explain + '\n' + explain + '\nROLLBACK;\n'
    warm, measured = decode_plans(psql(args, sql))
    return measured


def nodes(node):
    yield node
    for child in node.get('Plans', []):
        yield from nodes(child)


def metrics(plan):
    report = plan[0]
    root = report['Plan']
    return dict(execution_ms=report['Execution Time'], planning_ms=report.get('Planning Time'),
                shared_hit_blocks=root.get('Shared Hit Blocks', 0), shared_read_blocks=root.get('Shared Read Blocks', 0),
                temp_read_blocks=root.get('Temp Read Blocks', 0), temp_written_blocks=root.get('Temp Written Blocks', 0),
                actual_rows=root.get('Actual Rows'), operators='; '.join(sorted({n['Node Type'] for n in nodes(root)})),
                sort_methods='; '.join(sorted({n['Sort Method'] for n in nodes(root) if 'Sort Method' in n})))


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def summarize(rows):
    output = []
    for case in dict.fromkeys(r['case'] for r in rows):
        before = [r for r in rows if r['case']==case and r['condition']=='before']
        after = [r for r in rows if r['case']==case and r['condition']=='after']
        b = [r['execution_ms'] for r in before]; a = [r['execution_ms'] for r in after]
        bm, am = statistics.mean(b), statistics.mean(a)
        output.append(dict(case=case, before_runs=len(b), after_runs=len(a), before_mean_ms=bm, after_mean_ms=am,
                           before_sd_ms=statistics.stdev(b), after_sd_ms=statistics.stdev(a),
                           reduction_pct=100*(bm-am)/bm if bm else None,
                           before_temp_written_mean=statistics.mean(r['temp_written_blocks'] for r in before),
                           after_temp_written_mean=statistics.mean(r['temp_written_blocks'] for r in after)))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--include-s08', action='store_true', help='Optional independent replication of P1 sorting experiment')
    parser.add_argument('--container', default='tuning_lab_pg17')
    parser.add_argument('--user', default='projectuser')
    parser.add_argument('--database', default='tuning_lab')
    args = parser.parse_args()
    if args.runs < 3: parser.error('At least three repetitions required')
    cases = build_cases()
    if not args.include_s08: cases = {k:v for k,v in cases.items() if not k.startswith('S08')}
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    raw = ROOT / 'results/raw' / ('exp3_'+stamp); raw.mkdir(parents=True)
    processed = ROOT / 'results/processed'; processed.mkdir(parents=True, exist_ok=True)
    config = psql(args, "SELECT json_build_object('version',version(),'settings',(SELECT json_object_agg(name,setting || COALESCE(' ' || unit,'')) FROM pg_settings WHERE name IN ('work_mem','shared_buffers','effective_cache_size','random_page_cost','maintenance_work_mem','checkpoint_timeout','max_wal_size','log_min_duration_statement','max_parallel_workers_per_gather')),'customers',(SELECT count(*) FROM customers),'orders',(SELECT count(*) FROM orders),'indexes',(SELECT json_agg(indexdef ORDER BY indexname) FROM pg_indexes WHERE schemaname='public' AND tablename IN ('customers','orders')));")
    state = json.loads(config)
    (raw/'initial_state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
    if state['customers'] != 20000 or state['orders'] != 500000:
        raise RuntimeError('Unexpected dataset size; inspect initial_state.json before proceeding.')
    (raw/'protocol.json').write_text(json.dumps({'runs':args.runs,'cases':cases,'timezone':'UTC','warmups_per_measurement':1},indent=2),encoding='utf-8')
    rows=[]
    for case,(before,after,bsetup,asetup) in cases.items():
        for run in range(1,args.runs+1):
            conditions=[('before',before,bsetup),('after',after,asetup)]
            if run%2==0: conditions.reverse()
            for label,query,setup in conditions:
                plan=measure(args,query,setup)
                (raw/f'{case}_{label}_{run}.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
                row=dict(case=case,condition=label,run=run,**metrics(plan)); rows.append(row)
                write_csv(processed/f'exp3_{stamp}_per_run.csv',rows)
                print(f"{case} {label} run {run}: {row['execution_ms']:.3f} ms",flush=True)
    summary=summarize(rows)
    path=processed/f'exp3_{stamp}_summary.csv'; write_csv(path,summary)
    (processed/f'exp3_{stamp}_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print('Saved:',path, '\nRaw plans:',raw)

if __name__=='__main__': main()
