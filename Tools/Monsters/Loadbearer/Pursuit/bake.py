"""Bake human motion only. The load and the three links are Chaos bodies."""
from pathlib import Path
import bpy,sys,json,numpy as np
from mathutils import Matrix,Vector
root=Path(sys.argv[-1]);base=root/'Master'
timing=json.loads((root/'Receipts/motion.json').read_text())
def select(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:obj.hide_set(False);obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
prev={}
def animate(obj,name,f,p,R):
    q=R.to_quaternion()
    if name in prev and prev[name].dot(q)<0:q.negate()
    prev[name]=q.copy()
    obj.rotation_mode='QUATERNION'
    obj.rotation_quaternion=q;obj.location=p
    obj.keyframe_insert('rotation_quaternion',frame=f,group=name)
    obj.keyframe_insert('location',frame=f,group=name)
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
def rigid(name,P,R):
    ob=bpy.data.objects[name];ob.parent=None;ob.matrix_parent_inverse=Matrix.Identity(4)
    ob.matrix_basis=Matrix.Identity(4)
    ob.hide_set(False)
    for f,(p,r) in enumerate(zip(P,R)):animate(ob,name,f,Vector(p),Matrix(r))
    ob.animation_data.action.name='LB_Stone_'+name
    return ob

for suffix in timing:
    bpy.ops.wm.open_mainfile(filepath=str(base/'Ready.blend'))
    scene=bpy.context.scene;rig=bpy.data.objects['Armature']
    for obj in [rig]+[o for o in scene.objects if o.name.startswith(('SM_LB_','Link_'))]:
        obj.animation_data_clear()
    for act in list(bpy.data.actions):bpy.data.actions.remove(act)
    for item in bpy.data.images:
        if item.source=='FILE' and (root/'Maps'/Path(item.filepath).name).exists():
            item.filepath=str(root/'Maps'/Path(item.filepath).name)
    # The bound walk drags the right axe. Dual clips carry it on the left.
    axe=bpy.data.objects['SM_LB_DoubleAxe']
    armed=suffix.startswith('Left') or suffix in ('Move','Leap')
    axe.hide_viewport=axe.hide_render=not armed
    scene.render.fps=60
    scene['Authoring']='V46 '+suffix
    for marker in list(scene.timeline_markers):scene.timeline_markers.remove(marker)
    markers=[(0,suffix),(timing[suffix]['frames']-1,'收势')]
    if suffix=='Leap':
        markers[1:1]=[(42,'并手'),(54,'蓄力'),(58,'蹬伸'),(61,'锁定'),(66,'离地'),(90,'腾空'),(114,'落刃')]
    elif suffix.endswith('Resonance'):
        markers[1:1]=[(25,'沉肩收链'),(66,'扶住外棱'),(110,'立碑')]+[(156+i*60,'掌击 %02d'%(i+1)) for i in range(10)]+[(756,'松碑'),(784,'回握')]
    elif suffix.endswith('StoneBreak'):
        markers[1:1]=[(12,'后仰'),(29,'第一步'),(53,'第二步'),(78,'站稳'),(98,'硬直')]
    else:markers[1:1]=[(timing[suffix]['frames']//2,'换重心')]
    for i,label in markers:
        scene.timeline_markers.new(label,frame=i)
    spec=json.loads((base/'bind.json').read_text())
    inv={k:rig.data.bones[k].matrix_local.inverted() for k in spec}
    bind={k:rig.data.bones[k].matrix_local.copy() for k in spec}
    src=np.load(base/(suffix+'.npz'))
    clip=src['poses'];prev={}
    rig.animation_data_create()
    action=bpy.data.actions.new('A_LB_'+suffix);action.use_fake_user=True
    rig.animation_data.action=action
    for f,sample in enumerate(clip):
        M=dict(zip(spec,[Matrix(t) for t in sample]))
        im={k:v.inverted() for k,v in M.items()}
        for k,(p,_,_) in spec.items():
            local=inv[k]@(im[p] if p else Matrix.Identity(4))@M[k]@bind[k]
            animate(rig.pose.bones[k],k,f,local.translation if k in ('pelvis','grip_r','grip_l','chain_05') else Vector(),local.to_3x3())
    export_clip('A_LB_'+suffix,len(clip))
    rest=np.load(base/'rest.npy')
    if armed:rigid('SM_LB_DoubleAxe',src['axeP'],src['axeR']@rest.T)
    for o in scene.objects:
        if o.name.startswith(('SM_LB_OathStone','Link_','SM_LB_ChainHaft')):o.hide_set(True);o.hide_render=True
    for text in list(bpy.data.texts):
        if text.name.startswith('PHASE_TWO_TIMING'):bpy.data.texts.remove(text)
    bpy.data.texts.new('Pursuit.json').write(json.dumps((timing[suffix]),indent=2))
    scene.frame_set(0)
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(base/(suffix+'.blend')),relative_remap=True,compress=True)
