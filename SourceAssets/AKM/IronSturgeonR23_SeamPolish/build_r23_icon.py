"""Generate the updated Fire Lance (R23) FramedFirearms gunsmith icon from AKM_RedRidge_R23_Exterior.glb.

Combines BlackFalconR1's full-silhouette auto-fit ortho framing (so muzzle collar,
CNC Picatinny rails, sculpted receiver, and flat rear collar all fit cleanly inside
the inner steel ring without viewport edge clipping) with IronSturgeonR6's red-lift
monochrome luminance curve so the ruby facets and hexagonal emblem separate crisply
from the woven carbon surround.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[3]
DATA = (PROJECT / "Content").resolve().parent
ART = DATA / "ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R23_RailSeamPolish"
RELEASE = DATA / "ArtProduction/AKMIronSturgeon/R23_RailSeamPolish"
TEMPLATE = PROJECT / "SourceAssets/KukriRefinement20261027/StandardEmptyFrame.png"
ICON = PROJECT / "Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_akm_receiver_iron_sturgeon_red_ridge.png"
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")


def render(mesh: Path, master: Path) -> None:
    import bpy
    from mathutils import Quaternion, Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(mesh))
    scene = bpy.context.scene
    points = [
        o.matrix_world @ Vector(corner)
        for o in scene.objects
        if o.type == "MESH"
        for corner in o.bound_box
    ]
    low = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    center = (low + high) * 0.5
    size = max(high - low)

    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 2
    scene.render.resolution_x = 1480
    scene.render.resolution_y = 680
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"

    world = scene.world = bpy.data.worlds.new("Studio fill")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.60, 0.60, 0.60, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.56

    cam_data = bpy.data.cameras.new("FireLance card")
    camera = bpy.data.objects.new(cam_data.name, cam_data)
    scene.collection.objects.link(camera)
    # Slight elevated three-quarter side hero matching Black Falcon & original Red Ridge
    camera.location = center + size * Vector((2.10, 0.19, 0.68))
    camera.rotation_mode = "QUATERNION"
    view = (center - camera.location).to_track_quat("-Z", "Y")
    camera.rotation_quaternion = view @ Quaternion((0, 0, 1), math.radians(-3.0))

    projected = [camera.rotation_quaternion.inverted() @ (p - center) for p in points]
    width = max(p[0] for p in projected) - min(p[0] for p in projected)
    height = max(p[1] for p in projected) - min(p[1] for p in projected)
    mid = Vector((
        0.5 * (max(p[0] for p in projected) + min(p[0] for p in projected)),
        0.5 * (max(p[1] for p in projected) + min(p[1] for p in projected)),
        0.0,
    ))
    camera.location += camera.rotation_quaternion @ mid
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = max(width, height * scene.render.resolution_x / scene.render.resolution_y) * 1.06
    cam_data.clip_start = size * 0.002
    cam_data.clip_end = size * 20.0
    scene.camera = camera

    for name, offset, intensity, span in (
        ("Overhead strip", (0.75, -0.52, 1.25), 115.0, 1.10),
        ("Side fill", (1.25, 0.50, 0.28), 42.0, 0.85),
        ("Edge strip", (-0.80, 0.12, 0.85), 145.0, 0.85),
    ):
        area = bpy.data.lights.new(name, "AREA")
        area.shape = "RECTANGLE"
        area.size = span * size
        area.size_y = 0.48 * span * size
        area.energy = intensity * size * size
        lamp = bpy.data.objects.new(name, area)
        scene.collection.objects.link(lamp)
        lamp.location = center + size * Vector(offset)
        lamp.rotation_euler = (center - lamp.location).to_track_quat("-Z", "Y").to_euler()

    master.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(master)
    bpy.ops.render.render(write_still=True)


def compose(master: Path, out_icon: Path) -> None:
    from PIL import Image, ImageFilter, ImageOps

    with Image.open(TEMPLATE) as orig_frame:
        frame = orig_frame.convert("RGBA")
    frame_alpha = frame.getchannel("A")
    border = ImageOps.grayscale(frame).convert("RGBA")
    border.putalpha(frame_alpha)

    with Image.open(master) as orig_part:
        part = orig_part.convert("RGBA")
    part = part.crop(part.getchannel("A").getbbox())
    part.thumbnail((int(frame.width * 0.735), int(frame.height * 0.50)), Image.Resampling.LANCZOS)

    alpha = part.getchannel("A")
    # Preserve IronSturgeonR6 red-lift grayscale curve so ruby facets and hex emblem
    # stay brighter than woven carbon while CNC Picatinny teeth read sharp.
    luminance = part.convert("RGB").convert("L", matrix=(0.57, 0.33, 0.10, 0))
    luminance = luminance.point(lambda v: min(255, round(246 * (v / 255.0) ** 0.77 + 7)))
    part = luminance.convert("RGBA")
    part.putalpha(alpha)

    x = (frame.width - part.width) // 2
    y = (frame.height - part.height) // 2
    shadow = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 152), (x + 3, y + 8, x + 3 + part.width, y + 8 + part.height), alpha)
    border = Image.alpha_composite(border, shadow.filter(ImageFilter.GaussianBlur(6)))
    border.alpha_composite(part, (x, y))

    out_icon.parent.mkdir(parents=True, exist_ok=True)
    pending = out_icon.with_suffix(".R23-pending.png")
    border.save(pending)
    pending.replace(out_icon)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    mesh = ART / "AKM_RedRidge_R23_Exterior.glb"
    if not mesh.exists():
        raise FileNotFoundError(mesh)

    icon_dir = ART / "Icon"
    icon_dir.mkdir(parents=True, exist_ok=True)
    master = icon_dir / "FireLance_R23_IconSource.png"
    framed = icon_dir / "FireLance_R23_Framed.png"

    with (icon_dir / "render.log").open("wb") as log:
        subprocess.run(
            [
                str(BLENDER), "-b", "--factory-startup", "-t", "6", "--python-exit-code", "1",
                "--python", str(Path(__file__).resolve()), "--", "--render", str(mesh), str(master),
            ],
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )

    compose(master, framed)

    backup_dir = RELEASE / "Before/FramedFirearms"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_png = backup_dir / ICON.name
    if not backup_png.exists() and ICON.exists():
        shutil.copy2(ICON, backup_png)
    uasset = ICON.with_suffix(".uasset")
    backup_uasset = backup_dir / uasset.name
    if not backup_uasset.exists() and uasset.exists():
        shutil.copy2(uasset, backup_uasset)

    pending = ICON.with_suffix(".R23-install.png")
    shutil.copy2(framed, pending)
    pending.replace(ICON)

    report = {
        "icon_png": str(ICON),
        "master": str(master),
        "framed_copy": str(framed),
        "model_sha256": digest(mesh),
        "icon_sha256": digest(ICON),
        "backup_png": str(backup_png),
        "backup_uasset": str(backup_uasset) if backup_uasset.exists() else None,
    }
    (RELEASE / "R23_IconReceipt.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("R23_ICON_OK", json.dumps(report), flush=True)


if __name__ == "__main__":
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1:]
        if args and args[0] == "--render":
            render(Path(args[1]), Path(args[2]))
        else:
            render(Path(args[0]), Path(args[1]))
    else:
        main()
