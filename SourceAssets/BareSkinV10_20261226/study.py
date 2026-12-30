"""Editable surface study. Centimetres, rest view, matched lighting and lens."""
from pathlib import Path
import bpy, numpy as np, json
from mathutils import Vector, Matrix
R=Path(__file__).resolve().parent
import sys
W=R.parents[1]/'Work'/R.name/'Study';W.mkdir(exist_ok=True)
m=np.load(R/'Master/sculpt.npz')
v={'perm':np.load(R/'Foundation/surface.npz')['permutation']}
t=m['tri'][:,v['perm']];uv=m['uv'][:,v['perm']];uv[:,:,1]=1-uv[:,:,1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=12;sc.cycles.use_denoising=True
sc.render.resolution_x=1000;sc.render.resolution_y=800;sc.render.resolution_percentage=100
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
world=bpy.data.worlds.new('Charcoal');world.use_nodes=True;sc.world=world
world.node_tree.nodes['Background'].inputs['Color'].default_value=(.055,.070,.092,1)
sc.view_settings.view_transform='AgX'
objects=[]
for key in ['V10']:
    pts=m['shape']*[1,-1,1]
    normal=m['normal'][:,v['perm']]*[1,-1,1]
    mesh=bpy.data.meshes.new(key);mesh.from_pydata(pts.tolist(),[],t.tolist());mesh.update()
    lay=mesh.uv_layers.new(name='Skin');lay.data.foreach_set('uv',uv.reshape(-1))
    for p in mesh.polygons:p.use_smooth=True
    mesh.normals_split_custom_set(normal.reshape(-1,3).tolist())
    ob=bpy.data.objects.new(key,mesh);sc.collection.objects.link(ob);objects.append(ob)
    if 'shape' in m:
        ob.shape_key_add(name='Basis')
        for name,delta in np.load(R/'Master/joints.npz').items():
            sk=ob.shape_key_add(name=name,from_mix=False);sk.value=0.;sk.data.foreach_set('co',(pts+delta*[1,-1,1]).astype('f').ravel())
    mat=bpy.data.materials.new('Skin '+key);mat.use_nodes=True;ob.data.materials.append(mat)
    nt=mat.node_tree;b=nt.nodes['Principled BSDF']
    def add(kind,x,y):
        nd=nt.nodes.new('ShaderNode'+kind);nd.location=(x,y);return nd
    def tex(path,cs,h):
        nd=add('TexImage',-1050,h);nd.image=bpy.data.images.load(str(path));nd.image.colorspace_settings.name=cs
        nd.image.alpha_mode='CHANNEL_PACKED'
        return nd
    prefix='T_BareSkinV10_'
    src=R/'Textures'
    color=tex(src/(prefix+'Colour.png'),'sRGB',420)
    masks=tex(src/(prefix+'Masks.png'),'Non-Color',100)
    normal=tex(src/(prefix+'Normal.png'),'Non-Color',-250)
    sep=add('SeparateColor',-670,90);nm=add('NormalMap',-200,-350);nm.uv_map='Skin'
    sepN=add('SeparateColor',-715,-300);comb=add('CombineColor',-387,-300);sub=add('Math',-550,-470)
    sub.operation='SUBTRACT';sub.inputs[0].default_value=1
    link=nt.links.new
    link(normal.outputs[0],sepN.inputs[0]);link(sepN.outputs[0],comb.inputs[0]);link(sepN.outputs[1],sub.inputs[1]);link(sub.outputs[0],comb.inputs[1]);link(sepN.outputs[2],comb.inputs[2])
    nm.inputs['Strength'].default_value=1.20
    link(comb.outputs[0],nm.inputs[1]);link(nm.outputs[0],b.inputs['Normal'])
    link(masks.outputs[0],sep.inputs[0]);link(sep.outputs[1],b.inputs['Roughness'])
    sat=add('HueSaturation',-510,410);sat.inputs['Saturation'].default_value=.97
    link(color.outputs[0],sat.inputs['Color']);link(sat.outputs[0],b.inputs['Base Color'])
    b.inputs['Subsurface Weight'].default_value=.31
    b.inputs['Subsurface Radius'].default_value=(1.,.48,.28)
    b.inputs['Subsurface Scale'].default_value=.198
    b.inputs['Specular IOR Level'].default_value=.31
cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));sc.collection.objects.link(cam);sc.camera=cam
w=Vector((-47.7686,15.0358,-58.10856))
axis=Vector((-.48,.65,-.59)).normalized()
dorsal=Vector((-.662,.255,.705)).normalized()
side=axis.cross(dorsal).normalized()
def aim(ob,target):
    z=(ob.location-target).normalized();y=z.cross(axis).normalized();x=y.cross(z)
    ob.rotation_euler=Matrix([x,y,z]).transposed().to_euler()
for name,power,size,offset,c in [('Window',29000,25,28*dorsal+23*side-6*axis,(1,.952,.87)),('Bounce',8500,36,13*dorsal-23*side+12*axis,(.8,.88,1.)),('Edge',17000,18,-20*dorsal+19*side+10*axis,(.97,.97,1.))]:
    a=bpy.data.lights.new(name,'AREA');a.energy=power;a.size=size;a.color=c
    obj=bpy.data.objects.new(name,a);sc.collection.objects.link(obj);obj.location=w+offset;aim(obj,w+axis*2)
for view,where,offset,lens in [('wrist',w+axis*2,dorsal*28+side*8,51),('hand',w+axis*6,dorsal*33-side*17+axis*6,51)]:
    cam.location=where+offset;aim(cam,where);cam.data.lens=lens
    for active in objects:
        for ob in objects:ob.hide_render=ob.hide_viewport=(ob!=active)
        sc.render.filepath=str(W/(view+'_'+active.name+'.png'))
        if '--render-study' in sys.argv: bpy.ops.render.render(write_still=True)
bpy.context.view_layer.objects.active=objects[-1];objects[-1].select_set(True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(R/'Master/Hands_V10.blend'))
