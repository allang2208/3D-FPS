"""Editable Blender masters. The four scenes each hold both independent actions, props, lens and embedded mix."""
from pathlib import Path
from mathutils import Matrix,Vector
import os,bpy,numpy as np,json,sys,math
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name;studio=job/'Master'
art=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
media={'N':art/'NightjarN9_20261217/Game_R1/Export/Maps','D':art/'DesertEagleArt20261216/Game_R1/Export/Maps'}
bpy.ops.wm.read_factory_settings(use_empty=True)
ctx=bpy.context;ctx.preferences.filepaths.save_version=0
base=ctx.scene
mats={}
def surface(k,slot):
    label='V9' if slot<3 else ['T_N9_Crown','T_N9_Chassis','T_N9_Walnut','T_N9_Magazine'][slot-3] if k=='N' else ['T_DE50X_A','T_DE50X_B','T_AW52'][slot-3]
    if label in mats:return mats[label]
    m=bpy.data.materials.new(label);m.use_nodes=True
    nt=m.node_tree;links=nt.links;bs=nt.nodes.get('Principled BSDF')
    folder=media[k] if label!='V9' else project/'SourceAssets/BareSkinV9M4_20261017/Work'
    dx=label not in ('V9','T_AW52')
    src=[label+'_'+role+'.png' for role in ('BaseColor','NormalDX' if dx else 'NormalGL','ORM')] if label!='V9' else ['T_M4SkinV9_Colour.png','normal_gl16.png','T_M4SkinV9_Masks.png']
    layers=[]
    for i,name in enumerate(src):
        tex=nt.nodes.new('ShaderNodeTexImage');tex.location=(-1100,440-380*i)
        tex.image=bpy.data.images.load(str(folder/name),check_existing=True)
        tex.image.colorspace_settings.name='sRGB' if i==0 else 'Non-Color'
        tex.image.pack();tex.image.filepath='//Textures/'+name
        layers.append(tex.outputs[0])
        if i==0:nt.nodes.active=tex
    color=layers[0]
    if label=='V9':
        m0=nt.nodes.new('ShaderNodeMixRGB');m0.blend_type='MULTIPLY';m0.inputs[0].default_value=1;m0.location=(-430,370)
        links.new(color,m0.inputs[1]);m0.inputs[2].default_value=(.57,.525,.501,1);color=m0.outputs[0]
    links.new(color,bs.inputs['Base Color'])
    nm=nt.nodes.new('ShaderNodeNormalMap');nm.location=(-265,-80)
    n=layers[1]
    if dx:
        flip=nt.nodes.new('ShaderNodeVectorMath');flip.operation='MULTIPLY_ADD';flip.location=(-720,0)
        links.new(n,flip.inputs[0]);flip.inputs[1].default_value=(1,-1,1);flip.inputs[2].default_value=(0,1,0)
        n=flip.outputs[0]
    links.new(n,nm.inputs['Color']);links.new(nm.outputs[0],bs.inputs['Normal'])
    arm=nt.nodes.new('ShaderNodeSeparateColor');arm.location=(-490,-420)
    links.new(layers[2],arm.inputs[0]);links.new(arm.outputs[1],bs.inputs['Roughness'])
    if label!='V9':links.new(arm.outputs[2],bs.inputs['Metallic'])
    mats[label]=m;return m
def action(obj,label):
    a=bpy.data.actions.new(label);slot=a.slots.new(id_type='OBJECT',name=obj.name)
    ad=obj.animation_data_create();ad.action=a;ad.action_slot=slot
    return a.layers.new('60 Hz').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
def curve(bag,path,axis,x,y,step=False):
    f=bag.fcurves.new(path,index=axis)
    points=f.keyframe_points;points.add(len(x))
    points.foreach_set('co',np.stack([x,y],1).astype('f').ravel())
    for p in points:p.interpolation='CONSTANT' if step else 'LINEAR'
    f.update()
def transform(bag,obj,times,values):
    obj.rotation_mode='QUATERNION'
    for j,y in enumerate(values.T):
        if abs(y-(1. if j==3 else 0.)).max()<1.e-6:continue
        u=[0,len(y)-1] if np.ptp(y)<1.e-7 else slice(None)
        key='location' if j<3 else 'rotation_quaternion'
        path=key if isinstance(obj,bpy.types.Object) else obj.path_from_id(key)
        curve(bag,path,j if j<3 else j-3,times[u],y[u])
def geo(scene,name,points,faces,uv=None):
    m=bpy.data.meshes.new(name);m.from_pydata(points.tolist(),[],faces.tolist());m.update()
    if uv is not None:m.uv_layers.new(name='UVMap').data.foreach_set('uv',np.ascontiguousarray(uv,'f').ravel())
    m.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    m.set_sharp_from_angle(angle=.78)
    ob=bpy.data.objects.new(name,m);scene.collection.objects.link(ob)
    return ob
def case(scene,k,name):
    nr=20;r=.673 if k=='D' else .48;l=3.12 if k=='D' else 1.91
    o=[];f=[]
    for j,(z,rad) in enumerate([(0,0.01),(0,r),(.08,r),(.09,r*.81),(.18,r*.81),(.24,r),(l,r),(l,r*.87),(.26,r*.86),(.26,.01)]):
        for i in range(nr):
            a=math.tau*i/nr;o.append([math.sin(a)*rad,math.cos(a)*rad,z-l/2])
            if j:
                x=(j-1)*nr+i;y=(j-1)*nr+(i+1)%nr;f.append([x,x+nr,y+nr,y])
    obj=geo(scene,name,np.array(o),np.array(f))
    if 'Brass' not in mats:
        m=bpy.data.materials.new('Brass');m.diffuse_color=(.55,.32,.08,1.);m.metallic=.94;m.roughness=.26;mats['Brass']=m
    obj.data.materials.append(mats['Brass']);return obj
def attach(scene,c,side,idx,path):
    key=c['guns'][idx];mesh=np.load(job/(key+side+'_mesh.npz'));label=c['name']+'  /  '+side.upper()+'  /  '+('DE-50X' if key=='D' else 'NIGHTJAR')
    names=mesh['names'].tolist()
    arm=bpy.data.armatures.new(label);rig=bpy.data.objects.new(label,arm);scene.collection.objects.link(rig)
    ctx.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
    seq=[]
    for n,r in zip(names,mesh['rest']):
        bone=arm.edit_bones.new(n);bone.head=(0,0,0);bone.tail=(0,1,0);bone.matrix=Matrix(r);bone.length=2.;seq.append(bone)
    for i,j in enumerate(mesh['parents']):
        if j>=0:seq[i].parent=seq[j]
    bpy.ops.object.mode_set(mode='OBJECT')
    arm.display_type='STICK';rig.select_set(False)
    ob=geo(scene,label+'   V9',mesh['points'],mesh['tri'],mesh['uv'])
    slots,imp=np.unique(mesh['mat'],return_inverse=True)
    for n in slots:ob.data.materials.append(surface(key,int(n)))
    ob.data.polygons.foreach_set('material_index',np.ascontiguousarray(imp,'i').ravel())
    ob.parent=rig
    mod=ob.modifiers.new('Manny','ARMATURE');mod.object=rig
    for i,w in enumerate(mesh['w'].T):
        ids=np.where(w>.00001)[0]
        if not len(ids):continue
        vg=ob.vertex_groups.new(name=names[i])
        if w[ids].min()>.99999:vg.add(ids.tolist(),1.,'REPLACE')
        else:
            for z in ids:vg.add([int(z)],float(w[z]),'REPLACE')
    bag=action(rig,label)
    values=np.load(path/(side+'_local.npy'));t=np.arange(1,len(values)+1)
    for i,n in enumerate(names):transform(bag,rig.pose.bones[n],t,values[:,i])
    props=np.load(path/(side+'_props.npz'))
    if key=='N':
        path_b=rig.pose.bones['WPN_Bullet'].path_from_id('scale')
        for j in range(3):curve(bag,path_b,j,t,np.where(props['empty'],.00001,1.),True)
    x=np.load(path/(side+'_extra.npz'))
    for k in x.files:
        if k.endswith('_t'):continue
        times=x[k+'_t']+1
        if k.startswith('case'):o=case(scene,key,side+' '+k)
        else:
            mask=np.ones(len(mesh['drop']),bool)
            if bool(props['dry'+k[4:]]):mask=mesh['djoint']!=names.index('WPN_Bullet')
            v=mesh['drop'][mask].reshape(-1,3)
            o=geo(scene,side+' '+k,v,np.arange(len(v)).reshape(-1,3),mesh['duv'][mask])
            o.data.materials.append(surface(key,6 if key=='N' else 5))
        bag=action(o,label+' / '+k);transform(bag,o,times,x[k])
        for j in range(3):curve(bag,'scale',j,[times[0]-1,times[0],times[-1],times[-1]+1],[0,1,1,0],True)
def scene_for(c,number):
    sc=base if not number else bpy.data.scenes.new(c['name'])
    ctx.window.scene=sc
    sc.name=f"0{number+1}   /   "+c['name']
    sc.unit_settings.scale_length=.01;sc.unit_settings.length_unit='CENTIMETERS'
    sc.render.fps=60;sc.render.fps_base=1;sc.frame_start=1;sc.frame_end=c['end'];sc.render.resolution_x=1600;sc.render.resolution_y=900
    path=studio/c['name']
    for i,side in enumerate('rl'):attach(sc,c,side,i,path)
    cam=bpy.data.objects.new('FPS • '+c['name'],bpy.data.cameras.new('Camera'));sc.collection.objects.link(cam);sc.camera=cam
    cam.data.clip_start=2.4;cam.data.clip_end=180.;cam.data.sensor_fit='HORIZONTAL';cam.data.sensor_width=36.;cam.data.lens=13.5/math.tan(math.radians(38))
    values=np.load(path/'CameraKeys.npy');transform(action(cam,cam.name),cam,np.arange(1,len(values)+1),values)
    for i,zh,code in c['labels']:sc.timeline_markers.new(zh,frame=i+1)
    for j,(p,power,col) in enumerate([((-35,-5,54),725,(1.,.83,.71)),((44,43,36),470,(.68,.81,1.)),((0,76,12),660,(1.,.89,.67))]):
        a=bpy.data.lights.new('Softbox','AREA');a.energy=power*12.;a.shape='RECTANGLE';a.size=43;a.size_y=14;a.color=col
        obj=bpy.data.objects.new(str(j)+' Key',a);sc.collection.objects.link(obj);obj.location=p;obj.rotation_euler=(Vector((0,39,-9))-Vector(p)).to_track_quat('-Z','Y').to_euler()
    sc.world=bpy.data.worlds.new('Midnight');sc.world.color=(.035,.054,.083)
    snd=sc.sequence_editor_create().strips.new_sound(c['name'],str(path/'Sound.wav'),1,1)
    snd.sound.pack();snd.sound.filepath='//'+c['name']+'/Sound.wav'
    sc.sync_mode='AUDIO_SYNC';sc.render.use_sequencer=False
    for track in c['tracks']:
        for r in track['spins']:
            for frame,label in [(11,'横击'),(24,'松握'),(33,'半圈'),(41,'接柄'),(47,'回稳')]:
                sc.timeline_markers.new(r['side'].upper()+' · '+label,frame=r['strike']+frame+1)
    sc.frame_set(101 if number<2 else 67);sc['Note']='Editable keys. World, muzzle sprites, depth shading, status labels and motion-review edit are supplied by render.py and edit.py.'
    print(sc.name,flush=True)
for i,c in enumerate(json.loads((studio/'Timeline.json').read_text(encoding='utf8'))):scene_for(c,i)
ctx.window.scene=base
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active;v.overlay.show_overlays=False;v.clip_start=.08;v.clip_end=4000;v.region_3d.view_perspective='CAMERA';v.shading.type='SOLID';v.shading.color_type='TEXTURE'
bpy.ops.wm.save_as_mainfile(filepath=str(studio/'Dual_V9_Spin_R2.blend'),compress=True,relative_remap=False)
