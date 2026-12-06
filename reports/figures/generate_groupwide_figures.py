"""Generate group-wide comparisons from pinned, committed Dec 6 evidence; no DB access."""
import csv, statistics as st
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
P=ROOT/'results/processed'; O=ROOT/'results/comparison'; F=ROOT/'reports/figures/groupwide'; F.mkdir(parents=True,exist_ok=True)
def read(p):
    with p.open(newline='',encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def save(p,rows):
    with p.open('w',newline='',encoding='utf-8') as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
metrics=['tps','latency_avg_ms','latency_p95_ms']
pairs=[('E1 S01','exp1_s01_before_20261204T183617Z','exp1_s01_after_20261204T184041Z',60,'custom_orders','controlled pair')]
allrows=[]
for name,b,a,d,w,status in pairs:
    x,y=[read(P/(i+'_summary.csv')) for i in [b,a]]
    assert len(x)==len(y)==3
    for m in metrics:
        v,z=[[float(t[m]) for t in q] for q in (x,y)]
        allrows.append(dict(case=name,metric=m,before_mean=st.mean(v),after_mean=st.mean(z),before_sd=st.stdev(v),after_sd=st.stdev(z),change_pct=100*(st.mean(z)/st.mean(v)-1),runs=3,duration_seconds=d,workload=w,status=status,source=b+'; '+a))
for q in read(P/'exp3_concurrent_20261204T203749519302Z_summary.csv'):
    for m in metrics:
        b,a=[float(q[m+'_'+c+'_mean']) for c in ['before','after']]
        allrows.append(dict(case='E3 '+q['case'],metric=m,before_mean=b,after_mean=a,before_sd=float(q[m+'_before_sd']),after_sd=float(q[m+'_after_sd']),change_pct=100*(a/b-1),runs=3,duration_seconds=60,workload='single scenario query',status='controlled pair',source='exp3_concurrent_20261204T203749519302Z_summary.csv'))
save(O/'groupwide_concurrent_comparison.csv',allrows)
# Separate metric panels into individual charts; relative change, not absolute cross-host ranking.
for m in metrics:
    data=[q for q in allrows if q['metric']==m]; labels=[q['case'].replace('_',' ') for q in data]; ratio=[q['after_mean']/q['before_mean'] for q in data]
    fig,ax=plt.subplots(figsize=(9,4.8)); bars=ax.barh(labels,ratio); ax.set_xscale('log');ax.axvline(1,color='black',lw=1);ax.invert_yaxis();ax.set_xlabel('After / before (log scale; 1 = unchanged)');ax.set_title({'tps':'Throughput ratio','latency_avg_ms':'Average latency ratio','latency_p95_ms':'Mean run p95 latency ratio'}[m]);
    for b,q,v in zip(bars,data,ratio):
        if q['status'].startswith('reported'): b.set_hatch('//');b.set_alpha(.55)
        ax.annotate(f'{v:.2f}×',(v,b.get_y()+b.get_height()/2),xytext=(5,0),textcoords='offset points',va='center',fontsize=8)
    ax.set_xlim(min(.006,min(ratio)/1.8),max(120,max(ratio)*2));fig.text(.02,.015,'E1 and E3 only: distinct workloads and hosts; within-pair ratios, not a ranking.',fontsize=8);fig.tight_layout(rect=(0,.045,1,1));fig.savefig(F/(m+'_ratio.png'),dpi=180);plt.close(fig)
# query-level comparison: E1 and E3 only, pair the tested conditions explicitly
qrows=[]; e1=read(P/'exp1_query_level_20261204T183535Z_summary.csv')
for before,after,label in [('s01_before_no_index','s01_after_composite_index','E1 S01'),('s08_baseline_workmem_4MB','s08_after_workmem_32MB','E1 S08 memory'),('s08_baseline_workmem_4MB','s08_after_v2_indexes_workmem_4MB','E1 S08 index')]:
    for q in [x for x in e1 if x['condition']==before]:
        a=next(x for x in e1 if x['condition']==after and x['query_id']==q['query_id']);bval=float(q['mean_of_run_means_ms']);aval=float(a['mean_of_run_means_ms']);qrows.append(dict(case=label+' '+q['query_id'],before_ms=bval,after_ms=aval,reduction_pct=100*(1-aval/bval),source='exp1_query_level_20261204T183535Z_summary.csv'))
for q in read(P/'exp3_20261204T202741094192Z_summary.csv'):
    qrows.append(dict(case='E3 '+q['case'],before_ms=float(q['before_mean_ms']),after_ms=float(q['after_mean_ms']),reduction_pct=float(q['reduction_pct']),source='exp3_20261204T202741094192Z_summary.csv'))
save(O/'groupwide_query_comparison.csv',qrows)
fig,ax=plt.subplots(figsize=(10,7)); ax.barh([q['case'].replace('_',' ') for q in qrows],[q['reduction_pct'] for q in qrows]); ax.axvline(0,color='black');ax.invert_yaxis();ax.set_xlabel('Execution-time reduction (%) — negative = slower');ax.set_title('Query-level optimization outcomes (E1 and E3)');fig.text(.02,.015,'S08 compares to 4 MB baseline; E3 planner-cost timing is inconclusive. Different queries, not a ranking.',fontsize=8);fig.tight_layout(rect=(0,.045,1,1));fig.savefig(F/'query_reduction.png',dpi=180);plt.close(fig)
# detection matrix and scores, all explicitly proposals
s=read(ROOT/'experiments/tool_evaluations/observed_detection_scores.csv'); keys=['pgbadger_proposed','pgmustard','dbforge_proposed','postgresqltuner']; mat=np.array([[int(x[k]) for k in keys] for x in s]); assert mat.shape==(8,4) and ((mat>=0)&(mat<=2)).all()
fig,ax=plt.subplots(figsize=(7,5.6)); im=ax.imshow(mat,vmin=0,vmax=2,cmap='Blues',aspect='auto');ax.set_xticks(range(4),['pgBadger','pgMustard','dbForge','postgresqltuner'],rotation=15);ax.set_yticks(range(8),[q['scenario_id'] for q in s]);
for i in range(8):
    for j in range(4):ax.text(j,i,str(mat[i,j]),ha='center',va='center',color='white' if mat[i,j]==2 else 'black')
ax.set_title('Scenario detection scores — final cross-review');fig.colorbar(im,ax=ax,ticks=[0,1,2]);fig.text(.02,.015,'Totals: '+', '.join(f'{k} {v}/16' for k,v in zip(['pgBadger','pgMustard','dbForge','postgresqltuner'],mat.sum(axis=0)))+'; final team scores.',fontsize=8);fig.tight_layout(rect=(0,.04,1,1));fig.savefig(F/'detection_heatmap.png',dpi=180);plt.close(fig)
# overhead measured configurations (not per-tool cost)
ov=read(P/'overhead_20261206T183549Z.csv')  # canonical interleaved run (3 x 60 s, rotated order); 145736Z is superseded (drift)
b=float(ov[0]['tps_mean']);save(O/'groupwide_overhead_comparison.csv',[dict(**q,tps_change_pct=100*(float(q['tps_mean'])/b-1)) for q in ov])
fig,ax=plt.subplots(figsize=(7.5,4)); bars=ax.bar(['Minimal','Stats + slow logs','Full logging'],[float(q['tps_mean']) for q in ov],yerr=[float(q['tps_stddev']) for q in ov],capsize=6)
ax.bar_label(bars,labels=[f"{float(q['tps_mean']):.1f} ± {float(q['tps_stddev']):.1f}" for q in ov],label_type='center',color='white');ax.set_ylabel('Mean TPS (3 runs × 60 s, ± SD)');ax.set_title('Logging overhead: differences are within run-to-run variation')
fig.tight_layout();fig.savefig(F/'monitoring_overhead.png',dpi=180);plt.close(fig)


# Corrected E2: targeted inserts and scan, never the rejected TPS comparisons.
e2=read(P/'exp2_20261206T183136Z_summary.csv')
e2rows=[]
for case in ('S02','S03','S04'):
    b,a=[next(x for x in e2 if x['scenario']==case and x['condition']==c) for c in ('before','after')]
    for m in ('mean_of_run_means_ms','mean_wal_bytes','orders_index_bytes','customers_index_bytes','orders_heap_bytes','dead_tuple_percent'):
        v,w=float(b[m]),float(a[m]);e2rows.append(dict(case=case,metric=m,before=v,after=w,change_pct=100*(w/v-1) if v else '',source='exp2_20261206T183136Z_summary.csv'))
save(O/'groupwide_exp2_comparison.csv',e2rows)
fig,ax=plt.subplots(figsize=(8,4.6)); data=[q for q in e2rows if q['metric']=='mean_of_run_means_ms']; pos=np.arange(3);ax.bar(pos-.18,[q['before'] for q in data],.36,label='Before');ax.bar(pos+.18,[q['after'] for q in data],.36,label='After');ax.set_xticks(pos,['S02: insert','S03: insert','S04: scan']);ax.set_ylabel('Mean execution time (ms)');ax.set_title('Experiment 2: corrected targeted measurements');ax.legend();fig.tight_layout();fig.savefig(F/'exp2_targeted_times.png',dpi=180);plt.close(fig)

print("Generated 4 comparison CSVs and 7 figures;",len(allrows),"concurrent metric rows,",len(qrows),"query pairs; scores",mat.sum(axis=0).tolist())
