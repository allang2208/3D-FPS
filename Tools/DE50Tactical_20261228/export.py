from pathlib import Path
import bpy,numpy as np,json,os
from mathutils import Matrix
here=Path(__file__).resolve().parent
job=here.parents[1]/'Work'/here.name
root=job/'Export'
source=Path(os.environ.get("FPS_WEAPON_ART_ROOT","F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons"))/"DE50X_Melee_20261218/Inputs/DE50_R12"
arm=np.load(source/'rig.npz')
names=arm['names'].tolist();parents=arm['parents'].tolist()
mesh=np.load(source/'Mesh.npz');basis=np.load(source/'Basis.npz')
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
def make_mesh(rig,side):
    co=mesh['co'].copy();w=mesh['weight'];f=mesh['faces'];uv=mesh['uv'].reshape(-1,3,2);mat=mesh['material'];armcount=int(mesh['arm_count'])
    geo=bpy.data.meshes.new('DE50X');skin=bpy.data.objects.new('DE50X',geo);bpy.context.collection.objects.link(skin)
    geo.from_pydata((co*.01).tolist(),[],f.tolist())
    geo.update()
    uv0=geo.uv_layers.new(name='UV0')
    uv0.data.foreach_set('uv',np.ascontiguousarray(uv,dtype='f').ravel())
    for key in mesh['slots'].tolist()[:int(mat.max()+1)]:
        geo.materials.append(bpy.data.materials.new(key))
    geo.polygons.foreach_set('material_index',np.ascontiguousarray(mat,dtype='i'))
    geo.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    geo.set_sharp_from_angle(angle=0.74)
    for i,name in enumerate(names):
        ids=np.where(w[:,i]>.00001)[0]
        if not len(ids):continue
        group=skin.vertex_groups.new(name=name)
        if np.all(w[ids,i]>.99999):group.add(ids.tolist(),1.,'REPLACE')
        else:
            for k in ids:group.add([int(k)],float(w[k,i]),'REPLACE')
    skin.parent=rig
    mod=skin.modifiers.new('Manny','ARMATURE');mod.object=rig
    if side=='Single':
        skin.shape_key_add(name='Basis')
        for i,d in enumerate(basis['shapes']):
            shape=skin.shape_key_add(name='DEContact%02d'%i,from_mix=False)
            pts=np.array(co,'f');pts[:armcount]+=d
            shape.data.foreach_set('co',np.ascontiguousarray(pts*.01,dtype='f').ravel());shape.value=0.
    skin.select_set(True)
    return skin
def make_clip(label,rig,clip):
    vals=clip['channels'];fps=int(clip['fps']);count=len(vals)
    sc=bpy.context.scene;sc.render.fps=fps;sc.render.fps_base=1.
    sc.frame_start=0;sc.frame_end=count-1
    a=bpy.data.actions.new(label)
    a.use_fake_user=True
    ad=rig.animation_data_create()
    slot=a.slots.new(id_type='OBJECT',name=rig.name);ad.action=a;ad.action_slot=slot
    bag=a.layers.new('DE50X').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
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
    sc.frame_set(0)
    return dict(fps=fps,frames=count,weights=clip['weights'].round(6).tolist() if clip['weights'].size and abs(clip['weights']).max()>.00001 else [])
def export(side):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder=root/side;(folder/'Animations').mkdir(exist_ok=True,parents=True)
    name='SK_DE50_Manny'
    rig=create_rig(name);skin=make_mesh(rig,side)
    args=dict(axis_forward='-Y',axis_up='Z',add_leaf_bones=False,use_selection=True,mesh_smooth_type='FACE',use_mesh_modifiers=False,path_mode='STRIP',embed_textures=False)
    skin.select_set(False)
    clips={}
    for fn in [job/side/'tactical_sprint.npz',job/side/'tactical_sprint_empty.npz']:
        key='A_DE50_'+fn.stem
        clips[key]=make_clip(key,rig,dict(np.load(fn)))
        bpy.ops.export_scene.fbx(filepath=str(folder/'Animations'/(key+'.fbx')),object_types={'ARMATURE'},bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_step=1.,bake_anim_simplify_factor=0.,**args)
        print('Baked',key,flush=True)
        # Keep matching mesh corrective actions editable alongside each armature action.
        keys=skin.data.shape_keys
        ad=keys.animation_data_create()
        act=bpy.data.actions.new(key+'_Contact')
        act.use_fake_user=True
        slot=act.slots.new(id_type='KEY',name=keys.name)
        ad.action=act;ad.action_slot=slot
        bag=act.layers.new('DE Contact').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
        for j,values in enumerate(np.array(clips[key]['weights']).T):
            shape=keys.key_blocks['DEContact%02d'%j]
            shape.slider_min=-1.
            fc=bag.fcurves.new(shape.path_from_id('value'))
            points=fc.keyframe_points;points.add(len(values))
            points.foreach_set('co',np.column_stack((np.arange(len(values)),values)).astype('f').ravel())
            for point in points:point.interpolation='LINEAR'
            fc.update()
    a=bpy.data.actions['A_DE50_tactical_sprint']
    rig.animation_data.action=a;rig.animation_data.action_slot=a.slots[0]
    sc=bpy.context.scene;sc.frame_set(0)
    for frame,label in [(0,'Release'),(46,'Loop'),(168,'Lower'),(180,'Support seated'),(216,'Idle')]:
        sc.timeline_markers.new(label,frame=frame)
    rig['motion_source']='PitViper2011 Single / R5 super_sprint_in + loop + out / 60 Hz'
    rig['grip']='R12 + V9, R13 compatible. Loaded and locked-open variants.'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'DE50_Tactical_V9.blend'),compress=True)
    (folder/'Motion.json').write_text(json.dumps(dict(mesh=name,animations=clips),separators=(',',':')))
export('Single')
