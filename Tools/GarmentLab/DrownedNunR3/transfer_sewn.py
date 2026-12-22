"""Dress the saved seam-solver result. Preserve the FC vertex-to-pattern correspondence.
Unroll the separate sewing mandrels to fitted shoulder, wrist and nape frames.
"""
from layout import *
import json,zipfile,math
import numpy as np
from scipy.interpolate import LinearNDInterpolator,NearestNDInterpolator
from scipy.ndimage import gaussian_filter,gaussian_filter1d
from scipy.spatial import cKDTree
dest=OUT/'Pattern'
with zipfile.ZipFile(dest/'Habit_R3.fcraft') as archive:
    info=json.loads(archive.read('project.json'))
    fc=np.frombuffer(archive.read('cache/x.f64'),'<f8').reshape(-1,3)
    tri=np.frombuffer(archive.read('cache/triangles.u32'),'<u4').reshape(-1,3)
    t=json.loads(archive.read('cache/state.json'))['time_s']
m=np.load(A/'PanelMap3.npz')
papers=json.loads((dest/'Coord.json').read_text())
keys=[p['key'] for p in papers.values()]
native=m['rest'];uv=m['uv']
if t<=0 or len(native)!=len(fc):raise ValueError('Need completed drape corresponding to this pattern mesh')
fs=info['template']['seams'];labels=info['template']['panels']
guides=np.load(A/'Arrangement.npz')
def normalize(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-9)
def limited(x,r):
    return x*np.minimum(1.,np.asarray(r)/np.maximum(np.linalg.norm(x,axis=-1),1.e-9))[...,None]
result={};measure={};closed={}
for name in guides.files:
    sel=np.array([keys[int(i)]==name for i in uv[:,2]])
    p=(fc[sel]*[1,1,-1])[:,[0,2,1]];q=(native[sel]*[1,1,-1])[:,[0,2,1]]
    hx=uv[sel,:2];g=guides[name]
    rows,n=g.shape[:2];ring=name not in ('Veil','Cape')
    s,v=np.meshgrid(np.linspace(0,1,n,endpoint=not ring),np.linspace(0,1,rows))
    coords=np.stack([v,s],-1)
    def regrid(x):
        samp=hx.copy()
        if ring:
            samp[:,1]%=1.
        # Pair the two sides of each real seam in paper coordinates.
        nodes,ids=np.unique(np.round(samp,5),axis=0,return_inverse=True)
        ids=ids.ravel();total=np.zeros((len(nodes),x.shape[1]))
        np.add.at(total,ids,x);x=total/np.bincount(ids)[:,None]
        if ring:
            lo=nodes[:,1]<.09;hi=nodes[:,1]>.91
            x=np.concatenate([x,x[lo],x[hi]]);nodes=np.concatenate([nodes,nodes[lo]+[0,1],nodes[hi]-[0,1]])
        val=LinearNDInterpolator(nodes,x)(coords)
        miss=~np.isfinite(val).all(2)
        if miss.any():val[miss]=NearestNDInterpolator(nodes,x)(coords[miss])
        return val
    def filt(x,r=.63):return gaussian_filter(x,(r,r,0),mode=('nearest','wrap' if ring else 'nearest','nearest'))
    if name in ('Bodice','Gown','Surcoat'):
        fit=filt(regrid(p),.69)
        # Keep the unsewn ragged cut and train. A narrow authoring envelope only
        # at the shape landmarks prevents the waistband and forearms lifting.
        if name=='Bodice':
            d=limited(fit-g,.011)
            final=g+.68*d
        else:
            base=regrid(q);delta=fit-base
            # Carry the actual FC sewn panel fluting onto the asymmetric graded cut.
            # Restore vertical length from the paper pattern before adding the train.
            delta-=.7*delta.mean(axis=1,keepdims=True)
            delta=limited(delta,.087)
            blend=np.clip((v-.02)*6,0,1)
            final=g+(.69*blend+.08)[...,None]*delta
            final[...,2]=g[...,2]*.69+final[...,2]*.31
    else:
        # Coordinates of the mandrel are not retained in the dressed mesh. Transform
        # the change of each paper point by the local tangent/bitangent/normal frame.
        original=regrid(q);deformed=regrid(p)
        def axes(x):
            u=normalize(np.roll(x,-1,1)-np.roll(x,1,1) if ring else np.gradient(x,axis=1))
            y=normalize(np.gradient(x,axis=0));n=normalize(np.cross(y,u))
            return [u,normalize(np.cross(u,n)),n]
        aa=axes(original);bb=axes(g)
        disp=deformed-original
        delta=sum(np.sum(a*disp,axis=2,keepdims=True)*b for a,b in zip(aa,bb))
        strong=name.startswith('Sleeve') or name in ('Veil','Cape')
        final=g+filt(limited(delta,.031 if strong else .003),.82)*(.65 if strong else .43)
    result[name]=final
    measure[name]=dict(pattern_particles=int(sel.sum()),polygon_samples=int(np.isin(tri[:,0],np.where(sel)[0]).sum()),source_panels=keys.count(name),fc_moved_mm=round(float(np.median(np.linalg.norm(p-q,axis=1))*1000),3))
np.savez_compressed(A/'SewnFit.npz',**result)
(A/'sewing.json').write_text(json.dumps(dict(seconds=t,source='Pattern/Habit_R3.fcraft',particle_count=len(fc),faces=len(tri),seams=len(fs),pieces=measure),indent=2))
print('FashionCraft solved mesh transferred',t,len(fc),len(tri),len(fs))
