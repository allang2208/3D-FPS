"""Bake the smooth high-surface shading onto the preserved low mesh at the index saddle.
No new sampler; run after finish.py. Uses the exported production vertex normals and a
geodesic low-pass of the change, restricted to the metacarpal seam.
"""
from paths10 import *
from meshio10 import Mesh
from derive import tan
from sculpt import unit, smoothmat, ss
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
a=Mesh('56a5bcfd1c23')
b=Mesh(a.k,'check')
assert np.array_equal(a.t,b.t)
tex=R/'Textures/T_BareSkinV10_Normal.png'
source=np.asarray(Image.open(W/'Bake/normal_gl16.png').convert('RGB'),dtype=np.float32)/255.
source[:,:,1]=1-source[:,:,1]
size=source.shape[0]
_,v,iw=np.unique(b.p.round(4),axis=0,return_index=True,return_inverse=True)
tri=iw[b.t];adj=smoothmat(tri,len(v))
change=np.zeros((len(v),3));weights=np.bincount(tri.ravel())
np.add.at(change,tri.ravel(),(b.n-a.n).reshape(-1,3))
change/=weights[:,None]
for _ in range(12):change=.62*change+.38*(adj@change)
tgt=unit(a.n+.62*change[tri])
# Use a smooth radial envelope on the dorsal side only.
f=np.zeros(len(b.p))
for side in 'lr':
    joint=np.array(b.bones['index_01_'+side]['t'])
    direction=unit(np.array([-.662 if side=='l' else .662,-.255,.705]))
    d=b.p-joint
    f+=ss((3.45-np.linalg.norm(d,axis=1))/1.30)*ss((d@direction+.1)/1.0)
normal_change=(tgt-b.n)*f[b.t,None]
tg,sign=tan(b.p,b.t,b.n,b.uv)
bitan=np.cross(b.n,tg)*sign[...,None]
delta=np.stack([(normal_change*tg).sum(2),(normal_change*bitan).sum(2)],axis=2)
ids=np.flatnonzero(f[b.t].max(1)>.00001)
corr=np.zeros((size,size,2),np.float32);mask=np.zeros((size,size),bool)
for i in ids:
    A,B,C=b.uv[i]*size
    lo=np.floor(np.minimum(np.minimum(A,B),C)).astype(int);hi=np.ceil(np.maximum(np.maximum(A,B),C)).astype(int)
    yy,xx=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]]
    v0=B-A;v1=C-A;den=v0[0]*v1[1]-v1[0]*v0[1]
    if abs(den)<1.e-8:continue
    px,py=xx+.5-A[0],yy+.5-A[1]
    s=(px*v1[1]-py*v1[0])/den;t=(py*v0[0]-px*v0[1])/den
    pick=(s>=-1.e-5)&(t>=-1.e-5)&(s+t<=1.00001)
    mask[yy[pick],xx[pick]]=True
    corr[yy[pick],xx[pick]]=np.stack([1.-s[pick]-t[pick],s[pick],t[pick]],1)@delta[i]
# 3 texels of padding inside the original chart gutters.
dist,(y,x)=distance_transform_edt(~mask,return_indices=True)
j,i=np.nonzero(dist<=3.)
out=source[j,i]*2.-1.
out[:,:2]+=corr[y[j,i],x[j,i]]/1.2
out[:,2]=np.sqrt(np.maximum(.01,1.-np.square(out[:,:2]).sum(1)))
source[j,i]=.5+.5*out
original=W/'Bake/normal_before_saddle.png'
if not original.exists():original.write_bytes(tex.read_bytes())
Image.fromarray(np.rint(np.clip(source,0,1)*255).astype('uint8')).save(tex)
report=load(tex.parent/'textures.json')
report['files'][tex.name]=sha(tex);save(tex.parent/'textures.json',report)
save(W/'saddle.json',dict(count=len(ids),texels=len(j),correction=float(np.max(np.linalg.norm(delta,axis=2))),source=sha(original),result=sha(tex)))
print(load(W/'saddle.json'))
