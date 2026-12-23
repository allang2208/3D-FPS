"""Export just four actions against the V20 armature. The editable take also includes
one continuous idle cycle, with the original axe and stone motion preserved.
"""
from pathlib import Path
import bpy,sys,json,numpy as np
from mathutils import Matrix,Vector
root=Path(sys.argv[-1]);base=root/'Master'
timing=json.loads((base/'timing.json').read_text(encoding='utf8'))
bpy.ops.wm.open_mainfile(filepath=str(base/'V20_RightCast.blend'))
scene=bpy.context.scene;rig=bpy.data.objects['Armature']
for obj in [rig]+[o for o in scene.objects if o.name.startswith(('SM_LB_','Link_'))]:
    obj.animation_data_clear()
for act in list(bpy.data.actions):bpy.data.actions.remove(act)
for item in bpy.data.images:
    if item.source=='FILE' and (root/'Maps'/Path(item.filepath).name).exists():
        item.filepath=str(root/'Maps'/Path(item.filepath).name)
scene.render.fps=60
scene['Authoring']='V21  •  chain release and one unloaded idle loop'
for m in list(scene.timeline_markers):scene.timeline_markers.remove(m)
for frame,title in timing['tracks']:
    if frame<260:scene.timeline_markers.new(title,frame=frame)
for frame,title in [(264,'卸力屈膝'),(275,'骨盆回正'),(288,'胸廓抬起'),(298,'视线稳定'),
        (306,'持链待机 · 首帧'),(432,'呼吸回程'),(558,'循环接缝')]:
    scene.timeline_markers.new(title,frame=frame)
def select(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:obj.hide_set(False);obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
src=np.load(base/'Recovery.npz')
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
rig.animation_data.action.name='LB_Unloaded_Sequence'
primary=rig.animation_data.action
primary.use_fake_user=True
for suffix in ['Cast','Hold','Stride','Sling']:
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
rig.animation_data.action_slot=primary.slots[0]
scene.frame_end=len(poses)-1
scene.frame_start=0
scene.frame_set(306)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(base/'Unloaded.blend'),relative_remap=True,compress=True)
