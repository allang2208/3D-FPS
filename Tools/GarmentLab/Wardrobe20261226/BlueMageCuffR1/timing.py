"""Summarise warmed adjacent D3D12 captures and the actual dual-arm tick. No I/O in measured regions."""
import csv
import json
from pathlib import Path
import statistics as stats
import sys

work=Path(__file__).resolve().parents[4]/'Work/BlueMageCuffR1'
def describe(values):
    return dict(avg=round(stats.mean(values),3), median=round(stats.median(values),3),
                p95=round(stats.quantiles(values,n=100,method='inclusive')[94],3))

def summary(inputs):
    results={}
    for action,folder in zip(('reload','swing'),inputs):
        with (work/folder/action/'timing.csv').open(encoding='utf-8-sig') as src:
            rows=list(csv.DictReader(src))
        for view in ('view','detail'):
            pairs={}
            for row in rows:
                if row['view']==view:
                    key=int(row['run']),int(row['frame'])
                    pairs.setdefault(key,{})[int(row['version'])]=row
            assert pairs and all(set(x)=={0,1} for x in pairs.values())
            for field in ('cpu_us','gpu_us'):
                d={key:[float(p[i][field])for i in (0,1)] for key,p in pairs.items()}
                valid={k:v for k,v in d.items() if min(v)>=0}
                if not valid:raise ValueError('Missing timestamps '+field)
                old,new=zip(*valid.values())
                diff=[r-l for l,r in valid.values()]
                results[f'{action}_{view}_{field}']=dict(pairs=len(valid),invalid=len(d)-len(valid),
                    old=describe(old),r1=describe(new),paired_delta=describe(diff),
                    run_delta=[round(stats.median(r-l for (n,_),(l,r) in valid.items() if n==run),3)
                               for run in sorted(set(a for a,_ in valid))])
    return results

if __name__=='__main__':
    s=summary(sys.argv[1:3])
    print(json.dumps(s,ensure_ascii=False))
    if len(sys.argv)>3:Path(sys.argv[3]).write_text(json.dumps(s,indent=2),encoding='utf8')
