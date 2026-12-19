"""Build an editable Blender 5.1 armature + Action library. All geometry is project-owned."""
from pathlib import Path
import json,os,sys,bpy
import numpy as np
from mathutils import Matrix,Vector
from math import radians
from collections import defaultdict
root=Path(__file__).resolve().parents[2]
out=root/'Work'/Path(__file__).resolve().parent.name
work=out/'Bake'
publish=out/'Output'
manifest=json.loads((publish/'Library.json').read_text(encoding='utf8'))
entries=manifest['entries'];names=manifest['channels']
centers=manifest['centers']
default_root=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216')
masters=Path(os.getenv('FPS_DE50X_ART_ROOT',str(default_root)))
skin=np.load(work/'skin.npz')
C=bpy.context
bpy.ops.wm.open_mainfile(filepath=str(masters/'ViewStudy_R4/DE50X_V9_Study_R4.blend'))
scene=C.scene
scene.frame_set(77)
scene.name='DE50X  /  V9  ·  R5 Library'
scene.render.fps=60;scene.render.fps_base=1.
scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=.01
scene.timeline_markers.clear()
for key in ['clip_frames','Mesh report','source','Version','UV report','Reference']:
    if key in scene:del scene[key]
scene['Content']='Project V2.2 + V9 • original R5 animation set'
scene['Animation index']='Library.json'
scene['Editable actions']=len(entries)
scene['Frames']=manifest['total_samples']
C.preferences.filepaths.save_version=0
cam=scene.camera
cam.animation_data_clear()
for act in list(bpy.data.actions):bpy.data.actions.remove(act)
objects=list(scene.objects)
v9=next(o for o in objects if o.type=='MESH' and o.name.startswith('V9 '))
mat=v9.data.materials[0]
gizmo=next(o for o in objects if o.type=='EMPTY' and o.name.startswith('Animated insert'))
actors=[]
# Create the read-only source duplicates before removing the previous scene's performance.
oldset=[o for o in objects if o.type=='MESH' and o.parent==gizmo]
containers={}
def collection(label):
    coll=bpy.data.collections.new(label);scene.collection.children.link(coll)
    return coll
rigcoll=collection('00   /   R5 Performance')
armscoll=collection('01   /   V9 Surface')
artcoll=collection('02   /   V2.2 Body')
extras=collection('03   /   Independent props')
surface=bpy.data.meshes.new('V9   /   corrected neutral')
surface.from_pydata(skin['base'].tolist(),[],skin['faces'].tolist())
surface.update()
uv=surface.uv_layers.new(name='UV_SkinV9')
uv.data.foreach_set('uv',np.ascontiguousarray(skin['uv'],dtype='f').ravel())
for p in surface.polygons:p.use_smooth=True
hands=bpy.data.objects.new('SK_AW5_V9',surface)
armscoll.objects.link(hands);surface.materials.append(mat);actors.append(hands)
for x in list(oldset):
    for role in ['Old','New']:
        ob=x.copy();ob.data=x.data.copy();ob.animation_data_clear()
        local=x.matrix_local.copy()
        ob.parent=None;ob.matrix_world=Matrix.Identity(4)
        ob.data.transform(local);ob.data.update()
        ob.name=role+' / '+x.name
        ob['role']=role
        extras.objects.link(ob)
        actors.append(ob)
for ob in objects:
    if ob==v9 or ob==gizmo or ob in oldset or ob.name.startswith('DE-50X'):
        bpy.data.objects.remove(ob,do_unlink=True)
bpy.data.orphans_purge(do_recursive=True)
with bpy.data.libraries.load(str(masters/'V2_2/DE50X_V2_2.blend'),link=False) as (src,dst):
    dst.objects=[obj for obj in src.objects if obj and obj[:2] in ['01','02','03','04','05'] and obj[2:3]=='.' and obj[:5] not in {'05.14','05.15','05.16'}]
buckets=defaultdict(list)
for ob in dst.objects:
    if ob is None or ob.type!='MESH':continue
    prefix=ob.name[:5]
    role='Display'
    if prefix in {'01.02','01.03','01.04','02.05','02.06','02.07','02.08'} or prefix.startswith('03.'):role='Crown'
    elif prefix in {'02.09','02.10'}:role='Accent'
    artcoll.objects.link(ob)
    buckets[role].append(ob)
C.view_layer.update()
placement=Matrix.Translation(Vector((-.11,42.7,-11.68)))@Matrix.Rotation(radians(-90),4,'Z')@Matrix.Scale(10.1,4)
def join(group,role):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in group:
        ob.hide_select=False;ob.hide_set(False);ob.select_set(True)
    C.view_layer.objects.active=group[0]
    if len(group)>1:bpy.ops.object.join()
    ob=C.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    ob.name='SK_AW5_'+role
    ob['role']=role
    if role not in ('Old','New'):ob.data.transform(placement)
    else:
        bind=Matrix(manifest['actor_rest']).to_4x4()
        bind.translation=Vector(centers[names.index(role)])
        ob.data.transform(bind)
    ob.data.update()
    return ob
for role,group in buckets.items():actors.append(join(group,role))
# Freeze bevels on the two cosmetic meshes only, before weight assignment.
for role in ('Old','New'):
    objs=[o for o in list(extras.objects) if o.get('role')==role]
    for ob in objs:
        actors.remove(ob)
        C.view_layer.objects.active=ob
        for m in list(ob.modifiers):
            if m.type=='BEVEL':bpy.ops.object.modifier_apply(modifier=m.name)
    actors.append(join(objs,role))
# Canonical bind axes. Each action stores quaternions relative to its parent.
adata=bpy.data.armatures.new('AW5_V9_Skeleton')
rig=bpy.data.objects.new('AW5_Rig',adata)
rigcoll.objects.link(rig)
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
C.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT')
rt=adata.edit_bones.new('root');rt.head=(0,0,0);rt.tail=(0,1,0)
for i,n in enumerate(names):
    b=adata.edit_bones.new(n)
    b.head=Vector(centers[i]);b.tail=b.head+Vector((0.,.37 if n.startswith('Delta') else .8,0.))
for i,n in enumerate(names):
    b=adata.edit_bones[n]
    b.parent=adata.edit_bones[manifest['parents'][i]]
    b.use_connect=False
bpy.ops.object.mode_set(mode='OBJECT')
rig.show_in_front=True;adata.display_type='STICK'
for n in ('V9 Left','V9 Right','Presentation','Correctives'):
    adata.collections.new(n)
for p in rig.pose.bones:
    p.rotation_mode='QUATERNION'
    n=p.name
    group='Correctives' if n.startswith('Delta') else ('V9 Left' if n.endswith('_l') else ('V9 Right' if n.endswith('_r') else 'Presentation'))
    adata.collections[group].assign(p.bone)
adata.collections['Correctives'].is_visible=False
for ob in actors:
    ob.parent=rig
    if ob==hands:
        weights=skin['weights']
        for j,n in enumerate(skin['names'].tolist()):
            group=ob.vertex_groups.new(name=n)
            for vi in np.flatnonzero(weights[:,j]>0):group.add([int(vi)],float(weights[vi,j]),'REPLACE')
    else:
        g=ob.vertex_groups.new(name=ob['role'])
        g.add(list(range(len(ob.data.vertices))),1.,'REPLACE')
    m=ob.modifiers.new('R5  /  V9','ARMATURE')
    m.object=rig;m.use_deform_preserve_volume=False
basis=hands.shape_key_add(name='Basis',from_mix=False)
rest=skin['base']
for i,correction in enumerate(skin['correctives']):
    key=hands.shape_key_add(name='V9_%s_%02d'%('Left' if i<24 else 'Right',i%24),from_mix=False)
    key.slider_min=-1.;key.slider_max=1.
    key.data.foreach_set('co',np.ascontiguousarray(rest+correction,dtype='f').ravel())
    dr=key.driver_add('value').driver;dr.type='AVERAGE'
    v=dr.variables.new();v.name='mix';v.type='SINGLE_PROP';v.targets[0].id=rig
    v.targets[0].data_path='pose.bones["Delta_%02d"].location[%d]'%(i//3,i%3)
# A bone drives the shot camera, without touching the world origin.
C.view_layer.update()
cam.parent=rig;cam.parent_type='BONE';cam.parent_bone='Camera'
cam.matrix_parent_inverse=Matrix.Identity(4)
cam.matrix_basis=Matrix.Translation((0,-.8,0))@Matrix(manifest['camera_rest']).to_4x4()
rig.animation_data_create()
adt=rig.animation_data
tline=adt.nla_tracks.new()
tline.name='R5    /    complete library    /    60 fps'
scene.frame_start=1;scene.frame_end=manifest['total_samples']
delta_entries=[dict(e,id=e['delta_action'],delta=True) for e in entries if 'delta_action' in e]
for i,meta in enumerate(entries+delta_entries):
    aid=meta['id']
    action=bpy.data.actions.new(aid)
    action.use_fake_user=True
    action.use_frame_range=True
    action.frame_start=1;action.frame_end=meta['samples'];action.use_cyclic=meta['loop']
    slot=action.slots.new(id_type='OBJECT',name=rig.name)
    layer=action.layers.new('V9');strip=layer.strips.new(type='KEYFRAME')
    bag=strip.channelbag(slot,ensure=True)
    anim=np.load(work/(aid+'.npz'))
    tx=anim['times'];ty=anim['values']
    def curve(path,idx,x,y,constant=False):
        fc=bag.fcurves.new(path,index=idx)
        pts=fc.keyframe_points;pts.add(len(x))
        pts.foreach_set('co',np.column_stack((x,y)).astype('f').ravel())
        for p in pts:p.interpolation='CONSTANT' if constant else 'LINEAR'
        fc.update()
    for j,ch,start,count in anim['tracks']:
        n=names[j];path='pose.bones["'+n+'"].'
        attr='location' if ch<3 else 'rotation_quaternion' if ch<7 else 'scale'
        axis=int(ch if ch<3 else ch-3 if ch<7 else ch-7)
        curve(path+attr,axis,tx[start:start+count],ty[start:start+count],ch>=7)
    curve('pose.bones["root"].location',0,[1,meta['samples']],[0,0])
    for evt in meta['events']:
        mark=action.pose_markers.new(evt['key']);mark.frame=evt['frame']
    action['Sequence']=meta['sequence'];action['Layer']=meta['mode'];action['Neutral']=meta['neutral']
    action['Endpoint']=meta['endpoint']
    action['SourceKind']='Original V9 performance'
    action.asset_mark()
    action.asset_data.description='AW5 / %s / %d frames at 60 fps'%(meta['mode'],meta['samples'])
    for label in ['DE50X','V9',meta['mode']]:action.asset_data.tags.new(label)
    if meta.get('delta'):
        action.asset_data.tags.new('COMBINE')
        action.asset_data.description='Use as an NLA COMBINE layer over an AW5 action. Neutral AW5_aim_offset_p0.'
        action['Mix']='COMBINE'
        continue
    clip=tline.strips.new(aid,meta['start'],action)
    clip.extrapolation='NOTHING'
    clip.blend_type='REPLACE'
    clip.use_auto_blend=False
    clip.blend_in=0;clip.blend_out=0
    scene.timeline_markers.new(aid,frame=meta['start'])
    if i%10==0: print('Authored action',i,aid,flush=True)
for im in list(bpy.data.images):
    if im.source=='FILE' and im.filepath and not im.packed_file:im.pack()
rig['Playback']='NLA: R5 full library. Mute the track when editing a single action.'
rig['Skin']='52 V9 channels + 48 driven surface correctives'
rig['Visibility']='Separate old/new silhouettes. A collapsed scale hides the off-stage part.'
rig['Mix layers']='AL5 assets contain local offsets. Use NLA COMBINE at adjustable influence.'
notes=bpy.data.texts.new('R5  ·  使用说明')
notes.write((Path(__file__).resolve().parent/'Guide.md').read_text(encoding='utf8'))
scene.frame_set(next(e['start'] for e in entries if e['id']=='AW5_idle'))
for ar in C.screen.areas:
    if ar.type=='VIEW_3D':
        sp=ar.spaces.active;sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=7.5
        sp.overlay.show_overlays=False;sp.show_gizmo=False
        sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
bpy.ops.wm.save_as_mainfile(filepath=str(publish/'DE50X_R5_Library.blend'),relative_remap=False)
print('LIBRARY_SAVED',len(entries),len(names),len(actors),'layers',len(delta_entries),flush=True)
