"""Sample only unchanged organic surfaces from the approved high-resolution Blender lookdev."""
import os,bpy as b, numpy as np,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
A=Path(os.environ['S12K_ART']);O=Path(os.environ['S12K_WORK'])
b.ops.wm.open_mainfile(filepath=str(A.parent/'Photo09/S12K_Photo09.blend'))
data=np.load(A.parent/'Game09/exterior.npz');xyz=data['v']*[1.,-1.,1.]
dg=b.context.evaluated_depsgraph_get();ids=[];sets=[];at=0
for name,count,part in json.loads((A.parent/'Game09/pieces.json').read_text('utf8'))['nodes']:
 start=at;at+=count
 if name not in ['Handguard | smooth die with recessed flanks','Pistol grip | rolled palm swell','Buttstock | dished cheek','Rubber heel']:continue
 ob=b.data.objects[name].evaluated_get(dg);me=ob.to_mesh();me.calc_loop_triangles()
 p=np.array([tuple(ob.matrix_world@v.co) for v in me.vertices])
 norm=np.array([tuple(c.vector)for c in me.corner_normals])
 ti=np.array([tuple(f.vertices)for f in me.loop_triangles]);ni=np.array([tuple(f.loops)for f in me.loop_triangles])
 tree=BVHTree.FromPolygons(p,ti,all_triangles=True)
 indices=np.unique(data['t'][start:at])
 surf=[tree.find_nearest(pt)for pt in xyz[indices]];points=np.array([tuple(row[0])for row in surf]);faces=np.array([row[2]for row in surf])
 tri=p[ti[faces]];ab,ac,delta=tri[:,1]-tri[:,0],tri[:,2]-tri[:,0],points-tri[:,0]
 def dot(x,y):return (x*y).sum(1)
 aa=dot(ab,ab);cc=dot(ac,ac);bb=dot(ac,ab);ad=dot(ab,delta);cd=dot(ac,delta)
 det=(aa*cc-bb*bb).clip(1e-20)
 s=(cc*ad-bb*cd)/det;t=(aa*cd-bb*ad)/det
 res=(np.stack([1-s-t,s,t],axis=1)[...,None]*norm[ni[faces]]).sum(1)*[1.,-1.,1.]
 res/=np.maximum(1e-10,np.linalg.norm(res,axis=1,keepdims=True))
 ids.extend(indices);sets.extend(res)
 print(name,len(indices),flush=True);ob.to_mesh_clear()
np.savez_compressed(A/'master_normals.npz',ids=ids,normals=sets)
