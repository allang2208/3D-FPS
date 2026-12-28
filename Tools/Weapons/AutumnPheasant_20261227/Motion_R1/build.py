"""Build a synchronized Blender 5.1 action board. Each take is a multi-slot Action."""
import bpy,sys,math
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
cfg=json.loads((WORK/'config.json').read_text(encoding='utf8'))
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
DRAFT='draft' in args
bpy.ops.wm.open_mainfile(filepath=str(SRC/'AutumnPheasant.blend'))
sc=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
gun=next(o for o in sc.objects if o.type=='ARMATURE')
for col in list(sc.collection.children):
    if 'stage' in col.name or 'LOD' in col.name:
        for ob in list(col.objects):bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.collections.remove(col)
col=bpy.data.collections.new('02   /   M4 • Skin V10');sc.collection.children.link(col)
with bpy.data.libraries.load(str(BODY/'Master/M4_BareArmsV10.blend'),link=False) as (lib,dst):dst.objects=lib.objects[:]
for ob in dst.objects:
    col.objects.link(ob)
    if ob.type=='ARMATURE':arm=ob
    else:skin=ob
    ob.hide_render=False;ob.hide_viewport=False
    ob.animation_data_clear()
for ob in [arm,gun]:
    ob.rotation_mode='QUATERNION';ob.data.display_type='STICK'
    for b in ob.pose.bones:b.matrix_basis=Matrix.Identity(4);b.rotation_mode='QUATERNION'
for mat in skin.data.materials:
    print(mat.name,[(q.type,q.image.name if q.type=='TEX_IMAGE' and q.image else '') for q in mat.node_tree.nodes][:18])
    for q in mat.node_tree.nodes:
        if q.type=='TEX_IMAGE' and q.image and 'Colour' in q.image.name:mat.node_tree.nodes.active=q
access=bpy.data.collections.new('03   /   Props • 2 live + 2 spent');sc.collection.children.link(access)
def finish(name,c,m,r):
    mt=bpy.data.materials.new('AP / '+name);mt.use_nodes=True;mt.diffuse_color=(*c,1.)
    bs=mt.node_tree.nodes.get('Principled BSDF')
    for i,v in [('Base Color',(*c,1)),('Metallic',m),('Roughness',r)]:bs.inputs[i].default_value=v
    return mt
mats=[finish('Crimson shell',(.38,.012,.009),.03,.38),finish('Drawn brass',(.68,.34,.058),.9,.26),finish('Shell lip',(.054,.022,.016),.18,.53),finish('Rim',(.42,.36,.25),.95,.3)]
def cartridge(spent):
    # Closed visual prop. Local origin matches each tracked j_ammo channel.
    rings=[(-.0175,.00035,3),(-.0176,.0026,3),(-.01755,.0031,2),(-.01753,.00355,1),(-.01745,.0093,1),(-.0171,.01005,1),(-.0159,.01005,1),(-.0157,.0093,1),(-.0141,.0094,1),(-.0136,.00953,1),(-.013,.0094,1),(-.004,.0093,1),(-.0038,.0092,0),(-.0027,.0092,0),(.0394,.00919,0),(.0403,.00873,0),(.0404,.0081,2 if spent else 0),(.0395,.0078,2 if spent else 0),(.037,.00045,2 if spent else 0)]
    n=40;vs=[];faces=[];fmat=[]
    for x,r,id in rings:
        for j in range(n):
            t=math.tau*j/n
            vs.append((x,math.cos(t)*r,math.sin(t)*r))
    for i in range(len(rings)-1):
        for j in range(n):
            a=i*n+j;b=i*n+(j+1)%n
            faces.append((a,b,b+n,a+n));fmat.append(rings[i][2])
    faces.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
    fmat.extend([2 if spent else 3,2 if spent else 0])
    me=bpy.data.meshes.new('AP / Hull' if spent else 'AP / Round')
    me.from_pydata(vs,[],faces)
    for m in mats:me.materials.append(m)
    for p,i in zip(me.polygons,fmat):p.material_index=i;p.use_smooth=True
    me.update();return me
models=[cartridge(False),cartridge(True)]
props=[]
for j,name in enumerate(['Live • A','Live • B','Ejected • A','Ejected • B']):
    ob=bpy.data.objects.new(name,models[j//2]);access.objects.link(ob);ob.rotation_mode='QUATERNION';props.append(ob)
stage=bpy.data.collections.new('04   /   POV');sc.collection.children.link(stage)
cd=bpy.data.cameras.new('AP • 1P')
camera=bpy.data.objects.new('AP • Eye',cd);stage.objects.link(camera)
camera.rotation_mode='QUATERNION';cd.clip_start=.012;cd.clip_end=30.;cd.angle=math.radians(94);sc.camera=camera
sc.render.resolution_x=1600;sc.render.resolution_y=900;sc.render.resolution_percentage=100
sc.render.fps=60;sc.render.fps_base=1.;sc.render.use_motion_blur=False
sc.render.filepath='//preview/Frame_';sc.render.image_settings.file_format='PNG'
sc.sync_mode='AUDIO_SYNC'
sc.view_settings.exposure=-.40
for name,at,power,colr,dims in [
 ('Skylight',(-.4,.2,.65),11,(.91,.95,1),(.83,.51)),('Silk',(.6,.52,.06),6,(1,.8,.64),(.9,.25)),
 ('Rim',(-.14,1.12,.5),19,(.68,.83,1),(.64,.25)),('Eye',(.0,-.24,.1),2.4,(1,.91,.83),(.8,.48))]:
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.color=colr;d.shape='RECTANGLE';d.size,d.size_y=dims
    o=bpy.data.objects.new(name,d);stage.objects.link(o);o.location=at
    o.rotation_euler=(Vector((0,.4,-.09))-o.location).to_track_quat('-Z','Y').to_euler()
for node in sc.world.node_tree.nodes:
    if node.type=='BACKGROUND' and not node.inputs[0].is_linked:node.inputs[0].default_value=(.056,.076,.094,1)
gun.scale=[cfg['scale']]*3
objs=[arm,gun,camera,*props]
tracks={}
for ob in objs:
    anim=ob.animation_data_create();anim.action=None
    tr=anim.nla_tracks.new();tr.name='AP • 60 Hz'
    tracks[ob]=tr
def quats(A):
    q=np.array([Matrix(r[:3,:3].tolist()).to_quaternion() for r in A])
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0,-1.,1.))[:,None]
    return q
def keys(bag,path,array,group=None):
    for d,vec in enumerate(array.T):
        if np.ptp(vec)<.0000001 and abs(vec[0]-(1. if 'quaternion' in path and d==0 else 0.))<1.e-7 and 'scale' not in path:continue
        fc=bag.fcurves.new(path,index=d)
        if group:fc.group=bag.groups.get(group) or bag.groups.new(group)
        n=len(vec)
        fc.keyframe_points.add(n)
        fc.keyframe_points.foreach_set('co',np.stack([np.arange(n)+1,vec],1).astype('f').ravel())
        fc.keyframe_points.foreach_set('interpolation',np.ones(n,np.int32))
        fc.update()
def trans(bag,A,bone=''):
    pre=f'pose.bones["{bone}"].' if bone else ''
    keys(bag,pre+'location',A[:,:3,3],bone)
    keys(bag,pre+'rotation_quaternion',quats(A),bone)
def skeletal(bag,rig,names,D):
    idx={k:i for i,k in enumerate(names)}
    for j,name in enumerate(names):
        bone=rig.data.bones[name];m=np.array(bone.matrix_local)
        parent=bone.parent
        while parent and parent.name not in idx:parent=parent.parent
        delta=D[:,j]
        if parent:delta=np.linalg.inv(D[:,idx[parent.name]])@delta
        trans(bag,np.linalg.inv(m)@delta@m,name)
def bagof(act,strip,ob):
    slot=act.slots.new(id_type='OBJECT',name=ob.name)
    bag=strip.channelbags.new(slot)
    return slot,bag
timeline=[]
cur=1
for i,(k,title) in enumerate(cfg['clips']):
    info=json.loads((WORK/'Takes'/(k+'.json')).read_text())
    N=info['length']
    name=f'{i+1:02d}  {title}  /  {k}'
    act=bpy.data.actions.new(name);act.use_fake_user=True
    layer=act.layers.new('Performance');strip=layer.strips.new(type='KEYFRAME')
    slots={}
    data=dict(np.load(WORK/'Takes'/(k+'.npz')))
    for ob in objs:
        slot,bag=bagof(act,strip,ob);slots[ob]=slot
        if ob==arm:skeletal(bag,arm,cfg['bones'],data['hands'])
        elif ob==gun:
            trans(bag,data['gun']);skeletal(bag,gun,cfg['mechanics'],data['mechanics'])
            keys(bag,'scale',np.full((N,3),cfg['scale']))
        elif ob==camera:trans(bag,data['camera'])
        else:
            j=props.index(ob);trans(bag,data['rounds'][:,j])
            keys(bag,'scale',np.repeat(np.maximum(data['show'][:,j:j+1],.00001),3,1))
    act.use_frame_range=True;act.frame_start=1;act.frame_end=N
    for ob in objs:
        seg=tracks[ob].strips.new(name,cur,act)
        seg.action_slot=slots[ob];seg.action_frame_start=1;seg.action_frame_end=N
        seg.frame_start=cur;seg.frame_end=cur+N-1;seg.extrapolation='NOTHING';seg.blend_type='REPLACE'
        seg.name=name
    sc.timeline_markers.new(f'{i+1:02d} {title}',frame=cur)
    for frame,event in info['events']:act.pose_markers.new(event).frame=frame+1
    info.update(start=cur,end=cur+N-1,title=title);timeline.append(info)
    print(name,cur,cur+N-1,flush=True)
    cur+=N
sc.frame_start=1;sc.frame_end=cur-1
sc.frame_set(timeline[1]['start']+12)
(FINAL/'Timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2),encoding='utf8')
text=bpy.data.texts.new('00 • 动作帧表')
text.write('秋林飞雉    /    R4   •   60 fps\n↑ / ↓ 或时间线标记定位动作。NLA 编辑器按对象显示同一套动作。\n\n'+'\n'.join([f"{i+1:02d}    {q['start']:04d} – {q['end']:04d}    {q['title']}   {q['id']}" for i,q in enumerate(timeline)]))
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            sp=a.spaces.active;sp.overlay.show_overlays=False;sp.clip_start=.001;sp.clip_end=50
            sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=12.
            sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.light='STUDIO';sp.shading.show_cavity=False
sc.render.use_sequencer=False
if (FINAL/'Motion.wav').exists() and not DRAFT:
    ed=sc.sequence_editor_create()
    sound=ed.strips.new_sound('AP • Timing / 48k',str(FINAL/'Motion.wav'),1,1)
    sound.sound.pack()
    sound.sound.filepath='//Motion.wav'
    sc.render.use_sequencer=False
for img in bpy.data.images:
    if img.source=='FILE' and img.filepath and not img.packed_file and img.has_data:img.pack()
bpy.ops.wm.save_as_mainfile(filepath=str(WORK/'Draft.blend' if DRAFT else FINAL/'AutumnPheasant_Motion.blend'),compress=True,relative_remap=False)
