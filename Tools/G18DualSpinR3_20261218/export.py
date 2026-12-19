import sys,bpy,json,numpy as np
from pathlib import Path
from mathutils import Matrix
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name
master=job.parent/'G18X13_Hands_R2_20261218';prior=job.parent/'G18X13_20261218'
names=np.load(prior/'rig.npz')['names'].tolist()
root=job/'Export'
bpy.context.preferences.filepaths.save_version=0
def make_clip(label,rig,clip):
    vals=clip['channels'];fps=int(clip['fps']);count=len(vals)
    sc=bpy.context.scene;sc.render.fps=fps;sc.render.fps_base=1.
    sc.frame_start=0;sc.frame_end=count-1
    a=bpy.data.actions.new(label)
    a.use_fake_user=True
    ad=rig.animation_data_create()
    slot=a.slots.new(id_type='OBJECT',name=rig.name);ad.action=a;ad.action_slot=slot
    bag=a.layers.new('X13').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
    t=np.arange(count)
    for i,n in enumerate(names):
        bone=rig.pose.bones[n]
        for j,y in enumerate(vals[:,i].T):
            xx=t if np.ptp(y)>1.e-7 else np.array([0,count-1])
            fc=bag.fcurves.new(bone.path_from_id('location' if j<3 else 'rotation_quaternion'),index=j if j<3 else j-3)
            pts=fc.keyframe_points;pts.add(len(xx))
            pts.foreach_set('co',np.array([xx,y[xx]],dtype='f').T.copy().ravel())
            for point in pts:point.interpolation='LINEAR'
            fc.update()
        if 'scales' in clip and clip['scales'][:,i].min()<1:
            for axis in range(3):
                fc=bag.fcurves.new(bone.path_from_id('scale'),index=axis)
                pts=fc.keyframe_points;pts.add(count)
                pts.foreach_set('co',np.array([t,clip['scales'][:,i]],dtype='f').T.copy().ravel())
                for point in pts:point.interpolation='CONSTANT'
                fc.update()
    sc.frame_set(0)
    return dict(fps=fps,frames=count,weights=clip['weights'].round(6).tolist() if clip['weights'].size and abs(clip['weights']).max()>.00001 else [])



for side in 'rl':
    bpy.ops.wm.open_mainfile(filepath=str(job.parent/'PistolPairAudit_20261218'/'Export'/side/f'G18_DualActions_{side}.blend'),load_ui=False)
    rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE');sc=bpy.context.scene
    folder=root/side;(folder/'Animations').mkdir(parents=True,exist_ok=True);clips={}
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    for f in sorted((job/side).glob('*.npz')):
        key=f'A_Dual_G18_{side}_'+f.stem
        bpy.data.actions.remove(bpy.data.actions[key])
        clips[key]=make_clip(key,rig,dict(np.load(f)))
        bpy.ops.export_scene.fbx(filepath=str(folder/'Animations'/(key+'.fbx')),axis_forward='-Y',axis_up='Z',add_leaf_bones=False,use_selection=True,object_types={'ARMATURE'},bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_step=1.,bake_anim_simplify_factor=0.)
    (folder/'Motion.json').write_text(json.dumps(dict(mesh=rig.name,animations=clips)))
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/f'G18_SpinR3_{side}.blend'),compress=True)
    print('G18',side,len(clips))
