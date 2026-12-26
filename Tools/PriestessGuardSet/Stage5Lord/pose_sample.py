"""Read only: run once in Blender on the final .blend and once with UE Python on the live package set."""
import json, os, sys
from pathlib import Path
out=Path(os.environ['PG_POSES'])
src=Path(os.environ['PG_SOURCE'])
frames=json.loads((src/'States.json').read_bytes())['frames']
names=['root','pelvis','spine_01','spine_03','spine_05','neck_01','neck_02','head']+[k+'_'+side for side in 'lr' for k in
    ('clavicle','upperarm','lowerarm','hand','index_03','thigh','calf','foot','upperarm_twist_01','upperarm_twist_02')]
data={'bones':names,'clips':{}}
if 'bpy' in sys.modules:
    import bpy, mathutils, gzip
    rig=bpy.data.objects['SK_Jason_Base']
    for obj in bpy.data.objects:
        if obj.type=='MESH':
            for mod in obj.modifiers: mod.show_viewport=False
    scene=bpy.context.scene
    anim=rig.animation_data
    anim.use_nla=False
    data['file']=bpy.data.filepath
    data['bone_count']=len(rig.data.bones)
    data['fps']=scene.render.fps/scene.render.fps_base
    rig.data.pose_position='POSE'
    data['basis']={b:list(map(list,rig.data.bones[b].matrix_local.to_3x3())) for b in names}
    for name,last in frames.items():
        act=bpy.data.actions['PG_'+name]
        anim.action=None
        for pb in rig.pose.bones: pb.matrix_basis=mathutils.Matrix.Identity(4)
        anim.action=act
        anim.action_slot=act.slots[0]
        rows=[]
        for frame in range(last+1):
            scene.frame_set(frame)
            row=[]
            for bone in names:
                mat=rig.pose.bones[bone].matrix
                x,y,z=mat.translation
                q=mat.to_quaternion()
                row.append([-100*x,-100*y,100*z,q.x,q.y,q.z,q.w])
            rows.append(row)
        data['clips'][name]=rows
        print('GUARD_SRC',name,len(rows),flush=True)
    dest='blend.json'
else:
    import unreal as u
    base='/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/'
    sk=u.load_asset(base+'Mesh/SK_PG_Guard_Halberd')
    opt=u.AnimPoseEvaluationOptions()
    opt.optional_skeletal_mesh=sk
    opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
    opt.should_retarget=True
    opt.extract_root_motion=False
    data['skeleton']=sk.get_editor_property('skeleton').get_path_name()
    data['meta']={}
    for name,last in frames.items():
        clip=u.load_asset(base+'Animations/A_PG_'+name)
        assert clip.get_editor_property('skeleton')==sk.get_editor_property('skeleton')
        duration=clip.get_play_length()
        rate=clip.get_editor_property('platform_target_frame_rate').get_editor_property('default')
        data['meta'][name]=[duration,rate.numerator,rate.denominator,clip.get_editor_property('enable_root_motion')]
        rows=[]
        for frame in range(last+1):
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(clip,min(duration,frame/60.),opt)
            row=[]
            for bone in names:
                tr=u.AnimPoseExtensions.get_bone_pose(pose,bone,u.AnimPoseSpaces.WORLD)
                v,q=tr.translation,tr.rotation
                row.append([v.x,v.y,v.z,q.x,q.y,q.z,q.w])
            rows.append(row)
        data['clips'][name]=rows
        print('GUARD_UE',name,len(rows),flush=True)
    dest='ue.json'
(out/dest).write_text(json.dumps(data,separators=(',',':'),allow_nan=False),encoding='utf8')
