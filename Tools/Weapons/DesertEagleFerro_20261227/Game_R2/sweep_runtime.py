from pathlib import Path
import sys,numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from motion import *
from remap import correct
from mathutils.bvhtree import BVHTree
from collections import Counter,defaultdict
def tree(v,f):
    return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)
def pack(v,f):
    ids,tri=np.unique(f,return_inverse=True)
    return v[ids],tri.reshape(f.shape)
def skin(v,f,w,names):
    ids,tri=np.unique(f,return_inverse=True)
    x=v[ids];w=w[ids]
    wt=w/np.maximum(1e-10,w.sum(1,keepdims=True))
    index=np.where(wt.sum(0)>1e-6)[0]
    wt=wt[:,index]
    return x,tri.reshape(f.shape),wt,names[index]
def bb(v):return v.min(0),v.max(0)
def contact(ob,v,f):
    mn,mx=bb(v);low,high,t=ob
    if (mx<low).any() or (mn>high).any():return 0
    # Conservative broad phase includes faces spanning either side of the box.
    ok=np.ones(len(f),dtype=bool)
    for axis in range(3):
        q=v[:,axis][f]
        ok &= ~((q<low[axis]).all(1)|(q>high[axis]).all(1))
        if not ok.any():return 0
    sub=f[ok]
    if not len(sub):return 0
    ev,ef=pack(v,sub)
    return len(t.overlap(tree(ev,ef)))
fits={}
for key in ['hx10','rd01','rl01','fl01','bl01']:
    a=np.load(out/(key+'.npz'))
    fits[key]=(*bb(a['v']),tree(a['v'],a['f']))
def move(T,points):return points@T[:3,:3].T+T[:3,3]
results={};em=np.load(out/'ext.npz')
for hand in ['solo','r','l']:
    d=json.loads((out/('evaluated_'+hand+'.json')).read_text())
    g=np.load(out/(hand+'.npz'))
    v,f,ids,wt,names=[g[k] for k in ('v','f','ids','wt','names')]
    hv,hf,hw,hn=skin(v,f[ids==2],wt,names)
    slide=wt[:,list(names).index('WPN_Slide')]>.8
    sv,sf=pack(v,f[slide[f].all(1)])
    mv,mf=pack(v,f[ids==5])
    fixed=(wt[:,list(names).index('WPN_root')]>.8)
    body=(*bb(v[fixed]),tree(*pack(v,f[fixed[f].all(1)])))
    inv=np.linalg.inv
    for role in d['clips']:
        fs=d['clips'][role]['poses']
        joints=list(set(list(hn)+['WPN_root','WPN_Barrel','WPN_Slide','DE_MagazineB','WPN_SOCKET_Magazine']))
        rr=relative(xf(d,role,joints))
        hits=defaultdict(list);mag=defaultdict(list)
        skinT=np.stack([rr[n] for n in hn],axis=1)
        # Evaluate the actual compressed animation samples against the arm skin weights.
        for i,frame in enumerate(fs):
            tv=skinT[i,:,:3,:].reshape(len(hn),12)
            matrices=(hw@tv).reshape(-1,3,4)
            points=np.einsum('ijk,ik->ij',matrices[:,:,:3],hv)+matrices[:,:,3]
            sp=move(rr['WPN_Slide'][i],sv)
            optic_hand=move(inv(rr['WPN_Barrel'][i]),points)
            for k,ob in fits.items():
                optic=k in ('hx10','rd01')
                for obj,p,tri in [('hands',optic_hand if optic else points,hf),('slide',move(inv(rr['WPN_Barrel'][i]),sp) if optic else sp,sf)]:
                    n=contact(ob,p,tri)
                    if n:hits[k+'_'+obj].append((i,n))
            for bone in (['WPN_SOCKET_Magazine','DE_MagazineB'] if hand=='solo' else ['WPN_SOCKET_Magazine']):
                tr=rr[bone][i]
                if np.linalg.norm(tr[:3,3])>500 or np.linalg.norm(tr[:3,0])<.1:continue
                for typ,av,af in [('stock',mv,mf),('ext',em['v'],em['f'])]:
                    if hand=='solo' and role in ('reload','exchange_extended') and (typ=='ext')!=(role=='exchange_extended'):continue
                    pos=move(tr,av)
                    # Crossings on the exterior of the grip matter, inserted tube area is reported separately.
                    nearby=np.nonzero((pos[:,2]<-17)&(pos[:,2]>-98)&(pos[:,1]<0))[0]
                    if len(nearby):
                        n=contact(body,pos,af)
                        if n:mag[bone+'_'+typ].append((i,n))
                    for k,ob in fits.items():
                        n=contact(ob,pos,af)
                        if n:hits[k+'_'+typ+'_'+bone].append((i,n))
        tag=hand+'_'+role
        results[tag]=dict(samples=len(fs),mount_contacts=hits,magazine_body=mag,max_sight_motion=float(np.max(abs(rr['WPN_Barrel']-np.eye(4)))))
        print('SWEEP',tag,len(fs),'mounts',[(k,len(v),max(v,key=lambda p:p[1])) for k,v in hits.items()],'mag',[(k,len(v),max(v,key=lambda p:p[1])) for k,v in mag.items()],flush=True)
        (out/'sweep_runtime.json').write_text(json.dumps(results,separators=(',',':')))
