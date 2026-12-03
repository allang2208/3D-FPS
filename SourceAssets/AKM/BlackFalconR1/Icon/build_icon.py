"""Produce the Black Falcon gunsmith card from the game mesh and its PBR maps."""
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[4]
SOURCE = (PROJECT / "Content").resolve().parent / "ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R1"
MASTER = SOURCE / "Icon/BlackFalcon_IconSource.png"
ICON = PROJECT / "Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_akm_receiver_black_falcon_chassis.png"


def render(mesh=None, master=MASTER):
    import bpy
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh=mesh or SOURCE / "Models/SM_AKM_BlackFalcon_Exterior.glb"
    bpy.ops.import_scene.gltf(filepath=str(mesh))
    scene = bpy.context.scene
    points = [o.matrix_world @ Vector(corner) for o in scene.objects if o.type == "MESH" for corner in o.bound_box]
    low = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    center, size = (low + high) * .5, max(high - low)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x,scene.render.resolution_y = 1480,680
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    world = scene.world = bpy.data.worlds.new("Studio fill")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.63,.67,.72,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .48
    camera = bpy.data.objects.new("Gunsmith card",bpy.data.cameras.new("Gunsmith card"))
    scene.collection.objects.link(camera)
    camera.location = center + size * Vector((2.1,.17,.72))
    camera.rotation_mode = "QUATERNION"
    camera.rotation_quaternion = (center-camera.location).to_track_quat("-Z","Y")
    projected = [camera.rotation_quaternion.inverted() @ (p-center) for p in points]
    width,height = (max(p[i] for p in projected)-min(p[i] for p in projected) for i in (0,1))
    mid = Vector(tuple((max(p[i] for p in projected)+min(p[i] for p in projected))*.5 for i in (0,1))+(0,))
    camera.location += camera.rotation_quaternion @ mid
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = max(width, height*scene.render.resolution_x/scene.render.resolution_y)*1.07
    camera.data.clip_start = size*.002
    camera.data.clip_end = size*20
    scene.camera = camera
    for name,offset,intensity,span in (
        ("Overhead strip",(.8,-.55,1.3),125.,1.15),
        ("Side fill",(1.25,.58,.3),44.,.85),
        ("Edge strip",(-.9,.1,.83),150.,.85)):
        area = bpy.data.lights.new(name,"AREA")
        area.shape = "RECTANGLE"
        area.size,area.size_y = span*size,.48*span*size
        area.energy = intensity*size*size
        lamp = bpy.data.objects.new(name,area)
        scene.collection.objects.link(lamp)
        lamp.location = center+size*Vector(offset)
        lamp.rotation_euler = (center-lamp.location).to_track_quat("-Z","Y").to_euler()
    master.parent.mkdir(parents=True,exist_ok=True)
    scene.render.filepath = str(master)
    bpy.ops.render.render(write_still=True)


def frame(master=MASTER, icon=ICON):
    from PIL import Image, ImageFilter, ImageOps
    with Image.open(PROJECT / "SourceAssets/KukriRefinement20261027/StandardEmptyFrame.png") as original:
        card = original.convert("RGBA")
    border = ImageOps.grayscale(card).convert("RGBA")
    border.putalpha(card.getchannel("A"))
    with Image.open(master) as original:
        item = original.convert("RGBA")
    item = item.crop(item.getchannel("A").getbbox())
    item.thumbnail((int(card.width*.75),int(card.height*.49)),Image.Resampling.LANCZOS)
    alpha = item.getchannel("A")
    item = ImageOps.grayscale(item).point(lambda v:round(242*(v/255)**.83+8)).convert("RGBA")
    item.putalpha(alpha)
    x,y = (card.width-item.width)//2,(card.height-item.height)//2
    shadow = Image.new("RGBA",card.size)
    shadow.paste((0,0,0,144),(x+3,y+7,x+3+item.width,y+7+item.height),alpha)
    border.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(5)))
    border.alpha_composite(item,(x,y))
    icon.parent.mkdir(parents=True,exist_ok=True)
    pending = icon.with_suffix(".pending.png")
    border.save(pending)
    pending.replace(icon)


if __name__ == "__main__":
    if "--render" in sys.argv:
        values=sys.argv[sys.argv.index("--render")+1:]
        render(*(Path(v) for v in values))
    else:
        frame(*(Path(v) for v in sys.argv[1:]))
