"""Separate original bone groups. Use the recorded coordinates and measured spheres."""
from pathlib import Path
import json
import numpy as np
import sys
import csv
from scipy.spatial.distance import cdist

root=Path(sys.argv[1])
project=Path(__file__).resolve().parents[4]
caps=json.loads((project/'SourceAssets/KaitlinPlayer20261023/robe_collision.json').read_text(encoding='utf-8'))['capsules']
dtype=np.dtype([('frame','<i4'),('side','<i4'),('points','<f4',(1920,3)),('body','<f4',(66,7))])
def group(b):
    return next((s for s in ('pelvis','spine','thigh','calf','foot','upperarm','lowerarm','hand') if b.startswith(s)))
indices=[group(c['bone']) for c in caps]
unique=list(dict.fromkeys(indices))
lookup=np.array([unique.index(i) for i in indices])
out=[]
for file in sorted(root.glob('*.bin')):
    rows=np.fromfile(file,dtype=dtype)
    assert len(rows)>0 and len(rows)%2==0
    # Bone order and scale must agree with the fitting source at capture.
    assert np.allclose(rows['body'][:,:,6],[c['radius'] for c in caps],rtol=1e-4)
    for side in (0,1):
        hit=np.zeros((len(unique),3),dtype=np.int64)
        depth=np.zeros(len(unique))
        for entry in rows[rows['side']==side]:
            p=entry['points'].astype('f8')
            c=entry['body'].astype('f8')
            a=c[:,:3]
            ab=c[:,3:6]-a
            r=c[:,6]
            n2=(ab*ab).sum(axis=1)
            j,k=np.where(cdist(p,a+ab*.5,'sqeuclidean')<=(r+.5*np.sqrt(n2)+.5)**2)
            d=p[j]-a[k]
            t=np.clip((d*ab[k]).sum(axis=1)/np.maximum(1e-18,n2[k]),0,1)
            into=r[k]-np.linalg.norm(d-t[:,None]*ab[k],axis=1)
            # Count a particle at most once per bone group and pose.
            closest=np.full((len(unique),len(p)),-np.inf)
            np.maximum.at(closest,(lookup[k],j),into)
            depth=np.maximum(depth,closest.max(axis=1))
            for i,threshold in enumerate((-.38,.1,.5)):
                hit[:,i]+=(closest>threshold).sum(axis=1)
        for idx,tag in enumerate(unique):
            out.append(dict(name=file.stem,version=side,group=tag,contact_band=int(hit[idx,0]),
                            over1mm=int(hit[idx,1]),over5mm=int(hit[idx,2]),max_depth_mm=round(10*depth[idx],5)))
with (root/'contacts.csv').open('w',encoding='utf-8-sig',newline='') as d:
    w=csv.DictWriter(d,fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
for g in unique:
    print(g,[(sum(r['contact_band'] for r in out if r['group']==g and r['version']==s),
              sum(r['over1mm'] for r in out if r['group']==g and r['version']==s),
              max(r['max_depth_mm'] for r in out if r['group']==g and r['version']==s)) for s in (0,1)])
