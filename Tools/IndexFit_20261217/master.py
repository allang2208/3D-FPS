"""NIGHTJAR V9. Assemble a portable Blender action library with synchronized prop, lens and hand channels."""
from pathlib import Path
import bpy,os,sys,numpy as np,json,math
from mathutils import Vector,Matrix
tool=Path(__file__).resolve().parent;prj=tool.parents[1];job=prj/'Work'/tool.name
out=job/'Animation'
plan=json.loads((out/'Timeline.json').read_text(encoding='utf8'));skin=np.load(job/'skin.npz')
bones=plan['bones'];parents=plan['parents'];rest=skin['rest'];segments=plan['segments'];scale=plan['model_scale']
ch=np.load(job/'local.npy','r')
bpy.ops.wm.open_mainfile(filepath=str(Path(os.environ.get('NIGHTJAR_R2','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2'))/'Model/N9_1911_Master_R2.blend'),load_ui=False)
bpy.context.preferences.filepaths.save_version=0;sc=bpy.context.scene
sc.name='NIGHTJAR N9 • V9   /   R5   /   60 Hz'
sc.unit_settings.scale_length=.01;sc.unit_settings.length_unit='CENTIMETERS'
sc.frame_start=1;sc.frame_end=len(ch);sc.render.fps=60;sc.render.fps_base=1
sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.render.filepath='//N9_Frames/';sc.render.use_motion_blur=False
parts=[o for o in sc.objects if o.type=='MESH']
old=bpy.data.objects['SK_M1911_Manny']
inv=Matrix(json.loads((job.parent/'NightjarN9_20261217/origin.json').read_text())['root']).inverted()
transform=Matrix.Diagonal((-100*scale,-100*scale,100*scale,1.))@inv
for co in bpy.data.collections:co.hide_render=False;co.hide_viewport=False
for o in parts:
    o.parent=None;o.matrix_world=Matrix.Identity(4)
    o.modifiers.clear();o.vertex_groups.clear();o.data.transform(transform);o.data.update()
bpy.data.objects.remove(old,do_unlink=True)
sk=bpy.data.armatures.new('V9 | hand and mechanism rig');rig=bpy.data.objects.new('N9_V9',sk);sc.collection.objects.link(rig)
rig.select_set(True);bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT')
edit=[]
for k,name in enumerate(bones):
    b=sk.edit_bones.new(name);b.head=(0,0,0);b.tail=(0,1,0)
    b.matrix=Matrix(rest[k]);b.length=1.2 if k>=54 else 2.1
    if parents[k]>=0:b.parent=edit[parents[k]]
    edit.append(b)
bpy.ops.object.mode_set(mode='OBJECT')
rig.data.display_type='STICK';rig.show_in_front=False
for p in rig.pose.bones:p.rotation_mode='QUATERNION'
def attach(o):
    o.parent=rig;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=Matrix.Identity(4)
    mod=o.modifiers.new('V9 • N9 pose','ARMATURE');mod.object=rig
for o in parts:
    key=o['bind']
    if 'Follower'in key:key='B_Lift' if 'N9' in key else 'A_Lift'
    if 'StackA'in key or key=='WPN_Bullet':key='A_Column'
    if 'StackB'in key or key=='N9_RoundB':key='B_Column'
    if key not in bones:raise ValueError(key)
    if key in ('WPN_SOCKET_Magazine','N9_MagazineB'):
        primary=o.vertex_groups.new(name=key)
        heel=o.vertex_groups.new(name='A_Heel' if key=='WPN_SOCKET_Magazine' else 'B_Heel')
        for v in o.data.vertices:
            a=max(0.,min(1.,(-v.co.z/scale-6.7)/2.25)) if 'MagazineShell' in o.name else 1.
            a=a*a*(3-2*a)
            if a<1:primary.add([v.index],1-a,'REPLACE')
            if a>0:heel.add([v.index],a,'REPLACE')
    else:o.vertex_groups.new(name=key).add(list(range(len(o.data.vertices))),1,'REPLACE')
    attach(o);o.hide_set(False);o.hide_render=False
me=bpy.data.meshes.new('V9 hands and arms')
me.from_pydata(skin['verts'].tolist(),[],skin['faces'].tolist());me.update()
me.uv_layers.new(name='UVMap').data.foreach_set('uv',np.ascontiguousarray(skin['uv'],'f').ravel())
me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
hands=bpy.data.objects.new('V9_Hands_N9',me);sc.collection.objects.link(hands)
for j,a in enumerate(skin['weights'].T):
    group=hands.vertex_groups.new(name=bones[j])
    for i in np.where(a>.00001)[0]:group.add([int(i)],float(a[i]),'REPLACE')
attach(hands)
mat=bpy.data.materials.new('M_V9_Hands');mat.use_nodes=True
tree=mat.node_tree;nodes=tree.nodes;links=tree.links;bs=nodes.get('Principled BSDF')
prev=prj/'SourceAssets/BareSkinV9M4_20261017/Work'
def tex(name,y,srgb=False):
    n=nodes.new('ShaderNodeTexImage');n.location=(-800,y)
    n.image=bpy.data.images.load(str(prev/name))
    n.image.colorspace_settings.name='sRGB' if srgb else 'Non-Color'
    n.image.pack();return n
t=tex('T_M4SkinV9_Colour.png',390,True)
mix=nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.location=(-345,330)
mix.inputs[0].default_value=1.;mix.inputs[2].default_value=(.57,.525,.501,1)
links.new(t.outputs[0],mix.inputs[1]);links.new(mix.outputs[0],bs.inputs['Base Color'])
normal=tex('normal_gl16.png',-190)
u=nodes.new('ShaderNodeNormalMap');u.location=(-345,-220);links.new(normal.outputs[0],u.inputs[1]);links.new(u.outputs[0],bs.inputs['Normal'])
orm=tex('T_M4SkinV9_Masks.png',100);split=nodes.new('ShaderNodeSeparateColor');split.location=(-325,70);links.new(orm.outputs[0],split.inputs[0]);links.new(split.outputs[1],bs.inputs['Roughness'])
nodes.active=t;me.materials.append(mat)
sys.path.insert(0,str(tool))
from relief import apply_index
apply_index(hands,out)
cam=bpy.data.objects.new('N9 CAMERA',bpy.data.cameras.new('Source camera'));sc.collection.objects.link(cam);sc.camera=cam
cam.data.clip_start=2.4;cam.data.clip_end=175;cam.data.sensor_width=36;cam.data.sensor_fit='HORIZONTAL'
copy=cam.constraints.new('COPY_TRANSFORMS');copy.target=rig;copy.subtarget='Camera'
sc.world=bpy.data.worlds.new('N9 review');sc.world.use_nodes=True
bg=sc.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.21,.25,.32,1.);bg.inputs[1].default_value=.78
for j,(pos,power,color) in enumerate([((-42,-8,59),750,(1,.81,.67)),((51,51,28),530,(.69,.81,1.)),((0,58,9),320,(1,.83,.64))]):
    lamp=bpy.data.lights.new('Panel '+str(j),'AREA');lamp.energy=power*12;lamp.shape='RECTANGLE';lamp.color=color;lamp.size=42;lamp.size_y=13
    light=bpy.data.objects.new(lamp.name,lamp);sc.collection.objects.link(light);light.location=pos;light.rotation_euler=(Vector((0,35,-13))-Vector(pos)).to_track_quat('-Z','Y').to_euler()
def bag_for(o,name):
    a=bpy.data.actions.new(name);a.use_fake_user=True
    slot=a.slots.new(id_type=o.id_type,name=o.name)
    bag=a.layers.new('Source').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
    return a,slot,bag
def curve(bag,path,index,x,y,constant=False):
    f=bag.fcurves.new(path,index=index);points=f.keyframe_points;points.add(len(x))
    points.foreach_set('co',np.stack([x,y],1).astype('f').ravel())
    for pt in points:pt.interpolation='CONSTANT' if constant else 'LINEAR'
    f.update()
delta=np.load(out/'V9_Index.npz')
hands.shape_key_add(name='Basis',from_mix=False)
finger=hands.shape_key_add(name='V9_Index',from_mix=False)
extra=skin['verts'].copy()
extra[delta['zone']]+=delta['delta']
finger.data.foreach_set('co',np.ascontiguousarray(extra,'f').ravel())
keyset=hands.data.shape_keys
track=keyset.animation_data_create().nla_tracks.new();track.name='V9 • index volume'
for seg in segments:
    name=seg['name']
    if not name.startswith('inspect'):continue
    values=np.load(out/'Poses'/(name+'.npz'))['index_weight']
    action,slot,bank=bag_for(keyset,'V9_Fit_'+name)
    curve(bank,finger.path_from_id('value'),0,np.arange(1,len(values)+1),values)
    strip=track.strips.new(name,seg['start'],action);strip.action_slot=slot
    strip.extrapolation='NOTHING';strip.blend_type='REPLACE';strip.use_auto_blend=False
adt=rig.animation_data_create();nla=adt.nla_tracks.new();nla.name='N9 • full library'
lens,slot,bag=bag_for(cam.data,'N9 | view angle')
cam.data.animation_data_create();cam.data.animation_data.action=lens;cam.data.animation_data.action_slot=slot
curve(bag,'lens',0,[x['start'] for x in segments],[13.5/math.tan(math.radians(x['fov']/2)) for x in segments],True)
sc.timeline_markers.clear()
seq=sc.sequence_editor_create()
registered={}
for ordinal,seg in enumerate(segments):
    key=seg['name'];start=seg['start'];end=seg['end'];L=end-start+1
    if key not in registered:
        act,slot,bag=bag_for(rig,'N9_'+key)
        act['Source']=key;act['Role']=seg['title'];act.asset_mark();act.use_frame_range=True;act.frame_start=1;act.frame_end=L
        act.asset_data.description='NIGHTJAR N9 / '+seg['title']+' / 60 Hz'
        v=ch[start-1:end];ticks=np.arange(1,L+1)
        for j,name in enumerate(bones):
            p=rig.pose.bones[name]
            for u,y in enumerate(v[:,j].T):
                if u==7 and y.min()>.99999:continue
                default=1. if u in (3,7) else 0.
                if np.max(np.abs(y-default))<1.e-7:continue
                ix=np.array([0,L-1]) if np.ptp(y)<1.e-7 else slice(None)
                path=p.path_from_id('location' if u<3 else 'rotation_quaternion' if u<7 else 'scale')
                for axis in (range(3) if u==7 else [u if u<3 else u-3]):curve(bag,path,axis,ticks[ix],y[ix],u==7)
        registered[key]=act,slot
    act,slot=registered[key]
    st=nla.strips.new(key,start,act);st.action_slot=slot
    st.blend_type='REPLACE';st.extrapolation='HOLD_FORWARD';st.use_auto_blend=False;st.blend_in=0.;st.blend_out=0.
    # Blender evaluates the end sample inclusively. Never cover the next clip's first frame.
    st.action_frame_start=1;st.action_frame_end=L
    st.scale=1.;st.frame_start=start;st.frame_end=end
    sc.timeline_markers.new('%02d  '%(ordinal+1)+seg['title'],frame=start)
    snd=seq.strips.new_sound(key,str(out/'Audio'/(key+'.wav')),channel=ordinal%12+1,frame_start=start)
    if not snd.sound.packed_file:snd.sound.pack()
    snd.sound.filepath='//Audio/'+key+'.wav'
    print(key,start,end,flush=True)
sc.frame_set(segments[1]['start']);bpy.context.view_layer.update()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active;v.overlay.show_overlays=False;v.clip_start=.05;v.clip_end=2000;v.region_3d.view_perspective='CAMERA';v.shading.type='SOLID';v.shading.color_type='TEXTURE'
sc['Source']='Workshop 3529260905 • supplied pistol pack / mg_iw9_mike2011'
sc['Correction']='R5 | R4 base, right index common flexion plane + V9 open-hand volume'
sc['Notes']='V9 single action rig with independent props. 75 actions in 7 groups. Read Timeline.json for clip ranges.'
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'N9_V9_ActionLibrary_R5.blend'),compress=True,relative_remap=False)
print('N9_MASTER',len(registered),len(segments),sc.frame_end,flush=True)
