"""Optional Blender export for the axe and pickaxe into a new Work subdirectory."""
import bpy
import math
import os

from mathutils import Vector, Matrix

from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[3]
if '--' not in sys.argv: raise ValueError('Supply a new Work subdirectory after --')
HERE = Path(sys.argv[sys.argv.index('--') + 1]).absolute()
if HERE.resolve()!=HERE or not HERE.is_relative_to(ROOT / 'Work'): raise ValueError('Use an unlinked Work subdirectory')
HERE.mkdir(exist_ok=False)

SOURCES = {
    'axe': (str(ROOT / 'SourceAssets/BattleAxeReplace20260919/Fitted/BattleAxe_32000.fbx'), 0),
    'pickaxe': (str(ROOT / 'SourceAssets/RusticPickaxe20260919/Export/RusticPickaxe_World.fbx'), 0),
}


TEXTURES = {
    'axe': str(ROOT / 'SourceAssets/BattleAxeReplace20260919/Input/Meshy_AI_Weathered_Battle_Axe_0918025738_texture_fbx/Meshy_AI_Weathered_Battle_Axe_0918025738_texture.png'),
    'pickaxe': str(ROOT / 'SourceAssets/RusticPickaxe20260919/Textures/BaseColor.jpg'),
}


def render_icon(name, fbx):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=fbx)
    meshes = [o for o in scene.objects if o.type == 'MESH']
    # keep only the tool mesh: the largest mesh (arms have many parts)
    tool = max(meshes, key=lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons))
    for o in meshes:
        if o is not tool:
            bpy.data.objects.remove(o, do_unlink=True)
    for o in list(scene.objects):
        if o.type == 'ARMATURE':
            bpy.data.objects.remove(o, do_unlink=True)
    tool.data.transform(tool.matrix_world)
    tool.matrix_world = Matrix.Identity(4)
    # The FBX textures are path-stripped; bind the real base-color map so the
    # icon does not render magenta.
    material = bpy.data.materials.new('IconMat')
    material.use_nodes = True
    nodes = material.node_tree.nodes
    texnode = nodes.new('ShaderNodeTexImage')
    texnode.image = bpy.data.images.load(TEXTURES[name], check_existing=False)
    texnode.image.colorspace_settings.name = 'sRGB'
    links = material.node_tree.links
    links.new(texnode.outputs['Color'], nodes['Principled BSDF'].inputs['Base Color'])
    if tool.data.materials:
        tool.data.materials.clear()
    tool.data.materials.append(material)
    tool.data.uv_layers.new(name='UVMap') if not tool.data.uv_layers else None
    pts = [v.co for v in tool.data.vertices]
    low = Vector([min(p[i] for p in pts) for i in range(3)])
    high = Vector([max(p[i] for p in pts) for i in range(3)])
    dims = high - low
    center = (low + high) * .5
    tool.data.transform(Matrix.Translation(-center))
    # Upright: longest axis to +Z.
    axis_map = {'x': ('y', 'z'), 'y': ('x', 'z'), 'z': ('x', 'y')}
    long_axis = max(range(3), key=lambda i: dims[i])
    if long_axis != 2:  # rotate to bring long axis to Z
        # rotate -90 about the perpendicular axis
        if long_axis == 0:  # X is long: rotate Y by -90 => +X becomes +Z
            tool.data.transform(Matrix.Rotation(math.radians(-90), 4, 'Y'))
        else:  # Y is long: rotate X by +90 => +Y becomes +Z
            tool.data.transform(Matrix.Rotation(math.radians(90), 4, 'X'))
    # Flat tools (shovel blade, spade) end up edge-on after the upright rotation:
    # their sheet plane still contains the old long axis. Spin about Z until the
    # projected X extent is widest - that is the sheet facing the camera.
    from mathutils import Euler
    base = [v.co.copy() for v in tool.data.vertices]

    def xz_extent(angle):
        rot = Matrix.Rotation(math.radians(angle), 4, 'Z')
        xs = [(rot @ p).x for p in base]
        return max(xs) - min(xs)
    best_angle = max((0, 90, 180, 270), key=xz_extent)
    if best_angle:
        tool.data.transform(Matrix.Rotation(math.radians(best_angle), 4, 'Z'))
    pts = [v.co for v in tool.data.vertices]
    low = Vector([min(p[i] for p in pts) for i in range(3)])
    high = Vector([max(p[i] for p in pts) for i in range(3)])
    height = max(p.z for p in pts) - min(p.z for p in pts)
    depth = max(max(abs(p.x) for p in pts), max(abs(p.y) for p in pts))
    # camera: orthographic, front view (looking -Y at the XY plane)
    cam_data = bpy.data.cameras.new('IconCam')
    cam_data.type = 'ORTHO'
    # fit: ortho scale covers the projected extent; leave ~9% margin (91% fill)
    pts2 = [(p.x, p.z) for p in pts]
    xs = [p[0] for p in pts2]; zs = [p[1] for p in pts2]
    extent = max(max(xs) - min(xs), max(zs) - min(zs))
    cam_data.ortho_scale = extent / .91
    cam = bpy.data.objects.new('IconCam', cam_data)
    scene.collection.objects.link(cam)
    cam.location = Vector((0., -(depth * 3 + 1.), 0.))
    cam.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = cam
    # light: two-area setup for even icon lighting
    for i, loc in enumerate(((2, -1, 2), (-2, -1, 2), (0, -2, 1))):
        ld = bpy.data.lights.new('L%d' % i, 'AREA')
        ld.size = 5
        ld.energy = 120 if i == 0 else 60
        light = bpy.data.objects.new('L%d' % i, ld)
        scene.collection.objects.link(light)
        light.location = Vector(loc)
        direction = Vector((0, 0, 0)) - Vector(loc)
        light.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 64
    scene.view_settings.view_transform = 'Standard'
    scene.render.film_transparent = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    path = os.path.join(HERE, 'icon_' + name + '_raw.png')
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print('ICON_RAW', name, path, flush=True)


for name, (fbx, _) in SOURCES.items():
    assert os.path.exists(fbx), 'missing source: ' + fbx
    render_icon(name, fbx)
print('ICONS_DONE', flush=True)
