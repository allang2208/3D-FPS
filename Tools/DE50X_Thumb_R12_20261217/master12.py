from pathlib import Path
import bpy,sys,os,json,time,numpy as np
from mathutils import Matrix
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
name=sys.argv[sys.argv.index('--')+1]
label={'equip':'Equip','idle':'Idle','inspect':'Inspect','reload':'Reload','fire':'Fire','last':'Last','empty':'Empty'}[name]
srcname={'equip':'draw_first','idle':'idle + a_idle_active P0','inspect':'inspect','reload':'reload P0','fire':'fire P0','last':'fire_last P0 + empty_offset P1','empty':'reload_empty P0 + B thumb release'}[name]
out=work/'Project'
folder=work/name
folder.mkdir(exist_ok=True)
tracks=np.load(folder/'tracks.npz')
snap=np.load(folder/'motion.npz' if name=='idle' else work/(name+'.npz'))
actors=snap['m'];expected=np.load(folder/'surface.npy','r') if name=='idle' else snap['p']
N=len(actors)

art=Path(os.environ.get('FPS_DE50X_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
target=art/'V9_Retarget_Base_A'
bpy.ops.wm.open_mainfile(filepath=str(target/'V9_DE50X_Target_A.blend'))
ctx=bpy.context;ctx.preferences.filepaths.save_version=0
sc=ctx.scene;sc.name='DE-50X · V9  /  R12'
sc.frame_start=1;sc.frame_end=N;sc.render.fps=180;sc.render.fps_base=1.
sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.render.use_motion_blur=False;sc.render.filepath='//R12_Render/'
cam=sc.camera
cam.data.lens=13.5/np.tan(np.radians(32));cam.data.clip_start=1.3*2.685;cam.data.clip_end=5000
rig=bpy.data.objects['RT_V9_DE50X'];hands=bpy.data.objects['V9_Surface']

# Modify both instances in bind space. Existing UV islands and PBR slots remain in place.
coords=json.loads((target/'Target.json').read_text(encoding='utf8'))['body_actor_local']
shell=np.load(work/'Shell.npz')['co']
old_shell=np.load(work.parent/'DE50XHero_R52_20261217'/'Shell.npz')['co']
for key in ('Magazine_A','Magazine_B'):
    co=np.array(coords[key]);mesh=bpy.data.objects['DE50X_'+key].data
    points=np.empty((len(mesh.vertices),3),'f');mesh.vertices.foreach_get('co',points.ravel())
    oldpoints=old_shell@co[:3,:3].T+co[:3,3]
    print('BIND',key,points.shape,oldpoints.shape,flush=True)
    err=np.max(abs(points-oldpoints))
    print('bind registration error',err,flush=True)
    if err>.001:raise ValueError('prop bind mismatch')
    mesh.vertices.foreach_set('co',np.ascontiguousarray(shell@co[:3,:3].T+co[:3,3],dtype='f').ravel())
    mesh.update()
sys.path[:0]=[str(here),str(here.parent/'DE50X_Index_R10_20261217')]
from material10 import apply_index
apply_index(hands,work)
def animate(o,name,label):
    adt=o.animation_data_create()
    action=bpy.data.actions.new(name)
    action.use_fake_user=True;action.use_frame_range=True;action.frame_start=1;action.frame_end=N
    slot=action.slots.new(id_type=o.id_type,name=o.name)
    adt.action=action;adt.action_slot=slot
    bag=action.layers.new(label).strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
    return action,bag
def addcurve(bag,path,axis,x,y,mode='LINEAR'):
    fc=bag.fcurves.new(path,index=axis)
    pts=fc.keyframe_points;pts.add(len(x))
    pts.foreach_set('co',np.column_stack((x,y)).astype('f').ravel())
    for k in pts:k.interpolation=mode
    fc.update()
a,bag=animate(rig,'R12_DE50X_'+label,'V9 / props / camera')
a['Source']='3529260905 / mg_iw9_decho · '+srcname
a['Clock']='%d baked samples at 180 Hz. Source playback %d Hz' % (N,dict(fire=50,last=60).get(name,30))
a.asset_mark()
a.asset_data.description='V9 · R12 · One take / dual props / camera'
t=np.arange(1,N+1)
for n in tracks.files:
    pose=rig.pose.bones[n];pose.rotation_mode='QUATERNION'
    data=tracks[n]
    for j,y in enumerate(data.T):
        path=pose.path_from_id('location' if j<3 else 'rotation_quaternion')
        x=t if np.ptp(y)>1.e-7 else np.array([1,N])
        addcurve(bag,path,j if j<3 else j-3,x,y[x-1])
for i,n in enumerate(('Magazine_A','Magazine_B')):
    visible=(actors[:,3+i,2,3]>-120).astype('f')
    addcurve(bag,'pose.bones["'+n+'"]["visible"]',0,t,visible,'CONSTANT')
sc.timeline_markers.clear()
for f,s in [(1,srcname),(N,'End')]:
    sc.timeline_markers.new(s,frame=f);a.pose_markers.new(s).frame=f
def shape_pass():
    arr=np.load(folder/'shapes.npy',mmap_mode='r')
    action,bag=animate(hands.data.shape_keys,'R12_Contact_'+label,'Surface corrections')
    for i,x in enumerate(arr):
        key=hands.shape_key_add(name='R12_%s_%03d'%(label,i+1),from_mix=False)
        key.data.foreach_set('co',x.ravel());key.value=0.
        if name=='idle':addcurve(bag,key.path_from_id('value'),0,[1,N],[1,1])
        else:addcurve(bag,key.path_from_id('value'),0,[i,i+1,i+2],[0,1,0])
    print('SHAPES',len(arr),flush=True)
shape_pass()
sys.path.append(str(here.parent/'DE50X_Release_R11_20261217'))
import control11
lever,lev=control11.install(work,np.array(coords['Display']))
lever_action,lever_slot=control11.curve(lever,lev['track'],'R12_Catch_Empty')
lever.id_data.animation_data.action=lever_action
lever.id_data.animation_data.action_slot=lever_slot
control11.events(sc,1)
if name in ('fire','last'):
    tr=np.load(folder/'trigger.npz')
    ob=bpy.data.objects['DE50X_Display']
    if not ob.data.shape_keys:ob.shape_key_add(name='Basis')
    key=ob.shape_key_add(name='R12_Trigger',from_mix=False)
    coord=np.array(json.loads((target/'Target.json').read_text(encoding='utf8'))['body_actor_local']['Display'])
    for j,idx in enumerate(tr['ids']):
        vert=key.data[int(idx)]
        if np.linalg.norm(np.asarray(vert.co)-(coord[:3,:3]@tr['start'][j]+coord[:3,3]))>1.e-3:raise ValueError('Unexpected display vertex')
        vert.co=coord[:3,:3]@(tr['start'][j]+tr['delta'][j])+coord[:3,3]
    action,bg=animate(ob.data.shape_keys,'R12_Trigger_'+label+'','Trigger from MDL')
    addcurve(bg,key.path_from_id('value'),0,t,tr['track'])
for txt in list(bpy.data.texts):bpy.data.texts.remove(txt)
bpy.data.texts.new('R12').write('V9 · DE-50X / '+label+' / 180 Hz')
sc['State']='Skeletal animation · R12 / '+label+''
rig['Calibration']='V9 project surface / corrective pass on V9_Surface'
rig['Props']='Two independent source-driven transforms and render visibility channels'
rig['Camera']='Source camera attachment. No second additive rotation.'
sc.frame_set(min(N,181))
ctx.view_layer.objects.active=rig
for area in ctx.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.region_3d.view_perspective='CAMERA'
        sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.overlay.show_overlays=False
file=folder/'scene.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(file),relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(file))
sc=ctx.scene;rig=bpy.data.objects['RT_V9_DE50X'];hands=bpy.data.objects['V9_Surface']
dg=ctx.evaluated_depsgraph_get()
meta=json.loads((target/'Target.json').read_text(encoding='utf8'))
poses=snap;ref=poses['bones'];names=meta['bones']
pts=np.empty_like(expected[0]);row=[];errors=[]
px=np.lib.format.open_memmap(folder/'evaluated.npy',mode='w+',dtype='f',shape=expected.shape)
for i in range(N):
    sc.frame_set(i+1)
    mesh=hands.evaluated_get(dg).data
    mesh.vertices.foreach_get('co',pts.ravel())
    px[i]=pts
    b=rig.evaluated_get(dg)
    cam=np.array(sc.camera.evaluated_get(dg).matrix_world)
    pose=np.stack([np.asarray(b.pose.bones[n].matrix) for n in names])
    err=[float(np.max(abs(pts-expected[i]))),float(np.max(abs(cam-actors[i,5]))),float(np.max(abs(pose-ref[i])))]
    for j,n in enumerate(['Display','Crown','Accent','Magazine_A','Magazine_B']):
        m=np.array(b.pose.bones[n].matrix)@np.linalg.inv(np.array(meta['controls'][n]['rest']))@np.array(meta['body_actor_local'][n])
        err.append(float(np.max(abs(m-actors[i,j]))))
    errors.append(err)
    if i%90==0:print(i+1,err,flush=True)
px.flush()
maximum=np.max(errors,axis=0)
print('READBACK',maximum)
(out/('Readback_'+label+'.json')).write_text(json.dumps(dict(samples=len(errors),max_values=maximum.tolist(),fields=['V9 xyz','camera','hand bones','body','crown','accent','A','B']),indent=2))
if max(maximum)>.003:raise RuntimeError('Readback mismatch, see max_values')
# Skeletal take only. The master contains the mesh correction stack.
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);ctx.view_layer.objects.active=rig
sc.frame_set(1)
bpy.ops.export_scene.fbx(filepath=str(out/('A_R12_'+label+'.fbx')),use_selection=True,object_types={'ARMATURE'},
    apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',axis_forward='-Y',axis_up='Z',use_mesh_modifiers=False,
    add_leaf_bones=False,armature_nodetype='NULL',use_armature_deform_only=False,bake_anim=True,bake_anim_use_all_bones=True,
    bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,
    bake_anim_step=1.,bake_anim_simplify_factor=0.)
print('SAVED',name,N)
