from pathlib import Path
import bpy,sys,os,json,time,numpy as np
from mathutils import Matrix
t0=time.time()
here=Path(__file__).resolve().parent
root=here.parents[1]
w=root/'Work'/here.name
src=Path(os.environ.get('DE50X_R5','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5'))
lib=json.loads((src/'Library.json').read_text(encoding='utf8'))
bpy.ops.wm.open_mainfile(filepath=str(src/lib['library']))
sc=bpy.context.scene;rig=bpy.data.objects['AW5_Rig'];cam=sc.camera
cast=['Display','Crown','Accent','Old','New','V9']
hands=bpy.data.objects['SK_AW5_V9']
def read(group,key,n,dtype='f'):
    dst=np.empty(len(group)*n,dtype=dtype)
    group.foreach_get(key,dst)
    return dst.reshape(-1,n)
entries=[dict(e) for e in lib['entries']]
rt=lib['total_samples']+1
ad=rig.animation_data
base=next(e for e in entries if e['id']=='AW5_aim_offset_p0')
mix=ad.nla_tracks.new();mix.name='Layer audition'
for e in lib['entries']:
    if not e.get('delta_action'):continue
    a=ad.nla_tracks[0].strips.new('Base_'+str(rt),rt,bpy.data.actions[base['id']])
    a.extrapolation='NOTHING';a.frame_end=rt+e['samples']-1
    st=mix.strips.new(e['delta_action'],rt,bpy.data.actions[e['delta_action']])
    st.extrapolation='NOTHING';st.blend_type='COMBINE';st.influence=1.
    entries.append(dict(e,id=e['delta_action'],start=rt,end=rt+e['samples']-1,preview_layer=True))
    rt+=e['samples']
sc.frame_end=rt-1
import struct
from mathutils import Vector
dest=w/'Project';dest.mkdir(exist_ok=True);cache=dest/'V9';cache.mkdir(exist_ok=True)
bpy.context.preferences.filepaths.save_version=0
data=np.load(w/'final.npy','r')
mx=np.load(w/'camera.npy')
for i in range(0,rt-1,3200):
    a=i+1;b=min(i+3200,rt-1)
    name='V9_%05d_%05d.pc2'%(a,b)
    with (cache/name).open('wb') as file:
        file.write(struct.pack('<12siiffi',b'POINTCACHE2\x00',1,len(data[0]),float(a),1.,b-a+1))
        data[i:b].tofile(file)
    mod=hands.modifiers.new('R5.1 Contact %d – %d'%(a,b),'MESH_CACHE')
    mod.cache_format='PC2';mod.filepath=str(cache/name)
    mod.forward_axis='POS_Y';mod.up_axis='POS_Z';mod.deform_mode='OVERWRITE'
    mod.time_mode='FRAME';mod.play_mode='SCENE';mod.frame_start=a;mod.frame_scale=1.
    for f,v in [(a-1,0.),(a,1.),(b,1.),(b+1,0.)]:
        mod.factor=v;mod.keyframe_insert('factor',frame=f)
cam.animation_data_clear();cam.parent=None
cam.data.lens=28.75;cam.data.clip_start=15.35;cam.rotation_mode='QUATERNION'
cam.location=Vector(mx[0,5,:3,3])
prior=None
te=cam.animation_data_create()
a=bpy.data.actions.new('Camera • R5.1');te.action=a
slot=a.slots.new(id_type='OBJECT',name=cam.name);te.action_slot=slot
layer=a.layers.new('Framing');keys=layer.strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
quat=[]
for tr in mx[:,5]:
    q=Matrix(tr[:3,:3]).to_quaternion()
    if prior:q.make_compatible(prior)
    quat.append(list(q));prior=q
quat=np.asarray(quat)
for j in range(4):
    fc=keys.fcurves.new('rotation_quaternion',index=j)
    pts=fc.keyframe_points;pts.add(len(quat))
    pts.foreach_set('co',np.column_stack((np.arange(1,rt),quat[:,j])).astype('f').ravel())
    for key in pts:key.interpolation='LINEAR'
    fc.update()
for e in entries:
    if e.get('preview_layer'):sc.timeline_markers.new(e['id'],frame=e['start'])
sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.name='DE50X  /  V9  ·  R5.1 Review'
sc['Animation index']='Timeline.json'
sc['Frames']=rt-1
sc['Contact cache']='Timeline-bound V9/*.pc2. Disable the five R5.1 Mesh Cache modifiers when re-authoring the underlying R5 actions.'
sc['Content']='R5.1 visual review / 94 main entries + 22 NLA layer auditions'
sc.frame_set(444)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.region_3d.view_perspective='CAMERA';sp.overlay.show_overlays=False
        sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
(dest/'Timeline.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf8')
for mod in hands.modifiers:
    if mod.type=='MESH_CACHE':mod.filepath='//V9/'+Path(mod.filepath).name
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'DE50X_R51_Review.blend'),relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(dest/'DE50X_R51_Review.blend'))
sc=bpy.context.scene;dg=bpy.context.evaluated_depsgraph_get();hand=bpy.data.objects['SK_AW5_V9']
def check(f):
    sc.frame_set(f)
    handgeo=read(hand.evaluated_get(dg).data.vertices,'co',3)
    error=float(abs(handgeo-data[f-1]).max())
    camera=float(abs(np.asarray(sc.camera.evaluated_get(dg).matrix_world)-mx[f-1,5]).max())
    return error,camera
print('READBACK',[(i,check(i)) for i in [1,335,441,460,1380,3200,3201,6400,6401,9601,11049,12800,12801,13801]],flush=True)
