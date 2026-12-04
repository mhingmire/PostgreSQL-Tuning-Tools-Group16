"""Verify Experiment 3 CSV against raw plans and generate reproducible figures."""
import argparse, csv, json, statistics as st
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[2]
LABELS={'S05_memory':'S05 Memory','S05_planner_cost':'S05 Planner cost','S06_email':'S06 Email index','S06_year':'S06 Date predicate','S07_cast_join':'S07 Join cast','S07_hash_memory':'S07 Hash memory'}

def nodes(p):
    yield p
    for child in p.get('Plans',[]): yield from nodes(child)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stamp',required=True)
    args=parser.parse_args(); stamp=args.stamp
    raw=ROOT/'results/raw'/f'exp3_{stamp}'
    source=ROOT/'results/processed'/f'exp3_{stamp}_per_run.csv'
    rows=list(csv.DictReader(source.open(encoding='utf-8')))
    protocol=json.loads((raw/'protocol.json').read_text())
    expected={(case,cond,str(i)) for case in protocol['cases'] for cond in ('before','after') for i in range(1,protocol['runs']+1)}
    keys=[(r['case'],r['condition'],r['run']) for r in rows]
    if set(keys)!=expected or len(keys)!=len(expected): raise ValueError('Missing or duplicate measurements')
    for r in rows:
        p=json.loads((raw/f"{r['case']}_{r['condition']}_{r['run']}.json").read_text())[0]; root=p['Plan']
        for col,val in [('execution_ms',p['Execution Time']),('planning_ms',p['Planning Time']),('shared_hit_blocks',root.get('Shared Hit Blocks',0)),('shared_read_blocks',root.get('Shared Read Blocks',0)),('temp_read_blocks',root.get('Temp Read Blocks',0)),('temp_written_blocks',root.get('Temp Written Blocks',0)),('actual_rows',root['Actual Rows'])]:
            if float(r[col])!=val: raise ValueError(f'Mismatch {r["case"]} {r["run"]}: {col}')
        r['hash_batches']=max((n.get('Hash Batches',0) for n in nodes(root)),default=0)
    out=[]
    for case in protocol['cases']:
        b=[r for r in rows if r['case']==case and r['condition']=='before']; a=[r for r in rows if r['case']==case and r['condition']=='after']
        mean=lambda rr,key: st.mean(float(r[key]) for r in rr)
        bm,am=mean(b,'execution_ms'),mean(a,'execution_ms')
        d={'case':case,'before_runs':len(b),'after_runs':len(a),'before_mean_ms':bm,'after_mean_ms':am,'before_sd_ms':st.stdev(float(r['execution_ms']) for r in b),'after_sd_ms':st.stdev(float(r['execution_ms']) for r in a),'reduction_pct':100*(bm-am)/bm}
        for metric in ('shared_hit_blocks','shared_read_blocks','temp_read_blocks','temp_written_blocks','hash_batches','actual_rows'):
            for cond,rr in [('before',b),('after',a)]: d[f'{cond}_{metric}_mean']=mean(rr,metric)
        d['before_operators']=b[0]['operators']; d['after_operators']=a[0]['operators']; out.append(d)
    original={r['case']:r for r in csv.DictReader((ROOT/'results/processed'/f'exp3_{stamp}_summary.csv').open())}
    for d in out:
        for k in ('before_mean_ms','after_mean_ms','before_sd_ms','after_sd_ms','reduction_pct'):
            if abs(d[k]-float(original[d['case']][k]))>1e-8: raise ValueError(f'Summary mismatch: {k}')
    dest=ROOT/'results/comparison'; dest.mkdir(parents=True,exist_ok=True)
    with (dest/f'exp3_{stamp}_verified.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
    figs=ROOT/'reports/figures/experiment3';figs.mkdir(parents=True,exist_ok=True)
    labels=[LABELS.get(d['case'],d['case']) for d in out]; x=list(range(len(out)))
    def paired(name,title,ylabel,bkey,akey,errors=False,log=False):
        fig,ax=plt.subplots(figsize=(10,5),layout='constrained')
        for offset,key,label,sd in [(-.19,bkey,'Before','before_sd_ms'),(.19,akey,'After','after_sd_ms')]:
            ax.bar([i+offset for i in x],[d[key] for d in out],.36,label=label,yerr=[d[sd] for d in out] if errors else None,capsize=4 if errors else 0)
        ax.set_xticks(x,labels,rotation=20,ha='right');ax.set_ylabel(ylabel);ax.set_title(title);ax.legend();ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
        if log: ax.set_yscale('log')
        fig.savefig(figs/f'{name}.png',dpi=220);plt.close(fig)
    paired('execution_time','Experiment 3: mean execution time (± sample SD; n=3)','Execution time (ms)','before_mean_ms','after_mean_ms',True,True)
    paired('shared_buffers','Experiment 3: shared buffer hits per query','Shared blocks hit (mean)','before_shared_hit_blocks_mean','after_shared_hit_blocks_mean')
    paired('temporary_blocks','Experiment 3: temporary blocks written per query','Temporary blocks written (mean)','before_temp_written_blocks_mean','after_temp_written_blocks_mean')
    fig,ax=plt.subplots(figsize=(9,4.5),layout='constrained');ax.barh(labels,[d['reduction_pct'] for d in out]);ax.invert_yaxis();ax.set_xlabel('Reduction in mean execution time (%)');ax.set_title('Experiment 3: observed relative improvement');ax.bar_label(ax.containers[0],fmt='%.1f%%',padding=4);ax.set_xlim(0,115);fig.savefig(figs/'time_reduction.png',dpi=220);plt.close(fig)
    print(f'Verified {len(rows)} plans and summary; generated CSV and four figures.')
if __name__=='__main__': main()
