from pathlib import Path
import sys,numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from motion import *
from mathutils.bvhtree import BVHTree
d=json.loads((out/'evaluated_solo.json').read_text())
r=relative(xf(d,'reload',['WPN_root','WPN_SOCKET_Magazine','DE_MagazineB']))
outcome={}
for label in ['ext','solo']:
    r=relative(xf(d,'exchange_extended' if label=='ext' else 'reload',['WPN_root','WPN_SOCKET_Magazine','DE_MagazineB']))
    mesh=np.load(out/(label+'.npz'));v=mesh['v'];f=mesh['f']
    if label=='solo':
        ix,k=np.unique(f[mesh['ids']==5],return_inverse=True)
        v=v[ix];f=k.reshape(-1,3)
    def trans(x):return v@x[:3,:3].T+x[:3,3]
    hits=[]
    for i,(x,y) in enumerate(zip(r['WPN_SOCKET_Magazine'],r['DE_MagazineB'])):
        vp=trans(x);vs=trans(y)
        if np.any(vp.min(0)>vs.max(0)) or np.any(vp.max(0)<vs.min(0)):continue
        a,b=[BVHTree.FromPolygons(arr.tolist(),f.tolist(),all_triangles=True) for arr in (vp,vs)]
        n=len(a.overlap(b))
        if n:hits.append((i,n))
    print('HANDOFF',label,len(hits),hits[:6],max(hits,key=lambda k:k[1]) if hits else None)
    outcome[label]=hits
(out/'retained.json').write_text(json.dumps(outcome))
