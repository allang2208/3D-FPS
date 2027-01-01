"""Export display copies from the saved master in a disposable Blender process."""
import bpy
import sys
from pathlib import Path
import argparse

ap=argparse.ArgumentParser()
ap.add_argument('--views',type=Path,required=True)
args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
out=Path(bpy.data.filepath).parent/'GLB'
out.mkdir(exist_ok=True)
scene=bpy.context.scene
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=96
scene.render.resolution_percentage=60
scene.render.filepath=str(args.views/'CS01_Preview.jpg')
scene.cycles.samples=96
prefs=bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type='OPTIX'
    prefs.refresh_devices()
    for device in prefs.devices:device.use=device.type=='OPTIX'
    if any(device.use for device in prefs.devices):scene.cycles.device='GPU'
    else:scene.cycles.device='CPU'
except Exception:
    scene.cycles.device='CPU'
bpy.ops.render.render(write_still=True)

# Direct image -> baseColor and scalar metallic/roughness are portable glTF.
# The fully procedural paper / metallic finish stays in the untouched master.
for mat in bpy.data.materials:
    if not mat.node_tree:continue
    nt=mat.node_tree
    ink=next((n.image for n in nt.nodes if n.type=='TEX_IMAGE' and n.image),None)
    if not any(n.type=='BSDF_PRINCIPLED' for n in nt.nodes):continue
    nt.nodes.clear()
    p=nt.nodes.new('ShaderNodeBsdfPrincipled')
    target=nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(p.outputs['BSDF'],target.inputs['Surface'])
    if ink:
        tex=nt.nodes.new('ShaderNodeTexImage');tex.image=ink
        nt.links.new(tex.outputs['Color'],p.inputs['Base Color'])
    else:
        p.inputs['Base Color'].default_value=mat.diffuse_color
    p.inputs['Metallic'].default_value=mat.metallic
    p.inputs['Roughness'].default_value=mat.roughness if mat.metallic else .76
for code in ['LP','PS','AP']:
    prefix='CS01_'+code
    bpy.ops.object.select_all(action='DESELECT')
    root=bpy.data.objects[prefix+' | WOLF']
    root.location=(0,0,0)
    root.rotation_euler=(0,0,0)
    bpy.context.view_layer.objects.active=root
    for obj in [root]+list(root.children_recursive):
        obj.select_set(True)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(out/(prefix+'.glb')),export_format='GLB',
        use_selection=True,export_texcoords=True,export_normals=True,export_yup=True,
        export_materials='EXPORT',export_apply=True,export_extras=True,
        export_cameras=False,export_lights=False,export_animations=False)
    print('CS01_EXPORTED',code,flush=True)
