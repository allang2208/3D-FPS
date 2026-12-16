"""Render the selected production book for the shared equipment/inventory icon.

Blender background entry. Reads the catalog's display orientation and footprint;
saves an independent author scene and the actual transparent catalog PNG.
Does not export or modify the held mesh, grip, animation, or UE assets.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

OUT,REVIEW = map(Path,sys.argv[sys.argv.index('--')+1:][:2])
REVIEW.mkdir(parents=True,exist_ok=True)
PROJECT = Path(__file__).resolve().parents[3]
SOURCE = PROJECT/'SourceAssets/SpellbookEvildeer20261009'
DEFINITION = 'ue_alchemy_spellbook'
FILL = 0.91
catalog = json.loads((PROJECT / 'Content/ColdSteelData/items.json').read_text(encoding='utf-8-sig'))
item = catalog[DEFINITION]
width, height = round(320 * item['grid_w'] / item['grid_h']), 320


bpy.ops.wm.open_mainfile(filepath=str(SOURCE / 'Spellbook_Alchemy.blend'))
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
book = bpy.data.objects['SM_Spellbook_Alchemy_Closed']
for obj in list(bpy.data.objects):
    if obj != book:
        bpy.data.objects.remove(obj, do_unlink=True)
for collection in bpy.data.collections:
    collection.hide_render = False
    collection.hide_viewport = False
book.hide_render = False
book.hide_viewport = False
book.hide_set(False)
book.data = book.data.copy()
book.data.transform(Matrix.Scale(0.01, 4))
book.matrix_world = Matrix.Identity(4)
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

# UE FRotator: yaw about +Z, pitch about -Y, roll about -X.
# Capture looks along UE +X with screen right +Y and up +Z.
pitch, yaw, roll = [math.radians(item[key]) for key in ('ue_icon_pitch', 'ue_icon_yaw', 'ue_icon_roll')]
orient = (Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(-pitch, 3, 'Y')
          @ Matrix.Rotation(-roll, 3, 'X'))
ue_to_blender = Matrix.Diagonal(Vector((1, -1, 1)))
right = ue_to_blender @ (orient.transposed() @ Vector((0, 1, 0)))
up = ue_to_blender @ (orient.transposed() @ Vector((0, 0, 1)))
normal = right.cross(up).normalized()
points = [book.matrix_world @ vertex.co for vertex in book.data.vertices]
xs = [point.dot(right) for point in points]
ys = [point.dot(up) for point in points]
zs = [point.dot(normal) for point in points]
center = (right * ((min(xs) + max(xs)) / 2) + up * ((min(ys) + max(ys)) / 2)
          + normal * ((min(zs) + max(zs)) / 2))
span_x, span_y = max(xs) - min(xs), max(ys) - min(ys)
camera_data = bpy.data.cameras.new('BookIconCamera')
camera_data.type = 'ORTHO'
camera_data.ortho_scale = max(span_y, span_x * height / width) / FILL
camera_data.clip_start, camera_data.clip_end = 0.01, 10
camera = bpy.data.objects.new('BookIconCamera', camera_data)
scene.collection.objects.link(camera)
camera.location = center + normal * 0.8
camera.rotation_euler = Matrix((right, up, normal)).transposed().to_euler()
scene.camera = camera

for name, offset, power, size in (
    ('Key', (-0.38, 0.42, 0.58), 35, 0.5),
    ('Fill', (0.4, 0.08, 0.45), 12, 0.45),
    ('TopRim', (0.05, 0.45, -0.1), 18, 0.3),
):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy, data.shape, data.size = power, 'DISK', size
    light = bpy.data.objects.new(name, data)
    scene.collection.objects.link(light)
    light.location = center + right * offset[0] + up * offset[1] + normal * offset[2]
    light.rotation_euler = (center - light.location).to_track_quat('-Z', 'Y').to_euler()

scene.world = bpy.data.worlds.new('BookIconStudio')
scene.world.use_nodes = True
scene.world.node_tree.nodes.clear()
background = scene.world.node_tree.nodes.new('ShaderNodeBackground')
world_output = scene.world.node_tree.nodes.new('ShaderNodeOutputWorld')
scene.world.node_tree.links.new(background.outputs['Background'], world_output.inputs['Surface'])
background.inputs['Color'].default_value = (0.3, 0.32, 0.4, 1)
background.inputs['Strength'].default_value = 0.25
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 128
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = width, height
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '8'
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.view_settings.exposure = -0.5

# Feed only the turned margins into the source material. The untouched centre still
# evaluates exactly the original four maps, including the artist's gold leaf and lettering.
mat=book.data.materials[0]
tree=mat.node_tree
bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
def node(kind,x,y):
    n=tree.nodes.new('ShaderNode'+kind)
    n.location=x,y
    return n
def assign(dest,src):
    if isinstance(src,bpy.types.NodeSocket):
        tree.links.new(src,dest)
    else:
        dest.default_value=src
def mathop(op,a,b,x,y):
    n=node('Math',x,y)
    n.operation=op
    n.use_clamp=True
    assign(n.inputs[0],a);assign(n.inputs[1],b)
    return n.outputs[0]
def sample(key,y):
    n=node('TexImage',-1360,y)
    n.image=bpy.data.images.load(str(OUT/('T_AlchemyEdge_'+key+'.png')))
    n.image.alpha_mode='CHANNEL_PACKED'
    n.image.colorspace_settings.name='sRGB' if key=='Border' else 'Non-Color'
    return n
border=sample('Border',630)
ridge=sample('N',-500)
mask=mathop('SUBTRACT',border.outputs[1],1/255,-1020,450)
separate=node('SeparateColor',-1020,160)
assign(separate.inputs[0],border.outputs[0])
metal=mathop('MULTIPLY',separate.outputs[0],1.96,-800,100)
rough=mathop('SUBTRACT',.65,mathop('MULTIPLY',metal,.335,-796,-108),-561,-98)
n=node('NormalMap',-992,-500)
assign(n.inputs['Color'],ridge.outputs[0])
for i,(socket,over) in enumerate([('Base Color',border.outputs[0]),('Metallic',metal),('Roughness',rough),('Normal',n.outputs[0])]):
    inp=bs.inputs[socket]
    orig=inp.links[0].from_socket
    mix=node('MixRGB',-310,560-i*280)
    mix.blend_type='MIX'
    assign(mix.inputs[0],mask)
    assign(mix.inputs[1],orig)
    assign(mix.inputs[2],over)
    assign(inp,mix.outputs[0])
mat.name='M_AlchemyEdge'
bpy.ops.file.pack_all()
scene.render.filepath=str(OUT/'ue_alchemy_spellbook.png')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Binding_Icon.blend'),compress=True)
bpy.ops.render.render(write_still=True)
scene.render.resolution_x=scene.render.resolution_y=1200
scene.render.filepath=str(REVIEW/'Elemental_Alchemy.png')
scene.cycles.samples=64
bpy.ops.render.render(write_still=True)
