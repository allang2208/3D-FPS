"""Editable DCC blocking: animate body, detached axe, heavy stone, grip and eight link transforms."""
from pathlib import Path
import bpy,sys,json,numpy as np
from mathutils import Matrix,Vector
root=Path(sys.argv[-1]);base=root/'Master'
timing=json.loads((Path(__file__).parent/'timing.json').read_text(encoding='utf8'))
bpy.ops.wm.open_mainfile(filepath=str(base/'SocketRig.blend'))
scene=bpy.context.scene;rig=bpy.data.objects['Armature']
mat=bpy.data.objects['SK_LB_Unbound'].data.materials[0]
def geo(label,source):
    data=bpy.data.meshes.new(label)
    data.from_pydata(source['V'].tolist(),[],source['T'].tolist());data.update()
    data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),bool))
    data.uv_layers.new(name='UVMap').data.foreach_set('uv',source['uv'].astype('f').ravel())
    data.normals_split_custom_set(source['norm'].reshape(-1,3).tolist())
    data.materials.append(mat)
    return data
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
def hull(name,i,pairs):
    mesh=bpy.data.meshes.new('SimpleHull')
    pts=[]
    for x,y,z,w,d in pairs:
        pts.extend([(x+a*w,y+b*d,z) for a,b in [(-1,-.7),(-.78,-1),(.78,-1),(1,-.7),(1,.7),(.78,1),(-.78,1),(-1,.7)]])
    faces=[list(reversed(range(8))),list(range(8,16))]+[[k,(k+1)%8,8+(k+1)%8,8+k] for k in range(8)]
    mesh.from_pydata(pts,[],faces);mesh.update()
    ob=bpy.data.objects.new('UCX_'+name+'_%02d'%i,mesh);scene.collection.objects.link(ob)
    return ob

for key,obj in [('SM_LB_ForgedLink','Link_01'),('SM_LB_ChainHaft','SM_LB_FetterGrip')]:
    ob=bpy.data.objects[obj]
    ob.data=geo(key,np.load(base/(key+'.npz')))
    if obj=='Link_01':
        for j in range(2,9):bpy.data.objects['Link_%02d'%j].data=ob.data
    else:ob.name=key
    prop=bpy.data.objects.new(key+'_Export',ob.data)
    scene.collection.objects.link(prop)
    if obj=='Link_01':export(key,[prop])
    else:
        collision=hull(key,0,[(0,0,-34,8,8),(0,0,32,8,8)])
        export(key,[prop,collision])
        bpy.data.objects.remove(collision,do_unlink=True)
    bpy.data.objects.remove(prop,do_unlink=True)
scene.frame_start=timing['first'];scene.frame_end=timing['last']
scene.render.fps=timing['fps'];scene.render.fps_base=1.
scene['HpFraction']=timing['threshold']['health_fraction']
scene['Authoring']='Right hand cast and tear / 60 Hz'
for m in list(scene.timeline_markers):scene.timeline_markers.remove(m)
for i,title in timing['tracks']:scene.timeline_markers.new(title,frame=i)
src=np.load(base/'Change.npz')
spec=json.loads((base/'bind.json').read_text());names=list(spec)
inv={k:rig.data.bones[k].matrix_local.inverted() for k in names}
bind={k:rig.data.bones[k].matrix_local.copy() for k in names}
poses=src['poses']
prev={}
def animate(obj,name,f,p,R):
    q=R.to_quaternion()
    if name in prev and prev[name].dot(q)<0:q.negate()
    prev[name]=q.copy()
    obj.rotation_mode='QUATERNION'
    obj.rotation_quaternion=q;obj.location=p
    obj.keyframe_insert('rotation_quaternion',frame=f,group=name)
    obj.keyframe_insert('location',frame=f,group=name)
for f,sample in enumerate(poses):
    M=dict(zip(spec,[Matrix(a) for a in sample]))
    matinv={k:v.inverted() for k,v in M.items()}
    for name,(parent,_,_) in spec.items():
        pose=rig.pose.bones[name]
        local=inv[name]@(matinv[parent] if parent else Matrix.Identity(4))@M[name]@bind[name]
        animate(pose,name,f,local.translation if name in ('pelvis','grip_r','chain_05') else Vector(),local.to_3x3())
def export_clip(name,count):
    select([rig])
    scene.frame_start=0;scene.frame_end=count-1
    scene.frame_set(0);bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=str(root/'Export'/(name+'.fbx')),use_selection=True,
        object_types={'ARMATURE'},add_leaf_bones=False,use_mesh_modifiers=False,
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',primary_bone_axis='Y',secondary_bone_axis='X',
        armature_nodetype='NULL',bake_anim=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,
        bake_anim_use_all_bones=True,bake_anim_simplify_factor=0.,bake_anim_force_startend_keying=True,
        axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',path_mode='STRIP')
rig.animation_data.action.name='A_LB_Cast'
primary=rig.animation_data.action
primary.use_fake_user=True
export_clip('A_LB_Cast',len(poses))
for suffix in ['Hold','Stride','Sling']:
    clip=np.load(base/(suffix+'.npy'))
    name='A_LB_'+suffix
    action=bpy.data.actions.new(name);action.use_fake_user=True
    rig.animation_data.action=action;prev={}
    for f,sample in enumerate(clip):
        M=dict(zip(spec,[Matrix(t) for t in sample]))
        im={k:v.inverted() for k,v in M.items()}
        for k,(p,_,_) in spec.items():
            local=inv[k]@(im[p] if p else Matrix.Identity(4))@M[k]@bind[k]
            animate(rig.pose.bones[k],k,f,local.translation if k in ('pelvis','grip_r','chain_05') else Vector(),local.to_3x3())
    export_clip(name,len(clip))
rig.animation_data.action=primary
rig.animation_data.action_slot=primary.slots[0]
scene.frame_end=len(poses)-1
prev={}
def rigid(name,P,R):
    ob=bpy.data.objects[name];ob.parent=None;ob.matrix_parent_inverse=Matrix.Identity(4)
    ob.matrix_basis=Matrix.Identity(4)
    ob.hide_set(False)
    for f,(p,r) in enumerate(zip(P,R)):animate(ob,name,f,Vector(p),Matrix(r))
    ob.animation_data.action.name='LB_Cast_'+name
    return ob
axe=rigid('SM_LB_DoubleAxe',src['axeP'],src['axeR'])
axe.hide_viewport=False;axe.hide_render=False
stone=rigid('SM_LB_OathStone',src['stoneP'],src['stoneR'])
grip=rigid('SM_LB_ChainHaft',src['gripP'],src['gripR'])
for j,tr in enumerate(src['links'].transpose(1,0,2,3)):
    rigid('Link_%02d'%(j+1),tr[:,:3,3],tr[:,:3,:3])
for obj in [rig,stone,grip,axe]:obj.animation_data.action.use_fake_user=True
timeline=bpy.data.texts.new('PHASE_TWO_TIMING.json')
timeline.write(json.dumps(timing,indent=2,ensure_ascii=False))
(base/'timing.json').write_text(json.dumps(timing,indent=2,ensure_ascii=False),encoding='utf8')
scene.frame_set(0)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(base/'RightCast.blend'),relative_remap=True,compress=True)
