from pathlib import Path
import bpy,numpy as np,json,sys
from mathutils import Matrix
here=Path(__file__).resolve().parent
job=here.parents[1]/'Work'/here.name
root=job/'Export'
def create_rig(label):
    data=bpy.data.armatures.new(label)
    rig=bpy.data.objects.new(label,data);bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig;rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    cache={}
    for n,rest in zip(names,arm['rest']):
        b=data.edit_bones.new(n)
        m=rest.copy();m[:3,3]*=.01
        b.head=(0.,0.,0.);b.tail=(0.,.02,0.)
        b.matrix=Matrix(m);b.length=.022;cache[n]=b
    for n,p in zip(names,parents):
        if p:cache[n].parent=cache[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    for b in rig.pose.bones:b.rotation_mode='QUATERNION'
    return rig
def make_clip(label,rig,clip):
    vals=clip['channels'];fps=int(clip['fps']);count=len(vals)
    sc=bpy.context.scene;sc.render.fps=fps;sc.render.fps_base=1.
    sc.frame_start=0;sc.frame_end=count-1
    a=bpy.data.actions.new(label)
    ad=rig.animation_data_create()
    slot=a.slots.new(id_type='OBJECT',name=rig.name);ad.action=a;ad.action_slot=slot
    bag=a.layers.new(('DE50X' if de else 'Nightjar')).strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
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

def export(side):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder=root/tag/side;(folder/'Animations').mkdir(exist_ok=True,parents=True)
    ident={'M1911':'N9','DesertEagle':'DE50','PitViper2011':'PitViper2011'}[tag]
    stem=ident if side in ('Single','Left') else 'Dual_'+ident+'_'+side
    name='SK_'+stem+('_Manny' if side in ('Single','Left') else '')
    rig=create_rig(name)
    args=dict(axis_forward='-Y',axis_up='Z',add_leaf_bones=False,use_selection=True,mesh_smooth_type='FACE',use_mesh_modifiers=False,path_mode='STRIP',embed_textures=False)
    clips={}
    for fn in sorted((job/tag/side).glob('*.npz')):
        key='A_'+stem+'_'+fn.stem
        clip=dict(np.load(fn))
        clips[key]=make_clip(key,rig,clip)
        bpy.ops.export_scene.fbx(filepath=str(folder/'Animations'/(key+'.fbx')),object_types={'ARMATURE'},bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_step=1.,bake_anim_simplify_factor=0.,**args)
        print('Baked',tag,side,key,flush=True)
    for c in bpy.data.actions:c.use_fake_user=True
    bpy.context.scene.timeline_markers.new('Contact 8/30',frame=32 if de else 16)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/(stem+'_'+side+'_Bash.blend')),compress=True)
    (folder/'Motion.json').write_text(json.dumps(dict(mesh=name,animations=clips),separators=(',',':')))
for tag in ('DesertEagle','M1911','PitViper2011'):
    de=tag=='DesertEagle'
    arm=np.load(job/tag/'rig.npz')
    names=arm['names'].tolist();parents=arm['parents'].tolist()
    export('Single')
    if not de:export('Left')
