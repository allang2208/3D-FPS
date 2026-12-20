"""Determine the best seated width at the normal of each host surface, then solve the separation with mesh contacts."""
import numpy as np,json,sys,os
from pathlib import Path
import mounts as art
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
src,work=[Path(x).resolve() for x in sys.argv[1:3]];art.inputs(src,work)
def depth(v,f,span,back,sign):
    obj=EmbreeScene()
    mesh=TriangleMesh(obj,np.ascontiguousarray(v,'f'),np.ascontiguousarray(f,'i'))
    y,z=np.meshgrid(span,back)
    dist=v[:,0].max()+20 if sign==-1 else v[:,0].min()-20
    a=np.stack([np.full(y.shape,dist),y,z],-1).reshape(-1,3).astype('f')
    d=np.zeros_like(a);d[:,0]=sign
    h=obj.run(a,d,query='DISTANCE')
    return np.where((h>=0)&(h<1.e5),dist+sign*h,1e4*sign).reshape(y.shape)
results=[]
for key,tag in enumerate(art.labels):
    v,f=art.gunmesh(key)
    z0=[71.8,71.8,71.8,79.13,-79.13,81.1,0.][key]
    station=[328,326.5,296.5,240,267,186,295][key]
    span=np.arange(station-80,station+86,.1);back=np.arange(z0-25,z0+25,.1)
    surface=depth(v,f,span,back,-1)
    for kind in art.devices:
        q,tri,T=art.start(key,kind);a=art.posed(key,q,T)
        base=depth(a,tri,span,back,1)
        old=base-surface
        # +/- 0.7 on centerline reduces one-sided point contact. No scaling of optics.
        best=None
        for zi in range(-7,8):
            gap=np.roll(base,zi,axis=0)-surface
            dx=-float(gap.min())
            near=gap+dx<.036;foot=gap+dx<.14
            bearing=float(near.sum())*.01
            both=float(min(near[:250].sum(),near[250:].sum()))*.01
            load=float(foot.sum())*.01
            merit=min(bearing,140.)+min(both,60.)*1.86+min(load,236.)*.12-abs(zi)*.6-abs(dx)*1.7
            if best is None or merit>best[0]:best=(merit,zi,dx,bearing,both,load)
        merit,zi,dx,bearing,both,load=best
        trial=art.adjust(key,T,[dx,0.,zi*.1])
        ans=dict(name=tag,device=kind,key=key,before=float(old.min()),area=bearing,both=both,within14=load,z_shift=zi*.1,pose=trial.tolist())
        results.append(ans);print(tag,kind,round(ans['before'],3),'to',round(dx,3),'z',zi,'area',round(bearing,2),round(both,2),round(load,2),flush=True)
(work/'start.json').write_text(json.dumps(results,indent=2))
