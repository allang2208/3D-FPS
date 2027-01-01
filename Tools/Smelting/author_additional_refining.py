"""Blender 5.1. Reuse the approved ingot studio for inventory and the two-metal upgrade."""
import math
from pathlib import Path
import shutil
import sys
import bpy

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import render_unified_ingot_icons_v2 as studio

out = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items/AdditionalRefining_20261231")
out.mkdir(parents=True, exist_ok=True)
studio.clear_scene()
scene = bpy.context.scene
studio.configure_cycles(scene, samples=64)
studio.setup_bullion_studio(scene)
bars = []
for item, style, stops, dark, metal, rough, cast, brush in [
    ("leadIngot", "recess_plain", ["40485e", "747f99", "9ba9bd"], "272938", .72, (.47,.66), .00086, .00012),
    ("tungstenIngot", "double_groove", ["242423", "4c4d4b", "8c8e8e"], "101211", .94, (.24,.39), .00028, .00025),
]:
    obj = studio.build_ingot_mesh(item, style)
    spec = dict(albedo_stops=list(zip((.20,.52,.84),stops)), crevice_hex=dark,
                ao_strength=.76, metallic=metal, rough_min=rough[0], rough_max=rough[1],
                cast_bump=cast, brush_bump=brush)
    obj.data.materials.append(studio.build_metal_material("Cast_"+item, spec))
    bpy.context.view_layer.update()
    studio.render_topdown_icon(obj, out / (item+".png"))
    bars.append(obj)

# A pair of crossed bars on a third billet. The final square brush has transparent padding.
bpy.ops.object.select_all(action="DESELECT")
for base, x, y, z, angle in [(bars[1],0,.046,0,15),(bars[1],.026,-.047,0,15),(bars[0],0,0,.050,-37)]:
    copy = base.copy()
    copy.data = base.data.copy()
    bpy.context.collection.objects.link(copy)
    copy.location = (x,y,z)
    copy.rotation_euler.z = math.radians(angle)
    copy.hide_render = False
    copy.select_set(True)
    bpy.context.view_layer.objects.active = copy
bpy.ops.object.join()
stack = bpy.context.object
stack.name = "AdditionalRefining"
bpy.context.view_layer.update()
studio.render_topdown_icon(stack, out/"sulfurmine_metals.png",256,256,-80,40,.89)
for index,obj in enumerate(bars):
    obj.location.y = .25 + .13*index
    obj.hide_render = False
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/"AdditionalRefining.blend"),compress=True)
for name in ["leadIngot.png","tungstenIngot.png","sulfurmine_metals.png"]:
    target = "ColdSteelUI/OutpostUpgrades" if name.startswith("sulfurmine") else "ColdSteelData/Icons"
    shutil.copyfile(out/name,root/"Content"/target/name)
