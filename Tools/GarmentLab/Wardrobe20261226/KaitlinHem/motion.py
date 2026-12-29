"""Compare observed cloth motion and original-body contact at matched poses."""
from pathlib import Path
from scipy.spatial.distance import cdist
import numpy as np
import csv
import sys

root=Path(sys.argv[1])
dtype=np.dtype([('frame','<i4'),('side','<i4'),('p','<f4',(1920,3)),('caps','<f4',(66,7))])

def signed_depth(pos,shapes):
    # Filter by a sphere containing the full capsule, then use exact ball-to-line
    # distance. Positive numbers are penetration into the original body volumes.
    a=shapes[:,:3]
    ab=shapes[:,3:6]-a
    r=shapes[:,6]
    n2=(ab*ab).sum(axis=1)
    out=np.zeros(len(pos))
    point,k=np.where(cdist(pos,a+ab*.5,'sqeuclidean')<=(r+np.sqrt(n2)*.5)**2)
    d=pos[point]-a[k]
    t=np.clip((d*ab[k]).sum(axis=1)/np.maximum(1e-16,n2[k]),0.,1.)
    np.maximum.at(out,point,r[k]-np.linalg.norm(d-ab[k]*t[:,None],axis=1))
    return out

def analyze(file):
    rows=np.fromfile(file,dtype=dtype)
    rows.sort(order=('frame','side'))
    assert len(rows)>0 and len(rows)%2==0
    assert np.all(rows['frame']==np.arange(len(rows))//2)
    assert np.all(rows['side']==np.arange(len(rows))%2)
    assert np.array_equal(rows['caps'][::2],rows['caps'][1::2])
    hz=int(file.stem.split('_')[-1])
    pose=rows['p'].astype('f8').reshape(-1,2,1920,3)
    parts=rows['caps'].astype('f8').reshape(-1,2,66,7)
    assert np.isfinite(pose).all() and np.isfinite(parts).all()
    diff=np.linalg.norm(pose[:,0]-pose[:,1],axis=-1)
    low=pose[0,0,:,2]<np.percentile(pose[0,0,:,2],25)
    free=pose[0,0,:,2]<np.percentile(pose[0,0,:,2],75)
    d=dict(name=file.stem,frames=len(pose),points=diff.size,
           mean_mm=10*diff.mean(),p95_mm=10*np.percentile(diff,95),p99_mm=10*np.percentile(diff,99),max_mm=10*diff.max(),
           body_travel_cm=np.max(np.linalg.norm(parts[:,0,:,:3]-parts[0,0,:,:3],axis=-1)))
    for side,name in enumerate(('old','new')):
        points=pose[:,side]
        depth=np.stack([signed_depth(p,c) for p,c in zip(points,parts[:,side])])
        vel=np.diff(points,axis=0)*hz
        amp=points-points.mean(axis=0)
        d[name+'_sway_rms_cm']=np.sqrt((amp[:,low]**2).sum(axis=-1).mean())
        d[name+'_speed_rms_cms']=np.sqrt((vel[:,low]**2).sum(axis=-1).mean())
        d[name+'_penetrating']=int((depth>.001).sum())
        d[name+'_depth_max_mm']=10*depth.max()
        d[name+'_depth_mean_mm']=10*depth.mean()
        d[name+'_over1mm']=int((depth>.1).sum())
        d[name+'_free_over1mm']=int((depth[:,free]>.1).sum())
        d[name+'_free_max_mm']=10*depth[:,free].max()
        d[name+'_free_mean_mm']=10*depth[:,free].mean()
        d[name+'_hem_max_mm']=10*depth[:,low].max()
    for metric in ('sway_rms_cm','speed_rms_cms'):
        d[metric+'_percent']=100.*(d['new_'+metric]/max(d['old_'+metric],1e-9)-1.)
    return {k:round(float(v),7) if isinstance(v,(np.floating,float)) else v for k,v in d.items()}

out=[]
for path in sorted(root.glob('*.bin')):
    data=analyze(path)
    out.append(data)
    print(path.stem,*[round(data[k],4) for k in ('mean_mm','p95_mm','max_mm','sway_rms_cm_percent','speed_rms_cms_percent','old_depth_max_mm','new_depth_max_mm','old_over1mm','new_over1mm')])
if not out:raise SystemExit('No observations')
with (root/'motion.csv').open('w',encoding='utf-8-sig',newline='') as dest:
    writer=csv.DictWriter(dest,fieldnames=list(out[0]))
    writer.writeheader()
    writer.writerows(out)
