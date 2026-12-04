"""Compare compatible benchmark summaries without treating missing observations as zero."""
from __future__ import annotations
import argparse
import csv
import json
import math
import re
import statistics
from pathlib import Path

METRICS = [
    ('TPS', 'tps_mean', 'transactions/s', 'higher'),
    ('Average latency', 'latency_avg_ms_mean', 'ms', 'lower'),
    ('Mean of run p95 latencies', 'latency_p95_ms_mean', 'ms', 'lower'),
    ('Cache hit ratio', 'cache_hit_ratio_pct_mean', '%', 'higher'),
    ('Shared blocks hit', 'blks_hit_mean', 'blocks/run', 'context'),
    ('Shared blocks read', 'blks_read_mean', 'blocks/run', 'context'),
    ('Temporary bytes', 'temp_bytes_mean', 'bytes/run', 'context'),
]

def number(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f'Invalid measurement: {value!r}')
    return float(value)

def pct_change(before, after):
    return None if before is None or after is None or before == 0 else round((after-before)/before*100, 4)

def metric_row(label, unit, direction, b, a):
    b, a = number(b), number(a)
    if b is None or a is None:
        status = 'missing'
    elif b == a:
        status = 'unchanged'
    elif direction == 'context':
        status = 'context-dependent'
    else:
        status = 'improved' if (a>b if direction=='higher' else a<b) else 'regressed'
    return dict(metric=label, unit=unit, direction=direction, before=b, after=a,
                delta_pct=pct_change(b,a), status=status,
                improved=True if status=='improved' else False if status=='regressed' else None)

def run_values(data, key):
    return [number(r.get('pgbench', {}).get(key)) for r in data.get('per_run', [])]

def variability(values):
    if len(values)<2 or any(v is None for v in values):
        return None
    return round(statistics.stdev(values), 4)

def build_comparison(before_data, after_data):
    for key in ('workload_mode', 'parameters'):
        if key not in before_data or key not in after_data or before_data[key] != after_data[key]:
            raise ValueError(f'Incompatible or missing benchmark {key}; use identical workload and parameters.')
    if any(d.get('runs_completed', 0)<3 for d in (before_data,after_data)):
        raise ValueError('At least three completed runs per condition are required.')
    for d in (before_data,after_data):
        if len(d.get('per_run', [])) != d['runs_completed']:
            raise ValueError('Per-run records do not match runs_completed.')
    b_agg, a_agg = before_data['aggregate_metrics'], after_data['aggregate_metrics']
    aggregate_rows = [metric_row(label,unit,direction,b_agg.get(key),a_agg.get(key)) for label,key,unit,direction in METRICS]
    for row,key in zip(aggregate_rows, ('tps','latency_avg_ms','latency_p95_ms')):
        row['before_stddev'] = variability(run_values(before_data,key))
        row['after_stddev'] = variability(run_values(after_data,key))
    query_rows = []
    bq, aq = before_data.get('custom_query_summary',{}),after_data.get('custom_query_summary',{})
    for qid in sorted(bq.keys() | aq.keys()):
        b,a = bq.get(qid,{}),aq.get(qid,{})
        row = metric_row(qid,'ms','lower',b.get('mean_exec_ms'),a.get('mean_exec_ms'))
        query_rows.append(dict(query_id=qid,before_ms=row['before'],after_ms=row['after'],delta_pct=row['delta_pct'],status=row['status'],
            before_stddev=number(b.get('stddev_exec_ms')),after_stddev=number(a.get('stddev_exec_ms')),
            before_blks_read=number(b.get('avg_shared_blks_read')),after_blks_read=number(a.get('avg_shared_blks_read'))))
    return dict(before_label=before_data['label'],after_label=after_data['label'],workload_mode=before_data['workload_mode'],parameters=before_data['parameters'],before_runs=before_data['runs_completed'],after_runs=after_data['runs_completed'],aggregate_comparison=aggregate_rows,query_comparison=query_rows,
        notes=['Percent change = 100 × (after − before) / before; unavailable for zero or missing baselines.', 'Shared block counts and temp bytes are totals per run, not normalized per transaction; the harness includes diagnostic queries in database stats.', 'The p95 metric is the mean of individual run p95 values, not a pooled percentile.', 'Matching parameters do not prove identical hardware, data, logging or configuration; verify experiment records.'])

def fmt(v):
    return 'N/A' if v is None else f'{v:.3f}' if isinstance(v,(int,float)) else str(v)

def write_markdown(comp,out_md):
    lines=[f"# {comp['before_label']} vs {comp['after_label']}",'',f"Workload: {comp['workload_mode']}; runs: {comp['before_runs']} / {comp['after_runs']}",'','## Aggregate performance','', '| Metric | Unit | Before | After | Change (%) | Status |','|---|---|---:|---:|---:|---|']
    for r in comp['aggregate_comparison']:
        lines.append('| '+' | '.join(fmt(r[k]) for k in ('metric','unit','before','after','delta_pct','status'))+' |')
    lines += ['', '## Query execution times','', '| Query | Before (ms) | After (ms) | Change (%) | Status |','|---|---:|---:|---:|---|']
    for r in comp['query_comparison']:
        lines.append('| '+' | '.join(fmt(r[k]) for k in ('query_id','before_ms','after_ms','delta_pct','status'))+' |')
    lines += ['', '## Interpretation notes',''] + ['- '+n for n in comp['notes']]
    out_md.write_text('\n'.join(lines)+'\n',encoding='utf-8')

def write_csv(rows,path,fields):
    with path.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
        writer.writeheader(); writer.writerows(rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--before',required=True,type=Path);p.add_argument('--after',required=True,type=Path)
    p.add_argument('--out-prefix');p.add_argument('--out-dir',type=Path,default=Path(__file__).resolve().parent)
    args=p.parse_args()
    try:
        if args.before.resolve()==args.after.resolve():
            raise ValueError('Choose distinct before and after files.')
        comp=build_comparison(json.loads(args.before.read_text(encoding='utf-8')),json.loads(args.after.read_text(encoding='utf-8')))
        prefix=args.out_prefix or f"{comp['before_label']}_vs_{comp['after_label']}"
        if not re.fullmatch(r'[A-Za-z0-9_.-]+',prefix) or prefix in ('.','..'):
            raise ValueError('Output prefix must be a safe filename.')
        args.out_dir.mkdir(parents=True,exist_ok=True)
        base=args.out_dir/prefix
        paths=[Path(str(base)+s) for s in ('.md','.csv','_queries.csv','.json')]
        write_markdown(comp,paths[0]);write_csv(comp['aggregate_comparison'],paths[1],['metric','unit','direction','before','after','delta_pct','status','before_stddev','after_stddev','improved']);write_csv(comp['query_comparison'],paths[2],['query_id','before_ms','after_ms','delta_pct','status','before_stddev','after_stddev','before_blks_read','after_blks_read']);paths[3].write_text(json.dumps(comp,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        print('\n'.join(str(x) for x in paths))
    except (ValueError,KeyError,OSError) as e:
        p.error(str(e))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
