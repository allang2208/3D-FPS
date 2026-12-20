"""Triangle check of the hand surface during the actual sampled free motions."""
from pathlib import Path
import numpy as np,json,sys
from mathutils.bvhtree import BVHTree
w=Path(__file__).resolve().parents[3]/'Work/ASH12_Oden_Game_20261218/SupportR2'
d=w/('Unwrap' if '--unwrap' in sys.argv else 'Moving')
def bvh(p,t):
    return BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True,epsilon=0.)
def test(poses,keys,mount,kind,hardware,bins):
    a=np.load(w/'Moving'/(kind+'.npz'));coeff=a['coeff'];bind=a['bind'];t=a['t']
    lo=mount.min((0,1));hi=mount.max((0,1))
    out={};count=0
    for start in range(0,len(poses),24):
        batch=poses[start:start+24]@bind
        xyz=coeff@batch[:,:,:3].transpose(0,1,3,2).reshape(len(batch),-1,3)
        active=(xyz.max(1)>=lo).all(1)&(xyz.min(1)<=hi).all(1)
        for i in np.flatnonzero(active):
            p=xyz[i]
            # Filter by independent AABBs of the rail and the mounted accessory.
            ok=np.zeros(len(t),dtype=bool)
            for low,high in bins:
                inside=((p>=low)&(p<=high)).all(1)
                if not inside.any():continue
                ok|=inside[t].any(1)
            if not ok.any():continue
            q=t[ok]
            count+=1
            overlaps=bvh(p,q).overlap(hardware)
            if overlaps:
                hits=np.unique([i for i,_ in overlaps])
                out[str(keys[start+i])]=[len(hits),p[q[hits]].mean((0,1)).round(2).tolist()]
    return dict(samples=len(poses),near=count,hits=out)
report={}
for f in sorted(d.glob('*_*.npz')):
    a=np.load(f)
    hw=np.load(w/'Contact'/f.name)['hardware']
    hardware=bvh(hw.reshape(-1,3),np.arange(hw.size//3).reshape(-1,3))
    bins=[]
    for z0,z1 in [(-32.,-14.),(-14.,0.)]:
        sub=hw[(hw[:,:,2].min(1)<=z1)&(hw[:,:,2].max(1)>=z0)]
        if len(sub):
            bins.append((sub.min((0,1))-1.6,sub.max((0,1))+1.6))
    rec=report[f.stem]={}
    for kind in ['skin','gloves']:
        r=rec[kind]=test(a['poses'],a['keys'],hw,kind,hardware,bins)
        print(f.stem,kind,r['samples'],r['near'],len(r['hits']),sorted(r['hits'].items(), key=lambda x:-x[1][0])[:2],flush=True)
    (d/'moving.json').write_text(json.dumps(report,indent=1),'utf8')
