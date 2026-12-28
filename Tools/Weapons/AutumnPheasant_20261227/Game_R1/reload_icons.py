"""Render the R4 cartridge props in the standard neutral workbench frame."""
import bpy,math,sys
from mathutils import Matrix,Vector
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
out=SOURCE/'FramedFirearms';out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
# Load the authored prop without the motion or any animation curves.
with bpy.data.libraries.load(str(MOTION/'AutumnPheasant_Motion.blend')) as (data,local):
    local.objects=['Live • A']
shell=local.objects[0].data.copy()
surface_ids=[p.material_index for p in shell.polygons]
shell.materials.clear()
def metal(name,shade,m,r):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(shade,shade,shade,1)
    p.inputs['Metallic'].default_value=m;p.inputs['Roughness'].default_value=r
    return mat
for i,(s,m,r) in enumerate([(.24,.38,.34),(.77,.76,.24),(.075,.15,.42),(.68,.6,.26)]):
    shell.materials.append(metal('Cartridge '+str(i),s,m,r))
shell.polygons.foreach_set('material_index',surface_ids)
scene.world=bpy.data.worlds.new('Softbox');scene.world.color=(.19,)*3
def area(name,pos,power,size):
    data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=size
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o)
    o.location=pos;o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
area('Key',(-.07,.08,.085),.28,.07)
area('Kicker',(.08,.025,.014),.17,.045)
area('Fill',(-.04,-.09,.06),.12,.06)
bpy.ops.object.camera_add(location=(0,0,.24));scene.camera=bpy.context.object
scene.camera.data.type='ORTHO';scene.camera.data.ortho_scale=.104;scene.camera.data.clip_start=.001
bpy.ops.mesh.primitive_plane_add(size=.104,location=(0,0,-.024))
frame=bpy.context.object;frame.visible_shadow=False
mat=bpy.data.materials.new('Workshop frame');mat.use_nodes=True
tree=mat.node_tree;tree.nodes.clear()
image=tree.nodes.new('ShaderNodeTexImage')
image.image=bpy.data.images.load(str(PROJ/'Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/reload_device_false.png'))
emission=tree.nodes.new('ShaderNodeEmission');output=tree.nodes.new('ShaderNodeOutputMaterial')
tree.links.new(image.outputs['Color'],emission.inputs[0])
alpha=tree.nodes.new('ShaderNodeMixShader');transparent=tree.nodes.new('ShaderNodeBsdfTransparent')
tree.links.new(image.outputs['Alpha'],alpha.inputs[0]);tree.links.new(transparent.outputs[0],alpha.inputs[1])
tree.links.new(emission.outputs[0],alpha.inputs[2]);tree.links.new(alpha.outputs[0],output.inputs[0])
frame.data.materials.append(mat)
bpy.ops.mesh.primitive_cylinder_add(vertices=192,radius=.0395,depth=.001,location=(0,0,-.0215))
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
bullets=[]
for j in range(2):
    ob=bpy.data.objects.new('Shell '+str(j),shell);scene.collection.objects.link(ob);bullets.append(ob)
for k,key in enumerate(['ue_725_reload_device_false','reload_device_725_fast_load']):
    for j,ob in enumerate(bullets):
        ob.hide_render=j>k
        shift=(j-.5*k)*.021
        ob.matrix_world=(Matrix.Rotation(.90,4,'Z')@Matrix.Translation((0,shift,0))@
                         Matrix.Rotation(.38,4,'Y')@Matrix.Translation((-.0114,0,0)))
    scene.render.filepath=str(out/(key+'.png'))
    bpy.ops.render.render(write_still=True)
