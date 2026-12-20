"""Blender BVH checks, units in the game's WPN_root frame after scale, mm."""
from pathlib import Path
from mathutils.bvhtree import BVHTree
import numpy as np, json,os
T=Path(__file__).resolve().parent
w=T.parents[2]/'Work'/T.name
out=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction')).parent/'ArtReviews/Weapons'/T.name
tags=['RL1','BL1','FL1','RL2','BL2','FL2']
grips=['angled','vertical','canted','tactical_vertical','prism']
def geom(k):
    with np.load(w/(k+'.npz')) as data:return data['p'],data['f']
def crop(g,lo,hi):
    p,f=g;b=p[f]
    keep=f[((b.max(1)>=lo)&(b.min(1)<=hi)).all(1)]
    ids,ix=np.unique(keep.ravel(),return_inverse=True)
    return p[ids],ix.reshape(-1,3)
def tree(g):
    v,f=g
    return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)
def area(g):return np.array([g[0].min(0),g[0].max(0)])
def cap(g,h):
    a,b=area(g),area(h)
    return bool(np.all((a[1]>=b[0])&(b[1]>=a[0])))
def shifts(g,other,axis,sign):
    # Only measure a separation distance along the installed seat normal.
    # Positive is outside movement to clear; negative is inside to touch.
    v,t=other;delta=np.zeros(3);delta[axis]=-sign
    def cross(mm):return bool(g.overlap(tree((v+delta*mm,t))))
    if cross(0):a=0.;b=1.
    else:
        a=-.25;b=0.
        while a>=-20 and not cross(a):a-=.25
        if a< -20:return None
    while cross(b) and b<35:b*=2.
    if b>=35:return None
    for i in range(14):
        c=.5*(a+b)
        if cross(c):a=c
        else:b=c
    return round((a+b)*.5,4)
def probe(bv,dev,k,ax,sign):
    # Sample in two directions, starting outside the shell and on the inward side of the shoe.
    lo,hi=area(mesh[k])
    if ax==0:
        u=np.arange(284,410,.25);v=np.arange(26,66,.25)
    else:
        u=np.arange(218,361,.25);v=np.arange(-24,26,.25)
    def trace(x,y):
        a,b,d=((90*sign,float(x),float(y)),(.8,float(x),float(y)),(sign,0,0)) if ax==0 else ((float(y),float(x),-150),(float(y),float(x),95),(0,0,sign))
        p=bv.ray_cast(a,tuple(-j for j in d),230)[0];q=dev.ray_cast(b,d,230)[0]
        return (sign*p[ax] if p else np.nan,sign*q[ax] if q else np.nan)
    grid=np.array([[trace(x,y) for y in v] for x in u]);diff=grid[:,:,1]-grid[:,:,0]
    np.savez_compressed(w/(k+'_gap.npz'),u=u,v=v,shell=grid[:,:,0],part=grid[:,:,1],gap=diff)
    return dict(projected_overlap_mm2=float((diff<-.12).sum()*.0625),close_mm2=float((abs(diff)<=.12).sum()*.0625),min_sample_mm=round(float(np.nanmin(diff)),4))
shell=crop(geom('shell'),[-86,188,-78],[86,485,127]);bt=tree(shell)
mesh={k:geom(k)for k in tags+grips}
bvh={k:tree(g)for k,g in mesh.items()}
result={'registration':json.loads((w/'registration.json').read_text()),'seat':{},'pair':{},'device_grip':{},'poses':{},'axes':{}}
def flush():(out/'measurements.json').write_text(json.dumps(result,indent=2))
for k in tags+grips:
    g=mesh[k];hits=bt.overlap(bvh[k])
    axis=0 if k in tags else 2
    s=(1 if k[-1]=='1' else -1) if axis==0 else -1
    a,b=area(g);pad=np.array([1.,1.,1.]);pad[axis]=40.
    other=crop(shell,a-pad,b+pad)
    res=dict(overlap_pairs=len(hits),shift_out_mm=shifts(bvh[k],other,axis,s),bounds_mm=area(g).round(3).tolist())
    res.update(probe(bt,bvh[k],k,axis,s))
    result['seat'][k]=res
    print('SEAT',k,res,flush=True)
    flush()
for a in tags[:3]:
    for b in tags[3:]:
        result['pair'][a+'_'+b]=len(bvh[a].overlap(bvh[b]))
inputs=json.loads((w/'render_inputs.json').read_text())
for a in tags:
    for b in grips:
        hit=len(bvh[a].overlap(bvh[b]))
        result['device_grip'][a+'_'+b]=dict(overlap_pairs=hit,vertical_clearance_mm=round(float(area(mesh[a])[0,2]-area(mesh[b])[1,2]),3))
    em=inputs[a]['sockets']
    o=np.array(em['Emitter']);d=np.array(em['AimGuide'])-o;d/=np.linalg.norm(d)
    h=bt.ray_cast(o.tolist(),d.tolist(),650.)[0]
    result['axes'][a]=dict(origin_mm=o.round(3).tolist(),direction=d.round(6).tolist(),front_hit=h is not None)
flush()
for label in ['base_skin','angled_gloves','angled_skin','vertical_skin','tactical_vertical_skin','canted_skin','prism_skin']:
    dat=np.load(w/(label+'.npz'));times=list(dat['labels']) if 'labels' in dat.files else ['R2/'+str(i) for i in range(len(dat['p']))]
    report={}
    for time,p in zip(times,dat['p']):
        h=(p,dat['f']);ht=tree(h) if any(cap(h,mesh[d]) for d in tags) else None
        record={}
        for a in tags:
            hits=ht.overlap(bvh[a]) if cap(h,mesh[a]) else []
            row=dict(pairs=len(hits))
            if hits:
                f=dat['f'][np.unique([i for i,j in hits])]
                sides=p[np.unique(f)]
                row.update(region_y_mm=np.round([sides[:,1].min(),sides[:,1].max()],2).tolist(),region_z_mm=np.round([sides[:,2].min(),sides[:,2].max()],2).tolist())
            record[a]=row
        report[str(time)]=record
    result['poses'][label]=report
    print('POSE',label,{a:sum(int(r[a]['pairs']>0)for r in report.values()) for a in tags},flush=True)
    flush()
