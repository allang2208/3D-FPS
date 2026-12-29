"""Paired timing by test, body and timestep. Original csv units are microseconds."""
from pathlib import Path
import csv
import statistics as stats
import math
import sys
from collections import defaultdict

out=Path(sys.argv[1])
groups=defaultdict(list)
records={}
with (out/'combined.csv').open(encoding='utf-8-sig') as fp:
    for row in csv.DictReader(fp):
        d={k:(v if k in ('item','body','phase') else float(v)) for k,v in row.items()}
        d['cpu']=sum(d[k] for k in ('cuff','control','prepare','solve','write','coverage','detail'))
        d['chaos']=d['solve']+d['prepare']+d['write']
        k=(d['item'],d['body'],int(d['hz']),int(d['down']),int(d['run']),int(d['frame']))
        pair=records.setdefault(k,{})
        assert d['version'] not in pair
        pair[d['version']]=d
for key,pair in records.items():
    a,b=pair[0],pair[1]
    assert a['phase']==b['phase'] and a['first']+b['first']==1
    assert min(a['particles'],b['particles'])>0
    assert a['channels']==b['channels']==36
    groups[key[:4]+('all',)].append((a,b))
    groups[key[:4]+(a['phase'],)].append((a,b))
def quantile(x,p):
    return sorted(x)[math.ceil(p*len(x))-1]
def save(name,data):
    with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows([{k:round(v,7) if isinstance(v,float) else v for k,v in row.items()} for row in data])
timing=[]
for key,pairs in groups.items():
    for metric in ('solve','cpu','chaos','cuff','control','detail','prepare','gpu'):
        samples=[(a[metric]/1000,b[metric]/1000) for a,b in pairs if metric!='gpu' or min(a[metric],b[metric])>0]
        if not samples:continue
        old,new=zip(*samples)
        diff=[b-a for a,b in samples]
        flags=[math.dist([a['point_'+k] for k in 'xyz'],[b['point_'+k] for k in 'xyz']) for a,b in pairs]
        before=stats.fmean(old)
        after=stats.fmean(new)
        timing.append(dict(zip(('case','body','hz','down','phase'),key),metric=metric,pairs=len(old),
            old_ms=before,new_ms=after,delta_ms=stats.fmean(diff),percent_saved=100*(before-after)/before if before else 0,
            old_p50=stats.median(old),new_p50=stats.median(new),paired_p50=stats.median(diff),
            old_p95=quantile(old,.95),new_p95=quantile(new,.95),old_p99=quantile(old,.99),new_p99=quantile(new,.99),
            point_checksum_max=max(flags),point_checksum_changed=sum(i>.0001 for i in flags)))
        if metric=='solve' and key[4]=='all':
            print(*key[:4],f'{before:.4f} -> {after:.4f} ms, {timing[-1]["percent_saved"]:.2f}% saved, P95 {quantile(old,.95):.4f} -> {quantile(new,.95):.4f}, diff {max(flags):.6f}')
save('timing_ms.csv',timing)
print('pairs',len(records))
