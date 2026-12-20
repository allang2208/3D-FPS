"""Extract the seven moving armour components from the existing LOD0 data by connectivity. Do not move amber cells."""
import trimesh,numpy as np,sys
from common import *
out,w,base=map(Path,sys.argv[1:4])
v,f=raw(source(base,2,1)/'receiver.bin')
m=trimesh.Trimesh(v,f,process=False);m.merge_vertices(digits_vertex=3)
v=m.vertices;f=m.faces
parts=trimesh.graph.connected_components(m.edges,min_len=70)
sets=sorted([p for p in parts if len(p)==2306 and np.ptp(v[p,0])>54 and v[p,1].mean()<-200],key=lambda q:-v[q,1].mean())
for j,p in enumerate(sets):
    q=v[p]
    extras=[z for z in parts if len(z)==80 and abs(v[z,1].mean()-q[:,1].mean())<13.85 and v[z,2].min()>64 and v[z,2].max()<74 and abs(v[z,0].mean())>22]
    take=np.concatenate([p]+extras);used=np.isin(f[:,0],take)
    verts,indices=np.unique(f[used].ravel(),return_inverse=True)
    print(j,len(p),len(extras),used.sum(),q[:,1].min(),q[:,1].max())
    np.savez(w/f'plate{j}.npz',p=v[verts],f=indices.reshape(-1,3))
