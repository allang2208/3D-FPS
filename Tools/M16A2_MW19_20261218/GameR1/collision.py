from pathlib import Path
import json,numpy as np
from mathutils.bvhtree import BVHTree
T=Path(__file__).resolve().parent
W=T.parents[2]/'Work'/T.parent.name;U=W/T.name
d=U/'Contact'
skin=np.load(d/'skin.npz');coeff=skin['coeff'];tri=skin['tri'].tolist()
hw=np.load(W/'surfaces.npz')
parts=json.loads((W/'pieces.json').read_text('utf8'))
def bvh(p,t):return BVHTree.FromPolygons(p.tolist(),t,all_triangles=True,epsilon=0.)
result={}
for fn in sorted(d.glob('*_*.npz')):
    v,f=fn.stem.split('_',1)
    x=np.vstack([hw[str(i)][:,:3] for i,(grp,name,b,ma) in enumerate(parts) if (grp==v and b in ['WPN_root','WPN_M16Handguard']) or grp==f]).reshape(-1,3,3)
    x=x[(x[:,:,1].max(1)>20.5)&(x[:,:,1].min(1)<52.)]
    obj=bvh(x.reshape(-1,3),np.arange(x.size//3).reshape(-1,3).tolist())
    data=np.load(fn);poses=data['pose'];times=data['t'];rec=[]
    for j in range(0,len(poses),32):
        z=poses[j:j+32]
        xyz=coeff@z[:,:,:3,:].transpose(0,1,3,2).reshape(len(z),-1,3)
        for i,p in enumerate(xyz):
            if p[:,1].max()<18 or p[:,0].max()<-8.:continue
            hits=bvh(p,tri).overlap(obj)
            if hits:rec.append([j+i,round(float(times[j+i]),5),len(set(a for a,b in hits))])
    result[fn.stem]=dict(samples=len(times),hits=rec)
    (U/'contact.json').write_text(json.dumps(result,indent=1),'utf8')
    print(fn.stem,len(poses),len(rec),rec[:2],flush=True)
