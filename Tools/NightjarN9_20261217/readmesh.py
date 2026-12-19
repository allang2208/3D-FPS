from pathlib import Path
from mathutils import Matrix
import bpy,json,numpy as np
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
bpy.ops.wm.open_mainfile(filepath=str(job/'Body_R2/N9_1911_Master_R2.blend'))
basis=Matrix(json.loads((job/'origin.json').read_text())['root']).inverted()
data={};meta=[]
for o in bpy.context.scene.objects:
    if o.type!='MESH':continue
    mesh=o.data;idx=len(meta)
    pos=np.array([basis@v.co for v in mesh.vertices])*[-100,-100,100]
    no=np.array([basis.to_3x3()@v.vector for v in mesh.corner_normals])*[-1,-1,1]
    uv=np.array([x.uv[:] for x in mesh.uv_layers.active.data])
    data[str(idx)]=np.column_stack((pos[[l.vertex_index for l in mesh.loops]],no,uv)).astype('f')
    meta.append([o.name,o['bind'],o['atlas']])
np.savez(job/'body.npz',**data)
(job/'mesh.json').write_text(json.dumps(meta))
print(len(meta),'parts')
