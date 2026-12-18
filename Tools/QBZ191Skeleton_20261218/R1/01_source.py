"""Read the 191 attachment in its stored game frame, no edit to the donor file."""
from pathlib import Path
import bpy,math,json,sys
from mathutils import Matrix,Vector
import numpy as np
t=Path(__file__).resolve().parent
root=t.parents[2];w=root/'Work'/t.parent.name/t.name
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(root/'SourceAssets/QBZ191Attachments20260913/SM_QBZ191_skeleton.fbx'))
mesh=next(o for o in bpy.context.scene.objects if o.type=='MESH')
points=np.array([tuple(mesh.matrix_world@v.co) for v in mesh.data.vertices])
polygons=np.array([p.material_index for p in mesh.data.polygons])
records={}
for k,m in enumerate(mesh.data.materials):
 ids={v for p in mesh.data.polygons if p.material_index==k for v in p.vertices}
 if ids:
  ps=points[list(ids)]
  records[m.name]=[ps.min(0).tolist(),ps.max(0).tolist(),len(ids)]
print('ORIGINAL',records)
(w/'original.json').write_text(json.dumps(records,indent=2))
# Source geometry for blockout, classified by existing material section.
mesh.data.calc_loop_triangles()
tri=np.array([p.vertices[:] for p in mesh.data.loop_triangles])
ix=np.array([p.material_index for p in mesh.data.loop_triangles])
np.savez_compressed(w/'original.npz',p=points,f=tri,m=ix)
