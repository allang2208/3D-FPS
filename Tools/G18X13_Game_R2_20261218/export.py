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



def export(side,drum):
    fn=master/('G18_V9_R2_'+side+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(fn),load_ui=False)
    rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    dual=side in ('l','r')
    sc=bpy.context.scene
    bpy.ops.object.select_all(action='DESELECT')
    for o in sc.objects:
        if o.type in ('MESH','ARMATURE'):o.select_set(True)
    bpy.context.view_layer.objects.active=rig
    folder=root/side;(folder/'Animations').mkdir(exist_ok=True,parents=True)
    stem='Dual_G18_'+side if dual else 'G18'
    name=rig.name
    args=dict(axis_forward='-Y',axis_up='Z',add_leaf_bones=False,use_selection=True,mesh_smooth_type='FACE',use_mesh_modifiers=False,path_mode='STRIP',embed_textures=False)


    if not drum:
        rig.animation_data_clear()
        for bone in rig.pose.bones:bone.matrix_basis=Matrix.Identity(4)
        sc.frame_set(0)
        bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),object_types={'ARMATURE','MESH'},bake_anim=False,**args)
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
    clips={}
    for path in sorted((master/side).glob('*.npz')):
        role=path.stem;key='A_'+stem+'_'+role
        a=bpy.data.actions[key]
        with np.load(path) as d:
            fps=int(d['fps']);count=len(d['channels'])
        clips[key]=dict(fps=fps,frames=count)
        special='_drum' in role and not dual
        if special!=drum:continue
        if special:
            bpy.data.actions.remove(a)
            make_clip(key,rig,dict(np.load(job/side/path.name)))
            a=bpy.data.actions[key]
        ad=rig.animation_data_create();ad.action=a;ad.action_slot=a.slots[0]
        sc.render.fps=fps;sc.render.fps_base=1.;sc.frame_start=0;sc.frame_end=count-1;sc.frame_set(0)
        file=folder/'Animations'/(key+'.fbx')
        bpy.ops.export_scene.fbx(filepath=str(file),object_types={'ARMATURE'},bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_step=1.,bake_anim_simplify_factor=0.,**args)
        print('Baked',side,key,flush=True)
    if drum or dual:
        if drum:
            a=bpy.data.actions['A_'+stem+'_reload_drum']
            rig.animation_data.action=a;rig.animation_data.action_slot=a.slots[0]
            sc.frame_end=int(a.frame_range[1]);sc.render.fps=60;sc.frame_set(90)
            rig['revision']='G18 V9 Hands R2 / 50-round support'
            bpy.ops.wm.save_as_mainfile(filepath=str(folder/('G18_Game_R2_'+side+'.blend')),compress=True)
        (folder/'Motion.json').write_text(json.dumps(dict(mesh=name,animations=clips),separators=(',',':')))
drum='drum' in sys.argv
for side in (['Single','Left'] if drum else ['r','l','Single','Left']):export(side,drum)
