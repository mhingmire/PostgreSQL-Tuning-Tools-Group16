"""Generate separate, unit-consistent comparison figures from P3 comparison JSON."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def plot(rows, labels, unit, title, out):
    rows=[r for r in rows if r[1] is not None and r[2] is not None]
    if not rows:
        print(f'Skipped {title}: no paired measurements'); return
    fig,ax=plt.subplots(figsize=(max(6,len(rows)*1.65),4.8))
    xs=list(range(len(rows))); width=.36
    for i,label in enumerate(labels):
        vals=[r[i+1] for r in rows]; errs=[r[i+3] for r in rows]
        ax.bar([x+(i-.5)*width for x in xs],vals,width,label=label,
               yerr=errs if all(e is not None for e in errs) else None,capsize=3)
    ax.set_xticks(xs,[r[0] for r in rows],rotation=20,ha='right')
    ax.set_ylabel(unit);ax.set_title(title);ax.set_ylim(bottom=0);ax.legend();fig.tight_layout()
    for ext in ('png','svg'):
        path=out.with_suffix('.'+ext);fig.savefig(path,dpi=220,bbox_inches='tight');print(path)
    plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--comparison-json',required=True,type=Path);p.add_argument('--out-dir',type=Path,default=Path(__file__).resolve().parent);a=p.parse_args()
    comp=json.loads(a.comparison_json.read_text(encoding='utf-8'));a.out_dir.mkdir(parents=True,exist_ok=True)
    labels=[comp['before_label'],comp['after_label']];prefix=a.comparison_json.stem
    ag=comp['aggregate_comparison']; qs=comp['query_comparison']
    def row(r): return (r['metric'],r['before'],r['after'],r.get('before_stddev'),r.get('after_stddev'))
    plot([row(r) for r in ag if r.get('unit')=='transactions/s'],labels,'Transactions / second','Workload throughput (higher is better)',a.out_dir/(prefix+'_throughput'))
    plot([row(r) for r in ag if r.get('unit')=='ms'],labels,'Milliseconds','Workload latency (lower is better)',a.out_dir/(prefix+'_latency'))
    plot([(r['query_id'].split('_')[0],r['before_ms'],r['after_ms'],r.get('before_stddev'),r.get('after_stddev')) for r in qs],labels,'Milliseconds','Diagnostic query execution time',a.out_dir/(prefix+'_queries'))
    for r in ag:
        if r.get('unit') in ('blocks/run','bytes/run','%'):
            slug=r['metric'].lower().replace(' ','_');plot([row(r)],labels,r['unit'],r['metric']+' (context metric)',a.out_dir/(prefix+'_'+slug))
    return 0

if __name__=='__main__':raise SystemExit(main())
