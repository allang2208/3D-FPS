import os,numpy as np,math
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
p=Path(os.environ['DN_WORK'])/'Author'
d=np.load(p/'Carving.npz');v=d['v'];q=d['q']
b=BVHTree.FromPolygons(v.tolist(),q.tolist(),all_triangles=False)
a=np.cross(v[q[:,1]]-v[q[:,0]],v[q[:,3]]-v[q[:,0]])
n=np.zeros_like(v)
for i in range(4):np.add.at(n,q[:,i],a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1.e-8))
n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1.e-8)
ao=[]
for i,(x,h) in enumerate(zip(v,n)):
    N=Vector(h);X=N.orthogonal().normalized();Y=N.cross(X)
    val=0.
    for j in range(36):
        phi=j*2.39996323+.63*i
        r=math.sqrt((j+.5)/36)
        direction=N*math.sqrt(1.-r*r)+(math.cos(phi)*X+math.sin(phi)*Y)*r
        hit=b.ray_cast(Vector(x)+N*.34,direction,39)[-1]
        if hit is not None:val+=1.-(hit/39)**.65
    ao.append(max(.21,1.-val/36))
np.savez(p/'Contact.npz',n=n,ao=ao)
