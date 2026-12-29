"""Paired analysis of the owner wardrobe commandlet. Inputs and outputs use microseconds."""
import csv
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median, fmean
from math import dist, ceil

root = Path(sys.argv[1])
counter = '-ClothCounter' in (root.parent/'capture.json').read_text(encoding='utf-8-sig')
pairs = defaultdict(dict)
with (root/'combined.csv').open(encoding='utf-8-sig') as src:
    for row in csv.DictReader(src):
        r = {k:v if k in ('item','body','phase') else float(v) for k,v in row.items()}
        r['chaos'] = r['prepare']+r['solve']+r['write']
        r['driver'] = r['cuff']+r['control']+r['detail']+r['coverage']
        r['cpu'] = r['driver']+r['chaos']
        key = tuple(r[k] for k in ('item','body','hz','down','run','frame'))
        assert r['version'] not in pairs[key]
        pairs[key][r['version']] = r

def p(v,t):
    return sorted(v)[max(0,ceil(len(v)*t)-1)]

def summarize(rows,field):
    a=[x[field] for x,y in rows]
    b=[y[field] for x,y in rows]
    d=[y-x for x,y in zip(a,b)]
    ab=[z for z,(x,y) in zip(d,rows) if x['first']]
    ba=[z for z,(x,y) in zip(d,rows) if y['first']]
    # Mean of the middle 90% of paired differences. Keep all spikes in raw statistics.
    ordered=sorted(d)
    trim=int(len(d)*.05)
    return dict(n=len(rows),old_mean=fmean(a),new_mean=fmean(b),diff=fmean(d),
                old50=median(a),new50=median(b),old95=p(a,.95),new95=p(b,.95),
                old99=p(a,.99),new99=p(b,.99),delta50=median(d),delta95=p(d,.95),
                trimmed_delta=fmean(ordered[trim:len(d)-trim]),
                old_first_delta=median(ab) if ab else None,new_first_delta=median(ba) if ba else None)

groups=defaultdict(list)
proof=defaultdict(list)
for (item,body,hz,down,run,frame),pair in pairs.items():
    a,b=pair[0],pair[1]
    assert a['first']+b['first']==1
    assert a['phase']==b['phase']
    assert a['particles']==b['particles']>0
    assert a['channels']==b['channels']==(36 if 'robe' in item else 0)
    angle={2:'old_vs_old',1:'down',0:'flat' if counter else 'shallow'}[down]
    hz=int(hz)
    phase=b['phase']
    for family in (item,'robes' if 'robe' in item else 'armor'):
        groups[(family,'all',hz,angle,'all')].append((a,b))
        groups[(family,'all',hz,angle,phase)].append((a,b))
    groups[(item,body,hz,angle,'all')].append((a,b))
    if hz==60 and down==1:
        proof[(item,body)].append((a,b))
        if 'robe' in item:
            groups[('robes','run%d'%run,hz,angle,'all')].append((a,b))

def save(name, data):
    with (root/name).open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=list(data[0]))
        writer.writeheader()
        for line in data:
            writer.writerow({k:round(v,5) if isinstance(v,float) else v for k,v in line.items()})

stats=[]
for (item,body,hz,angle,phase),rows in groups.items():
    for field in ('cpu','driver','chaos','solve','cuff','control','detail','prepare','write','coverage','gpu'):
        filtered = rows if field!='gpu' else [(a,b) for a,b in rows if min(a['gpu'],b['gpu'])>0]
        if not filtered:continue
        desc=dict(item=item,body=body,hz=hz,angle=angle,phase=phase,metric=field)
        stats.append(dict(**desc,**summarize(filtered,field)))
save('cost_us.csv',stats)
bindings=[]
for (item,body),rows in proof.items():
    def span(k):
        samples=[b[k] for a,b in rows]
        return {k+'_min':min(samples),k+'_max':max(samples)}
    delta=[dist([a[k] for k in ('point_x','point_y','point_z')],[b[k] for k in ('point_x','point_y','point_z')]) for a,b in rows]
    noise=[abs(v['repeat']-v['gpu']) for pair in rows for v in pair if v['repeat']>0 and v['gpu']>0]
    bindings.append(dict(item=item,body=body,pairs=len(rows),**span('particles'),**span('panels'),**span('channels'),**span('blend'),
        checksum_changed=sum(x>.0001 for x in delta),checksum_max=max(delta),
        gpu_repeats=len(noise),repeat_abs_median_us=median(noise) if noise else None,
        repeat_abs_p95_us=p(noise,.95) if noise else None))
save('active.csv',bindings)
print('Pairs',len(pairs),'Bindings',len(bindings))
for x in stats:
    if x['body']=='all' and x['phase']=='all' and x['metric'] in ('cpu','gpu') and (x['item']=='robes' or (x['hz']==60 and x['angle']=='down')):
        print(x['item'],x['hz'],x['angle'],x['metric'],*[round(x[k],2) for k in ('n','old50','new50','old95','new95','old_mean','new_mean','delta50','trimmed_delta')])
