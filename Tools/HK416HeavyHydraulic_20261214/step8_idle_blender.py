"""Blender 5.1 --background --python step8_idle_blender.py

Re-use V7 topology, UVs, baked textures and skeleton. The FBX is always exported
in bind pose. Editor-only shape keys are installed afterwards on the editable copy.
"""
import bpy
import json
import importlib.util
from mathutils import Vector
from mathutils.kdtree import KDTree
from pathlib import Path

def v7_recipe():
    path = Path(__file__).with_name("step1b_build_heavy_hydraulic_blender.py")
    spec = importlib.util.spec_from_file_location("hydraulic_v7", path)
    v7 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v7)
    return v7

v7 = v7_recipe()
OUT = v7.PROD if v7.SURFACE_V9 else v7.BASE / "V8_Idle_20261215"
BLEND = OUT / ("Blend/HK416_HeavyHydraulic_V9_Editable.blend" if v7.SURFACE_V9 else "Blend/HK416_HeavyHydraulic_V8_Editable.blend")
FBX = OUT / "Exports/SK_HK416_HeavyHydraulic_Manny.fbx"
for directory in (BLEND.parent, FBX.parent):
    directory.mkdir(parents=True, exist_ok=True)

# The A channel distinguishes rigid subgroups on the Pistons material only.
# G selects the upper row, B stays reserved for the original moving light rings.
# Index -> (alpha, fraction of the chrome shaft travel).
GROUPS = {1: (.25, .14), 2: (.50, -.22), 3: (1., .54)}

def part_locations(material):
    # Collect the exact vertices from the analytic source primitives rather than
    # a bounding-box selection, which would catch stationary plate and LED faces.
    make_tube = v7.add_cylinder_y
    points = []
    def remember(bm, cx, cz, a, b, *args, **kwargs):
        faces = make_tube(bm, cx, cz, a, b, *args, **kwargs)
        group = (1 if a == 101 else 2 if 227 <= a < 231 else 3 if 128 <= a < 168 else 0)
        if group:
            for v in {v for face, _ in faces for v in face.verts}:
                points.append((v.co.copy(), group if cz > v7.BORE_Z else -group))
        return faces
    v7.add_cylinder_y = remember
    try:
        proxy = v7.build_hydraulic_housing({"armor": material})
    finally:
        v7.add_cylinder_y = make_tube
    tmp = proxy.data
    bpy.data.objects.remove(proxy, do_unlink=True)
    if not tmp.users:
        bpy.data.meshes.remove(tmp)
    tree = KDTree(len(points))
    for idx,(pos, _) in enumerate(points):
        tree.insert(pos, idx)
    tree.balance()
    return tree, points

def assign_shells(housing, pistons):
    mesh = housing.data
    tree, points = part_locations(mesh.materials[0])
    tags = []
    for v in mesh.vertices:
        _, idx, dist = tree.find(v7.T_WORLD_TO_MM @ v.co)
        tags.append(points[idx][1] if dist < .025 else 0)
    moving_slot = len(mesh.materials)
    mesh.materials.append(pistons.data.materials[0])
    colors = mesh.color_attributes["Color"].data
    for face in mesh.polygons:
        groups = {tags[i] for i in face.vertices}
        if len(groups) != 1:
            raise RuntimeError("Non-rigid boundary in the V7 source; refusing to split a face")
        group = groups.pop()
        if not group:
            continue
        face.material_index = moving_slot
        for i in face.loop_indices:
            c = colors[i]
            c.color = (c.color[0],float(group > 0),0.,GROUPS[abs(group)][0])
    mesh.update()
    housing["UE_Motion"] = "Pistons A: .25 braid, .50 front collar, 1.0 sleeve pack. Armor retains V7 gauge."
    return tags

def export_rig():
    arm = bpy.data.objects["SK_M4_Infima"]
    keep = json.loads((v7.PROD / "blender_build_receipt.json").read_text(encoding="utf-8"))["exported"]
    bpy.ops.object.select_all(action="DESELECT")
    for name in keep + [arm.name]:
        o = bpy.data.objects[name]
        o.hide_viewport = False
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=str(FBX),use_selection=True,object_types={"ARMATURE","MESH"},
                             add_leaf_bones=False,bake_anim=False,mesh_smooth_type="FACE",
                             colors_type="SRGB",use_tspace=False)
    return keep

def bind_idle(housing, slider, tags):
    scene=bpy.context.scene
    scene["HH_Idle"] = 1.
    scene.id_properties_ui("HH_Idle").update(min=0.,max=1.,description="Idle blend. Set to zero for the parked pose")
    scene["HH_IdlePeriod"] = 1.56
    scene.id_properties_ui("HH_IdlePeriod").update(min=.55,max=4.,description="Seconds per unloaded idle cycle")
    scene["HH_StrokeMS"] = 1000.
    scene.id_properties_ui("HH_StrokeMS").update(min=0.,max=1000.,description="Time since shot. 0-200 impulse, 250-720 blend back to idle")
    housing.shape_key_add(name="Basis",from_mix=False)
    delta = v7.T_MM_TO_WORLD.to_3x3() @ Vector((0,-19.5,0))
    for upper, name in ((True,"HH Upper"),(False,"HH Lower")):
        sleeve = housing.shape_key_add(name=name+" sleeves",from_mix=False)
        for i,tag in enumerate(tags):
            if tag and (tag>0)==upper:
                sleeve.data[i].co = housing.data.vertices[i].co + delta * GROUPS[abs(tag)][1]
        # Drive both pieces with the same single normalized source, preserving
        # the original shot curve and adding a staggered rest cycle.
        primary = slider.data.shape_keys.key_blocks[name]
        underlying = next(fc for fc in slider.data.shape_keys.animation_data.drivers
                          if fc.data_path==primary.path_from_id("value"))
        # Keep the original curve on a scene property to keep each driver short.
        prop = "HH_FireUpper" if upper else "HH_FireLower"
        scene[prop] = 0.
        path = '["'+prop+'"]'
        raw = scene.driver_add(path).driver
        raw.type="SCRIPTED"
        def variable(driver, key, data_path):
            v=driver.variables.new()
            v.name=key
            v.type="SINGLE_PROP"
            v.targets[0].id_type="SCENE"
            v.targets[0].id=scene
            v.targets[0].data_path=data_path
        for var in underlying.driver.variables:
            variable(raw,var.name,var.targets[0].data_path)
        raw.expression=underlying.driver.expression
        phase = '0.' if upper else '.5'
        pulse='smoothstep(.06,.94,.5-.5*cos(6.2831853*((frame-1)*base*(1+.30*s/6+.18*h)/(fps*period)+'+phase+')))'
        for block in (primary,sleeve):
            drv=block.driver_add("value").driver
            drv.type="SCRIPTED"
            for old in list(drv.variables):
                drv.variables.remove(old)
            for key,source in (("s",'["HH_Stacks"]'),("h",'["HH_Heavy"]'),("t",'["HH_StrokeMS"]'),
                              ("amt",'["HH_Idle"]'),("period",'["HH_IdlePeriod"]'),("fire",path),
                              ("base","render.fps_base"),("fps","render.fps")):
                variable(drv,key,source)
            drv.expression='min(1,fire+amt*smoothstep(250,720,t)*(7.2+3.6*s/6)/19.5*'+pulse+')'

bpy.ops.wm.open_mainfile(filepath=str(v7.EDITABLE_BLEND))
bpy.context.preferences.filepaths.save_version=0
housing=bpy.data.objects["HH_HydraulicHousing"]
slider=bpy.data.objects["HH_HydraulicPistons"]
tags=assign_shells(housing,slider)
exported=export_rig()
bind_idle(housing,slider,tags)
# Relative links point back to the common V7 atlas from the new master.
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),relative_remap=True)
receipt={"source":str(v7.EDITABLE_BLEND),"blend":str(BLEND),"fbx":str(FBX),"exported":exported,
         "travel":GROUPS,"tagged_vertices":{i:tags.count(i) for i in (-3,-2,-1,1,2,3)}}
(OUT/("idle_build_receipt.json" if v7.SURFACE_V9 else "blender_build_receipt.json")).write_text(json.dumps(receipt,indent=2),encoding="utf-8")
print("HH_IDLE_SAVED",BLEND,receipt["tagged_vertices"],flush=True)
