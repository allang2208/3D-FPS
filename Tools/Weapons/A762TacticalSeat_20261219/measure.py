"""Use the render LOD of the saved parts, in local art mm. Preserve the hand contact region."""
from pathlib import Path
import sys,numpy as np,json
from scipy.spatial import cKDTree
from common import *
src,w,batch,base=map(Path,sys.argv[1:5])
saved=json.loads((batch/'saved.json').read_text())
bind=np.array(json.loads((src/'bind.json').read_text()))
def unpack(key,sub='Release'):
    with (batch/sub/(key+'.bin')).open('rb') as h:
        nv,ni=np.fromfile(h,'<i4',2)
        p=np.fromfile(h,'<f4',nv*3).reshape(-1,3).astype('d')
        f=np.fromfile(h,'<i4',ni).reshape(-1,3)
        ids=np.fromfile(h,'<i4')
    return p,f,ids
def compact(key,p,f):
    used,indices=np.unique(f.ravel(),return_inverse=True)
    np.savez(w/(key+'.npz'),p=p[used],f=indices.reshape(-1,3))
def change(a,b):
    return max(cKDTree(a).query(b)[0].max(),cKDTree(b).query(a)[0].max())
report={}
for key,rec in saved.items():
    p,f,ids=unpack(key)
    if key in labels:
        local=(p-bind[:3,3]*1000)@np.linalg.inv(bind[:3,:3]).T
        rail=f[ids==rec['seat']]
        compact(key+'_rail',local,rail)
        d=np.load(w/('FactoryTwin.npz' if key=='factory' else 'EMKeeper.npz'))
        report[key]=dict(rail_tris=len(rail),max_vertex_error_mm=change(d['p'],local[rail.ravel()]))
    else:
        compact(key+'_result',p,f)
        compact(key+'_seat',p,f[ids==rec['seat']])
        x,y,m=unpack(key,'Inputs')
        def held(p,f,idx):
            v=p[f[idx].ravel()]
            return v if key.startswith('light') else v[v[:,2]<18.59]
        hand0=held(x,y,m!=rec['seat']);hand1=held(p,f,ids!=rec['seat'])
        report[key]=dict(verts=len(hand1),remaining_body_delta_mm=change(hand0,hand1),tris=len(f),mount_tris=int((ids==rec['seat']).sum()),max_z=p[f.ravel(),2].max())
    print(key,report[key])
(batch/'measure.json').write_text(json.dumps(report,indent=2))
