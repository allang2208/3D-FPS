"""Editable DCC blocking: animate body, detached axe, heavy stone, grip and eight link transforms."""
from pathlib import Path
import bpy,sys,json,numpy as np
from mathutils import Matrix,Vector
root=Path(sys.argv[-1]);base=root/'Master'
timing=json.loads((Path(__file__).parent/'timing.json').read_text(encoding='utf8'))
bpy.ops.wm.open_mainfile(filepath=str(base/'Unbound.blend'))
scene=bpy.context.scene;rig=bpy.data.objects['Armature']
scene.frame_start=timing['first'];scene.frame_end=timing['last']
scene.render.fps=timing['fps'];scene.render.fps_base=1.
scene['HpFraction']=timing['threshold']['health_fraction']
scene['Authoring']='Phase 2 timing study / 60 Hz / not a live game recording'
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
rig.animation_data.action.name='LB_Change_Study'
def rigid(name,P,R):
    ob=bpy.data.objects[name];ob.parent=None;ob.matrix_parent_inverse=Matrix.Identity(4)
    ob.matrix_basis=Matrix.Identity(4)
    ob.hide_set(False)
    for f,(p,r) in enumerate(zip(P,R)):animate(ob,name,f,Vector(p),Matrix(r))
    ob.animation_data.action.name='LB_Study_'+name
    return ob
axe=rigid('SM_LB_DoubleAxe',src['axeP'],src['axeR'])
# The axe stops being a local hand prop after release. Hide it at the example hit.
for f,v in [(0,False),(timing['projectile_study']['hide_at_frame'],True)]:
    axe.hide_viewport=v;axe.hide_render=v
    axe.keyframe_insert('hide_viewport',frame=f);axe.keyframe_insert('hide_render',frame=f)
stone=rigid('SM_LB_OathStone',src['stoneP'],src['stoneR'])
grip=rigid('SM_LB_FetterGrip',src['gripP'],src['gripR'])
for j,tr in enumerate(src['links'].transpose(1,0,2,3)):
    rigid('Link_%02d'%(j+1),tr[:,:3,3],tr[:,:3,:3])
for obj in [rig,stone,grip,axe]:obj.animation_data.action.use_fake_user=True
timeline=bpy.data.texts.new('PHASE_TWO_TIMING.json')
timeline.write(json.dumps(timing,indent=2,ensure_ascii=False))
(base/'timing.json').write_text(json.dumps(timing,indent=2,ensure_ascii=False),encoding='utf8')
scene.frame_set(0)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(base/'Phase2_Study.blend'),relative_remap=True,compress=True)
