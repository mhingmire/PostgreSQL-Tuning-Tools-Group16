"""Targeted read-only concurrent validation of Experiment 3, reusing P1 metric parsing."""
import argparse
import json
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from run_experiment3 import ROOT, build_cases, psql, write_csv
sys.path.insert(0, str(ROOT / 'workload/benchmark_scripts'))
from run_benchmark import parse_pgbench_output


def docker(args, *command, input_text=None):
    result = subprocess.run(['docker', 'exec', '-i', args.container, *command], input=input_text,
                            capture_output=True, text=True, encoding='utf-8', cwd=ROOT)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return result.stdout


def measure(args, folder, tag, query, memory):
    remote = '/tmp/p3_exp3_' + folder.name + '_' + tag
    options = '-c timezone=UTC -c work_mem=' + memory
    docker(args, 'mkdir', remote)
    try:
        docker(args, 'sh', '-c', 'cat > "$1"', 'sh', remote+'/query.sql', input_text=query+';\n')
        cmd = ['pgbench', '-n', '-c', str(args.clients), '-j', str(args.threads), '-U', args.user,
               '-f', remote+'/query.sql']
        env = ['env', 'PGOPTIONS='+options]
        warm = docker(args, *env, *cmd, '-T', str(args.warmup), args.database)
        (folder/(tag+'_warmup.txt')).write_text(warm, encoding='utf-8')
        result = docker(args, *env, *cmd, '-T', str(args.duration), '-l', '--log-prefix', remote+'/tx', args.database)
        (folder/(tag+'_pgbench.txt')).write_text(result, encoding='utf-8')
        local = folder/tag
        local.mkdir()
        subprocess.run(['docker','cp',args.container+':'+remote+'/.',str(local)], check=True, cwd=ROOT)
        latencies = []
        for path in local.glob('tx*'):
            for line in path.read_text(encoding='utf-8').splitlines():
                parts = line.split()
                if len(parts) < 3:
                    raise RuntimeError('Malformed transaction log: '+str(path))
                latencies.append(float(parts[2])/1000)
        metrics = parse_pgbench_output(result, latencies)
        if not latencies or metrics['transactions_processed'] != len(latencies) or metrics['tps'] <= 0:
            raise RuntimeError('Missing or inconsistent transaction evidence for '+tag)
        return metrics
    finally:
        docker(args, 'rm', '-rf', remote)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for flag, default in [('runs',3),('clients',10),('threads',2),('duration',60),('warmup',5)]:
        p.add_argument('--'+flag,type=int,default=default)
    p.add_argument('--container',default='tuning_lab_pg17'); p.add_argument('--user',default='projectuser'); p.add_argument('--database',default='tuning_lab')
    args=p.parse_args()
    if args.runs<3 or min(args.clients,args.threads,args.duration,args.warmup)<1 or args.threads>args.clients:
        p.error('Use at least three runs, positive parameters, and threads <= clients.')
    all_cases=build_cases()
    # Only three representative P3 tests; no persistent indexes, settings, or writes.
    choices={'S05_memory':('256kB','4MB'),'S06_year':('4MB','4MB'),'S07_cast_join':('512kB','512kB')}
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    raw=ROOT/'results/raw'/('exp3_concurrent_'+stamp); raw.mkdir(parents=True)
    processed=ROOT/'results/processed'; processed.mkdir(parents=True,exist_ok=True)
    state=json.loads(psql(args,"SELECT json_build_object('version',version(),'customers',(SELECT count(*) FROM customers),'orders',(SELECT count(*) FROM orders),'settings',(SELECT json_object_agg(name,setting || COALESCE(' ' || unit,'')) FROM pg_settings WHERE name IN ('shared_buffers','work_mem','random_page_cost','effective_cache_size','max_parallel_workers_per_gather','log_min_duration_statement')),'indexes',(SELECT json_agg(indexdef ORDER BY indexname) FROM pg_indexes WHERE schemaname='public' AND tablename IN ('customers','orders')));"))
    (raw/'initial_state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
    if state['customers']!=20000 or state['orders']!=500000: raise RuntimeError('Unexpected dataset counts')
    (raw/'protocol.json').write_text(json.dumps({'parameters':vars(args),'cases':{k:{'queries':all_cases[k][:2],'work_mem':v} for k,v in choices.items()},'notes':'One read-only query per transaction. Session-only PGOPTIONS. Alternating order. No shared configuration changes.'},indent=2),encoding='utf-8')
    rows=[]
    for case, memories in choices.items():
        for run in range(1,args.runs+1):
            order=[0,1] if run%2 else [1,0]
            for index in order:
                condition=('before','after')[index]
                tag=f'{case}_{condition}_{run}'
                m=measure(args,raw,tag,all_cases[case][index],memories[index])
                rows.append(dict(case=case,condition=condition,run=run,**m))
                write_csv(processed/f'exp3_concurrent_{stamp}_per_run.csv',rows)
                print(f'{tag}: TPS={m["tps"]:.3f}, avg={m["latency_avg_ms"]:.3f} ms, p95={m["latency_p95_ms"]:.3f} ms',flush=True)
    summary=[]
    for case in choices:
        row={'case':case,'runs_per_condition':args.runs}
        for metric in ['tps','latency_avg_ms','latency_p95_ms']:
            b=[r[metric] for r in rows if r['case']==case and r['condition']=='before']; a=[r[metric] for r in rows if r['case']==case and r['condition']=='after']
            bm,am=statistics.mean(b),statistics.mean(a)
            row.update({f'{metric}_before_mean':bm,f'{metric}_after_mean':am,f'{metric}_before_sd':statistics.stdev(b),f'{metric}_after_sd':statistics.stdev(a),f'{metric}_improvement_pct':100*((am-bm) if metric=='tps' else (bm-am))/bm if bm else None})
        summary.append(row)
    write_csv(processed/f'exp3_concurrent_{stamp}_summary.csv',summary)
    (processed/f'exp3_concurrent_{stamp}_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print('Saved:',processed/f'exp3_concurrent_{stamp}_summary.csv','\nRaw evidence:',raw)

if __name__=='__main__': main()
