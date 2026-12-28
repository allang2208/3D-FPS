"""Short variant of Game_R1. Keep the original attachment joint, morph keys and material slots."""
from pathlib import Path
import sys,bpy,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base725 import *
from mathutils import Matrix
src=ART/'Game_R1'/'Source'
T=np.array(read(src/'matrix.json')['T'])
# Retain the full rigid tip and the forend, changing only the straight running sections.
delta=.140
def move(x):
    return delta*np.clip((-.210-x)/(.474-.210),0.,1.)
bpy.ops.wm.open_mainfile(filepath=str(src/'SK_725_Manny.blend'))
bpy.context.preferences.filepaths.save_version=0
ob=bpy.data.objects['SK_725_Manny'];rig=ob.parent
mesh=ob.data
ob.name=mesh.name=SK
index=ob.vertex_groups['tag_barrel_attach'].index
points=np.array([v.index for v in mesh.vertices if any(g.group==index and g.weight>.999 for g in v.groups)],dtype=int)
coords=np.empty(len(mesh.vertices)*3,dtype=np.float32)
mesh.vertices.foreach_get('co',coords)
x=(coords.reshape(-1,3)[points,1]-T[1,3])/T[1,0]
dy=move(x)*T[1,0]
for group in [mesh.vertices]+[key.data for key in mesh.shape_keys.key_blocks]:
    group.foreach_get('co',coords)
    coords.reshape(-1,3)[points,1]+=dy
    group.foreach_set('co',coords)
mesh.update()
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True);ob.select_set(True);bpy.context.view_layer.objects.active=rig
bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/(SK+'.blend')),compress=True)
bpy.ops.export_scene.fbx(filepath=str(SOURCE/(SK+'.fbx')),use_selection=True,object_types={'MESH','ARMATURE'},axis_forward='-Y',axis_up='Z',
    primary_bone_axis='Y',secondary_bone_axis='X',bake_anim=False,add_leaf_bones=False,mesh_smooth_type='FACE',use_mesh_modifiers=False,use_tspace=False,path_mode='STRIP')
write(SOURCE/'variant.json',dict(mesh=SK,shift_ue_cm=abs(float(T[1,0]))*100*delta,art_delta=delta,
    parent='tag_barrel_attach',source='Game_R1',factory='SK_725_Manny',rigid_tip=-.474,rigid_rear=-.210))
print('AP725_SHORT exported',SK,flush=True)
