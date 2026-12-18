from pathlib import Path
import os,ctypes,pickle,sys,time
import numpy as np, trimesh
tool=Path(__file__).resolve().parent;wk=tool.parents[2]/'Work'/tool.parent.name/tool.name
lib1=os.add_dll_directory('E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64')
lib2=os.add_dll_directory('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Redist/MSVC/14.44.35112/x64/Microsoft.VC143.OpenMP')
deps=[ctypes.CDLL(str(Path(p))) for p in [
 'C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Redist/MSVC/14.44.35112/x64/Microsoft.VC143.OpenMP/vcomp140.dll',
 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/tbb12.dll',
 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/embree4.dll']]
dll=ctypes.CDLL(str(wk/'occlusion.dll'))
dll.shade.argtypes=[ctypes.c_void_p]+[ctypes.c_int]*5+[ctypes.c_void_p]
pk,ch,labels,pal,groups=pickle.load(open(wk/'uv.pkl','rb'))
geom=[]
for o in pk:
 t=trimesh.Trimesh(o['p'],o['f'],process=False)
 a=t.face_adjacency;ang=t.face_adjacency_angles
 sharp=np.clip((ang-.18)/.9,0,1)*t.face_adjacency_convex
 edge=np.zeros((len(t.faces),3),'f')
 for di in [0,1]:
  key=a[:,di]
  verts=t.faces[key]
  paired=t.face_adjacency_edges
  idx=np.argmax((verts!=paired[:,0:1])&(verts!=paired[:,1:]),axis=1)
  edge[key,idx]=sharp
 geom.append(np.column_stack([t.triangles.reshape(-1,9),o['packed'].reshape(-1,6)*4096,t.face_normals,edge,o['mat'],np.full(len(t.faces),groups[o['part']])]))
tr=np.ascontiguousarray(np.concatenate(geom),'f')
for g in [int(a) for a in sys.argv[1:]] or range(1):
 ts=time.time()
 dest=np.zeros((4096,4096,9),'f')
 print('Embree • baking',g,'samples 48',flush=True)
 err=dll.shade(tr.ctypes.data,len(tr),list(pal).index('transparent'),g,4096,48,dest.ctypes.data)
 if err:raise RuntimeError(err)
 np.save(wk/f'bake{g}.npy',dest)
 print('BAKED',g,'fill',round((dest[:,:,6]>0).mean(),5),'time',round(time.time()-ts,3),flush=True)
 del dest
