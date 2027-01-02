"""Blender 5.1 offline export. Only use the staged authoring files beside this script."""
import bpy, json, runpy, sys
from pathlib import Path
from mathutils import Vector

root = Path(__file__).resolve().parent
author = root/'SourceAssets'
v3 = author/'CastingStation20260926/AnvilReferenceV3/Authored'
v5 = author/'CastingStationRealism20260927'
mode = sys.argv[-1]

# The accepted V3 master already contains the solved boolean body, forged lugs,
# baked split normals and wear colours. Do not regenerate booleans with a newer solver.
def export_anvil():
    bpy.ops.wm.open_mainfile(filepath=str(v3/'CastingStation_AnvilReference_Source.blend'))
    scene = bpy.context.scene
    parts = [o for o in scene.objects if o.type == 'MESH' and o.name.startswith('Anvil V3 ')]
    print('V3 components', [o.name for o in parts], flush=True)
    body, = [o for o in parts if 'single forged solid' in o.name]
    if len(parts) != 5: raise ValueError('Unexpected V3 part count')
    bpy.ops.object.select_all(action='DESELECT')
    for ob in parts: ob.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    ob = bpy.context.object
    ob.name='SM_CastingAnvil'
    pivot = json.loads((v3/'manifest.json').read_bytes())['assets'][ob.name]['pivot_ue_cm']
    if pivot != [27,22,62]: raise ValueError(pivot)
    scene.cursor.location=Vector((pivot[0]*.01,-pivot[1]*.01,pivot[2]*.01))
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    ob.location=(0,0,0)
    tri=ob.modifiers.new('Export triangles','TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=tri.name)
    bpy.ops.export_scene.fbx(filepath=str(v3/'SM_CastingAnvil.fbx'),use_selection=True,
        object_types={'MESH'},apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        axis_forward='-Y',axis_up='Z',use_mesh_modifiers=True,mesh_smooth_type='FACE',
        use_tspace=True,colors_type='LINEAR',add_leaf_bones=False,bake_anim=False)

if mode=='STATION': export_anvil()
if mode=='MOTION':
    runpy.run_path(str(root/'Tools/Forging/author_quench_motion.py'),run_name='__main__')
elif mode in ('STATION','QUENCH'):
    runpy.run_path(str(v5/'author_geometry.py'),run_name='__main__')
else: raise ValueError(mode)
