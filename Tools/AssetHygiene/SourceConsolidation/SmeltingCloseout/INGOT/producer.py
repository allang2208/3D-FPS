"""Runs only from a staged copy, with no formal outputs or package references in the job."""
from pathlib import Path
import sys, json
import bpy

box = Path(__file__).resolve().parent
out = box / 'Export'
out.mkdir()
if not bpy.app.background or Path.cwd() != box:
    raise RuntimeError("Use rebuild.py")

# Substitute the one path assignment before compiling the approved generator.
recipe = (box / 'build_ingot_blender.py').read_text(encoding='utf-8-sig')
setting = r'OUT = r"D:\FPS3D\FPSGAME\Saved\IngotPipeline"'
if recipe.count(setting) != 1:
    raise ValueError('Unexpected generator')
recipe = recipe.replace(setting, 'OUT = "Export"')
if any(p in recipe for p in ('D:\\', 'F:\\', 'Y:\\')):
    raise ValueError('External root')
exec(compile(recipe, 'build_ingot_blender.py', 'exec'), {'__name__':'__main__'})
bpy.ops.object.convert(target='MESH')
lib = box/'tmp'/'ingot.blend'
bpy.data.libraries.write(str(lib), {bpy.data.objects['SM_Ingot']}, compress=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(str(lib), link=False) as (_, target):
    target.objects = ['SM_Ingot']
bpy.context.scene.collection.objects.link(target.objects[0])
bpy.context.preferences.filepaths.file_preview_type = 'NONE'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'SM_Ingot.blend'), compress=True)

def open_master(name):
    bpy.ops.wm.open_mainfile(filepath=str(box / (name+'.blend')), load_ui=False, use_scripts=False)
    if list(bpy.data.libraries) or any(im.source=='FILE' and not im.packed_file for im in bpy.data.images):
        raise ValueError('unpacked dependencies')

open_master('Export/SM_Ingot')
if len(bpy.context.scene.objects['SM_Ingot'].data.vertices) != 68:
    raise ValueError("Common ingot")
for metal in ['Platinum', 'Steel']:
    name = 'SM_Ingot_' + metal
    open_master(name)
    bpy.ops.object.select_all(action='DESELECT')
    obj = bpy.data.objects[name]
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,object_types={'MESH'},apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False)

open_master("UnifiedIngotIcons_Master")
icons = {}
for item in ('ironIngot','copperIngot','silverIngot','platinumIngot','goldIngot','steelIngot'):
    obj=bpy.data.objects['SM_Icon_'+item]
    material,=obj.data.materials
    if material.name!='Mat_Icon_'+item or not material.node_tree or not len(obj.data.vertices):
        raise ValueError(item)
    icons[item]=dict(object=obj.name,material=material.name,vertices=len(obj.data.vertices),faces=len(obj.data.polygons))
with (box/'built.json').open('x', encoding='utf8') as file:
    json.dump(dict(blender=bpy.app.version_string,iconObjects=icons),file,indent=2)
