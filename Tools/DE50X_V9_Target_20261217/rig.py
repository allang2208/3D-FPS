"""Editable project-owned target rig. No source animation data, no NLA strips and no point caches."""
from pathlib import Path
import bpy,os,json,numpy as np
from mathutils import Matrix,Vector
here=Path(__file__).resolve().parent
stage=here.parents[1]/'Work'/here.name
out=stage/'Output'
meta=json.loads((out/'Target.json').read_text(encoding='utf8'))
geom=np.load(stage/'surface.npz')
art=Path(os.environ.get('FPS_DE50X_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
bpy.ops.wm.open_mainfile(filepath=str(art/'IdleReload_R5_2/DE50X_R52.blend'))
ctx=bpy.context;ctx.preferences.filepaths.save_version=0
sc=ctx.scene;sc.frame_set(1);ctx.view_layer.update()
sc.name='DE-50X   /   V9 · Target A'
cam=sc.camera
hands=bpy.data.objects['V9  /  R5.2']
body=bpy.data.objects['SK_AW5_Display'];top=bpy.data.objects['SK_AW5_Crown'];trim=bpy.data.objects['SK_AW5_Accent']
first=bpy.data.objects['AW52   /   Exit'];second=bpy.data.objects['AW52   /   Carry']
part={'Display':body,'Crown':top,'Accent':trim,'Magazine_A':first,'Magazine_B':second}
# Preserve only the project's first frame as the target calibration.
basis={k:o.matrix_world.copy() for k,o in part.items()}
basis['Magazine_B']=basis['Magazine_A'].copy()
basis['Magazine_B'].translation=Vector((-52.,31.,-18.))
eye=cam.matrix_world.copy()
for ob in list(part.values())+[hands,cam]:
    ob.animation_data_clear();ob.parent=None;ob.matrix_parent_inverse=Matrix.Identity(4)
    ob.matrix_world=Matrix.Identity(4)
    if ob.type=='MESH':
        ob.modifiers.clear()
        ob.vertex_groups.clear()
for a in list(bpy.data.actions):bpy.data.actions.remove(a)
for prop in list(sc.keys()):
    if prop!='_RNA_UI':del sc[prop]
sc.timeline_markers.clear();sc.frame_start=1;sc.frame_end=1
sc.render.fps=60;sc.render.fps_base=1.
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
for text in list(bpy.data.texts):bpy.data.texts.remove(text)
bpy.data.orphans_purge(do_recursive=True)
def new_collection(label):
    co=bpy.data.collections.new(label);sc.collection.children.link(co);return co
def move_to(obj,co):
    for old in list(obj.users_collection):old.objects.unlink(obj)
    co.objects.link(obj)
arm_co=new_collection('01   /   V9 skeleton')
skin_co=new_collection('02   /   V9 surface')
prop_co=new_collection('03   /   DE-50X · A + B')
cam_co=new_collection('04   /   First-person camera')
move_to(hands,skin_co);move_to(cam,cam_co)
hands.name='V9_Surface';hands.data.name='V9 · R5.2 contact bind'
if hands.data.shape_keys:hands.shape_key_clear()
hands.data.vertices.foreach_set('co',np.ascontiguousarray(geom['P'],'f').ravel());hands.data.update()
hands.shape_key_add(name='Basis',from_mix=False)
for n,adj in zip(meta['shape_keys'],geom['adjust']):
    k=hands.shape_key_add(name=n,from_mix=False)
    k.data.foreach_set('co',np.ascontiguousarray(geom['P']+adj,'f').ravel())
    k.value=0.
for n,ob in part.items():
    move_to(ob,prop_co)
    ob.name='DE50X_'+n
    ob.data=ob.data.copy()
    ob.data.transform(basis[n]);ob.data.update()
    ob.data.name='V52_'+n
bpy.ops.object.select_all(action='DESELECT')
sk=bpy.data.armatures.new('V9_Arms_DE50X')
rig=bpy.data.objects.new('RT_V9_DE50X',sk);arm_co.objects.link(rig)
ctx.view_layer.objects.active=rig;rig.select_set(True);rig.show_in_front=True
sk.display_type='STICK'
sets=['V9 · L','V9 · R','V9 · Twists','Body','A + B','Camera','Guides']
for category in sets:sk.collections.new(category)
M={n:Matrix(t) for n,t in meta['reference_bones'].items()}
parents=dict(zip(meta['bones'],meta['parents']))
parts={}
for n in M:parts[n]='V9 · Twists' if 'twist' in n else ('V9 · L' if n.endswith('_l') else 'V9 · R')
def register(key,mat,parent,group):
    M[key]=mat;parents[key]=parent;parts[key]=group
register('root',Matrix.Identity(4),None,'Body')
def control_frame(key,pivot):
    f=basis[key].copy()
    f.translation=f@Vector(pivot)
    return f
register('Display',control_frame('Display',(1.,30.,-14.5)),'root','Body')
register('Crown',control_frame('Crown',(0.,43.,-6.55)),'Display','Body')
register('Accent',control_frame('Accent',(0.,32.,-6.2)),'Display','Body')
for n in ('Magazine_A','Magazine_B'):register(n,basis[n],'root','A + B')
register('Camera_Base',eye,'root','Camera')
register('Camera_Delta',eye,'Camera_Base','Camera')
register('Guide_Display',M['Display'],'hand_r','Guides')
register('Guide_Grip_L',M['hand_l'],'Display','Guides')
register('Guide_Grip_R',M['hand_r'],'Display','Guides')
register('Guide_Seated',M['Magazine_A'],'Display','Guides')
register('Guide_Carry_L',M['hand_l']@Matrix(meta['carry_surface']['hand_to_actor']),'hand_l','Guides')
def displaylength(n):
    if n.startswith('Guide'):return .85
    if n=='Camera_Base':return 1.65
    if n.startswith('Magazine'):return 2.65
    if n in ('root','Display'):return 3.25
    if n not in meta['bones']:return 1.3
    if n.startswith('hand'):return 5.
    if '_twist_' in n:return 3.25
    if '_03_' in n:return 1.48
    ch=[k for k in meta['bones'] if parents[k]==n and '_twist_' not in k]
    if not ch:return 1.35
    return max(.5,min(31.,(M[ch[0]].translation-M[n].translation).length))
bpy.ops.object.mode_set(mode='EDIT')
for n,f in M.items():
    b=sk.edit_bones.new(n)
    b.head=f.translation;b.tail=f.translation+f.to_3x3().col[1]*displaylength(n)
    b.align_roll(f.to_3x3().col[2])
    b.use_deform=n in meta['weighted'] or n in part
for n,parent in parents.items():
    if parent:
        b=sk.edit_bones[n];b.use_connect=False;b.parent=sk.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
for n,b in sk.bones.items():
    sk.collections[parts[n]].assign(b)
    rig.pose.bones[n].rotation_mode='QUATERNION'
    b.color.palette={'V9 · L':'THEME04','V9 · R':'THEME03','V9 · Twists':'THEME13','Body':'THEME09','A + B':'THEME02','Camera':'THEME10','Guides':'THEME12'}[parts[n]]
    if parts[n]=='Guides':b.hide_select=True
sk.collections['Guides'].is_visible=False
def skin(ob):
    ob.parent=rig
    ob.matrix_parent_inverse=Matrix.Identity(4)
    mod=ob.modifiers.new('V9 · Skeleton','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=False
for n,o in part.items():
    group=o.vertex_groups.new(name=n);group.add(list(range(len(o.data.vertices))),1.,'REPLACE')
    skin(o)
weights=geom['weights']
for j,n in enumerate(meta['bones']):
    if n not in meta['weighted']:continue
    g=hands.vertex_groups.new(name=n)
    for k in np.flatnonzero(weights[:,j]):g.add([int(k)],float(weights[k,j]),'REPLACE')
skin(hands)
cam.name='FPV_Camera';cam.parent=rig;cam.parent_type='BONE';cam.parent_bone='Camera_Delta'
cam.matrix_parent_inverse=Matrix.Identity(4)
cam.matrix_basis=Matrix.Translation((0,-sk.bones['Camera_Delta'].length,0))
sc.camera=cam
sc['State']='Target rig only. Project-owned reference hold. No animation.'
rig['Calibration']='Evaluated V9 contact surface from R5.2. Armature deforms it directly.'
rig['Props']='Two independent root-space actors. Both can be visible at the same time.'
rig['Camera']='Base lens placement and a separate local motion channel.'
rig['Reference']='The hidden Guides bone collection contains static, project-owned registration references.'
for n in ('Magazine_A','Magazine_B'):
    pb=rig.pose.bones[n]
    pb['visible']=1.0;pb.id_properties_ui('visible').update(min=0.,max=1.,default=1.)
    ob=part[n]
    for key in ('hide_render','hide_viewport'):
        dr=ob.driver_add(key).driver;dr.type='SCRIPTED'
        v=dr.variables.new();v.name='visibility';v.type='SINGLE_PROP';v.targets[0].id=rig;v.targets[0].data_path='pose.bones["'+n+'"]["visible"]'
        dr.expression='visibility < 0.5'
meta['controls']={n:{'parent':parents[n],'rest':[[float(x) for x in row] for row in b.matrix_local],'category':parts[n],'deform':b.use_deform} for n,b in sk.bones.items()}
meta['body_actor_local']={n:[list(v) for v in mat] for n,mat in basis.items()}
meta['lens_mm']=cam.data.lens;meta['units_in_meters']=sc.unit_settings.scale_length
(out/'Target.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
notes=bpy.data.texts.new('V9 · Target A 使用说明')
notes.write((here/'Rig.md').read_text(encoding='utf8'))
for a in ctx.screen.areas:
    if a.type=='VIEW_3D':
        sp=a.spaces.active;sp.region_3d.view_perspective='CAMERA';sp.overlay.show_overlays=False
        sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
        sp.show_gizmo=False
ctx.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(out/'V9_DE50X_Target_A.blend'),relative_remap=False)
print('SAVED_TARGET',len(sk.bones),'bones;',len(part),'rigid actors;',len(hands.vertex_groups),'skinning groups;',len(hands.data.shape_keys.key_blocks)-1,'surface controls',flush=True)
bpy.ops.object.select_all(action='DESELECT')
for ob in [rig,hands]+list(part.values()):ob.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(out/'SK_V9_DE50X_Target_A.fbx'),use_selection=True,
    object_types={'ARMATURE','MESH'},apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',
    axis_forward='-Y',axis_up='Z',use_mesh_modifiers=False,mesh_smooth_type='FACE',add_leaf_bones=False,
    armature_nodetype='NULL',use_armature_deform_only=False,bake_anim=False,path_mode='STRIP',embed_textures=False)
print('SAVED_BIND_FBX',flush=True)
