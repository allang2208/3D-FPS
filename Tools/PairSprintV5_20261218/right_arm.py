"""Transfer the approved V9 skin and motion-dependent correctives only; no weapon scale edit."""
from pathlib import Path
import bpy,numpy as np,json,sys
from mathutils import Matrix
tool=Path(__file__).resolve().parent;proj=tool.parents[1];job=proj/'Work'/tool.name
family=job.parent/'PistolFamily_20261217';n9=family/'M1911';source=job.parent/'Nightjar_Game_20261217'
out=job/'Export';out.mkdir(exist_ok=True)
mesh=dict(np.load(n9/'Mesh.npz'));co=mesh['co'];n=int(mesh['arm_count'])
names=np.load(n9/'rig.npz')['names'].tolist();parents=np.load(n9/'rig.npz')['parents'].tolist()
arm=np.load(n9/'rig.npz')
def select(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
def paired(r):
    rightMask=mesh['right']
    pick=np.flatnonzero(rightMask)
    lut=np.full(n,-1,int);lut[pick]=np.arange(len(pick))
    f=mesh['faces'];keep=np.max(f,1)<n
    keep[keep]=rightMask[f[keep]].all(1)
    tri=lut[f[keep]]
    geo=bpy.data.meshes.new('V9');ob=bpy.data.objects.new('Arms_V9',geo);bpy.context.scene.collection.objects.link(ob)
    geo.from_pydata((mesh['raw'][pick]*.01).tolist(),[],tri.tolist());geo.update()
    uv=geo.uv_layers.new(name='UV0');uv.data.foreach_set('uv',np.ascontiguousarray(mesh['uv'].reshape(-1,3,2)[keep],'f').ravel())
    for tag in ['UpperArm','Forearm','Hand']:
        key='M_PitViper2011_Manny_Skin_'+tag
        geo.materials.append(bpy.data.materials.get(key) or bpy.data.materials.new(key))
    geo.polygons.foreach_set('material_index',np.ascontiguousarray(mesh['material'][keep],'i'))
    geo.polygons.foreach_set('use_smooth',np.ones(len(tri),bool));geo.set_sharp_from_angle(angle=.74)
    for j,name in enumerate(names):
        w=mesh['weight'][pick,j];idx=np.where(w>.00001)[0]
        if not len(idx):continue
        group=ob.vertex_groups.new(name=name)
        for i in idx:group.add([int(i)],float(w[i]),'REPLACE')
    ob.parent=r;ob.modifiers.new('Manny','ARMATURE').object=r
    return ob


# Preserve the repaired weapon and the original dual skeleton. Only the arm
# section uses the same R3 contact bind as the accepted independent left rig.
out=job/'Export/PitViper2011/r';out.mkdir(parents=True,exist_ok=True)
master=job.parent/'ViperSlideRear_20261218/Export/Rigs/r/Viper_Rear_r.blend'
bpy.ops.wm.open_mainfile(filepath=str(master),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.make_paths_absolute()
r=bpy.data.objects['SK_Dual_PitViper2011_r']
r.animation_data_clear();r.data.pose_position='POSE'
for bone in r.pose.bones:bone.matrix_basis=Matrix.Identity(4)
gun=[]
for obj in list(bpy.context.scene.objects):
    if obj.type!='MESH':continue
    if 'slot' in obj:gun.append(obj)
    else:bpy.data.objects.remove(obj,do_unlink=True)
arm=paired(r)
select([r]);bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Viper_V9_Dual_Right.blend'),compress=True)
select(gun);bpy.ops.object.join();body=gun[0];body.name='ZZ_PV2_Mechanics'
select([r,arm,body]);bpy.context.view_layer.update()
bpy.ops.export_scene.fbx(filepath=str(out/(r.name+'.fbx')),axis_forward='-Y',axis_up='Z',
    add_leaf_bones=False,use_selection=True,bake_anim=False,mesh_smooth_type='FACE',
    use_mesh_modifiers=False,path_mode='STRIP',embed_textures=False,object_types={'ARMATURE','MESH'},use_tspace=False)
