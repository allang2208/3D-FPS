"""Factory thumbnails made from the approved R6 art only."""
import sys,bpy,bmesh,math
from pathlib import Path
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
PROJ=PROJECT
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
def metal(name,shade,m,r):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(shade,shade,shade,1)
    p.inputs['Metallic'].default_value=m;p.inputs['Roughness'].default_value=r
    return mat
scene.world=bpy.data.worlds.new('Softbox');scene.world.color=(.108,)*3
def area(name,pos,power,size):
    data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=size
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o)
    o.location=pos;o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
area('Key',(-.07,.08,.085),.28,.07)
area('Kicker',(.08,.025,.014),.17,.045)
area('Fill',(-.04,-.09,.06),.12,.06)
bpy.ops.object.camera_add(location=(0,0,.24));scene.camera=bpy.context.object
scene.camera.data.type='ORTHO';scene.camera.data.ortho_scale=.104;scene.camera.data.clip_start=.001
bpy.ops.mesh.primitive_plane_add(size=.104,location=(0,0,-.038))
frame=bpy.context.object;frame.visible_shadow=False
mat=bpy.data.materials.new('Workshop frame');mat.use_nodes=True
tree=mat.node_tree;tree.nodes.clear()
image=tree.nodes.new('ShaderNodeTexImage')
image.image=bpy.data.images.load(str(PROJ/'Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/reload_device_false.png'))
emission=tree.nodes.new('ShaderNodeEmission');output=tree.nodes.new('ShaderNodeOutputMaterial')
grayscale=tree.nodes.new('ShaderNodeRGBToBW')
tree.links.new(image.outputs['Color'],grayscale.inputs[0]);tree.links.new(grayscale.outputs[0],emission.inputs[0])
alpha=tree.nodes.new('ShaderNodeMixShader');transparent=tree.nodes.new('ShaderNodeBsdfTransparent')
tree.links.new(image.outputs['Alpha'],alpha.inputs[0]);tree.links.new(transparent.outputs[0],alpha.inputs[1])
tree.links.new(emission.outputs[0],alpha.inputs[2]);tree.links.new(alpha.outputs[0],output.inputs[0])
frame.data.materials.append(mat)
bpy.ops.mesh.primitive_cylinder_add(vertices=192,radius=.0415,depth=.001,location=(0,0,-.0355))
plate=bpy.context.object;plate.data.materials.append(metal('Matte insert',.032,.32,.48))
bevel=plate.modifiers.new('Bevel','BEVEL');bevel.width=.00042;bevel.segments=3
scene.render.engine='CYCLES';scene.render.film_transparent=True
p=bpy.context.preferences.addons['cycles'].preferences
p.compute_device_type='OPTIX';p.refresh_devices()
for dev in p.devices:dev.use=dev.type=='OPTIX'
scene.cycles.device='GPU' if any(o.use for o in p.devices) else 'CPU'
scene.cycles.samples=12;scene.cycles.use_denoising=True
scene.render.resolution_x=scene.render.resolution_y=768;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
scene.view_settings.view_transform='Standard'

out=SOURCE/'FramedFirearms';out.mkdir(exist_ok=True)
with bpy.data.libraries.load(str(ART/'R6'/'AutumnPheasant.blend'),link=False) as (db,lib):
    lib.objects=[n for n in db.objects if n[:2] in ('04','05','06','07','08','09','10') and ' • ' in n]
opt=metal('Pearl',.86,.7,.24)
bright=metal('Polished',.51,.86,.28)
dark=metal('Blued',.057,.78,.31)
scene.cycles.samples=28
for k in ('optic','tactical'):
    objs=[]
    for src in lib.objects:
        if not src or src.type!='MESH':continue
        if k=='optic' and (src.name[:2] not in ('08','09','10') or 'Ivory' in src.name):continue
        m=src.data.copy()
        bm=bmesh.new();bm.from_mesh(m)
        clip=-.458 if k=='optic' else -.444
        bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.0000001,plane_co=(clip,0,0),plane_no=(1,0,0),clear_outer=True)
        if not bm.faces:bm.free();continue
        bm.to_mesh(m);bm.free()
        m.materials.clear();m.materials.append(opt if 'bead' in src.name.lower() else bright if src.name[:2] in ('06','09') else dark)
        ob=bpy.data.objects.new(src.name+' • detail',m);scene.collection.objects.link(ob)
        objs.append(ob)
    ray=Vector((-.6,-1,.61) if k=='optic' else (-1.1,-1,.43))
    look=(-ray).to_track_quat('-Z','Y').to_matrix().to_4x4().inverted()
    mat=Matrix.Rotation(math.radians(22 if k=='optic' else 9),4,'Z')@look
    points=[mat@v.co for ob in objs for v in ob.data.vertices]
    center=Vector([(min(v[i] for v in points)+max(v[i] for v in points))*.5 for i in range(3)])
    scale=.036/max((v-center).xy.length for v in points)
    transform=Matrix.Scale(scale,4)@Matrix.Translation(-center)@mat
    for ob in objs:ob.matrix_world=transform
    scene.camera.location.z=.28
    scene.render.filepath=str(out/('ue_725_'+k+'_false.png'))
    bpy.ops.render.render(write_still=True)
    for ob in objs:ob.hide_render=True
