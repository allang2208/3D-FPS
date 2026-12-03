"""Render the actual R6 game mesh, then frame it for the gunsmith.

Run with Python/Pillow: build_icon.py path/to/blender.exe path/to/Exterior.glb
"""
from pathlib import Path
import sys


def render(mesh, output):
    import bpy
    import math
    from mathutils import Quaternion, Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(mesh))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 2
    scene.render.resolution_x = 1450
    scene.render.resolution_y = 700
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("Softbox ambient")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.58,.58,.58,1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = .62
    points = [obj.matrix_world @ Vector(p) for obj in scene.objects if obj.type=="MESH"
              for p in obj.bound_box]
    center = Vector([(min(p[i] for p in points) + max(p[i] for p in points))*.5
                     for i in range(3)])
    camera_data = bpy.data.cameras.new("Cosmetic thumbnail")
    camera = bpy.data.objects.new(camera_data.name,camera_data)
    scene.collection.objects.link(camera)
    camera.location = center + Vector((1.8,.36,.72))
    camera.rotation_mode = "QUATERNION"
    view = (center-camera.location).to_track_quat("-Z","Y")
    camera.rotation_quaternion = view @ Quaternion((0,0,1),math.radians(-7))
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = .79
    scene.camera = camera

    for i,(offset,energy,size) in enumerate((
        ((.55,-.5,.86),24,.65), ((.8,.35,.20),15,.42), ((-.2,.2,.87),34,.56),
    )):
        lamp = bpy.data.lights.new(f"Card {i}","AREA")
        lamp.energy = energy
        lamp.shape = "DISK"
        lamp.size = size
        light = bpy.data.objects.new(lamp.name,lamp)
        scene.collection.objects.link(light)
        light.location = center+Vector(offset)
        light.rotation_euler = (center-light.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


def build(blender, mesh, dest=None):
    import subprocess
    import tempfile
    from PIL import Image, ImageFilter, ImageOps

    project = Path(__file__).resolve().parents[4]
    template = project/"SourceAssets/KukriRefinement20261027/StandardEmptyFrame.png"
    dest = Path(dest) if dest is not None else project/"Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms"
    filename = "ue_akm_receiver_iron_sturgeon_red_ridge.png"
    with tempfile.TemporaryDirectory(prefix="AKMRedRidgeIcon-") as temp:
        subject = Path(temp)/"model.png"
        subprocess.run([str(blender),"-b","--factory-startup","-t","4","--python-exit-code","1",
                        "--python",__file__,"--",str(mesh),str(subject)],check=True)
        part = Image.open(subject).convert("RGBA")
        part = part.crop(part.getchannel("A").getbbox())
        frame = Image.open(template).convert("RGBA")
        frame_alpha = frame.getchannel("A")
        frame = ImageOps.grayscale(frame).convert("RGBA")
        frame.putalpha(frame_alpha)
        part.thumbnail((int(frame.width*.735), int(frame.height*.5)), Image.Resampling.LANCZOS)
        alpha = part.getchannel("A")
        # The existing UI uses neutral grayscale. Lift red lacquer midtones so that
        # the six-sided centrepiece reads separately from its dark woven surround.
        luminance = part.convert("RGB").convert("L",matrix=(.57,.33,.10,0))
        luminance = luminance.point(lambda value: round(246*(value/255)**.77 + 7))
        part = luminance.convert("RGBA")
        part.putalpha(alpha)
        x,y = (frame.width-part.width)//2, (frame.height-part.height)//2
        shadow = Image.new("RGBA",frame.size)
        shadow.paste((0,0,0,152),(x+3,y+8,x+3+part.width,y+8+part.height),alpha)
        frame = Image.alpha_composite(frame,shadow.filter(ImageFilter.GaussianBlur(6)))
        frame.alpha_composite(part,(x,y))
        frame.save(dest/filename)
        print(dest/filename)


if __name__ == "__main__":
    if "--" in sys.argv:
        source, out = sys.argv[sys.argv.index("--")+1:]
        render(Path(source),Path(out))
    else:
        build(Path(sys.argv[1]),Path(sys.argv[2]))
