"""Offline 715 action library; never launch the engine or modify the calibration .blend."""
from pathlib import Path
import json,math,sys,os,bpy,numpy as np
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths715 import *
timeline=json.loads((job/'Timeline.json').read_text(encoding='utf8'))
clips=timeline['clips'];hz=timeline['fps']
fbx=assets/'FBX';animations=fbx/'Animations';animations.mkdir(exist_ok=True,parents=True)
targets=np.load(job/'target.npz');names=targets['names'].tolist()
shapes=np.load(job/'Contact.npz')
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene;sc.name='DW715 | Basilisk • R2'
sc.render.fps=hz;sc.render.fps_base=1.;sc.sync_mode='AUDIO_SYNC'
sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.render.use_motion_blur=False
sc.render.filepath='//Frames/'
sc.timeline_markers.clear()
if sc.sequence_editor:sc.sequence_editor_clear()
rig=bpy.data.objects[model];skin=bpy.data.objects[arms]
gun=[x for x in bpy.data.collections['DW715_LOW'].objects if x.type=='MESH']
wanted=[rig,skin]+gun
# Only the original game geometry, not the co-located bake high-poly.
for x in wanted:
    if x.name not in sc.collection.objects:sc.collection.objects.link(x)
    for old in list(x.users_collection):
        if old!=sc.collection:old.objects.unlink(x)
    x.hide_viewport=x.hide_render=False;x.hide_set(False)
    x.animation_data_clear()
for x in list(sc.collection.children):sc.collection.children.unlink(x)
for x in list(sc.collection.objects):
    if x not in wanted:sc.collection.objects.unlink(x)
for a in list(bpy.data.actions):
    if not a.library:a.use_fake_user=False
for b in rig.pose.bones:
    b.rotation_mode='QUATERNION';b.matrix_basis=Matrix.Identity(4)
rig.show_in_front=False
bpy.context.view_layer.objects.active=rig
bpy.context.view_layer.update()
# Match the existing Detail structural maps. UE's Chrome/weather pass stays in-engine.
for ob in [skin]+gun:
    if ob.data.library:ob.data=ob.data.copy()
    for slot in ob.material_slots:
        m=slot.material
        if not m:continue
        if m.library:
            local=bpy.data.materials.get(m.name+'_DW715')
            if not local:
                local=m.copy();local.name=m.name+'_DW715'
            slot.material=local;m=local
        if not m.node_tree:continue
        for node in m.node_tree.nodes:
            if node.type!='TEX_IMAGE' or not node.image:continue
            im=node.image
            if im.name.startswith('T_DW715_Hero_'):
                p=detail/(im.name.replace('T_DW715_Hero_','T_DW715_Detail_').split('.')[0]+'.png')
                if p.exists():
                    new=bpy.data.images.load(str(p),check_existing=True)
                    new.colorspace_settings.name=im.colorspace_settings.name
                    node.image=new;im=new
            if im.library:
                tag=im.name+'_DW715'
                local=bpy.data.images.get(tag)
                if not local:
                    local=im.copy();local.name=tag
                im=node.image=local
            if not im.packed_file and im.source=='FILE' and Path(bpy.path.abspath(im.filepath)).is_file():im.pack()
            if im.packed_file:im.filepath='//Textures/'+Path(im.filepath).name
            if 'BaseColor' in im.name:m.node_tree.nodes.active=node
skin.shape_key_add(name='Basis',from_mix=False)
xyz=np.array([tuple(v.co) for v in skin.data.vertices],dtype='d')
tr=np.array((rig.matrix_world.inverted()@skin.matrix_world).to_3x3().inverted())
for n,delta in zip(shapes['names'].tolist(),shapes['shape']):
    kb=skin.shape_key_add(name=n,from_mix=False)
    kb.data.foreach_set('co',np.ascontiguousarray(xyz+delta@tr.T,'f').ravel());kb.value=0.
keyset=skin.data.shape_keys
def export(path,animate):
    args=dict(filepath=str(path),use_selection=True,axis_forward='-Y',axis_up='Z',add_leaf_bones=False,
              bake_anim=animate,object_types={'ARMATURE'} if animate else {'ARMATURE','MESH'},
              mesh_smooth_type='FACE',use_mesh_modifiers=False,path_mode='STRIP',embed_textures=False,
              bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_step=1.,bake_anim_simplify_factor=0.)
    if 'FINISHED' not in bpy.ops.export_scene.fbx(**args):raise RuntimeError(str(path))
bpy.ops.object.select_all(action='DESELECT')
for x in wanted:x.select_set(True)
bpy.context.view_layer.objects.active=rig
export(fbx/'SK_DW715_Manny_Contact.fbx',False)
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
def bag_for(obj,name):
    a=bpy.data.actions.new(name);a.use_fake_user=True
    slot=a.slots.new(id_type=obj.id_type,name=obj.name)
    return a,slot,a.layers.new('DW715').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
def curve(bag,path,idx,y,x=None,fixed=False):
    if x is None:
        x=np.arange(len(y))
        if np.ptp(y)<1.e-7:x=x[[0,-1]];y=y[[0,-1]]
    fc=bag.fcurves.new(path,index=idx)
    pts=fc.keyframe_points;pts.add(len(x))
    pts.foreach_set('co',np.stack([x,y],1).astype('f').ravel())
    for pt in pts:pt.interpolation='CONSTANT' if fixed else 'LINEAR'
    fc.update()
def action(obj,name,seg):
    a,slot,bag=bag_for(obj,name)
    a.use_frame_range=True;a.frame_start=0;a.frame_end=seg['end']-seg['start']
    a['record']=seg['record'];a['sequence']=seg['sequence']
    a['source_fps']=seg['source_fps'];a['rate']=seg['playback_fps']
    for k,t in seg['markers'].items():a.pose_markers.new(k).frame=round(t*hz)
    return a,slot,bag
registry=[]
for seq in clips:
    key=seq['key'];v=np.load(job/'Actions'/(key+'.npz'));c=v['channels']
    sc.frame_start=0;sc.frame_end=len(c)-1
    a,slot,bag=action(rig,seq['action'],seq)
    for j,n in enumerate(names):
        pb=rig.pose.bones[n]
        for k,y in enumerate(c[:,j].T):
            if k>=7 and n!='WPN_Loader':continue
            path,axis=('location',k) if k<3 else ('rotation_quaternion',k-3) if k<7 else ('scale',k-7)
            curve(bag,pb.path_from_id(path),axis,y)
    a.asset_mark();a.asset_data.description='DW715 • '+key+' / '+str(seq['record'])+' / 180 Hz'
    ad=rig.animation_data_create();ad.action=a;ad.action_slot=slot
    sc.frame_set(0);bpy.context.view_layer.update()
    export(animations/(seq['action']+'.fbx'),True)
    b,bs,bag=action(keyset,'Contact_'+key,seq)
    for i,n in enumerate(shapes['names'].tolist()):curve(bag,keyset.key_blocks[n].path_from_id('value'),0,v['weights'][:,i])
    registry.append(((a,slot),(b,bs)))
    print('EXPORTED',key,flush=True)
rig.animation_data.action=None
tracks=[]
for obj,n in [(rig,'715 | motions'),(keyset,'715 | index contact')]:
    ad=obj.animation_data_create();ad.use_nla=True;t=ad.nla_tracks.new();t.name=n;tracks.append(t)
sc.frame_start=1;sc.frame_end=clips[-1]['end']+round(hz*.33)
editor=sc.sequence_editor_create()
for i,(seq,acts) in enumerate(zip(clips,registry)):
    key=seq['key'];start=seq['start'];end=seq['end']
    for t,(a,slot) in zip(tracks,acts):
        st=t.strips.new(key,start,a);st.action_slot=slot
        st.blend_type='REPLACE';st.extrapolation='HOLD_FORWARD';st.use_auto_blend=False
        st.blend_in=0;st.blend_out=0;st.action_frame_start=0;st.action_frame_end=end-start
        st.frame_start=start;st.frame_end=end;st.scale=1.
    sc.timeline_markers.new('%02d  %s'%(i+1,key),frame=start)
    for n,at in seq['markers'].items():sc.timeline_markers.new(n,frame=start+round(hz*at))
    sound=editor.strips.new_sound(key,str(assets/'Audio'/(key+'.wav')),channel=1+i%3,frame_start=start)
    if not sound.sound.packed_file:sound.sound.pack()
    sound.sound.filepath='//Audio/'+key+'.wav'
# The source camera delta is already in each action. A fixed camera is used
# for hip; the target 715 sight axis supplies the ADS base position.
def camera(name,lens,near=.012):
    ob=bpy.data.objects.new(name,bpy.data.cameras.new(name))
    sc.collection.objects.link(ob);ob.data.sensor_fit='HORIZONTAL';ob.data.sensor_width=36.
    ob.data.lens=lens;ob.data.clip_start=near;ob.data.clip_end=4.;ob.data.display_size=.025
    ob.rotation_mode='QUATERNION'
    return ob
spec=timeline['game_camera']
cam=camera('01 • DW715 | FPSGAME',spec['hip']['lens_mm'],spec['hip']['near_cm']*.01)
sc.camera=cam
frames=[spec[x['framing']] for x in clips]
starts=[x['start'] for x in clips]
a,slot,bag=bag_for(cam,'715 | camera transform')
for j in range(3):curve(bag,'location',j,[x['world'][j][3]*.01 for x in frames],starts,True)
qs=[Matrix(x['world']).to_quaternion() for x in frames]
for j in range(4):curve(bag,'rotation_quaternion',j,[q[j] for q in qs],starts,True)
ad=cam.animation_data_create();ad.action=a;ad.action_slot=slot
a,slot,bag=bag_for(cam.data,'715 | iron sight FOV')
curve(bag,'lens',0,[x['lens_mm'] for x in frames],starts,True)
ad=cam.data.animation_data_create();ad.action=a;ad.action_slot=slot
# A second, independent barrel-side camera follows the actual 715 frame,
# so the hammer, cylinder and index can be edited at full scale.
detailcam=camera('02 • DW715 | mechanism',54.,.003)
adap=detailcam.constraints.new('CHILD_OF');adap.target=rig;adap.subtarget='WPN_root'
adap.inverse_matrix=Matrix.Identity(4)
detailcam.location=(.36,.11,.105)
detailcam.rotation_quaternion=(Vector((0,-.048,.013))-detailcam.location).to_track_quat('-Z','Y')
sc.world=bpy.data.worlds.new('DW715 | studio');sc.world.use_nodes=True
bg=next(n for n in sc.world.node_tree.nodes if n.type=='BACKGROUND')
bg.inputs[0].default_value=(.24,.275,.325,1);bg.inputs[1].default_value=.74
for i,(loc,power,color) in enumerate([((-.38,-.08,.65),10,(1,.91,.83)),((.55,-.44,.2),7,(.74,.86,1)),((.1,-1.1,.28),13,(.86,.94,1))]):
    light=bpy.data.lights.new('Softbox '+str(i+1),'AREA');light.energy=power;light.color=color
    light.shape='RECTANGLE';light.size=.6;light.size_y=.24
    ob=bpy.data.objects.new(light.name,light);sc.collection.objects.link(ob)
    ob.location=loc;ob.rotation_euler=(Vector((0,-.4,-.14))-ob.location).to_track_quat('-Z','Y').to_euler()
sc['Source']='Local 3529260905 • mg_iw9_swhiskey • v48 • 715 single'
sc['Timing']='180 Hz. Full source recoveries. Trigger event at 80 ms. Melee fork at 8/30 s.'
sc['Camera']='First person with one baked source camera contribution. 02 follows the 715 mechanism.'
sc['Engine']='Offline authoring. No in-engine tests or game edits.'
info=bpy.data.texts.new('DW715 • action index')
info.write('Dan-Wesson 715   /   Basilisk   /   R2\n'+'\n'.join(f"{s['start']:04d} – {s['end']:04d}    {s['key']}" for s in clips))
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active;sp.overlay.show_overlays=False;sp.clip_start=.003;sp.clip_end=12.
            sp.region_3d.view_perspective='CAMERA';sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
            sp.shading.show_specular_highlight=True
sc.frame_set(clips[0]['start']+10*6)
bpy.context.view_layer.update()
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(assets/'DW715_Basilisk_R2.blend'),compress=True,relative_remap=False)
print('SAVED',len(registry),flush=True)
