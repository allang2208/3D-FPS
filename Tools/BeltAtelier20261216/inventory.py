"""Author packed full model and true-model inventory artwork in the accepted cameras."""
import bpy, json, sys, math
import numpy as np
from pathlib import Path
from mathutils import Vector, kdtree
P=Path(__file__).resolve().parents[2]
R=Path('F:/FPSGAMEData/ArtProduction/BeltAtelier20261216')
policy=json.loads((P/'Tools/BeltIcons/policy.json').read_text(encoding='utf8'))
jobs=json.loads((R/'sources.json').read_text())
styles=json.loads((R/'mill.json').read_text())['styles']
def material(name):
    q=styles[name];m=bpy.data.materials.new('Atelier_'+name)
    m.use_nodes=True
    nt=m.node_tree;bs=nt.nodes.get('Principled BSDF');link=nt.links.new
    def node(id,x,y):
        ob=nt.nodes.new('ShaderNode'+id);ob.location=(x,y)
        return ob
    def tex(role,y):
        im=bpy.data.images.load(str(R/'Surfaces'/('T_'+q['tile']+'_'+role+'.png')),check_existing=True)
        if role!='BaseColor':im.colorspace_settings.name='Non-Color'
        t=node('TexImage',-1240,y);t.image=im
        return t.outputs[0]
    def mix(a,b,op,x,y):
        t=node('MixRGB',x,y);t.blend_type=op;t.inputs[0].default_value=1.
        for idx,pin in enumerate([a,b],1):
            if isinstance(pin,tuple):t.inputs[idx].default_value=pin
            else:link(pin,t.inputs[idx])
        return t.outputs[0]
    orm=node('SeparateColor',-880,-220);link(tex('ORM',-210),orm.inputs[0])
    bc=mix(tex('BaseColor',360),tuple(q['rgb']+[1.]),'MULTIPLY',-830,380)
    vc=node('VertexColor',-820,670);vc.layer_name='EdgeFinish'
    color=mix(bc,vc.outputs[0],'MULTIPLY',-600,390)
    link(mix(color,orm.outputs[0],'MULTIPLY',-340,310),bs.inputs['Base Color'])
    link(orm.outputs[2],bs.inputs['Metallic'])
    rough=node('Math',-440,-250);rough.operation='ADD';rough.inputs[1].default_value=q['rough']
    link(orm.outputs[1],rough.inputs[0]);link(rough.outputs[0],bs.inputs['Roughness'])
    nm=node('NormalMap',-440,-540)
    link(tex('Normal',-580),nm.inputs['Color']);link(nm.outputs[0],bs.inputs['Normal'])
    if q['tile'] in ('Nap','Cord','Twill','Air','Rib'):bs.inputs['Sheen Weight'].default_value=.095
    if q['light']>0:link(color,bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=q['light']
    return m
def run(stem,row):
    family=row['family'];key=row['item']
    out=R/'Icons'/key;out.mkdir(parents=True,exist_ok=True)
    cam=policy['camera_offset'];w,h=480,320
    if family=='Quiver':
        source=P/'SourceAssets/LeatherQuiverBelt20261025'/f'{key}-icon.blend'
        label='LeatherQuiverBelt_Inventory_Source'
        cam=(-3.,-1.4,1.3);w,h=h,w
    else:
        recipe=policy['items'][key];source=Path(recipe['scene']);label=recipe['object']
    bpy.ops.wm.open_mainfile(filepath=str(source))
    bpy.context.preferences.filepaths.save_version=0
    obj=bpy.data.objects[label];mesh=obj.data
    slots=list(row['slots'])
    more={'Tactical':'Accent_Ochre','Melee':'Accent_Copper'}.get(family)
    if more:slots.append(more)
    for i,name in enumerate(slots):
        if name not in styles:continue
        mat=material(name)
        if i<len(mesh.materials):mesh.materials[i]=mat
        else:mesh.materials.append(mat)
    path=R/'Relief'/stem
    v=np.fromfile(path/'detail.vert','<f4').reshape(-1,9)
    t=np.fromfile(path/'detail.tri','<i4').reshape(-1,4)
    p=np.fromfile(R/'Source'/stem/'0.pos','<f4').reshape(-1,3)
    gb=np.fromfile(path/'0.gb',np.uint8).reshape(-1,2)/255.
    kd=kdtree.KDTree(len(p))
    for i,co in enumerate(p):kd.insert(co,i)
    kd.balance()
    xyz=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',xyz)
    xyz=xyz.reshape(-1,3);cen=.5*(xyz.min(0)+xyz.max(0))
    ids=[kd.find(pt)[1] for pt in (xyz-cen)*[100,-100,100]]
    gain=np.full(len(xyz),.44)
    for poly in mesh.polygons:
        name=slots[poly.material_index]
        gain[list(poly.vertices)]=styles.get(name,{}).get('edge',.26)
    col=mesh.color_attributes.new(name='EdgeFinish',type='FLOAT_COLOR',domain='POINT')
    value=gb[ids,0]*(1+gb[ids,1]*gain)
    col.data.foreach_set('color',np.column_stack((value,value,value,np.ones(len(value)))).astype('f').ravel())
    add=bpy.data.meshes.new('ChasedRelief')
    add.from_pydata((cen+v[:,:3]*[.01,-.01,.01]).tolist(),[],t[:,:3].tolist());add.update()
    for mat in mesh.materials:add.materials.append(mat)
    uv=add.uv_layers.new(name=mesh.uv_layers.active.name)
    uv.data.foreach_set('uv',np.column_stack((v[:,6],1-v[:,7]))[t[:,:3].ravel()].astype('f').ravel())
    add.polygons.foreach_set('material_index',t[:,3].copy())
    add.polygons.foreach_set('use_smooth',np.ones(len(t),dtype=bool))
    add.normals_split_custom_set_from_vertices((v[:,3:6]*[1,-1,1]).tolist())
    edge=add.color_attributes.new(name='EdgeFinish',type='FLOAT_COLOR',domain='POINT')
    edge.data.foreach_set('color',np.ones(len(v)*4,dtype='f'))
    detail=bpy.data.objects.new('Die work',add)
    bpy.context.scene.collection.objects.link(detail);detail.matrix_world=obj.matrix_world.copy()
    bpy.ops.object.select_all(action='DESELECT');obj.hide_set(False)
    bpy.context.view_layer.objects.active=obj;obj.select_set(True);detail.select_set(True)
    bpy.ops.object.join()
    for ob in list(bpy.data.objects):
        if ob!=obj:bpy.data.objects.remove(ob,do_unlink=True)
    obj.name='Atelier_'+family
    bpy.context.view_layer.update()
    coords=np.array([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])
    center=Vector((coords.max(0)+coords.min(0))*.5)
    span=float(np.max(np.ptp(coords,axis=0)))
    sc=bpy.context.scene;sc.camera=None
    camera=bpy.data.cameras.new('Catalogue');camera.type='ORTHO';camera.clip_start=.001
    co=bpy.data.objects.new('Catalogue',camera);sc.collection.objects.link(co)
    co.location=center+Vector(cam)*span;co.rotation_euler=(center-co.location).to_track_quat('-Z','Y').to_euler()
    sc.camera=co;bpy.context.view_layer.update()
    basis=co.rotation_euler.to_matrix()
    front=(coords-np.array(center))@np.array(basis);extent=np.ptp(front,axis=0)
    camera.ortho_scale=float(max(extent[0]*max(1,h/w),extent[1]*max(1,w/h))/.91)
    offset=.5*(front.min(0)+front.max(0));co.location+=basis@Vector((offset[0],offset[1],0))
    for name,shift,power,size,tint in [('Softbox',(-.76,1.12,1.27),51,.93,(1,.915,.80)),('Sky',(.98,.32,1.1),28,1.06,(.75,.85,1)),('Silk',(.4,1.04,-.66),52,.58,(1,.945,.85)),('Bounce',(-.4,-.55,1.6),11,1.24,(1,.89,.77))]:
        light=bpy.data.lights.new(name,'AREA');light.energy=power*span*span;light.size=size*span;light.color=tint
        lamp=bpy.data.objects.new(name,light);sc.collection.objects.link(lamp)
        lamp.location=center+basis@(Vector(shift)*span)
        lamp.rotation_euler=(center-lamp.location).to_track_quat('-Z','Y').to_euler()
    world=bpy.data.worlds.new('Studio');world.color=(.25,.25,.25);sc.world=world
    sc.render.engine='CYCLES';sc.cycles.samples=80;sc.cycles.use_denoising=True;sc.cycles.device='CPU'
    sc.render.resolution_x=w;sc.render.resolution_y=h;sc.render.resolution_percentage=100
    sc.render.film_transparent=True;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA'
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Base Contrast'
    sc.view_settings.exposure=.19;sc.view_settings.gamma=1.
    sc.render.filepath=str(out/(key+'.png'));obj.hide_render=False
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(key+'-icon.blend')))
    bpy.ops.render.render(write_still=True)
    print('ATELIER ICON '+key,flush=True)
for stem,row in jobs.items():
    if row['body']=='pickup' and ('--' not in sys.argv or row['family'] in sys.argv[sys.argv.index('--')+1:]):run(stem,row)
