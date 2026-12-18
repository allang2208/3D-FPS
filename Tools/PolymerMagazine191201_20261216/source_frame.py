"""Extract the two production game authoring frames without changing their scenes."""
from pathlib import Path
import bpy, numpy as np, json
from mathutils import Matrix
t=Path(__file__).resolve().parent
root=t.parents[1];work=root/'Work'/t.name
origin=root/'SourceAssets/LMG20120260927'
bpy.ops.wm.open_mainfile(filepath=str(origin/'Assembly40/LMG201_Assembly40.blend'),load_ui=False)
for obj in bpy.context.scene.objects:
 if obj.type=='ARMATURE' and obj.data.bones.get('WPN_SOCKET_Magazine'):
  rig=obj
  print('source',obj.name)
 if obj.type=='MESH' and any('Magazine' in m.name for m in obj.data.materials if m):
  mesh=obj;print('surface',obj.name,len(obj.data.vertices))
rig.data.pose_position='REST';bpy.context.view_layer.update()
to_frame=(rig.matrix_world@rig.data.bones['WPN_SOCKET_Magazine'].matrix_local).inverted()@mesh.matrix_world
idle=Matrix(json.loads((origin/'DrumJoint47/interface.json').read_text())['idle_root_from_mag'])
ids=sorted(set(i for f in mesh.data.polygons if 'Magazine' in mesh.data.materials[f.material_index].name for i in f.vertices))
v=np.array([tuple(to_frame@mesh.data.vertices[i].co) for i in ids])
ref=np.array([tuple(idle@to_frame@mesh.data.vertices[i].co) for i in ids])
np.savez_compressed(work/'201_artist_frame.npz',ref=ref,idle=np.array(idle),seat=v)
print('bounds',v.min(0),v.max(0),ref.min(0),ref.max(0))
