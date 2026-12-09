"""Render 1:1 exact orthographic bare blades + 4x oblique blank macro for Crystal Dagger Concept V4.

Usage:
  blender.exe -b --factory-startup -P render_bare_blades_1to1.py
  python render_bare_blades_1to1.py --compose-only
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError:
    bpy = None
    Matrix = None
    Vector = None

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

V2_CACHE = Path(r"F:\FPSGAMEData\ArtProduction\MeleeUniversalRunesV2_20261208\MeshCache")
BASE_DIFFUSE = V2_CACHE / "BaseColor" / "M_CrystalDagger.png"

OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CrystalDaggerUniversalRelief_20261209\Concepts_V4_1to1")
TILE_DIR = OUT_DIR / "_bare_tiles"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TILE_DIR.mkdir(parents=True, exist_ok=True)

VARIANTS = [
    ("factory", "1. Factory", V2_CACHE / "crystal_dagger__factory.fbx"),
    ("swift_blade", "2. Swift (3 Cutouts)", V2_CACHE / "crystal_dagger__swift_blade.fbx"),
    ("heavy_back_blade", "3. HeavyBack", V2_CACHE / "crystal_dagger__heavy_back_blade.fbx"),
    ("folded_balanced_blade", "4. FoldedBalanced", V2_CACHE / "crystal_dagger__folded_balanced_blade.fbx"),
    ("crescent_recurve_blade", "5. CrescentRecurve", V2_CACHE / "crystal_dagger__crescent_recurve_blade.fbx"),
    ("crystal_strata_blade", "6. CrystalStrata", V2_CACHE / "crystal_dagger__crystal_strata_blade.fbx"),
]


def create_white_crystal_mat():
    m = bpy.data.materials.new("M_CrystalDagger")
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if BASE_DIFFUSE.exists():
        img = bpy.data.images.load(str(BASE_DIFFUSE))
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.76, 0.74, 0.69, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.25
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def setup_studio():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type in ("OPTIX", "CUDA")
    sc.cycles.device = "GPU"
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"

    w = bpy.data.worlds.new("BareStudioWorld")
    sc.world = w
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.72, 0.77, 0.88, 1.0)
    bg.inputs["Strength"].default_value = 0.34
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    def area(name, loc, target, energy, size, col):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    t = (0.0, 0.0, 0.172)
    area("KeyTopLeft", (-0.36, 0.34, 0.42), t, 4.2, 0.26, (1.0, 0.97, 0.92))
    area("RimRight", (0.42, 0.22, 0.14), t, 2.8, 0.20, (0.76, 0.88, 1.0))
    area("SoftFill", (0.04, 0.58, 0.12), t, 0.85, 0.45, (0.88, 0.92, 1.0))


def render_cam(cam_obj, sc, loc, tgt, ortho_scale, lens, out_path: Path, rx: int, ry: int, track_up="Z"):
    cam_obj.data.clip_start = 0.002
    cam_obj.data.clip_end = 10.0
    cam_obj.data.type = "ORTHO" if ortho_scale is not None else "PERSP"
    if ortho_scale is not None:
        cam_obj.data.ortho_scale = ortho_scale
    else:
        cam_obj.data.lens = lens
    cam_obj.location = loc
    if isinstance(track_up, str):
        cam_obj.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", track_up).to_euler()
    else:
        fwd = (Vector(tgt) - Vector(loc)).normalized()
        up_proj = (track_up - fwd * track_up.dot(fwd)).normalized()
        right = fwd.cross(up_proj).normalized()
        real_up = right.cross(fwd).normalized()
        cam_obj.rotation_euler = Matrix((right, real_up, -fwd)).transposed().to_euler()
    sc.render.resolution_x = rx
    sc.render.resolution_y = ry
    sc.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def render_all():
    for v_id, _lbl, fbx_path in VARIANTS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        setup_studio()
        sc = bpy.context.scene
        bpy.ops.import_scene.fbx(filepath=str(fbx_path))
        blade = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
        blade.data.materials.clear()
        blade.data.materials.append(create_white_crystal_mat())

        cam_d = bpy.data.cameras.new("RenderCam")
        cam_o = bpy.data.objects.new("RenderCam", cam_d)
        sc.collection.objects.link(cam_o)
        sc.camera = cam_o

        out_ortho = TILE_DIR / f"bare_{v_id}.png"
        # Uniform 1:1 ortho scale = 0.242 m across all 6 blades, +Z upright via explicit Vector basis
        render_cam(cam_o, sc, (0.0, 0.45, 0.172), (0.0, 0.0, 0.172), 0.242, 50.0, out_ortho, 420, 840, track_up=Vector((0.0, 0.0, 1.0)))

        if v_id == "factory":
            out_macro = TILE_DIR / "bare_factory_macro4x.png"
            render_cam(
                cam_o,
                sc,
                (0.046, 0.145, 0.122),
                (0.002, 0.004, 0.160),
                None,
                62.0,
                out_macro,
                1280,
                560,
                track_up=Vector((0.82, 0.0, 0.57)),
            )


def compose_templates():
    from PIL import Image, ImageDraw, ImageFont

    bg = (22, 25, 32)
    fg = (232, 226, 212)
    sub = (165, 175, 192)
    border = (54, 62, 76)
    font = ImageFont.load_default()

    # 1. Pure 6-blade 1:1 ortho strip
    sw, sh = 420, 860
    strip = Image.new("RGB", (sw * 6, sh + 48), bg)
    sd = ImageDraw.Draw(strip)
    sd.text((18, 14), "CRYSTAL DAGGER — 6 REAL BLADE VARIANTS (1:1 EXACT ORTHO PROPORTION)", fill=fg, font=font)
    for i, (v_id, label, _) in enumerate(VARIANTS):
        tile = Image.open(TILE_DIR / f"bare_{v_id}.png").convert("RGBA")
        # Crop central 420x810 cleanly, alpha composite on bg
        box = Image.new("RGB", (tile.width, tile.height), bg)
        box.paste(tile, (0, 0), tile)
        strip.paste(box, (i * sw, 36))
        sd.line([(i * sw, 38), (i * sw, sh + 40)], fill=(38, 44, 54), width=1)
        sd.text((i * sw + 18, sh + 16), label, fill=fg, font=font)
    strip.save(OUT_DIR / "bare_6blades_1to1_ortho_strip.png")

    # 2. Full 16:9 2560x1440 Concept Artist Template
    W, H = 2560, 1440
    tpl = Image.new("RGB", (W, H), bg)
    td = ImageDraw.Draw(tpl)

    # Top-left title & slim-relief spec card
    td.rectangle([36, 32, 1080, 548], fill=(26, 30, 38), outline=border, width=2)
    td.text((64, 62), "CRYSTAL DAGGER UNIVERSAL RUNE — 1:1 EXACT SHAPE CONCEPT BOARD", fill=fg, font=font)
    td.text((64, 96), "TEMPLATE SPEC: ALL 6 REAL BLADE SILHOUETTES LOCKED 1:1 BELOW", fill=(120, 210, 240), font=font)
    td.text((64, 132), "INLAY THICKNESS RULE: SLIM FLUSH-INLAID RELIEF (~50% OF ASTRAL ECLIPSE)", fill=(240, 200, 120), font=font)
    td.text((64, 166), "TARGET DEPTH: 0.09-0.14 cm PROTRUSION | RAZOR CHAMFERS | UNIFORM WHITE MARGINS", fill=sub, font=font)

    # Top-right 4x oblique macro bare crystal canvas
    td.rectangle([1116, 32, 2524, 548], fill=(24, 28, 35), outline=border, width=2)
    macro_rgba = Image.open(TILE_DIR / "bare_factory_macro4x.png").convert("RGBA")
    macro_bg = Image.new("RGB", macro_rgba.size, (24, 28, 35))
    macro_bg.paste(macro_rgba, (0, 0), macro_rgba)
    macro_fit = macro_bg.resize((1360, 480), Image.Resampling.LANCZOS)
    tpl.paste(macro_fit, (1140, 54))
    td.text((1136, 44), "MACRO CRAFTSMANSHIP 4x / SLIM FLUSH INLAY DETAIL", fill=fg, font=font)

    # Bottom row: 6 real 1:1 bare blades side-by-side
    td.rectangle([36, 572, 2524, 1408], fill=bg, outline=border, width=2)
    td.text((56, 586), "ALL 6 REAL BLADE VARIANTS (1:1 EXACT PROPORTION & CUTOUTS LOCKED)", fill=fg, font=font)
    col_w = 2460 // 6  # 410 px
    for i, (v_id, label, _) in enumerate(VARIANTS):
        x0 = 48 + i * col_w
        tile = Image.open(TILE_DIR / f"bare_{v_id}.png").convert("RGBA")
        # Crop top/bottom slight excess empty vertical padding if needed while maintaining uniform 1:1 scale!
        scale = 760.0 / tile.height  # exact same scale factor across ALL 6 blades!
        nw = int(round(tile.width * scale))
        nh = int(round(tile.height * scale))
        tile_rs = tile.resize((nw, nh), Image.Resampling.LANCZOS)
        px = x0 + (col_w - nw) // 2
        py = 610
        tpl.paste(tile_rs, (px, py), tile_rs)
        if i > 0:
            td.line([(x0, 610), (x0, 1390)], fill=(38, 44, 54), width=1)
        td.text((x0 + (col_w - len(label) * 6) // 2, 1378), label, fill=fg, font=font)

    tpl.save(OUT_DIR / "bare_6blades_1to1_template_16x9.png")
    print(f"[render_bare_blades_1to1] Saved templates in {OUT_DIR}")


def main():
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1 :]
    elif bpy is not None:
        argv = []
    else:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--compose-only", action="store_true")
    args = ap.parse_args(argv)
    if args.compose_only:
        compose_templates()
    else:
        render_all()


if __name__ == "__main__":
    main()