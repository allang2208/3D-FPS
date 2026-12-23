"""Replace only the skin and cloth section of the split body. Preserve loops, UVs, normals and fitted iron."""
import sys,json,bpy,numpy as np
from mathutils import Matrix
from pathlib import Path
root=Path(sys.argv[-1]);base=root/'Master'
bpy.ops.wm.open_mainfile(filepath=str(base/'V21_Unloaded.blend'))
scene=bpy.context.scene;arm=bpy.data.objects['Armature']
body=bpy.data.objects['SK_LB_Unbound']
arm.animation_data_clear()
for bone in arm.pose.bones:bone.matrix_basis=Matrix.Identity(4)
for img in bpy.data.images:
    if img.source=='FILE' and (root/'Maps'/Path(img.filepath).name).is_file():
        img.filepath=str(root/'Maps'/Path(img.filepath).name)
def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:ob.hide_set(False);ob.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
def export(name,obs,skeletal=False):
    select(obs)
    bpy.ops.export_scene.fbx(filepath=str(root/'Export'/(name+'.fbx')),use_selection=True,
        object_types={'ARMATURE','MESH'} if skeletal else {'MESH'},add_leaf_bones=False,
        use_mesh_modifiers=False,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        primary_bone_axis='Y',secondary_bone_axis='X',armature_nodetype='NULL',bake_anim=False,
        axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',path_mode='STRIP')

skin=np.load(base/'unbound.npz');p=np.load(base/'panels.npz')
if len(body.data.vertices)!=len(skin['V']) or len(body.data.polygons)!=len(skin['T']):raise ValueError('Incompatible split body')
spec=json.loads((base/'bind.json').read_text())
def weights(ob,W):
    ob.vertex_groups.clear()
    for i,k in enumerate(spec):
        vg=ob.vertex_groups.new(name=k)
        for j in np.flatnonzero(W[:,i]):vg.add([int(j)],float(W[j,i]),'REPLACE')
weights(body,skin['W'])
body.data.polygons.foreach_set('material_index',skin['sections'].astype('i').ravel())
body.data.update();bpy.context.view_layer.update()
export('SK_LB_Unbound',[arm,body],True)
data=bpy.data.meshes.new('HemSim')
data.from_pydata(p['points'].tolist(),[],p['T'].tolist());data.update()
data.uv_layers.new(name='UVMap').data.foreach_set('uv',p['uv'][p['T']].astype('f').ravel())
data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),bool))
data.materials.append(bpy.data.materials.new('M_LB_HemProxy'))
proxy=bpy.data.objects.new('HemProxy',data);scene.collection.objects.link(proxy)
proxy.parent=arm;proxy.modifiers.new('Skin','ARMATURE').object=arm
weights(proxy,p['W'])
bpy.context.view_layer.update();export('SK_LB_HemSource',[arm,proxy],True)
bpy.data.objects.remove(proxy,do_unlink=True)
select([arm]);bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(base/'Ready.blend'),relative_remap=True,compress=True)
