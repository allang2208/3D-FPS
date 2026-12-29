"""Use identical vertex sets across clips/runs. Retain old/old and old/new data."""
from pathlib import Path
from scipy.spatial.distance import cdist
import sys
import numpy as np
import csv

dtype=np.dtype([('frame','<i4'),('side','<i4'),('points','<f4',(1920,3)),('body','<f4',(66,7))])
reference=Path(sys.argv[1])
dest=Path(sys.argv[2])
reference_p=np.fromfile(reference/'Cover46_60.bin',dtype=dtype,count=1)['points'][0]
order=reference_p[:,2].argsort()
lengths=[480,960,1440,1920]
def depth(p,c):
    a=c[:,:3]
    ab=c[:,3:6]-a
    r=c[:,6]
    n2=(ab*ab).sum(axis=1)
    pt,i=np.where(cdist(p,a+ab*.5,'sqeuclidean')<=(r+np.sqrt(n2)*.5)**2)
    d=p[pt]-a[i]
    t=np.clip((d*ab[i]).sum(axis=1)/np.maximum(1.e-17,n2[i]),0.,1.)
    out=np.zeros(len(p))
    np.maximum.at(out,pt,r[i]-np.linalg.norm(d-ab[i]*t[:,None],axis=-1))
    return out
def byrun(source):
    for path in sorted(source.glob('*_60.bin')):
        data=np.fromfile(path,dtype=dtype)
        assert len(data)>0 and len(data)%180==0
        for side in (0,1):
            row=data[data['side']==side]
            assert (row['frame']==np.arange(len(row))).all()
            for i in range(len(row)//90):
                trial=row[90*i:90*(i+1)]
                pos=trial['points'].astype(float)
                dist=10*np.stack([depth(p,c) for p,c in zip(pos,trial['body'].astype(float))])
                hem=pos[:,order[:480]]
                shape=np.sqrt(np.mean(((hem-hem.mean(axis=0))**2).sum(axis=-1)))
                speed=np.sqrt(np.mean((np.diff(hem,axis=0)**2).sum(axis=-1)))*60
                for n in lengths:
                    d=dist[:,order[:n]]
                    yield dict(sample=source.parent.name,case=path.stem,version=side,run=i,lowest_percent=n*100//1920,
                        pointframes=d.size,over1mm=int((d>1).sum()),over5mm=int((d>5).sum()),worst_mm=d.max(),
                        mean_depth_mm=d.mean(),rms_cm=shape,rms_speed_cms=speed)
rows=[]
for src in sys.argv[3:]:
    rows.extend(byrun(Path(src)))
with dest.open('w',encoding='utf-8-sig',newline='') as file:
    writer=csv.DictWriter(file,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
for name in sorted(set(r['case'] for r in rows)):
    both=[[r for r in rows if r['case']==name and r['version']==i] for i in (0,1)]
    print(name, 'rounds',len(both[0])//4)
    for n in (25,50,75,100):
        pair=[[r for r in group if r['lowest_percent']==n] for group in both]
        print(n,[(sum(r['over1mm'] for r in g),sum(r['over5mm'] for r in g),round(float(max(r['worst_mm'] for r in g)),3)) for g in pair])
    print('rms % changes',*[round(float(100*(np.mean([r[k] for r in both[1]])/np.mean([r[k] for r in both[0]])-1)),4) for k in ('rms_cm','rms_speed_cms')])
