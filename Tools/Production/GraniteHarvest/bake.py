"""Bake the selected multiview granite in its own local coordinates. No edits to the source blend."""
import sys, math, json, bpy, bmesh
from pathlib import Path
from mathutils import Vector, Matrix
args=sys.argv[sys.argv.index('--')+1:]
output=Path(args[0])
variant=args[1] if len(args)>1 else None
if variant and variant not in ('A_Slab','B_Fin','C_Erratic'):
    raise ValueError(variant)
for part in ('FBX','Textures'): (output/part).mkdir(exist_ok=True,parents=True)
scene=bpy.context.scene
rock=next(o for o in scene.objects if o.type=='MESH' and 'job' in o)
if variant and rock.get("variant")!=variant: raise RuntimeError("Wrong selected blend")
src=rock.data
stone=src.materials[0]
while len(src.materials)>1:src.materials.pop(index=1)
for obj in list(scene.objects):
    if obj!=rock:bpy.data.objects.remove(obj,do_unlink=True)
def activate(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
activate(rock)
if not src.uv_layers:src.uv_layers.new(name="UV0")
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(69),island_margin=.0028,area_weight=.6,correct_aspect=True,scale_to_bounds=True)
bpy.ops.object.mode_set(mode='OBJECT')
print("GRANITE UVs ready",flush=True)
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.cycles.samples=2
try:
    cp=bpy.context.preferences.addons['cycles'].preferences
    cp.compute_device_type='OPTIX'
    cp.refresh_devices()
    for dev in cp.devices: dev.use=dev.type=='OPTIX'
    if any(dev.use for dev in cp.devices): scene.cycles.device='GPU'
except Exception: pass
scene.render.bake.margin=12
scene.render.bake.use_selected_to_active=False
scene.render.bake.use_clear=True
scene.render.bake.normal_space='TANGENT'
scene.render.bake.normal_g='NEG_Y'
tree=stone.node_tree
nodes=tree.nodes
links=tree.links
shader=nodes.get('Principled BSDF')
matout=nodes.get('Material Output')
emission=nodes.new("ShaderNodeEmission")
for suffix,pin in [('BC','Base Color'),('R','Roughness'),('N',None)]:
    name='T_HillsGraniteMV_'+((variant+'_' if variant else ''))+suffix
    path=output/'Textures'/(name+'.png')
    image=bpy.data.images.new(name,width=2048,height=2048,alpha=False)
    image.colorspace_settings.name='sRGB' if suffix=='BC' else 'Non-Color'
    image.filepath_raw=str(path)
    image.file_format='PNG'
    tex=nodes.new('ShaderNodeTexImage')
    tex.image=image
    for n in nodes:n.select=(n==tex)
    nodes.active=tex
    if pin:
        links.new(shader.inputs[pin].links[0].from_socket,emission.inputs[0])
        links.new(emission.outputs[0],matout.inputs[0])
    else:links.new(shader.outputs[0],matout.inputs[0])
    print("GRANITE baking",name,scene.cycles.device,flush=True)
    bpy.ops.object.bake(type='EMIT' if pin else 'NORMAL',margin=12,use_clear=True)
    image.save()
    nodes.remove(tex)
    bpy.data.images.remove(image)
nodes.remove(emission)
print('GRANITE maps complete',flush=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(output/((variant or 'Granite')+'_UV.blend')),compress=True)
