"""Produce the shared V5 attachment icon source, not a gameplay/acceptance render."""
import bpy
from pathlib import Path
from mathutils import Vector

P = Path(__file__).resolve().parents[3]
O = P / 'SourceAssets/LegendaryStock20261006/RefinementV5'
O.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(P / 'SourceAssets/LegendaryStock20261006/Model/TacticalStock_Editable.blend'))
for mat in bpy.data.materials:
    if not mat.use_nodes:
        continue
    bs = mat.node_tree.nodes.get('Principled BSDF')
    if bs:
        c = bs.inputs['Base Color'].default_value
        g = .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
        # Readable monochrome hierarchy for small inventory cards:
        # bright satin steel hardware, warm light-gray bronze skeleton truss,
        # medium-dark anodized tube/housing, deep matte obsidian cheek riser & buttpad.
        if mat.name == 'Stock_Steel':
            g = 0.72
        elif mat.name == 'Stock_Champagne':
            g = 0.44
        elif mat.name == 'Stock_Graphite':
            g = 0.14
        elif mat.name == 'Stock_RedInset':
            g = 0.10
        if bs.inputs['Base Color'].is_linked:
            old = bs.inputs['Base Color'].links[0].from_socket
            gray = mat.node_tree.nodes.new('ShaderNodeRGBToBW')
            mat.node_tree.links.new(old, gray.inputs['Color'])
            mat.node_tree.links.new(gray.outputs['Val'], bs.inputs['Base Color'])
        else:
            bs.inputs['Base Color'].default_value = (g, g, g, 1)
        bs.inputs['Emission Strength'].default_value = 0

import json
scale = float(json.loads((P / 'SourceAssets/LegendaryStock20261006/authoring.json').read_text(encoding='utf-8')).get('uniform_scale', 1.0))
target = Vector((-.136 * scale, 0, -.003 + (-.035 + .003) * scale))


def look(ob):
    ob.rotation_euler = (target - ob.location).to_track_quat('-Z', 'Y').to_euler()


bpy.ops.object.camera_add(location=(-.136 * scale, .85, -.003 + (-.028 + .003) * scale))
cam = bpy.context.object
look(cam)
cam.data.type = 'ORTHO'
cam.data.ortho_scale = .350 * scale
bpy.context.scene.camera = cam

for position, power, size in [
    ((.14, .38, .48), 8.5, .45),
    ((-.42, .32, .22), 5.5, .40),
    ((-.15, -.25, .40), 4.5, .40),
    ((-.12, .34, -.28), 2.5, .52),
]:
    bpy.ops.object.light_add(type='AREA', location=position)
    lamp = bpy.context.object
    lamp.data.energy = power
    lamp.data.shape = 'DISK'
    lamp.data.size = size
    look(lamp)

s = bpy.context.scene
s.render.engine = 'CYCLES'
s.cycles.device = 'CPU'
s.cycles.samples = 56
s.cycles.use_denoising = True
s.render.resolution_x = 1024
s.render.resolution_y = 1024
s.render.resolution_percentage = 100
s.render.film_transparent = True
s.world = bpy.data.worlds.new('Attachment icon studio')
s.world.color = (.30, .30, .30)
s.view_settings.view_transform = 'AgX'
s.view_settings.look = 'AgX - Medium High Contrast'
s.render.image_settings.file_format = 'PNG'
s.render.image_settings.color_mode = 'RGBA'
s.render.filepath = str(O / 'tactical-stock-icon-source.png')
bpy.ops.render.render(write_still=True)
print('TACTICAL_STOCK_ICON_SOURCE ' + s.render.filepath, flush=True)
