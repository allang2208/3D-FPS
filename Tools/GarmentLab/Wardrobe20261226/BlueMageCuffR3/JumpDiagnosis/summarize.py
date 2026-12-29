"""Summarize blue and skin masks without treating motion as an image defect by itself."""
import csv
import math
from pathlib import Path
import statistics as stat
import sys

base=Path(sys.argv[1])/'jump'
with (base/'takeoff.csv').open(encoding='utf8') as src:
    rows=[{k:v if k in ('camera','case') else float(v) for k,v in r.items()} for r in csv.DictReader(src)]
summary=[]
def report(vals):
    frames=vals[1:13] # t = 1..12 / 60, first 200 ms
    stat_pts={k:stat.mean(r[k] for r in frames) for k in
           ('blue_change','blue_edges','skin_change','skin_edges','cpu_us','blue_pixels','skin_pixels')}
    stat_pts['peak_jump_lag_delta_cm']=max(math.dist([x['lag_'+c] for c in 'xyz'],[y['lag_'+c] for c in 'xyz'])
                             for x,y in zip(vals,frames))
    stat_pts['peak_jump_lag_origin_cm']=max(math.dist([vals[0]['lag_'+c] for c in 'xyz'],[y['lag_'+c] for c in 'xyz'])
                             for y in frames)
    return stat_pts

for camera in ('view','detail'):
    for case in dict.fromkeys(r['case'] for r in rows):
        arr=[r for r in rows if (r['camera'],r['case'])==(camera,case)]
        if [int(r['frame']) for r in arr]!=list(range(26)):raise ValueError(case)
        summary.append(dict(camera=camera,case=case,**report(arr)))

with (base/'summary.csv').open('w',encoding='utf-8-sig',newline='') as out:
    data=csv.DictWriter(out,fieldnames=list(summary[0]))
    data.writeheader()
    for r in summary:
        short={k:round(v,5) if isinstance(v,float) else v for k,v in r.items()}
        data.writerow(short)
        print(*short.values())

with (base/'steps.csv').open(encoding='utf-8') as src:
    values=list(csv.DictReader(src))
modes=[[float(row['us_for_both_arms']) for row in values if int(row['steps'])==n] for n in (2,4)]
print('2 / 4 substeps, median us and median paired difference',*[round(stat.median(seq),4) for seq in modes],
      round(stat.median(b-a for a,b in zip(*modes)),4))
