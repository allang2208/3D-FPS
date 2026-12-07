"""Render standard 320x320 Coyote Tan V2 Tactical Helmet inventory icon from TS01_Helmet_Jason_V2_GAME.blend
and mirror cleanly to all 3 icon paths (Icons/, Icons/ModernTacticalSet20261113/, HelmetV2_20261206/Icons/)."""
import hashlib
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
P = HERE.parents[2]
SET = P / "SourceAssets/ModernTacticalSet20261113"
HV2 = SET / "HelmetV2_20261206"
BLEND = HV2 / "Models/TS01_Helmet_Jason_V2_GAME.blend"
OUT_ICON = HV2 / "Icons/ue_modern_tactical_helmet.png"
OUT_ICON.parent.mkdir(parents=True, exist_ok=True)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def measure_png(path):
    im = bpy.data.images.load(str(path), check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    buf = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(buf)
    w, h = im.size
    rgba = buf.reshape(h, w, 4)
    bpy.data.images.remove(im)
    mask = rgba[:, :, 3] > 0.95
    rgb = rgba[:, :, :3][mask]
    yy, xx = np.where(rgba[:, :, 3] > 0.05)
    fx = float((xx.max() - xx.min() + 1) / w)
    fy = float((yy.max() - yy.min() + 1) / h)
    return dict(
        size=[w, h],
        fill=round(max(fx, fy), 4),
        center=[round(float((xx.min() + xx.max() + 1) / (2 * w)), 4), round(float((yy.min() + yy.max() + 1) / (2 * h)), 4)],
        luma_srgb=round(float(rgb.mean() * 255.0), 1),
    )


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    # Reload all V2_*.png textures from disk so Blender picks up the newly generated Coyote Tan PNGs!
    for img in bpy.data.images:
        if img.filepath:
            p = Path(bpy.path.abspath(img.filepath))
            if p.is_file():
                img.reload()
    # Update Principled sheen tint / diffuse colors cleanly on V2_* materials
    for mat in bpy.data.materials:
        if mat.name.startswith("V2_") and mat.use_nodes:
            for n in mat.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    n.image.reload()

    scene = bpy.context.scene
    # Collect ONLY visible renderable helmet mesh vertices (exclude any hidden head/reference meshes!)
    pts = []
    for o in scene.objects:
        if o.type == "MESH" and not o.hide_render and not o.hide_viewport and o.visible_get():
            if any(k in o.name.lower() for k in ("head", "body", "hair", "floor", "studio", "backdrop")):
                o.hide_render = True
                continue
            mw = o.matrix_world
            pts.extend([list(mw @ v.co) for v in o.data.vertices])
    coords = np.asarray(pts, dtype=np.float64)

    # Standard Front 3/4 LEFT camera (matching all 5 armor sets!)
    towards = unit(np.array([-0.68, -0.78, 0.24], dtype=np.float64))
    up_hint = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    right = unit(np.cross(up_hint, towards))
    up = np.cross(towards, right)
    axes = np.stack((right, up, towards))
    proj = coords @ axes.T
    center = ((proj.min(0) + proj.max(0)) * 0.5) @ axes
    span = float(np.max(np.ptp(proj, axis=0)))

    for o in list(scene.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)

    cd = bpy.data.cameras.new("HelmetIconCam")
    cd.type = "ORTHO"
    cd.clip_start = 0.001
    cam = bpy.data.objects.new(cd.name, cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.matrix_world = Matrix.Translation(Vector(center + towards * (span * 3.0))) @ Matrix(axes.T.tolist()).to_4x4()
    w_s, h_s, _ = np.ptp(proj, axis=0)
    cd.ortho_scale = float(max(w_s, h_s) / 0.91)

    for lname, off, power, lsize, rgb in (
        ("Key",  (-0.82, 0.70,  1.45), 34.0, 1.25, (1.00, 0.98, 0.94)),
        ("Fill", ( 0.90, 0.10,  1.20), 15.0, 1.55, (0.92, 0.96, 1.00)),
        ("Rim",  ( 0.25, 0.95, -0.85), 22.0, 0.85, (1.00, 0.97, 0.92)),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = power * span * span
        ld.size = lsize * span
        ld.color = rgb
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(center + np.asarray(off) @ axes * span)
        lo.rotation_euler = (Vector(center) - lo.location).to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.new("HelmetIconWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.44, 0.45, 0.47, 1.0)
        bg.inputs[1].default_value = 0.24
    scene.world = world

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    # Remove auto-crop from Blender (done at 2x supersampled resolution in system Python!)
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.32
    scene.view_settings.gamma = 1.0
    scene.render.filepath = str(OUT_ICON)

    target_luma = 104.0  # Warm Coyote Tan standard brightness (matches Coyote Vest/Boots/Gloves!)
    for attempt in range(3):
        scene.cycles.samples = 48 if attempt < 2 else 144
        bpy.ops.render.render(write_still=True)
        m = measure_png(OUT_ICON)
        if attempt < 2 and abs(m["luma_srgb"] - target_luma) > 3.5:
            ratio = (target_luma / max(m["luma_srgb"], 1.0)) ** 2.2
            scene.view_settings.exposure += float(np.clip(np.log2(ratio), -1.2, 1.2))
        else:
            if attempt < 2:
                scene.cycles.samples = 144
                bpy.ops.render.render(write_still=True)
                m = measure_png(OUT_ICON)
            break

    # Mirror to both ColdSteelData icon paths (post-cropped to 320x320 by system Python!)
    for dst in (
        P / "Content/ColdSteelData/Icons/ModernTacticalSet20261113/ue_modern_tactical_helmet.png",
        P / "Content/ColdSteelData/Icons/ue_modern_tactical_helmet.png",
    ):
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(OUT_ICON, dst)

    sha = hashlib.sha256(OUT_ICON.read_bytes()).hexdigest()[:12]
    print(f"COYOTE_HELMET_ICON_DONE: {m} sha={sha}")


if __name__ == "__main__":
    main()
