"""Per-view stable windows. Retain all positive GPU results, including outliers."""
import csv,statistics as st,math,json,sys,re
from pathlib import Path
root=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA49')
batch=sys.argv[1] if len(sys.argv)>1 else 'Day'
folder=root/batch
rows=list(csv.DictReader((folder/'frames.csv').open(encoding='utf-8-sig')))
report=(folder/'run.txt').read_text(encoding='utf-8-sig')
if 'FINISH reason=complete failures=0' not in report:raise RuntimeError('Incomplete run')
def pct(xs,q):
    x=sorted(xs);i=(len(x)-1)*q
    return round(x[math.floor(i)]+(x[math.ceil(i)]-x[math.floor(i)])*(i%1),4)
summary={}
for cam in dict.fromkeys(t['view'] for t in rows):
    shots=re.findall('SHOT '+cam+'_[^ ]+ (at=.*)',report)
    if len(shots)!=2 or shots[0]!=shots[1]:raise RuntimeError((cam,shots))
    rec={'camera':shots[0],'byVersion':{}}
    group=[v for v in rows if v['view']==cam]
    for version in ('V48','V49'):
        data=[r for r in group if r['variant']==version]
        if len(data)!=400:raise RuntimeError((version,cam,len(data)))
        result={}
        for name in ('gpu_ms','wall_ms','draw_ms','game_ms'):
            sample=[float(r[name]) for r in data if float(r[name])>0]
            result[name]=dict(n=len(sample),p50=pct(sample,.5),p95=pct(sample,.95),mean=round(st.mean(sample),4)) if sample else None
        rec['byVersion'][version]=result
    for field in ('gpu_ms','wall_ms'):
        med=[]
        for p in range(8):
            block=[float(r[field]) for r in group if int(r['pass'])==p and float(r[field])>0]
            if not block:break
            med.append(pct(block,.5))
        if len(med)==8:
            variants={int(r['pass']):r['variant'] for r in group}
            assert all({variants[i],variants[i+1]}=={'V48','V49'} for i in range(0,8,2))
            deltas=[round((med[i+1]-med[i])*(1 if variants[i]=='V48' else -1),4) for i in range(0,8,2)]
            rec[field]={'blocks':med,'deltas':deltas,'paired_median':round(st.median(deltas),4)}
    summary[cam]=rec
    print(cam,'GPU',[(k,v['gpu_ms']['p50'],v['gpu_ms']['p95']) if v['gpu_ms'] else None for k,v in rec['byVersion'].items()],rec.get('gpu_ms',{}).get('deltas'), 'wall',rec['wall_ms']['paired_median'])
(folder/'stats.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
