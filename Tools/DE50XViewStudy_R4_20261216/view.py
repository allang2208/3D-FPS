"""DE-50X V2.2 and the V9 skin. Render-only first-person scene."""
import bpy,sys,os,math,time
from mathutils import Matrix,Vector,Quaternion,Euler
from pathlib import Path
import numpy as np
from math import radians,cos,sin,pi
here=Path(__file__).resolve()
root=here.parents[2]
out=root/'Work'/here.parent.name
args=sys.argv[sys.argv.index('--')+1:]
master=Path(os.environ.get('DE50X_MASTER','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_2/DE50X_V2_2.blend'))
bpy.ops.wm.open_mainfile(filepath=str(master))
scene=bpy.context.scene;C=bpy.context
data=np.load(out/'motion.npz')
pos=data['pos'];rot=data['rot'];off=data['off'];look=data['cam'];face=data['faces'];uv=data['uv']
# Unite display meshes in the preview scene only. The source master stays unchanged.
meshes=[o for o in scene.objects if o.type=='MESH']
# The rounded trim is visible both at rest and in motion. There is only one copy in view.
trim=[ob for ob in meshes if ob.name.startswith(('05.14','05.15','05.16'))]
meshes=[ob for ob in meshes if ob not in trim]
bpy.ops.object.select_all(action='DESELECT')
for ob in trim:ob.select_set(True)
C.view_layer.objects.active=trim[0]
bpy.ops.object.join()
foot=C.view_layer.objects.active
foot.name='DE-50X   /   curved end trim'
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
foot.select_set(False);foot.rotation_mode='QUATERNION'
for ob in meshes:ob.select_set(True)
C.view_layer.objects.active=meshes[0]
bpy.ops.object.join()
prop=C.view_layer.objects.active
prop.name='DE-50X     /     V2.2 • graphite'
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
prop.select_set(False)
prop.rotation_mode='QUATERNION'
main=bpy.data.collections.new('01   ·   Performance')
sset=bpy.data.collections.new('02   ·   Atrium')
scene.collection.children.link(main);scene.collection.children.link(sset)
for co in list(prop.users_collection):co.objects.unlink(prop)
main.objects.link(prop)
for co in list(foot.users_collection):co.objects.unlink(foot)
main.objects.link(foot)
for c in list(bpy.data.collections):
    if c not in [main,sset] and not c.objects and not c.children:bpy.data.collections.remove(c)
for o in list(scene.objects):
    if o.type=='LIGHT':bpy.data.objects.remove(o,do_unlink=True)
# skin textures from the local approved V9 authoring set
skin=root/'SourceAssets/BareSkinV9M4_20261017'/'Work'
def hands():
    me=bpy.data.meshes.new('BareSkin V9 / posed')
    me.from_pydata(pos[78].tolist(),[],face.tolist());me.update()
    lay=me.uv_layers.new(name='UV_SkinV9');lay.data.foreach_set('uv',np.ascontiguousarray(uv,dtype='f').ravel())
    for p in me.polygons:p.use_smooth=True
    ob=bpy.data.objects.new('V9   ·   arms / both sides',me);main.objects.link(ob)
    m=bpy.data.materials.new('MI_BareSkinV9   ·   studio')
    m.use_nodes=True;me.materials.append(m)
    nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
    def tex(name,cs,y):
        tex=nt.nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(str(skin/name))
        tex.image.colorspace_settings.name=cs
        tex.location=(-720,y);tex.width=250
        return tex
    rgb=tex('T_M4SkinV9_Colour.png','sRGB',400)
    norm=tex('normal_gl16.png','Non-Color',-260)
    masks=tex('T_M4SkinV9_Masks.png','Non-Color',60)
    nmap=nt.nodes.new('ShaderNodeNormalMap');nmap.location=(-300,-270);nmap.uv_map='UV_SkinV9'
    nmap.inputs['Strength'].default_value=1.45
    sep=nt.nodes.new('ShaderNodeSeparateColor');sep.location=(-300,60)
    sat=nt.nodes.new('ShaderNodeHueSaturation');sat.location=(-295,365)
    sat.inputs['Value'].default_value=.64;sat.inputs['Saturation'].default_value=1.15
    nt.links.new(rgb.outputs[0],sat.inputs['Color']);nt.links.new(sat.outputs[0],bs.inputs['Base Color'])
    nt.links.new(norm.outputs[0],nmap.inputs['Color']);nt.links.new(nmap.outputs[0],bs.inputs['Normal'])
    nt.links.new(masks.outputs[0],sep.inputs[0]);nt.links.new(sep.outputs[1],bs.inputs['Roughness'])
    grain=nt.nodes.new('ShaderNodeTexNoise');grain.location=(-680,-660)
    t=nt.nodes.new('ShaderNodeTexCoord');t.location=(-924,-658)
    nt.links.new(t.outputs['UV'],grain.inputs['Vector'])
    grain.inputs['Scale'].default_value=555;grain.inputs['Detail'].default_value=2
    bump=nt.nodes.new('ShaderNodeBump');bump.location=(-118,-455)
    bump.inputs['Strength'].default_value=.21;bump.inputs['Distance'].default_value=.045
    nt.links.new(grain.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(nmap.outputs[0],bump.inputs['Normal']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    bs.inputs['Specular IOR Level'].default_value=.34
    bs.inputs['Subsurface Weight'].default_value=.055
    bs.inputs['Subsurface Radius'].default_value=(.34,.12,.075)
    bs.inputs['Subsurface Scale'].default_value=1.
    soft=ob.modifiers.new('V9  /  skin relax','SMOOTH')
    soft.iterations=4;soft.factor=.45
    relaxed=ob.vertex_groups.new(name='Right side soft tissue')
    relaxed.add(np.flatnonzero(data['sideR']).tolist(),1.,'REPLACE')
    soft.vertex_group=relaxed.name
    return ob
arm=hands()
def lamp(name,loc,target,powr,w,h,col):
    l=bpy.data.lights.new(name,'AREA');l.energy=powr;l.shape='RECTANGLE';l.size=w;l.size_y=h;l.color=col
    ob=bpy.data.objects.new(name,l);sset.objects.link(ob)
    ob.location=loc;ob.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    return ob
lamp('Silk',(-36,6,57),(0,32,-12),64000,76,46,(1,.86,.73))
lamp('Steel sky',(25,69,58),(3,31,-8),92500,51,20,(.61,.80,1))
lamp('Reflection',(-10,-24,11),(0,30,-10),14000,47,16,(.94,.96,1))
lamp('Door',(-60,64,-6),(6,38,-6),17700,24,65,(1,.53,.26))
lamp('Cool fill',(48,11,-5),(0,35,-13),23500,25,63,(.69,.79,1))
world=scene.world.node_tree
hdr=next(node for node in world.nodes if node.bl_idname=='ShaderNodeTexEnvironment')
ambient=next(node for node in world.nodes if node.bl_idname=='ShaderNodeBackground' and node.name!='Backdrop')
ambient.inputs[1].default_value=.49
world.nodes['Studio falloff'].inputs[3].default_value=.68
world.nodes['Studio falloff'].inputs[4].default_value=.18
scene.unit_settings.system='NONE'
cam=scene.camera;cam.data.type='PERSP';cam.data.sensor_width=36;cam.data.lens=32
cam.data.clip_start=18.15;cam.data.clip_end=5000
cam.data.dof.use_dof=False
cam.rotation_mode='QUATERNION'
scene.cycles.device='GPU'
prefs=C.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.get_devices()
for dev in prefs.devices:dev.use=dev.type=='OPTIX'
scene.render.engine='CYCLES'
scene.render.film_transparent=False
scene.cycles.samples=21;scene.cycles.use_denoising=True;scene.cycles.denoiser='OPTIX'
scene.cycles.max_bounces=2;scene.cycles.diffuse_bounces=1;scene.cycles.glossy_bounces=1
scene.cycles.use_adaptive_sampling=False
scene.render.use_persistent_data=True
scene.render.resolution_x=1440;scene.render.resolution_y=810;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB';scene.render.image_settings.color_depth='8';scene.render.image_settings.compression=15
scene.render.fps=60;scene.frame_start=1;scene.frame_end=552
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=-.45
# Background is a separate out-of-focus 3D atrium. No game maps are loaded.
def finish(name,color,rough=.55,metal=.05,power=0):
    ma=bpy.data.materials.new(name);ma.use_nodes=True
    nd=ma.node_tree.nodes;link=ma.node_tree.links.new
    p=nd.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    if power:
        p.inputs['Emission Color'].default_value=(*color,1);p.inputs['Emission Strength'].default_value=power
    return ma
def cube(name,xyz,dims,ma,b=0,collection=None):
    from itertools import product
    vs=[(x*dims[0]*.5,y*dims[1]*.5,z*dims[2]*.5) for x,y,z in product((-1,1),repeat=3)]
    fs=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update();o=bpy.data.objects.new(name,me)
    (collection if collection else sset).objects.link(o);o.location=xyz;me.materials.append(ma)
    if b:
        bm=o.modifiers.new('Rolled edge','BEVEL');bm.width=b;bm.segments=3;bm.harden_normals=True
    return o
slate=finish('Slate',(.054,.086,.113),.65)
sand=finish('Stone',(.137,.156,.17),.63)
iron=finish('Iron',(.026,.039,.051),.32,.53)
azure=finish('Glass',(.23,.374,.52),.38,.2,.54)
white=finish('Overcast',(.59,.8,.96),.4,.1,2.6)
orange=finish('Warm light',(1,.375,.097),.4,.05,4.2)
copper=finish('Paint',(.25,.103,.045),.5,.24)
floor=finish('Damp floor',(.052,.068,.085),.32,.27)
cube('Floor',(0,317,-171),(1700,1600,8),floor)
cube('Ceiling',(0,303,244),(1400,1600,9),iron)
cube('Far wall',(0,802,51),(1340,16,660),slate)
for i in range(-5,7):
    x=i*94-10
    cube('Bay',(x,784,34),(90,18,387),sand if i%3 else iron)
    cube('Setback',(x,767,18),(78,16,352),iron)
    for j in range(3):
        cube('Frosted pane',(x,757,38+61*j),(69,5,56),azure if j!=2 else white)
    cube('Rib',(x-43,750,18),(6,40,400),iron)
    cube('Kick',(x,747,-144),(92,43,48),iron)
    if i%3==0:
        cube('Panel joint',(x,752,-77),(74,21,114),slate)
        cube('Signal',(x,740,-42),(38,2,3),orange)
cube('Cross beam',(0,705,-3),(1180,72,15),iron)
for xx,yy,sz in [(-186,356,1),(-247,635,1.2),(227,482,1.1),(156,263,.95),(-89,690,.72)]:
    cube('Column',(xx,yy,33),(44*sz,52,420),sand,1.3)
    cube('Edge',(xx+19*sz,yy-26,33),(6,4,420),iron)
    cube('Base',(xx,yy,-112),(49*sz,60,110),iron,2)
    cube('Accent',(xx,yy,-60),(49*sz,60,9),copper)
    cube('Louver',(xx,yy-27,34),(13,4,96),iron)
    cube('Softbox',(xx,yy-31,35),(5,2,67),orange if xx<0 else white)
for j in range(10):
    z=-164+3.8*j
    cube('Plinth',(-214,421+j*14,z),(253,16,9),slate)
    cube('Slat',(-214,411+j*14,z+3),(252,3,1),sand)
for side in [-1,1]:
    for y in (263,437,601):
        cube('Purlin',(side*243,y,105),(336,26,26),iron)
        cube('Skylight',(side*162,y,90),(148,6,5),white)
for i in range(8):
    cube('Fence',(-299+i*41,671,-98),(3,3,132),iron)
cube('Fence top',(-167,671,-33),(320,4,4),iron)
for i,(x,y,z) in enumerate([(-131,466,-121),(-63,581,-125),(173,548,-119),(228,574,-118),(-229,410,-130)]):
    cube('Plaster',(x,y,z),(80,78,86),slate,1.4)
    cube('Trim',(x,y,z+41),(84,82,6),iron,1)
    for k in [-26,26]:cube('Frame',(x+k,y-40,z),(4,3,82),iron)
lamp('Skylight',(0,345,194),(0,320,-169),360000,357,153,(.49,.69,.97))
lamp('Blue hour',(-31,632,148),(0,698,-65),195000,320,130,(.53,.76,1))
lamp('Firelight',(-212,275,19),(-156,365,-58),87000,59,78,(1,.347,.094))
cam.data.dof.use_dof=True
cam.data.dof.focus_distance=44
cam.data.dof.aperture_fstop=.053
cam.data.dof.aperture_blades=7
cam.data.dof.aperture_ratio=1.05
# A single stylised, opaque game marker. The change is timed to the left hand's occlusion.
graphite=finish('Token  /  graphite',(.048,.054,.061),.365,.87)
accent=finish('Token  /  satin',(.113,.127,.143),.34,.86)
flair=finish('Token  /  dark satin',(.119,.121,.123),.38,.86)
# One visual transform owns the trim and the fully closed animated insert.
# Build the visual in the original art coordinate frame. The transform at rest is exactly identity.
carried=data['carried'];turn=data['turn']
home_turn=Matrix.Rotation(radians(-13.7),3,'X')
cap=Vector((-.11,34.425,-20.5))
home=cap+home_turn@Vector((0,0,4.2))
base=Vector((-.11,42.7,-11.68))
turnZ=Matrix.Rotation(-pi/2,3,'Z')
foot.data.transform(Matrix.Translation(-home)@Matrix.Translation(base)@turnZ.to_4x4()@Matrix.Scale(10.1,4))
foot.data.transform(home_turn.transposed().to_4x4())
foot.data.update()
marker=bpy.data.objects.new('Animated insert   /   continuous frame',None)
main.objects.link(marker);marker.rotation_mode='QUATERNION';marker.empty_display_size=.5
foot.parent=marker
foot.location=(0,0,0);foot.scale=(1,1,1);foot.rotation_quaternion=Quaternion()
for loc,size,ma,b in [((0,0,.22),(2.73,4.19,8.45),graphite,.23),
                      ((0,0,3.67),(2.76,4.24,.49),accent,.08),
                      ((0,0,-3.23),(2.747,4.21,.09),flair,.02)]:
    panel=cube('Inset   /   graphite',loc,size,ma,b,main)
    panel.parent=marker
    if size[2]>.8 or loc[2]<0:
        # Follow the slanted trim silhouette right up to its visible return.
        for vert in panel.data.vertices:
            h=vert.co.z+loc[2]
            if h<0:
                vert.co.z+=.244*(vert.co.y+loc[1])-.20
        panel.data.update()
lip=cube('Trim   /   bevel shadow',(0.,0.,-3.87),(2.742,4.77,.49),graphite,.1,main)
lip.parent=marker
for vert in lip.data.vertices:vert.co.z+=.244*vert.co.y
lip.data.update()
for offset in [-1.22,1.22]:
    cube('Satin edge',(-1.337,offset,.15),(.097,.245,5.34),accent,.041,main).parent=marker
def stencil(f,m,v):
    marker.rotation_quaternion=(m@Matrix(turn[f])).to_quaternion()
    marker.location=v+m@Vector(carried[f])
def pose(f):
    m=Matrix(rot[f]);v=Vector(off[f]);stencil(f,m,v)
    scale=10.10*1.20/scene.get('Scale vs V2',1.0)
    prop.scale=(scale,)*3
    r=Matrix.Rotation(-pi/2,3,'Z')
    prop.rotation_quaternion=(m@r).to_quaternion()
    prop.location=v+m@Vector((-.11,42.70,-11.68))
    yaw,pitch,roll=look[f]
    cam.location=Vector((-10.45,-6.8,-.20))
    cam.rotation_quaternion=(Vector((.065+yaw*.014,1.,-.173+pitch*.015))).to_track_quat('-Z','Y')@Quaternion((0,0,1),radians(roll))
def stills(frames):
    scene.render.resolution_percentage=56
    for f in frames:
        pose(f);arm.data.vertices.foreach_set('co',np.ascontiguousarray(pos[f]).ravel());arm.data.update()
        scene.render.filepath=str(out/('View_%03d.png'%f))
        bpy.ops.render.render(write_still=True)
if args[0]=='pose':stills([int(v) for v in args[1:]])
def frames(start=0,end=552):
    for f in range(start,end):
        pose(f)
        arm.data.vertices.foreach_set('co',np.ascontiguousarray(pos[f]).ravel());arm.data.update()
        scene.render.filepath=str(out/'Frames'/('%04d.png'%(f+1)))
        bpy.ops.render.render(write_still=True)
def archive():
    scene.name='DE50X  /  R4  •  V9'
    scene.render.filepath='//Frames/'
    scene.render.fps=60
    scene.frame_start=1;scene.frame_end=552
    scene.sync_mode='FRAME_DROP'
    scene.timeline_markers.clear()
    for num,act in [(1,'01  Equip'),(97,'02  Inspect'),(391,'03  Reload')]:
        scene.timeline_markers.new(act,frame=num)
    # absolute surface animation keeps the corrective shapes without external cache dependencies
    arm.data.vertices.foreach_set('co',pos[0].ravel())
    kb=arm.shape_key_add(name='V9   ·   0001',from_mix=False)
    data=arm.data.shape_keys;data.use_relative=False
    kb.interpolation='KEY_LINEAR'
    last={}
    for f in range(len(pos)):
        pose(f)
        for o in (cam,prop,marker):
            if o.name in last and last[o.name].dot(o.rotation_quaternion)<0:
                o.rotation_quaternion.negate()
            last[o.name]=o.rotation_quaternion.copy()
            o.keyframe_insert(data_path='location',frame=f+1)
            o.keyframe_insert(data_path='rotation_quaternion',frame=f+1)
        if f:
            kb=arm.shape_key_add(name='V9   ·   %04d'%(f+1),from_mix=False)
            kb.data.foreach_set('co',pos[f].ravel())
            kb.interpolation='KEY_LINEAR'
        data.eval_time=kb.frame
        data.keyframe_insert(data_path='eval_time',frame=f+1)
        if f%100==0:print('Cached',f,kb.frame,flush=True)
    for im in list(bpy.data.images):
        if im.source=='FILE' and im.filepath and not im.packed_file:
            im.pack()
            im.filepath='//V9/'+im.name
    scene.frame_set(77)
    scene['source']='V2.2 and V9 with new left-arm IK. Local add-on timing and aggregate pose reference only.'
    scene['clip_frames']='01 Equip 1-96 / 02 Inspect 97-390 / 03 Reload 391-516 / 04 Idle 517-552'
    for ar in bpy.context.screen.areas:
        if ar.type=='VIEW_3D':
            sp=ar.spaces.active;sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=7.5
            sp.overlay.show_overlays=False;sp.show_gizmo=False;sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
    C.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Art/DE50X_V9_Study_R4.blend'),relative_remap=False)
if args[0]=='frames':frames(*map(int,args[1:]))
if args[0]=='save':archive()
if args[0]=='render_r4':
    scene.render.use_simplify=True
    scene.cycles.texture_limit_render='2048'
    scene.cycles.samples=12
    # Preview settings are isolated from the packed master.
    frames(390,552)
    frames(0,96)
    frames(96,390)
if args[0]=='tail_cpu':
    for im in bpy.data.images:
        if im.type=='IMAGE' and max(im.size)>1024:
            im.scale(1024,1024)
    scene.render.use_simplify=True
    scene.cycles.texture_limit_render='2048'
    scene.render.resolution_x=1152;scene.render.resolution_y=648
    scene.cycles.device='CPU';scene.cycles.denoiser='OPENIMAGEDENOISE'
    if hasattr(scene.cycles,'denoising_use_gpu'):scene.cycles.denoising_use_gpu=False
    scene.cycles.samples=10
    folder=out/'Compact'
    for f in range(383,390):
        target=folder/('%04d.png'%(f+1))
        if target.exists():continue
        pose(f)
        arm.data.vertices.foreach_set('co',pos[f].ravel());arm.data.update()
        scene.render.filepath=str(out/('Tail_%04d.png'%(f+1)))
        bpy.ops.render.render(write_still=True)
        if not target.exists():
            import shutil
            shutil.copyfile(scene.render.filepath,target)
if args[0]=='compact':
    # The saved .blend has full resolution textures. Reduce just the background preview's working set.
    import time
    for im in bpy.data.images:
        if im.type=='IMAGE' and max(im.size)>1024:
            im.scale(1024,1024)
    scene.render.use_simplify=True
    scene.cycles.texture_limit_render='1024'
    scene.render.resolution_x=1152
    scene.render.resolution_y=648
    scene.cycles.samples=10
    scene.render.use_persistent_data=True
    scene.render.image_settings.compression=10
    compact_out=out/'Compact'
    compact_out.mkdir(exist_ok=True)
    started=time.time()
    for start,end in [(390,552),(0,96),(96,390)]:
        for f in range(start,end):
            flag=out/'finish-current-frame'
            if flag.exists() and flag.stat().st_mtime>started:
                print('Preview held at',f,flush=True)
                break
            pose(f)
            arm.data.vertices.foreach_set('co',pos[f].ravel());arm.data.update()
            scene.render.filepath=str(compact_out/('%04d.png'%(f+1)))
            bpy.ops.render.render(write_still=True)
            time.sleep(.038)
