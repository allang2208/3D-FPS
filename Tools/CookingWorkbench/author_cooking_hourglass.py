"""Blender 5.1 AAA Photorealistic Authoring — Medieval Brass & Blown-Glass Cooking Hourglass (黄铜玻璃沙漏).

Strictly enforces FPSGAME Prop Color & Contrast Standard (Docs/Art/prop-color-contrast-standard.md):
  - Physical linear-light albedo calibration (calibrate_fpsgame_pbr_albedo)
  - AgX - Base Contrast studio renders
  - 4 modular watertight 3-LOD Non-Nanite meshes for real-time 180-deg flip & live sand-drain physics:
      * SM_CookingHourglassFrame      (centered at waist Z=0, H=18.0 cm, Ø=9.2 cm; slots: CookHourglass, BlownGlass)
      * SM_CookingHourglassSandUpper  (pivot at waist Z=0, spans Z=+0.08..+5.55 cm; drains downward cleanly!)
      * SM_CookingHourglassSandLower  (pivot at floor Z=0, spans Z=0.0..+4.75 cm; conical sand mound grows!)
      * SM_CookingHourglassStream     (pivot at waist Z=0, spans Z=-7.15..+0.20 cm; slender golden sand thread!)
  - 4-panel visual QA sheet saved to F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207/Hourglass_QA.png
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

IS_TEX_ONLY = ("--gen-textures" in sys.argv)
IS_SHEET_ONLY = ("--compose-sheet" in sys.argv)

if IS_TEX_ONLY or IS_SHEET_ONLY:
    from PIL import Image, ImageDraw
else:
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector

import author_aaa_seasonings_and_dish as base_art
import author_egg_and_tomato_eggs as egg_art
import author_heightmap_dishes as hm_art

SRC_ROOT = base_art.SRC_ROOT
TEX_DIR = SRC_ROOT / "Hourglass"
EXPORT_DIR = base_art.EXPORT_DIR
REVIEW_DIR = base_art.REVIEW_DIR
QA_TMP = REVIEW_DIR / "_tmp_hourglass_qa"

for d in (TEX_DIR, EXPORT_DIR, REVIEW_DIR, QA_TMP):
    d.mkdir(parents=True, exist_ok=True)

UV_BRASS = (0.02, 0.02, 0.48, 0.98)
UV_SAND  = (0.52, 0.02, 0.98, 0.98)


# ---------------------------------------------------------------------------
# 1. 2K Calibrated PBR Atlas — Aged Antique Brass (Left) + Golden Quartz Sand (Right)
# ---------------------------------------------------------------------------
def generate_hourglass_atlas() -> tuple[Path, Path, Path]:
    S = 2048
    H = S // 2
    bc = np.zeros((S, S, 3), dtype=np.float32)
    hmap = np.full((S, S), 0.5, dtype=np.float32)
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.35, dtype=np.float32)
    metal = np.zeros((S, S), dtype=np.float32)

    # Left half (X 0..1024): Burnished medieval antique brass with fine lathe rings & warm patina crevices
    n_b1 = base_art._fbm(S, H, 5, 16, seed=7101)
    n_b2 = base_art._fbm(S, H, 4, 64, seed=7102)
    yv = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    lathe = 0.5 + 0.5 * np.sin(yv * math.pi * 86.0 + n_b1 * 1.4)
    patina = np.clip((n_b1 - 0.54) * 3.0, 0.0, 1.0) * 0.48
    brass_c = np.stack([
        0.66 - 0.24 * patina + 0.06 * lathe + 0.04 * (n_b2 - 0.5),
        0.50 - 0.21 * patina + 0.05 * lathe + 0.03 * (n_b2 - 0.5),
        0.22 - 0.11 * patina + 0.03 * lathe + 0.02 * (n_b2 - 0.5),
    ], axis=-1)
    brass_c, st_brass = hm_art.calibrate_fpsgame_pbr_albedo(brass_c, luma_scale=0.80, lin_sat=0.90, v_cap=0.76, v_floor=0.08)
    bc[:, :H] = brass_c
    hmap[:, :H] = np.clip(0.5 + 0.14 * (lathe - 0.5) + 0.12 * (n_b2 - 0.5) - 0.16 * patina, 0.0, 1.0)
    ao[:, :H] = np.clip(0.95 - 0.22 * patina, 0.65, 1.0)
    rough[:, :H] = np.clip(0.24 + 0.18 * patina + 0.08 * (1.0 - lathe) + 0.05 * n_b2, 0.20, 0.56)
    metal[:, :H] = np.clip(0.92 - 0.18 * patina, 0.70, 0.96)

    # Right half (X 1024..2048): Fine warm golden-ochre hourglass quartz sand w/ crisp granular sparkle
    n_s1 = base_art._fbm(S, H, 5, 22, seed=7201)
    n_s2 = base_art._fbm(S, H, 4, 96, seed=7202)
    rng = np.random.default_rng(7203)
    grain = rng.normal(0.0, 1.0, (S, H)).astype(np.float32)
    grain = np.clip(0.5 + grain * 0.22, 0.0, 1.0)
    sparkle = (grain > 0.88).astype(np.float32)
    sand_c = np.stack([
        0.78 + 0.08 * (n_s1 - 0.5) + 0.10 * (grain - 0.5) + 0.08 * sparkle,
        0.61 + 0.07 * (n_s1 - 0.5) + 0.09 * (grain - 0.5) + 0.07 * sparkle,
        0.31 + 0.05 * (n_s1 - 0.5) + 0.06 * (grain - 0.5) + 0.04 * sparkle,
    ], axis=-1)
    sand_c, st_sand = hm_art.calibrate_fpsgame_pbr_albedo(sand_c, luma_scale=0.76, lin_sat=0.88, v_cap=0.78, v_floor=0.10)
    bc[:, H:] = sand_c
    hmap[:, H:] = np.clip(0.5 + 0.26 * (grain - 0.5) + 0.12 * (n_s2 - 0.5), 0.0, 1.0)
    ao[:, H:] = np.clip(0.84 + 0.16 * grain, 0.65, 1.0)
    rough[:, H:] = np.clip(0.64 + 0.10 * (1.0 - grain) - 0.26 * sparkle, 0.30, 0.82)
    metal[:, H:] = 0.0

    bc_p = TEX_DIR / "T_Cook_Hourglass_BC.png"
    n_p = TEX_DIR / "T_Cook_Hourglass_N.png"
    orm_p = TEX_DIR / "T_Cook_Hourglass_ORM.png"
    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(bc_p)
    Image.fromarray(base_art._height_to_dx_normal(hmap, strength=3.2), mode="RGB").save(n_p)
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(orm_p)
    print(f"HOURGLASS_ATLAS_OK: brass={st_brass}, sand={st_sand}")
    return bc_p, n_p, orm_p


# ---------------------------------------------------------------------------
# 2. 3D Geometry Builders (Center-Waist Pivot Z=0 for Clean 180-deg Flip!)
# ---------------------------------------------------------------------------
def _glass_radius_at_z(z_abs: float) -> float:
    """Smooth classic hourglass double-bulb profile for |z| in [0.0 .. 7.35] cm."""
    # Waist pinch at z=0 (R=0.46 cm), swells smoothly to R=3.25 cm around |z|=4.5..6.3 cm,
    # then tapers gracefully into the brass socket collar at |z|=7.35 cm (R=2.55 cm).
    if z_abs <= 1.2:
        t = z_abs / 1.2
        return 0.46 + (1.28 - 0.46) * (t * t)
    if z_abs <= 5.2:
        t = (z_abs - 1.2) / 4.0
        s = t * t * (3.0 - 2.0 * t)
        return 1.28 + (3.24 - 1.28) * math.sin(s * math.pi * 0.5)
    t = min(1.0, (z_abs - 5.2) / 2.15)
    return 3.24 - (3.24 - 2.48) * (t * t)


def build_hourglass_frame(lod: int) -> base_art.HighCraftMesh:
    """SM_CookingHourglassFrame — Symmetric antique brass 3-pillar frame + hand-blown double glass bulb.
    Pivot sits cleanly at geometric waist center (Z=0), spanning Z = [-9.0 .. +9.0] cm (H = 18.0 cm, Ø = 9.2 cm).
    """
    hc = base_art.HighCraftMesh("SM_CookingHourglassFrame")
    segs = (44, 26, 14)[lod]
    p_segs = (18, 12, 8)[lod]

    # 1. Bottom & Top Symmetric Turned Brass End-Caps (Z = -9.0..-7.15 & +7.15..+9.0 cm)
    cap_prof_bot = [
        (-9.00, 4.45), (-8.88, 4.62), (-8.52, 4.62), (-8.34, 4.35),
        (-8.12, 4.18), (-7.92, 4.32), (-7.74, 4.05), (-7.55, 3.05),
        (-7.32, 2.82), (-7.14, 2.60),
    ]
    hc.add_lathed(0.0, 0.0, 0.0, cap_prof_bot, segs=segs, mat="CookHourglass",
                  uv_rect=UV_BRASS, cap_bottom=True, cap_top=True)

    cap_prof_top = [(-z, r) for (z, r) in reversed(cap_prof_bot)]
    hc.add_lathed(0.0, 0.0, 0.0, cap_prof_top, segs=segs, mat="CookHourglass",
                  uv_rect=UV_BRASS, cap_bottom=True, cap_top=True)

    # 2. Three Turned Medieval Brass Baluster Pillars (angles 90° rear, 210° front-right, 330° front-left)
    #    Leaves a wide 120° unobstructed front window facing -Y (player POV) so golden sand reads crystal-clear!
    pillar_prof = [
        (-7.82, 0.44), (-7.55, 0.56), (-7.18, 0.34), (-6.75, 0.42),
        (-6.20, 0.27), (-2.10, 0.24), (-1.15, 0.34), (-0.52, 0.45),
        ( 0.00, 0.52), ( 0.52, 0.45), ( 1.15, 0.34), ( 2.10, 0.24),
        ( 6.20, 0.27), ( 6.75, 0.42), ( 7.18, 0.34), ( 7.55, 0.56),
        ( 7.82, 0.44),
    ]
    for deg in (90.0, 210.0, 330.0):
        rad = math.radians(deg)
        px = 3.88 * math.cos(rad)
        py = 3.88 * math.sin(rad)
        hc.add_lathed(px, py, 0.0, pillar_prof, segs=p_segs, mat="CookHourglass",
                      uv_rect=UV_BRASS, cap_bottom=True, cap_top=True)

    # 3. Delicate Brass Waist Ring Collar hugging the pinched glass waist (Z = -0.32 .. +0.32 cm)
    waist_prof = [
        (-0.34, 0.58), (-0.20, 0.72), (0.00, 0.76), (0.20, 0.72), (0.34, 0.58),
    ]
    hc.add_lathed(0.0, 0.0, 0.0, waist_prof, segs=(28, 16, 10)[lod], mat="CookHourglass",
                  uv_rect=UV_BRASS, cap_bottom=True, cap_top=True)

    # 4. Continuous Hand-Blown Double-Bulb Glass Ampoule (BlownGlass slot -> M_CookingBlownGlass!)
    n_half = (18, 11, 7)[lod]
    glass_prof = []
    for i in range(-n_half, n_half + 1):
        z = (i / float(n_half)) * 7.35
        r = _glass_radius_at_z(abs(z))
        glass_prof.append((z, r))
    hc.add_lathed(0.0, 0.0, 0.0, glass_prof, segs=segs, mat="BlownGlass",
                  uv_rect=(0.05, 0.05, 0.95, 0.95), cap_bottom=True, cap_top=True)
    return hc


def build_sand_upper(lod: int) -> base_art.HighCraftMesh:
    """SM_CookingHourglassSandUpper — Upper sand volume anchored at waist Z=0 (spans Z=+0.08..+5.55 cm).
    Scaling Z and XY smoothly around pivot Z=0 drains sand straight down into the waist!
    """
    hc = base_art.HighCraftMesh("SM_CookingHourglassSandUpper")
    segs = (36, 22, 12)[lod]
    prof = [
        (0.08, 0.16),
        (0.45, 0.44),
        (1.05, 0.94),
        (1.85, 1.66),
        (2.85, 2.38),
        (3.85, 2.78),
        (4.80, 2.94),
        (5.45, 2.92),
        # Concave funnel dimple on top surface as sand drains into center neck!
        (5.52, 2.35),
        (5.32, 1.45),
        (5.05, 0.55),
        (4.92, 0.08),
    ]
    hc.add_lathed(0.0, 0.0, 0.0, prof, segs=segs, mat="CookHourglass",
                  uv_rect=UV_SAND, cap_bottom=True, cap_top=True)
    return hc


def build_sand_lower(lod: int) -> base_art.HighCraftMesh:
    """SM_CookingHourglassSandLower — Conical accumulated sand mound anchored at bottom floor Z=0
    (spans Z=0.0..+4.65 cm, R_base=2.88 cm, classic 34-deg hourglass sand-cone peak!).
    """
    hc = base_art.HighCraftMesh("SM_CookingHourglassSandLower")
    segs = (36, 22, 12)[lod]
    prof = [
        (0.00, 2.38),
        (0.35, 2.68),
        (0.95, 2.90),
        (1.65, 2.94),
        (2.15, 2.74),
        (2.75, 2.18),
        (3.40, 1.44),
        (4.05, 0.68),
        (4.52, 0.18),
        (4.68, 0.04),
    ]
    hc.add_lathed(0.0, 0.0, 0.0, prof, segs=segs, mat="CookHourglass",
                  uv_rect=UV_SAND, cap_bottom=True, cap_top=True)
    return hc


def build_sand_stream(lod: int) -> base_art.HighCraftMesh:
    """SM_CookingHourglassStream — Slender golden falling sand thread from waist Z=0 down to bottom Z=-7.10 cm."""
    hc = base_art.HighCraftMesh("SM_CookingHourglassStream")
    segs = (14, 10, 6)[lod]
    prof = [
        (-7.10, 0.22),
        (-5.20, 0.16),
        (-2.60, 0.14),
        (-0.50, 0.15),
        ( 0.20, 0.20),
    ]
    hc.add_lathed(0.0, 0.0, 0.0, prof, segs=segs, mat="CookHourglass",
                  uv_rect=UV_SAND, cap_bottom=True, cap_top=True)
    return hc


# ---------------------------------------------------------------------------
# 3. Cycles Studio Materials & 4-Panel QA Sheet
# ---------------------------------------------------------------------------
def build_cycles_hourglass_materials(tex_paths: tuple[Path, Path, Path]) -> dict:
    bc_p, n_p, orm_p = tex_paths
    mats = {}

    # 1. CookHourglass (2K Brass + Golden Sand PBR)
    m = bpy.data.materials.new("CookHourglass")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])

    im_bc = bpy.data.images.load(str(bc_p), check_existing=True)
    im_n = bpy.data.images.load(str(n_p), check_existing=True); im_n.colorspace_settings.name = "Non-Color"
    im_orm = bpy.data.images.load(str(orm_p), check_existing=True); im_orm.colorspace_settings.name = "Non-Color"

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = im_bc
    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = im_n
    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = im_orm

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(t_bc.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bs.inputs["Metallic"])

    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    cmb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(cmb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bs.inputs["Normal"])
    mats["CookHourglass"] = m

    # 2. BlownGlass (Crystal-clear hand-blown glass so internal sand shines clearly!)
    mg = bpy.data.materials.new("BlownGlass")
    mg.use_nodes = True
    ntg = mg.node_tree
    ntg.nodes.clear()
    outg = ntg.nodes.new("ShaderNodeOutputMaterial")
    mixs = ntg.nodes.new("ShaderNodeMixShader")
    tr = ntg.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.95, 0.97, 0.96, 1.0)
    gl = ntg.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Color"].default_value = (0.94, 0.97, 0.98, 1.0)
    gl.inputs["Roughness"].default_value = 0.05
    lw = ntg.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.22
    ntg.links.new(lw.outputs["Facing"], mixs.inputs["Fac"])
    ntg.links.new(tr.outputs["BSDF"], mixs.inputs[1])
    ntg.links.new(gl.outputs["BSDF"], mixs.inputs[2])
    ntg.links.new(mixs.outputs["Shader"], outg.inputs["Surface"])
    mats["BlownGlass"] = mg
    return mats


def render_assembled_state(tex_paths: tuple[Path, Path, Path], out_path: Path, upper_frac: float, lower_frac: float, show_stream: bool,
                           elev_deg: float = 16.0, azim_deg: float = 18.0, zoom: float = 2.45):
    base_art.clear_scene()
    mats = build_cycles_hourglass_materials(tex_paths)
    frame = build_hourglass_frame(0).finish(mats, seat_z0=False)
    frame.location = (0.0, 0.0, 0.09)
    objs = [frame]

    if upper_frac > 0.01:
        up = build_sand_upper(0).finish(mats, seat_z0=False)
        up.location = (0.0, 0.0, 0.09)
        s_xy = 0.14 + 0.86 * (upper_frac ** 0.55)
        s_z = 0.06 + 0.94 * upper_frac
        up.scale = (s_xy, s_xy, s_z)
        objs.append(up)

    if lower_frac > 0.01:
        lo = build_sand_lower(0).finish(mats, seat_z0=False)
        lo.location = (0.0, 0.0, 0.09 - 0.0725)  # Bottom cap floor = Z -7.25 cm
        s_xy = 0.20 + 0.80 * (lower_frac ** 0.50)
        s_z = 0.06 + 0.94 * lower_frac
        lo.scale = (s_xy, s_xy, s_z)
        objs.append(lo)

    if show_stream:
        st = build_sand_stream(0).finish(mats, seat_z0=False)
        st.location = (0.0, 0.0, 0.09)
        objs.append(st)

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = frame
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    egg_art.render_studio_icon_close(frame, out_path, elev_deg, azim_deg, zoom)
    print(f"HOURGLASS_QA_OK: {out_path.name}")


def compose_qa_sheet():
    panels = [
        (QA_TMP / "hg_full_top.png",  "1. 上汽翻转 · 满沙启漏 (0s)"),
        (QA_TMP / "hg_mid_drain.png", "2. 计时慢炖 · 金沙流柱 (50%)"),
        (QA_TMP / "hg_empty_win.png", "3. 沙尽入窗 · 黄金出锅 (12-16s)"),
        (QA_TMP / "hg_closeup.png",   "4. 细节特写 · 黄铜柱与腰颈"),
    ]
    cols, rows = 2, 2
    cell = 520
    bar = 44
    pad = 16
    W = cols * cell + (cols + 1) * pad
    H = rows * (cell + bar) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (22, 24, 29))
    draw = ImageDraw.Draw(sheet)
    f_lbl = base_art._load_cjk_font(22)

    for idx, (img_path, title) in enumerate(panels):
        c, r = idx % cols, idx // cols
        x = pad + c * (cell + pad)
        y = pad + r * (cell + bar + pad)
        draw.rectangle([x, y, x + cell, y + cell + bar], fill=(32, 35, 42), outline=(124, 112, 92), width=2)
        if img_path.exists():
            im = Image.open(img_path).convert("RGBA").resize((cell - 16, cell - 16), Image.LANCZOS)
            sheet.paste(im, (x + 8, y + 8), im)
        bb = draw.textbbox((0, 0), title, font=f_lbl)
        draw.text((x + (cell - (bb[2] - bb[0])) // 2, y + cell + 9), title, font=f_lbl, fill=(232, 212, 160))

    out = REVIEW_DIR / "Hourglass_QA.png"
    sheet.save(out)
    print("HOURGLASS_SHEET_DONE:", out)


def main():
    if IS_TEX_ONLY:
        print("=== Generating 2K Calibrated PBR Atlas: Brass & Glass Hourglass ===")
        generate_hourglass_atlas()
        return
    if IS_SHEET_ONLY:
        compose_qa_sheet()
        return

    tex_paths = (TEX_DIR / "T_Cook_Hourglass_BC.png", TEX_DIR / "T_Cook_Hourglass_N.png", TEX_DIR / "T_Cook_Hourglass_ORM.png")

    # 1. Render 4 visual QA states
    render_assembled_state(tex_paths, QA_TMP / "hg_full_top.png",  1.00, 0.00, True,  elev_deg=14.0, azim_deg=14.0, zoom=2.45)
    render_assembled_state(tex_paths, QA_TMP / "hg_mid_drain.png", 0.52, 0.52, True,  elev_deg=14.0, azim_deg=14.0, zoom=2.45)
    render_assembled_state(tex_paths, QA_TMP / "hg_empty_win.png", 0.00, 1.00, False, elev_deg=14.0, azim_deg=14.0, zoom=2.45)
    render_assembled_state(tex_paths, QA_TMP / "hg_closeup.png",   0.62, 0.42, True,  elev_deg=24.0, azim_deg=-26.0, zoom=1.80)

    # 2. Export all 4 modular 3-LOD meshes cleanly (PRESERVING exact waist/floor pivots -> seat_z0=False!)
    manifest = {"assets": {}}
    specs = [
        ("SM_CookingHourglassFrame",     build_hourglass_frame, ["CookHourglass", "BlownGlass"], [
            {"center": [0.0, 0.0, 0.0], "size": [9.4, 9.4, 18.2], "yaw": 0.0},
        ]),
        ("SM_CookingHourglassSandUpper", build_sand_upper,      ["CookHourglass"], [
            {"center": [0.0, 0.0, 2.8], "size": [6.0, 6.0, 5.6], "yaw": 0.0},
        ]),
        ("SM_CookingHourglassSandLower", build_sand_lower,      ["CookHourglass"], [
            {"center": [0.0, 0.0, 2.3], "size": [6.0, 6.0, 4.7], "yaw": 0.0},
        ]),
        ("SM_CookingHourglassStream",    build_sand_stream,     ["CookHourglass"], [
            {"center": [0.0, 0.0, -3.5], "size": [0.6, 0.6, 7.4], "yaw": 0.0},
        ]),
    ]

    for name, builder, slots, colliders in specs:
        lods = []
        size_cm = None
        for lod in (0, 1, 2):
            base_art.clear_scene()
            mats = build_cycles_hourglass_materials(tex_paths)
            obj = builder(lod).finish(mats, seat_z0=False)
            fbx_p = EXPORT_DIR / f"{name}_LOD{lod}.fbx"
            base_art.export_fbx(obj, fbx_p)
            tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
            if lod == 0:
                xs = [v.co.x * 100.0 for v in obj.data.vertices]
                ys = [v.co.y * 100.0 for v in obj.data.vertices]
                zs = [v.co.z * 100.0 for v in obj.data.vertices]
                size_cm = [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)]
            lods.append({"lod": lod, "file": str(fbx_p), "tris": tris})
        manifest["assets"][name] = {
            "lods": lods,
            "size_cm": size_cm,
            "slots": slots,
            "colliders": colliders,
        }
        print(f"EXPORTED_HOURGLASS_ASSET: {name} tris={[e['tris'] for e in lods]} size={size_cm} slots={slots}")

    man_p = EXPORT_DIR / "hourglass_manifest.json"
    man_p.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("HOURGLASS_BLENDER_DONE:", man_p)


if __name__ == "__main__":
    main()
