"""Timing sensitivity for the fixed 4-round StockR3_01 schedule. Keep all raw rows."""
import csv
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
import sys

folder=Path(sys.argv[1])
groups=defaultdict(list)
spikes=[]
for action in ('reload','swing'):
    with (folder/action/'stock-vs-r3.csv').open(encoding='utf-8-sig') as stream:
        data=list(csv.DictReader(stream))
    # Ordinals include the six startup captures and the 24-pose warmup in
    # each visible scene: two draws per pose and another at frames 0,4,...20.
    index=6
    phase=Counter()
    pairs=[]
    for scene in ('view','detail','grid4','grid16'):
        index+=54
        for row in data:
            if row['scene']!=scene:continue
            names=['stock_gpu_us','r3_gpu_us']
            if int(row['first']):names.reverse()
            if int(row['frame'])%4==0:names.append('repeat_gpu_us')
            order=[index+1,index+2]
            for key in names:
                index+=1
                elapsed=int(row[key])
                if elapsed>1e6/60:
                    phase[index%255]+=1
                    spikes.append([action,scene,row['run'],row['frame'],key,index,index%255,elapsed])
            pairs.append((scene,order,(int(row['r3_gpu_us'])-int(row['stock_gpu_us']))/1000))
    # Period spotted after sampling. This diagnostic isn't the headline estimator.
    mode,n=phase.most_common(1)[0]
    print(action,'spikes',sum(phase.values()),'at dominant phase',n,'phase',mode)
    for scene,order,delta in pairs:
        groups[scene].append((any(i%255==mode for i in order),delta))

with (folder/'spikes.csv').open('w',newline='',encoding='utf-8-sig') as f:
    out=csv.writer(f)
    out.writerow(['action','scene','run','frame','draw','ordinal','phase_mod_255','us'])
    out.writerows(spikes)
for scene,rows in groups.items():
    rest=[d for flagged,d in rows if not flagged]
    print(scene,'all pairs',len(rows),'mean delta ms',round(mean(d for _,d in rows),5),
          'off-phase pairs',len(rest),'off-phase mean delta ms',round(mean(rest),5))
