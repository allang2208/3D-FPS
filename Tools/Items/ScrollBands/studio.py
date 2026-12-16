"""Create scroll inventory art and side-by-side images from the project's shipping mesh."""
from pathlib import Path
import bpy, json, sys
from mathutils import Vector
from math import radians

root=Path(__file__).resolve().parents[3]
old=root/'SourceAssets/MagicScroll5080_20260911'
src,review=map(Path,sys.argv[sys.argv.index('--')+1:][:2])
icons=src/'Icons'
for folder in [icons,review]:
    folder.mkdir(parents=True,exist_ok=True)
variants=json.loads(Path(__file__).with_name('bands.json').read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.view_settings.view_transform='AgX'
try:
    sc.view_settings.look='AgX - Base Contrast'
except TypeError:
    sc.view_settings.look='None'
sc.view_settings.exposure=.06
sc.cycles.samples=72
sc.cycles.use_denoising=True
sc.cycles.adaptive_threshold=.012
sc.cycles.max_bounces=5
sc.render.threads_mode='FIXED'
sc.render.threads=6
bpy.ops.import_scene.gltf(filepath=str(old/'Delivery/magic_scroll.glb'))
mesh=next(o for o in sc.objects if o.type=='MESH')
mesh.data.transform(mesh.matrix_world)
mesh.matrix_world.identity()
mesh.data.update()
bpy.context.view_layer.update()
positions=[v.co.copy() for v in mesh.data.vertices]
middle=Vector([(max(p[i] for p in positions)+min(p[i] for p in positions))/2 for i in range(3)])
for v in mesh.data.vertices:
    v.co-=middle
mesh.data.update()
detail=bpy.data.images.load(str(src/'T_Scroll_Detail.png'))
detail.colorspace_settings.name='Non-Color'
base=mesh.data.materials[0]
def dyed(name,spec):
    # Same linear channel operations as M_ScrollBands. The UE master samples original
    # metallic, roughness and baked normals, which are already wired in this GLB.
    m=base.copy()
    m.name='MI_'+name
    nt=m.node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    source=bs.inputs['Base Color'].links[0].from_socket
    def attach(v,socket):
        if isinstance(v,bpy.types.NodeSocket):
            nt.links.new(v,socket)
        else:
            socket.default_value=v
    cursor=[0]
    def node(kind):
        n=nt.nodes.new('ShaderNode'+kind)
        i=cursor[0]
        n.location=(-1100+200*(i//4),1400-250*(i%4))
        cursor[0]+=1
        return n
    def math(op,a,b,clamp=False):
        n=node('Math')
        n.operation=op
        n.use_clamp=clamp
        attach(a,n.inputs[0]);attach(b,n.inputs[1])
        return n.outputs[0]
    def rgb(c):
        n=node('SeparateColor')
        attach(c,n.inputs[0])
        return n.outputs[:3]
    def mix(a,b,fac,mode='MIX'):
        n=node('MixRGB')
        n.blend_type=mode
        for i,v in enumerate((fac,a,b)):
            attach(v,n.inputs[i])
        return n.outputs[0]
    tex=node('TexImage')
    tex.image=detail
    red,green,blue=rgb(source)
    ink,braid,_=rgb(tex.outputs[0])
    sel=math('MULTIPLY',math('SUBTRACT',blue,green),63,True)
    light=math('ADD',.36,math('MULTIPLY',23,blue),True)
    light=math('MULTIPLY',light,math('ADD',.17,math('MULTIPLY',1.18,braid)))
    tincture=mix((*spec['color'],1),light,1.,'MULTIPLY')
    paper=mix(source,(.13,.102,.083,1),math('MULTIPLY',ink,spec['ink']),'MULTIPLY')
    attach(mix(paper,tincture,sel),bs.inputs['Base Color'])
    return m

def aim(obj,point=(0,0,0)):
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat('-Z','Y').to_euler()
camera=bpy.data.cameras.new('Orthographic scroll studio')
cam=bpy.data.objects.new('Scroll camera',camera)
sc.collection.objects.link(cam)
sc.camera=cam
camera.type='ORTHO'
camera.clip_start=.001
cam.location=(0,-1.4,.098)
aim(cam)
sc.world=bpy.data.worlds.new('Neutral bounce')
sc.world.use_nodes=True
bg=sc.world.node_tree.nodes['Background']
bg.inputs[0].default_value=(.7,.72,.8,1)
bg.inputs[1].default_value=.27
def light(name,point,energy,width,height,color):
    lamp=bpy.data.lights.new(name,'AREA')
    lamp.shape='RECTANGLE'
    lamp.energy=energy
    lamp.size=width
    lamp.size_y=height
    lamp.color=color
    ob=bpy.data.objects.new(name,lamp)
    sc.collection.objects.link(ob)
    ob.location=Vector(point)
    aim(ob)
    return ob
key=light('Left key',(-.53,-.65,.42),13,.52,.64,(1,.95,.88))
fill=light('Cool reflection',(.51,-.52,.04),6,.51,.62,(.84,.90,.98))
rim=light('Paper edges',(.16,.38,.55),10,.62,.29,(1,.88,.72))
def shoot(path,w,h,span,alpha=False):
    sc.render.resolution_x=w
    sc.render.resolution_y=h
    camera.ortho_scale=span
    sc.render.film_transparent=alpha
    sc.render.image_settings.color_mode='RGBA' if alpha else 'RGB'
    sc.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    print('SCROLL_RENDER',path,flush=True)
mesh.data.materials.clear()
rolls=[]
for name,spec in variants.items():
    ob=bpy.data.objects.new(name,mesh.data.copy())
    sc.collection.objects.link(ob)
    ob.data.materials.append(dyed(name,spec))
    ob.hide_render=True
    rolls.append(ob)
bpy.data.objects.remove(mesh,do_unlink=True)
for ob,spec in zip(rolls,variants.values()):
    ob.hide_render=False
    shoot(icons/(spec['icon']+'.png'),512,1024,.264,True)
    ob.hide_render=True
# All three share the same projection and neutral matt backdrop.
for i,ob in enumerate(rolls):
    ob.hide_render=False
    ob.location.x=(i-1)*.121
    ob.rotation_euler.z=radians(3)
bpy.ops.mesh.primitive_plane_add(size=4,location=(0,.052,0),rotation=(radians(90),0,0))
board=bpy.context.object
paper=bpy.data.materials.new('Slate background')
paper.use_nodes=True
paper.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.095,.111,.137,1)
paper.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.94
board.data.materials.append(paper)
rim.location=(.3,.025,.41)
rim.data.energy=4.2
aim(rim)
cam.location=(0,-1.4,.13)
aim(cam)
shoot(review/'ScrollBands_Full.png',1656,1320,.375)
cam.location=(0,-1.4,.076)
aim(cam,(0,0,.018))
shoot(review/'ScrollBands_Detail.png',1950,735,.334)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(src/'ScrollBands.blend'),compress=True)
