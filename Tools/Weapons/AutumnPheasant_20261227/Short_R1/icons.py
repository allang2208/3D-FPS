import sys,bpy,bmesh,math
from pathlib import Path
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base725 import *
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

# Use the same view, PBR and pixel scale for both lengths. Frame the pair in a diagonal.
scene.cycles.samples=24
brand=metal('Brushed gold',.6,.91,.24)
brand.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.90,.52,.12,1)
bright=metal('Polished',.50,.82,.22)
dark=metal('Blued',.064,.78,.29)
scene.camera.location.z=.28
variant=read(SOURCE/'variant.json')
ray=Vector((-.94,-.39,.21))
look=(-ray).to_track_quat('-Z','Y').to_matrix().to_4x4().inverted()
view=Matrix.Rotation(math.radians(31),4,'Z')@look
for short,key in [(False,'ue_725_barrel_false'),(True,'ue_725_barrel_725_short_barrel')]:
    parts=[]
    for obj in lib.objects:
        if not obj or obj.type!='MESH' or obj.get('joint')!='tag_barrel_attach':continue
        m=obj.data.copy()
        if short:
            for v in m.vertices:
                v.co.x+=variant['art_delta']*max(0,min(1,(-.210-v.co.x)/.264))
        m.materials.clear()
        m.materials.append(brand if obj.name[:2] in ('06','10') else bright if obj.name[:2]=='09' else dark)
        part=bpy.data.objects.new(obj.name+' • Icon',m)
        scene.collection.objects.link(part)
        parts.append(part)
    pts=[view@v.co for part in parts for v in part.data.vertices]
    center=Vector([(min(q[i] for q in pts)+max(q[i] for q in pts))*.5 for i in range(3)])
    if not short: scale=.0365/max((q-center).xy.length for q in pts)
    transform=Matrix.Scale(scale,4)@Matrix.Translation(-center)@view
    for part in parts:part.matrix_world=transform
    scene.render.filepath=str(out/(key+'.png'))
    bpy.ops.render.render(write_still=True)
    for p in parts:p.hide_render=True
import shutil
shutil.copyfile(out/'ue_725_barrel_false.png',out/'ue_725_category_barrel.png')
