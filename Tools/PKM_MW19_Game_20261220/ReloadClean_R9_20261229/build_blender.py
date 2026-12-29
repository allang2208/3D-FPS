"""Editable R9 action with the production arm skin, no proxy sleeves."""
from pathlib import Path
import gzip,json,bpy, math, os, numpy as np
from mathutils import Matrix,Vector
work=Path(__file__).resolve().parents[3]/'Work/PKM_ReloadClean_R9_20261229'
src=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'PKMUpgrade_20261221/Model_R2'
bpy.ops.wm.open_mainfile(filepath=str(src/'SK_PKM_Manny_Modular_Upgraded_R2.blend'),load_ui=False)
sc=bpy.context.scene
arm=bpy.data.objects['PKM_Manny_Rig']
mesh=bpy.data.objects['PKM08_ExportAssembly']
arm.animation_data_clear();arm.data.pose_position='POSE'
bpy.ops.object.select_all(action='DESELECT')
mesh.select_set(True);bpy.context.view_layer.objects.active=mesh
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.separate(type='MATERIAL')
bpy.ops.object.mode_set(mode='OBJECT')
head=bpy.data.objects.new('Source   Camera',None);sc.collection.objects.link(head)
arm.parent=head
cam=bpy.data.objects.new('FP   68 deg vertical',bpy.data.cameras.new('PKM'))
sc.collection.objects.link(cam);cam.parent=head;cam.rotation_euler=(math.pi/2,0,0)
cam.data.clip_start=.01;cam.data.clip_end=100;cam.data.sensor_fit='HORIZONTAL'
cam.data.lens=cam.data.sensor_width/(2*(16/9)*math.tan(math.radians(34.)))
sc.camera=cam
sc.render.fps=60;sc.render.fps_base=1.
sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
data=[np.load(work/(k+'_edit.npz')) for k in ('reload','reload_empty')]
frames=np.r_[np.arange(583),600+np.arange(583)].astype('f')
def channels(ob,name):
    ob.animation_data_clear()
    a=bpy.data.actions.new(name);d=ob.animation_data_create()
    slot=a.slots.new(id_type=ob.id_type,name=ob.name)
    d.action=a;d.action_slot=slot
    return a.layers.new('R9').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
def keys(bag,prop,index,y,hold=False):
    fc=bag.fcurves.new(prop,index=index)
    sample=np.flatnonzero(np.abs(np.diff(y))>1.e-8)
    take=np.unique(np.r_[0,sample,sample+1,582,583,len(y)-1])
    pts=fc.keyframe_points;pts.add(len(take))
    pts.foreach_set('co',np.column_stack((frames[take],y[take])).astype('f').ravel())
    for p in pts:p.interpolation='CONSTANT' if hold else 'LINEAR'
    fc.update()
names=list(data[0]['names']);pose=np.vstack([d['skin'] for d in data]).astype(float)
bag=channels(arm,'PKM  /  R9  /  60 Hz')
for b in arm.pose.bones:
    b.rotation_mode='QUATERNION'
    M=pose[:,names.index(b.name)]
    if b.parent:M=np.linalg.inv(pose[:,names.index(b.parent.name)])@M
    B=np.array(b.bone.matrix_local)
    local=np.linalg.inv(B)@M@B
    q=np.stack([Matrix(x[:3,:3]).to_quaternion()[:] for x in local])
    q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(1)<0,-1.,1.))[:,None]
    for j in range(4):keys(bag,b.path_from_id('rotation_quaternion'),j,q[:,j])
    for j in range(3):keys(bag,b.path_from_id('location'),j,local[:,j,3])
head.rotation_mode='QUATERNION';bag=channels(head,'PKM  /  Source eye motion')
q=np.vstack([d['camera'] for d in data])[:,[3,0,1,2]]
for j in range(4):keys(bag,'rotation_quaternion',j,q[:,j])
vis=np.vstack([d['vis'] for d in data])
def newmat(name,col,metal=.0,rough=.65,unlit=0.):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*col,1)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*col,1)
    p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    if unlit:
        p.inputs['Emission Color'].default_value=(*col,1)
        p.inputs['Emission Strength'].default_value=unlit
    return m
def plate(name):
    m=newmat(name,(.13,.14,.15),.6,.35);nodes=m.node_tree.nodes;links=m.node_tree.links
    bs=nodes.get('Principled BSDF')
    def tex(key):
        im=bpy.data.images.load(str(src/'Textures'/('T_PKM26_'+name+'_'+key+'_4K.png')),check_existing=True)
        if key!='BaseColor':im.colorspace_settings.name='Non-Color'
        q=nodes.new('ShaderNodeTexImage');q.image=im;q.location=(-680,210 if key=='BaseColor' else -120)
        return q
    bc=tex('BaseColor');orm=tex('ORM')
    sep=nodes.new('ShaderNodeSeparateColor');sep.location=(-280,-120)
    links.new(orm.outputs[0],sep.inputs[0]);links.new(sep.outputs[1],bs.inputs['Roughness'])
    links.new(sep.outputs[2],bs.inputs['Metallic']);links.new(bc.outputs[0],bs.inputs['Base Color'])
    nodes.active=bc
    return m
metal=plate('ReceiverMetal');wood=plate('WoodBakelite');box=plate('AmmoBox4BO')
brass=newmat('Cartridge lacquer',(.48,.24,.062),.75,.29)
copper=newmat('Copper jacket',(.53,.155,.05),.72,.26)
steel=newmat('Belt links',(.08,.102,.132),.79,.36)

for ob in sc.objects:
    if ob.type!='MESH' or not ob.data.materials:continue
    mat=ob.data.materials[0].name
    if mat in ('MI_Manny_01','MI_Manny_02'):
        ob.hide_render=True;ob.hide_viewport=True
        continue
    name=mat
    ob.name='PKM   /   '+name
    ob.data.materials[0]=brass if 'CaseLacquer' in name else copper if 'CopperJacket' in name else steel if 'Belt' in name else box if 'Box' in name else wood if 'Wood' in name else metal
    col=(.36,.25,.17,1) if 'Manny' in mat else (.27,.19,.10,1) if 'Wood' in mat else (.12,.17,.14,1) if 'Box' in mat else (.18,.20,.22,1)
    ob.color=col
    k=next((j for j,text in enumerate(['__OldBox','__OldBelt','__New']) if text in mat),None)
    if k is not None:
        track=channels(ob,'Visibility / '+mat)
        for prop in ['hide_render','hide_viewport']:keys(track,prop,0,1.-vis[:,k],True)
# The whole approved bare mesh with all four surface sections, including the uncovered hands.
for tag in ('Jason','Kaitlin'):
    with gzip.open(work.parent/'PKM_ReloadArms_R5_20261229'/(tag+'.json.gz'),'rt',encoding='utf8') as f:blob=json.load(f)
    points=np.array(blob['points'])*[.01,-.01,.01]
    triangles=np.array(blob['faces'])[:,::-1]
    geo=bpy.data.meshes.new(tag)
    geo.from_pydata(points.tolist(),[],triangles.tolist());geo.update()
    for face in geo.polygons:face.use_smooth=True
    # Match the normals across coincident UV splits without modifying vertices or weights.
    _,rep,remap=np.unique(points.round(6),axis=0,return_index=True,return_inverse=True)
    remap=remap.ravel()
    ns=np.zeros((len(rep),3))
    q=points[triangles]
    normal=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
    for corner in triangles.T:np.add.at(ns,remap[corner],normal)
    ns/=np.linalg.norm(ns,axis=1,keepdims=True).clip(1.e-15)
    geo.normals_split_custom_set_from_vertices(ns[remap].tolist())
    obj=bpy.data.objects.new('PKM / '+tag,geo)
    sc.collection.objects.link(obj);obj.parent=arm
    obj.color=(.76,.47,.32,1.)
    mat=newmat('Bare  /  '+tag,(.58,.326,.205) if tag=='Jason' else (.635,.374,.25),.0,.49)
    nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Specular IOR Level'].default_value=.31
    obj.data.materials.append(mat)
    groups={n:obj.vertex_groups.new(name=n) for n in blob['bind']}
    for i,row in enumerate(blob['weights']):
        for n,w in row.items():groups[n].add([i],w,'REPLACE')
    shapes=np.load(work/(tag+'_shapes.npz'))
    obj.shape_key_add(name='Basis')
    bag=channels(obj.data.shape_keys,'Joint correctives / '+tag)
    for j,(name,displ) in enumerate(zip(shapes['names'],shapes['deltas'])):
        block=obj.shape_key_add(name=str(name),from_mix=False)
        block.data.foreach_set('co',np.ascontiguousarray(points+displ*[.01,-.01,.01],dtype='f').ravel())
        values=shapes['curves'][:,j]
        y=np.r_[values,np.zeros(583)] if tag=='Jason' else np.r_[np.zeros(583),values]
        keys(bag,block.path_from_id('value'),0,y)
    obj.modifiers.new('Game skin','ARMATURE').object=arm
    bag=channels(obj,'Role / '+tag)
    hide=(frames>=600) if tag=='Jason' else (frames<600)
    for prop in ['hide_render','hide_viewport']:keys(bag,prop,0,hide.astype(float),True)
# A real, static training bay keeps the amplitude of eye movement legible.
stage=bpy.data.collections.new('Range   /   framing landmarks');sc.collection.children.link(stage)
wall=newmat('Painted concrete',(.205,.244,.265))
back=newmat('Range rear',(.114,.154,.166))
floor=newmat('Matte epoxy',(.142,.165,.18),.08,.56)
trim=newmat('Charcoal',(.032,.05,.064),.25,.57)
paint=newmat('Ochre safety paint',(.91,.414,.068),.06,.7)
paper=newmat('Range card',(.68,.68,.57))
sign=newmat('Warm white lettering',(.84,.86,.83),.03,.67)
lightmat=newmat('Light housings',(.78,.89,1),0,.7,2.)
def cube(name,loc,scale,material):
    x,y,z=[a*.5 for a in scale]
    m=bpy.data.meshes.new(name)
    m.from_pydata([(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)],[],
      [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    m.materials.append(material)
    o=bpy.data.objects.new(name,m);stage.objects.link(o);o.location=loc
    return o
cube('Floor',(0,5,-1.74),(22,28,.08),floor)
cube('Back wall',(0,10.4,1),(19,.4,7),back)
cube('Baffle',(0,10,-1.18),(18.8,.15,1.25),trim)
cube('Back stripe',(0,9.97,-.56),(18.8,.18,.057),paint)
for s in [-1,1]:
    cube('Divider',(4.87*s,4,.8),(.25,14,5),wall)
    cube('Side stripe',(4.73*s,4,-.4),(.028,14,.17),paint)
    for y in (2.25,5.6,9.6):
        cube('Beam',(s*4.6,y,.75),(.28,.37,5.05),trim)
        cube('Lamp',(s*4.448,y,1.35),(.04,.21,1.74),lightmat)
for x in (-4,-2,0,2,4):
    cube('Floor lane',(x,4,-1.692),(.039,16,.01),paint)
    for y in np.arange(.5,9,1.75):cube('Dash',(x+.1,y,-1.69),(.17,.046,.011),sign)
for z in (-.85,.35,1.55,2.75):
    cube('Wall channel',(0,10.16,z),(10,.09,.04),trim)
for x in [-3.6,-1.2,1.2,3.6]:
    cube('Track',(x,6.35,2.25),(.1,7,.1),trim)
    cube('Hanger',(x,8.3,1.42),(.045,.05,1.6),trim)
    cube('Target board',(x,8.28,.07),(.95,.08,1.46),trim)
    cube('Paper',(x,8.23,.07),(.86,.03,1.34),paper)
    for i,r in enumerate([.35,.31,.235,.20,.135,.09]):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=r,depth=.005,location=(x,8.21-i*.009,.115),rotation=(math.pi/2,0,0))
        ob=bpy.context.object;ob.data.materials.append(paint if i==5 else (trim if i%2==0 else paper))
    cube('Mark',(x,8.16,-.36),(.32,.02,.025),trim)
for y in [1.1,4.6,8.9]:
    cube('Header',(0,y,2.48),(9.4,.42,.46),trim)
    for x in (-2.34,2.34):cube('Strip',(x,y,2.227),(3.25,.16,.05),lightmat)
def area(name,p,aim,size,power,color):
    l=bpy.data.lights.new(name,'AREA');l.energy=power;l.shape='DISK';l.size=size;l.color=color
    o=bpy.data.objects.new(name,l);stage.objects.link(o);o.location=p;o.rotation_euler=(Vector(aim)-Vector(p)).to_track_quat('-Z','Y').to_euler()
area('Window',(-2.45,1.3,3.7),(0,1,0),4.3,520,(.82,.91,1.))
area('Softbox',(1.4,-1.,1.2),(0,.2,-.22),2.35,120,(1.,.84,.69))
area('Edge',(2.5,3.3,1.25),(0,.25,-.1),2.5,220,(.93,.97,1.))
area('Range',(0,5.2,3.25),(0,7.,-.6),6.2,700,(.86,.94,1.))
sc.world=bpy.data.worlds.new('Ambient');sc.world.color=(.36,.407,.47)
sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=3;sc.cycles.max_bounces=2;sc.cycles.use_denoising=True
sc.render.use_persistent_data=True;sc.render.film_transparent=False
sc.render.resolution_percentage=100;sc.render.resolution_x=960;sc.render.resolution_y=540
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.compression=10
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=0.

sc['reference']='MW19 c_lmg_pkm.mdl | reload_short 49 and reload 48 | R9 preview'
sc['lens']='68 deg vertical • 16:9 • near 1 cm'
sc['motion']='9.70 s | 60 Hz | Jason 0–582 | Kaitlin 600–1182'
sc.timeline_markers.clear()
for i,scene in enumerate([sc,sc.copy()]):
    scene.name=['01    普通换弹','02    空仓换弹'][i]
    scene.frame_start=600*i;scene.frame_end=600*i+582
    for name,t in [('抬盖',2.32),('左手托枪',3.06),('退箱',3.7),('托箱',4.5),('装箱',5.1),('铺链',5.96),('合盖',6.88),('拉柄',7.95)]:
        scene.timeline_markers.new(name,frame=600*i+round(60*t))
    scene.frame_set(600*i+342)
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            space=a.spaces.active;space.region_3d.view_perspective='CAMERA'
            space.overlay.show_overlays=False;space.shading.type='SOLID';space.shading.color_type='OBJECT'
# Old working decals are baked into the current 4K atlases.
for ma in list(bpy.data.materials):
    if not ma.users:bpy.data.materials.remove(ma)
for im in list(bpy.data.images):
    if im.source!='FILE':continue
    if not im.users:
        bpy.data.images.remove(im)
    elif im.name.startswith('T_PKM26_') and not im.packed_file:
        im.pack()
        print('Packed',im.name)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(work/'PKM_ReloadClean_R9.blend'),compress=True,relative_remap=False)
