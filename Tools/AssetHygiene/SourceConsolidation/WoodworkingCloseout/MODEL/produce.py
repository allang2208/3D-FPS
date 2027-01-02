"""Blender 5.1: evaluate the two approved crystal bench objects in a fresh stage."""
import bpy
import json
from pathlib import Path
from mathutils import Vector

base = Path(__file__).resolve().parent
data = json.loads((base / 'collision.json').read_bytes())
bpy.ops.wm.open_mainfile(filepath=str(base / 'WoodworkingCrystalBench.blend'), use_scripts=False, load_ui=False)
scene = bpy.context.scene
if bpy.data.libraries:
    raise RuntimeError('Master has unresolved library dependencies')
if len(data['boxes']) != 27 or data['pivot'] != [86.5, 0, 88.8]:
    raise ValueError('Collision or saw datum changed')
scene.render.filepath = str(base)
def select(parts):
    bpy.ops.object.select_all(action='DESELECT')
    for part in parts:
        part.hide_set(False)
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]

def hull(name, box, index):
    lo, hi = Vector(box['min']), Vector(box['max'])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(lo+hi)*.5)
    ob = bpy.context.object
    ob.name = f'UCX_{name}_{index:02}'
    ob.dimensions = [max(.003,b-a) for a,b in zip(lo,hi)]
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return ob

products = {}
for name in ('SM_WoodworkingBench', 'SM_WoodworkingBenchBody'):
    master = bpy.data.objects[name]
    colliders = [hull(name, box, index) for index,box in enumerate(data['boxes'])]
    levels = []
    for level, ratio in enumerate((1., .55, .24)):
        part = master
        if level:
            part = master.copy()
            part.data = master.data.copy()
            scene.collection.objects.link(part)
            select([part])
            dec = part.modifiers.new('Distance only','DECIMATE')
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            dec.delimit = {'MATERIAL','UV','NORMAL'}
            bpy.ops.object.modifier_apply(modifier=dec.name)
        select([part]+([] if level else colliders))
        target = base / f'{name}_LOD{level}.fbx'
        bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},
            axis_forward='-Y',axis_up='Z',global_scale=1,apply_unit_scale=True,
            apply_scale_options='FBX_SCALE_NONE',use_mesh_modifiers=True,mesh_smooth_type='FACE',
            use_tspace=True,use_triangles=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
        part.data.calc_loop_triangles()
        levels.append(dict(file=target.name,triangles=len(part.data.loop_triangles),
                           slots=[m.name for m in part.data.materials],vertices=len(part.data.vertices)))
        if level:
            bpy.data.objects.remove(part,do_unlink=True)
    for box in colliders:
        bpy.data.objects.remove(box,do_unlink=True)
    products[name] = levels
with (base/'export.json').open('x',encoding='utf8') as handle:
    json.dump(dict(products=products,pivot=data['pivot'],boxes=len(data['boxes']),
                   blender=bpy.app.version_string,units=scene.unit_settings.scale_length),handle,indent=2)
