"""Recompute concurrent Experiment 3 summaries from pgbench text and transaction logs."""
import argparse, csv, json, math, re, statistics as st
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def percentile(values,p):
    values=sorted(values); rank=(len(values)-1)*p; lo=math.floor(rank); hi=math.ceil(rank)
    return values[lo]+(values[hi]-values[lo])*(rank-lo)

def require(ok,msg):
    if not ok: raise ValueError(msg)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--stamp',required=True); p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]); p.add_argument('--output-root',type=Path); args=p.parse_args()
    root=args.root; output=args.output_root or root; prefix='exp3_concurrent_'+args.stamp
    raw=root/'results/raw'/prefix; processed=root/'results/processed'; protocol=json.loads((raw/'protocol.json').read_text()); parameters=protocol['parameters']
    rows=list(csv.DictReader((processed/(prefix+'_per_run.csv')).open())); expected={(c,k,r) for c in protocol['cases'] for k in ('before','after') for r in range(1,parameters['runs']+1)}
    require(len(rows)==len(expected) and {(r['case'],r['condition'],int(r['run'])) for r in rows}==expected,'Unexpected runs')
    for r in rows:
        tag=f"{r['case']}_{r['condition']}_{r['run']}"; txt=(raw/(tag+'_pgbench.txt')).read_text(); logs=sorted((raw/tag).glob('tx.*')); vals=[float(line.split()[2])/1000 for path in logs for line in path.read_text().splitlines() if line.strip()]
        def extract(pattern): return float(re.search(pattern,txt).group(1))
        for field,pattern in [('number of clients','clients'),('number of threads','threads'),('duration','duration')]:
            require(extract(field+r': (\d+)')==parameters[pattern],tag+' parameter mismatch')
        require(extract(r'number of failed transactions: (\d+)')==0,tag+' failed transactions')
        n=int(extract(r'number of transactions actually processed: (\d+)')); require(n==len(vals)==int(r['transactions_processed'])==int(r['logged_tx_samples']),tag+' count mismatch')
        for key,v,tol in [('tps',extract(r'tps = ([\d.]+)'),1e-6),('latency_avg_ms',extract(r'latency average = ([\d.]+)'),.001),('latency_p50_ms',percentile(vals,.5),.001),('latency_p95_ms',percentile(vals,.95),.001),('latency_p99_ms',percentile(vals,.99),.001)]:
            require(abs(float(r[key])-v)<=tol+1e-9,tag+' '+key+' mismatch')
    metrics=['tps','latency_avg_ms','latency_p95_ms']; result=[]
    for case in protocol['cases']:
        row={'case':case,'runs_per_condition':parameters['runs']}
        for m in metrics:
            b,a=([float(r[m]) for r in rows if r['case']==case and r['condition']==k] for k in ('before','after')); bm,am=st.mean(b),st.mean(a)
            row.update({m+'_before_mean':bm,m+'_after_mean':am,m+'_before_sd':st.stdev(b),m+'_after_sd':st.stdev(a),m+'_improvement_pct':100*((am-bm) if m=='tps' else (bm-am))/bm})
        result.append(row)
    original=list(csv.DictReader((processed/(prefix+'_summary.csv')).open())); require(len(original)==len(result),'Summary count mismatch')
    for a,b in zip(result,original):
        require(a['case']==b['case'],'Summary case mismatch')
        for k in a:
            if k!='case': require(math.isclose(float(a[k]),float(b[k]),rel_tol=1e-9,abs_tol=1e-9),'Summary mismatch '+k)
    comparison=output/'results/comparison'; comparison.mkdir(parents=True,exist_ok=True)
    with (comparison/(prefix+'_verified.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(result[0])); w.writeheader(); w.writerows(result)
    figures=output/'reports/figures/experiment3'; figures.mkdir(parents=True,exist_ok=True)
    for m,title,unit in [('tps','Concurrent throughput','Transactions/s'),('latency_avg_ms','Mean transaction latency','Milliseconds'),('latency_p95_ms','Mean run p95 latency','Milliseconds')]:
        fig,axs=plt.subplots(1,3,figsize=(10,3.9),layout='constrained')
        for ax,r,label in zip(axs,result,['S05: work_mem','S06: date predicate','S07: join cast']):
            means=[r[m+'_before_mean'],r[m+'_after_mean']]; sd=[r[m+'_before_sd'],r[m+'_after_sd']]
            bars=ax.bar(['Before','After'],means,yerr=sd,capsize=4); ax.set_title(label); ax.set_ylabel(unit); ax.set_ylim(0,max(v+s for v,s in zip(means,sd))*1.25); ax.bar_label(bars,fmt='%.2f',padding=3); ax.grid(axis='y',alpha=.2)
        fig.suptitle(title+' | 3 runs per condition (mean ± sample SD)'); fig.savefig(figures/('concurrent_'+m+'.png'),dpi=220); plt.close(fig)
    print(f'Verified {len(rows)} runs, {sum(int(r["logged_tx_samples"]) for r in rows):,} transaction samples; generated comparison CSV and three figures.')
if __name__=='__main__': main()
