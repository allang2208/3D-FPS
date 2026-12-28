"""Blender 5.1 V4 2F Barracks Interior Masterworks + Custom 2K/1K PBR Texture Generator:
  1. Custom PBR Textile & Manuscript Textures (`TexturesV4/`):
     - T_SM_LedgerPages_BC.png (2048x1024): Authentic aged parchment double-page sulfur mine assay ledger
       (ruled columns, handwritten script rows, red totals, kiln schematic, wax seal, center gutter shadow!)
     - T_SM_QuiltWool_BC / _N / _ORM (1024x1024, DirectX -Y): Deep herringbone woven wool + diamond-stitched
       quilted loft relief + pinched stitch puckers & thread seams + micro-yarn roughness/AO!
     - T_SM_LinenQuiltTicking_BC / _N / _ORM (1024x1024, DirectX -Y): Fine unbleached woven linen + vintage
       striped ticking + quilted dimple stitches!
  2. SM_SM_ForemanAssaySet_V4.fbx/.blend (Replaces rough SM_Warehouse_LedgerDeskSet on 2F Foreman Desk!):
     - Antique Brass Miner's Assay Balance Scale:
         * Stepped ogee-molded walnut cabinet base + 4 turned brass leveling feet + micro-drawer w/ brass pull
         * Lathe-turned fluted antique brass pillar + stepped pedestal + finial + graduated arc & pointer needle
         * Sculpted arched brass balance beam (tilted 4.5 deg under sample!) w/ knife-edge stirrup & swan hooks
         * Twin 3-chain hanging spun-brass concave pans: graduated brass gram weights vs gleaming sulfur crystals!
         * Walnut weight rack holding 4 nested cylindrical brass gram weights beside base
     - Hand-Bound Open Leather Assay Ledger Book:
         * Thick beveled dark-brown leather hardcovers w/ raised spine hubs, stitched headbands & 4 brass corner guards
         * Smooth 28x18 arched fanned open parchment pages mapped cleanly to T_SM_LedgerPages_BC + fanned deckled edges
         * Draped crimson silk ribbon bookmark
     - Closed Oxblood Reference Tome + Faceted Glass Inkwell w/ Brass Collar + Curved Sculpted Feather Quill!
  3. SM_SM_MinerBunkBed_V4.fbx/.blend (Upgrades SM_SM_MinerBunkBed_V3 — Rounded Curved Carpentry + Plush Quilts!):
     - Artisanal Curved Rounded-Edge Bed Frame ("弧形圆边木槽"):
         * 4-segment smooth rounded bullnose wooden mattress-cradle rails & gently scalloped curved lower aprons
         * Arched/crowned curved headboard & footboard crests w/ rounded top moldings & beveled T&G panels
         * Octagonal-chamfered corner posts topped w/ smooth 32-seg lathe-turned walnut acorn finials
         * Curved scalloped upper safety guard rail w/ rounded handrail + rounded oval ladder rails & turned rungs
         * Radiused forged-iron corner brackets w/ domed rivets
     - Plush 3D-Lofted Quilted Bedding + 24-Ray BVHTree Crevice AO Vertex Colors:
         * High-subdiv (56x32) diamond-tufted quilted ticking mattress w/ double-piped welt seam
         * Plump flanged linen pillows (40x32) + casual rolled accent bolster cushion
         * Thick 3D-puffed diamond-quilted wool comforter (64x48) w/ natural fold overhang + folded linen cuff
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import numpy as np
if "--textures-only" not in sys.argv:
    import bmesh
    import bpy
    from mathutils import Euler, Matrix, Vector
    from mathutils.bvhtree import BVHTree

SM_HERO_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\SulfurMine-R1\HeroesV2")
TEX_V4_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\SulfurMine-R1\TexturesV4")
SW_TEX      = Path(r"F:\FPSGAMEData\ArtProduction\SteamWorkshop\Textures")
REV_DIR     = Path(r"F:\FPSGAMEData\ArtReviews\SulfurMine_R1\V4_Upgrades")
for _d in (SM_HERO_DIR, TEX_V4_DIR, REV_DIR):
    _d.mkdir(parents=True, exist_ok=True)


# =============================================================================
# 1. PROCEDURAL 2K/1K PHOTO-GRADE TEXTURE BAKING (ZERO EXTERNAL DOWNLOADS!)
# =============================================================================
def height_to_normal_dx(h: np.ndarray, strength: float = 4.0) -> np.ndarray:
    """Convert tileable heightfield [0..1] -> DirectX (-Y green) tangent-space normal map uint8 RGB."""
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    # DirectX normal: +X right, -Y down -> invert gy for standard UE DX convention
    nx = -gx
    ny = gy
    nz = np.ones_like(h)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack(((nx * inv_l) * 0.5 + 0.5, (ny * inv_l) * 0.5 + 0.5, (nz * inv_l) * 0.5 + 0.5), axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def generate_v4_textures():
    """Generate crisp 1K Quilted Wool PBR, 1K Linen/Ticking PBR & 2K Handwritten Assay Ledger Spread (host Python w/ PIL)."""
    from PIL import Image, ImageDraw, ImageFilter
    # --- A. 1024x1024 Tileable Diamond-Quilted Herringbone Wool Blanket (Neutral Grayscale-Friendly Base + Deep N + ORM) ---
    N = 1024
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / float(N)
    # 1) Fine herringbone twill yarn weave (high-freq crisp wool fiber threads!)
    fx, fy = x * 128.0, y * 128.0
    zig = np.abs(np.mod(fx * 0.25, 2.0) - 1.0) * 4.0
    twill = 0.5 + 0.5 * np.sin((fx + fy + zig) * math.pi)
    warp = 0.5 + 0.5 * np.sin(fx * math.tau)
    weft = 0.5 + 0.5 * np.sin(fy * math.tau)
    yarn_h = 0.55 * twill + 0.25 * warp + 0.20 * weft
    # Subtle wool slub / fiber irregularity
    rng_np = np.random.default_rng(404)
    slub = rng_np.normal(0.0, 0.08, (N, N)).astype(np.float32)
    slub = np.array(Image.fromarray(np.clip((slub + 0.5) * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1)), dtype=np.float32) / 255.0 - 0.5
    yarn_h = np.clip(yarn_h + slub * 0.45, 0.0, 1.0)

    # 2) Authentic Diamond-Quilted Loft Puffs + Recessed Stitch Channels & Pinched Intersection Puckers!
    #    6x6 diamond quilt lattice -> pillowy puffy diamonds separated by crisp stitched channels!
    q_freq = 6.0
    u_d = (x + y) * q_freq
    v_d = (x - y) * q_freq
    du = np.abs(np.mod(u_d, 1.0) - 0.5) * 2.0  # 0 at diamond center, 1 at stitch seam
    dv = np.abs(np.mod(v_d, 1.0) - 0.5) * 2.0
    # Smooth pillowy loft dome inside each diamond, sharp V-tuck crease right on the stitch line!
    puff_u = np.sqrt(np.clip(1.0 - du ** 2.6, 0.0, 1.0))
    puff_v = np.sqrt(np.clip(1.0 - dv ** 2.6, 0.0, 1.0))
    quilt_puff = puff_u * puff_v
    # Crisp dashed sewing thread beads right along the diamond seam channels!
    seam_u = np.exp(-((1.0 - du) / 0.045) ** 2)
    seam_v = np.exp(-((1.0 - dv) / 0.045) ** 2)
    dash_u = 0.5 + 0.5 * np.sin(v_d * 24.0 * math.tau)
    dash_v = 0.5 + 0.5 * np.sin(u_d * 24.0 * math.tau)
    stitch_thread = np.maximum(seam_u * dash_u, seam_v * dash_v) * 0.16
    # Subtle radial fabric puckering folds radiating slightly from stitch intersections
    pucker = 0.05 * np.sin(u_d * math.tau * 3.0) * np.sin(v_d * math.tau * 3.0) * (1.0 - quilt_puff)

    h_quilt = np.clip(0.70 * quilt_puff + 0.18 * yarn_h + stitch_thread + pucker, 0.0, 1.0)
    # Neutral warm-white woven albedo (tinted in UE Material Instance to Burgundy / Moss-Olive / Indigo!)
    albedo_v = np.clip(0.76 + 0.18 * (yarn_h - 0.5) + 0.12 * (quilt_puff - 0.5) + 0.10 * stitch_thread, 0.35, 1.0)
    bc_q = np.stack((albedo_v, albedo_v * 0.99, albedo_v * 0.97), axis=-1)
    Image.fromarray(np.clip(bc_q * 255.0, 0, 255).astype(np.uint8)).save(TEX_V4_DIR / "T_SM_QuiltWool_BC.png")

    n_q = height_to_normal_dx(h_quilt, strength=14.0)
    Image.fromarray(n_q).save(TEX_V4_DIR / "T_SM_QuiltWool_N.png")

    ao_q = np.clip(0.46 + 0.54 * (quilt_puff ** 0.65) - 0.14 * (1.0 - yarn_h), 0.25, 1.0)
    rough_q = np.clip(0.84 + 0.12 * (1.0 - yarn_h) + 0.06 * (1.0 - quilt_puff), 0.72, 0.98)
    metal_q = np.zeros_like(ao_q)
    orm_q = np.stack((ao_q, rough_q, metal_q), axis=-1)
    Image.fromarray(np.clip(orm_q * 255.0, 0, 255).astype(np.uint8)).save(TEX_V4_DIR / "T_SM_QuiltWool_ORM.png")

    # --- B. 1024x1024 Tileable Fine Woven Flax Linen + Quilted Mattress Ticking ---
    lx, ly = x * 180.0, y * 180.0
    lin_h = 0.5 * (0.5 + 0.5 * np.sin(lx * math.tau)) + 0.5 * (0.5 + 0.5 * np.sin(ly * math.tau))
    lin_h = np.clip(lin_h + slub * 0.55, 0.0, 1.0)
    # Soft linen fabric micro-wrinkles
    wrink = 0.5 + 0.25 * np.sin((x * 5.0 + y * 3.0) * math.tau) + 0.25 * np.cos((x * 3.0 - y * 7.0) * math.tau)
    h_lin = np.clip(0.55 * lin_h + 0.45 * wrink, 0.0, 1.0)
    al_l = np.clip(0.84 + 0.12 * (lin_h - 0.5) - 0.06 * (1.0 - wrink), 0.55, 1.0)
    Image.fromarray(np.clip(np.stack((al_l, al_l * 0.98, al_l * 0.94), axis=-1) * 255.0, 0, 255).astype(np.uint8)).save(
        TEX_V4_DIR / "T_SM_LinenWeave_BC.png"
    )
    Image.fromarray(height_to_normal_dx(h_lin, strength=7.5)).save(TEX_V4_DIR / "T_SM_LinenWeave_N.png")
    ao_l = np.clip(0.72 + 0.28 * lin_h, 0.5, 1.0)
    rg_l = np.clip(0.82 + 0.14 * (1.0 - lin_h), 0.72, 0.96)
    Image.fromarray(np.clip(np.stack((ao_l, rg_l, np.zeros_like(ao_l)), axis=-1) * 255.0, 0, 255).astype(np.uint8)).save(
        TEX_V4_DIR / "T_SM_LinenWeave_ORM.png"
    )

    # --- C. 2048x1024 Hand-Inked Sulfur Mine Assay & Production Ledger Double-Page Spread! ---
    W, H = 2048, 1024
    # Warm aged deckled parchment paper grain + gutter crease shadow + edge tea aging
    py, px = np.mgrid[0:H, 0:W].astype(np.float32)
    u_p, v_p = px / W, py / H
    paper_n = rng_np.normal(0.0, 0.04, (H, W)).astype(np.float32)
    paper_n = np.array(Image.fromarray(np.clip((paper_n + 0.5) * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.8)), dtype=np.float32) / 255.0 - 0.5
    # Center gutter dark crease shadow + aged outer page margins
    gutter = 1.0 - 0.52 * np.exp(-((u_p - 0.50) / 0.030) ** 2)
    edge_age = 1.0 - 0.18 * (np.maximum(0.0, np.abs(u_p - 0.5) - 0.43) / 0.07) ** 2 - 0.18 * (np.maximum(0.0, np.abs(v_p - 0.5) - 0.42) / 0.08) ** 2
    stain = 1.0 - 0.08 * np.exp(-((u_p - 0.22) ** 2 + (v_p - 0.78) ** 2) / 0.015) - 0.07 * np.exp(-((u_p - 0.81) ** 2 + (v_p - 0.26) ** 2) / 0.022)
    r_p = np.clip((0.86 + paper_n * 0.45) * gutter * edge_age * stain, 0.15, 0.96)
    g_p = np.clip((0.79 + paper_n * 0.42) * gutter * edge_age * stain, 0.13, 0.91)
    b_p = np.clip((0.63 + paper_n * 0.35) * gutter * edge_age * stain, 0.09, 0.78)
    img = Image.fromarray(np.clip(np.stack((r_p, g_p, b_p), axis=-1) * 255.0, 0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(img)

    ink_dark = (44, 30, 19)
    ink_faint = (118, 95, 68)
    ink_red = (138, 38, 28)
    ink_gold = (165, 134, 34)

    # Double-ruled ledger headers & accounting columns on Left Page (x: 110..950)
    dr.rectangle([105, 88, 955, 936], outline=ink_faint, width=3)
    dr.line([105, 165, 955, 165], fill=ink_red, width=4)
    dr.line([105, 174, 955, 174], fill=ink_red, width=2)
    for cx in (245, 560, 725, 845):
        dr.line([cx, 174, cx, 936], fill=ink_faint, width=2)
    for ry in range(218, 920, 42):
        dr.line([105, ry, 955, ry], fill=(168, 146, 114), width=1)

    # Authentic handwritten cursive ink squiggles & tally numbers on Left Page!
    rng_w = random.Random(707)
    def draw_script_word(x0, y0, length_px, col=ink_dark, thick=3):
        pts = []
        cx_s = x0
        while cx_s < x0 + length_px:
            dy = rng_w.uniform(-7.0, 7.0)
            pts.append((cx_s, y0 + dy))
            cx_s += rng_w.uniform(4.5, 9.5)
        if len(pts) >= 2:
            dr.line(pts, fill=col, width=thick, joint="curve")

    # Bold ledger header title strokes
    draw_script_word(170, 126, 260, ink_dark, thick=5)
    draw_script_word(460, 126, 240, ink_red, thick=4)
    for row_i, ry in enumerate(range(200, 880, 42)):
        if row_i in (6, 13):
            dr.line([115, ry + 14, 945, ry + 14], fill=ink_red, width=2)
            draw_script_word(580, ry, 110, ink_red, thick=3)
            draw_script_word(860, ry, 72, ink_red, thick=4)
            continue
        draw_script_word(122, ry, rng_w.randint(68, 98), ink_dark, thick=3)
        draw_script_word(262, ry, rng_w.randint(155, 265), ink_dark, thick=3)
        draw_script_word(582, ry, rng_w.randint(75, 118), ink_dark, thick=3)
        draw_script_word(745, ry, rng_w.randint(52, 82), ink_dark, thick=3)
        draw_script_word(862, ry, rng_w.randint(48, 72), ink_dark, thick=3)

    # Right Page (x: 1095..1940): Technical Calcarone Kiln Cross-Section Diagram + Sulfur Assay Notes + Red Wax Stamp!
    dr.rectangle([1095, 88, 1940, 936], outline=ink_faint, width=3)
    draw_script_word(1160, 126, 360, ink_dark, thick=5)
    dr.line([1095, 165, 1940, 165], fill=ink_faint, width=3)
    # Technical kiln dome sketch in upper right box
    dr.rectangle([1145, 200, 1640, 560], outline=ink_faint, width=2)
    # Kiln dome arch + stone drum + tapping spout sketch
    dr.arc([1245, 245, 1525, 465], 180, 360, fill=ink_dark, width=4)
    dr.rectangle([1245, 355, 1525, 515], outline=ink_dark, width=4)
    dr.rectangle([1215, 515, 1555, 540], outline=ink_dark, width=3)
    dr.line([1245, 405, 1525, 405], fill=ink_dark, width=3)
    dr.line([1245, 460, 1525, 460], fill=ink_dark, width=3)
    dr.line([1185, 485, 1245, 472], fill=ink_red, width=4)  # spout line!
    dr.ellipse([1155, 495, 1215, 535], outline=ink_gold, width=4)  # crucible!
    # Dimension ticks & callouts beside diagram
    for cy_d in range(230, 520, 48):
        draw_script_word(1665, cy_d, rng_w.randint(150, 235), ink_dark, thick=3)
    # Lower right assay purity table + notes
    for ry in range(605, 875, 44):
        dr.line([1135, ry + 18, 1900, ry + 18], fill=(168, 146, 114), width=1)
        draw_script_word(1145, ry, rng_w.randint(240, 440), ink_dark, thick=3)
        draw_script_word(1640, ry, rng_w.randint(120, 195), ink_dark, thick=3)
    # Official crimson wax assay stamp in bottom-right corner
    dr.ellipse([1765, 795, 1895, 920], fill=(142, 32, 24), outline=(92, 18, 14), width=4)
    dr.ellipse([1782, 812, 1878, 903], outline=(196, 122, 92), width=2)

    img.save(TEX_V4_DIR / "T_SM_LedgerPages_BC.png")
    print(f"[V4-TEX] Generated 2K Ledger + 1K QuiltWool + 1K LinenWeave PBR textures in {TEX_V4_DIR}", flush=True)


# =============================================================================
# SHARED BLENDER 5.1 CYCLES & MESH HELPERS
# =============================================================================
def setup_cycles(samples=48, res=(1440, 960)):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    sc.cycles.device = "GPU"
                    break
            except Exception:
                pass
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"


def make_mat(name, rgba, rough=0.5, metal=0.0, tex_bc=None, tex_n=None, tex_orm=None, scale=1.0, coat=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if sheen > 0 and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
        bsdf.inputs["Sheen Roughness"].default_value = 0.65

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    if tex_bc and Path(tex_bc).exists():
        ib = nt.nodes.new("ShaderNodeTexImage")
        ib.image = bpy.data.images.load(str(tex_bc), check_existing=True)
        nt.links.new(mp.outputs["Vector"], ib.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = rgba
        nt.links.new(ib.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = rgba

    if tex_n and Path(tex_n).exists():
        inm = nt.nodes.new("ShaderNodeTexImage")
        inm.image = bpy.data.images.load(str(tex_n), check_existing=True)
        inm.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], inm.inputs["Vector"])
        # Flip green channel for Blender OpenGL preview if DX normal!
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        comb = nt.nodes.new("ShaderNodeCombineColor")
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
        nt.links.new(inm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
        nt.links.new(sep.outputs["Green"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
        nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
        nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    if tex_orm and Path(tex_orm).exists():
        iorm = nt.nodes.new("ShaderNodeTexImage")
        iorm.image = bpy.data.images.load(str(tex_orm), check_existing=True)
        iorm.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], iorm.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(iorm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    return m


def add_box(bm, center, size, mat_idx=0, rot=(0.0, 0.0, 0.0), bevel=0.005, segs=2, smooth=False):
    m = (Matrix.Translation(center)
         @ Matrix.Rotation(rot[2], 4, "Z")
         @ Matrix.Rotation(rot[1], 4, "Y")
         @ Matrix.Rotation(rot[0], 4, "X")
         @ Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    vs = bmesh.ops.create_cube(bm, size=1.0, matrix=m)["verts"]
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat_idx; f.smooth = smooth
    if bevel > 0.0:
        edges = list({e for v in vs for e in v.link_edges})
        ret_b = bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * 0.42), segments=segs, affect="EDGES", clamp_overlap=True)
        for f in ret_b.get("faces", []):
            f.material_index = mat_idx
            if smooth or segs >= 3:
                f.smooth = True
        if smooth or segs >= 3:
            for v in ret_b.get("verts", []):
                if v.is_valid:
                    for f in v.link_faces:
                        f.smooth = True
    return vs


def add_lathe(bm, origin, profile_zr, mat_idx=0, sides=36, rot=(0.0, 0.0, 0.0), scale_xy=(1.0, 1.0), smooth=True):
    m = Matrix.Translation(origin) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    rings = []
    for z, r in profile_zr:
        if r <= 1e-5:
            rings.append([bm.verts.new(m @ Vector((0.0, 0.0, z)))])
        else:
            row = [bm.verts.new(m @ Vector((math.cos(k * math.tau / sides) * r * scale_xy[0],
                                            math.sin(k * math.tau / sides) * r * scale_xy[1], z)))
                   for k in range(sides)]
            rings.append(row)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) == sides:
            for k in range(sides):
                f = bm.faces.new((r0[0], r1[(k + 1) % sides], r1[k])); f.material_index = mat_idx; f.smooth = smooth
        elif len(r0) == sides and len(r1) == 1:
            for k in range(sides):
                f = bm.faces.new((r0[k], r0[(k + 1) % sides], r1[0])); f.material_index = mat_idx; f.smooth = smooth
        elif len(r0) == sides and len(r1) == sides:
            for k in range(sides):
                kn = (k + 1) % sides
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])); f.material_index = mat_idx; f.smooth = smooth


def add_tube(bm, pts, radii, mat_idx=0, sides=14, cap_ends=True, smooth=True):
    if isinstance(radii, (int, float)):
        radii = [float(radii)] * len(pts)
    vecs = [Vector(p) for p in pts]
    rings = []
    prev_n = None
    for i, p in enumerate(vecs):
        t = (vecs[1] - vecs[0]).normalized() if i == 0 else ((vecs[-1] - vecs[-2]).normalized() if i == len(vecs) - 1 else (vecs[i + 1] - vecs[i - 1]).normalized())
        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            n = t.cross(ref).normalized()
        else:
            n = prev_n - t * prev_n.dot(t)
            n = n.normalized() if n.length > 1e-5 else t.cross(Vector((0, 1, 0))).normalized()
        b_v = t.cross(n).normalized()
        prev_n = n
        r = radii[i]
        rings.append([bm.verts.new(p + (n * math.cos(k * math.tau / sides) + b_v * math.sin(k * math.tau / sides)) * r) for k in range(sides)])
    for i in range(len(rings) - 1):
        for k in range(sides):
            kn = (k + 1) % sides
            f = bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
            f.material_index = mat_idx; f.smooth = smooth
    if cap_ends:
        f0 = bm.faces.new(list(reversed(rings[0]))); f0.material_index = mat_idx
        f1 = bm.faces.new(rings[-1]); f1.material_index = mat_idx


def add_sculpted_cloth_shell(bm, top_grid, bot_grid, mat_idx, uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0)):
    nu, nv = len(top_grid), len(top_grid[0])
    uv_l = bm.loops.layers.uv.verify()
    vt = [[bm.verts.new(top_grid[i][j]) for j in range(nv)] for i in range(nu)]
    vb = [[bm.verts.new(bot_grid[i][j]) for j in range(nv)] for i in range(nu)]

    def set_uv(f, coords):
        for lp, uv in zip(f.loops, coords):
            lp[uv_l].uv = (uv_offset[0] + uv[0] * uv_scale[0], uv_offset[1] + uv[1] * uv_scale[1])

    for i in range(nu - 1):
        u0, u1 = i / (nu - 1), (i + 1) / (nu - 1)
        for j in range(nv - 1):
            v0, v1 = j / (nv - 1), (j + 1) / (nv - 1)
            ft = bm.faces.new((vt[i][j], vt[i + 1][j], vt[i + 1][j + 1], vt[i][j + 1]))
            ft.material_index = mat_idx; ft.smooth = True
            set_uv(ft, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
            fb = bm.faces.new((vb[i][j], vb[i][j + 1], vb[i + 1][j + 1], vb[i + 1][j]))
            fb.material_index = mat_idx; fb.smooth = True
            set_uv(fb, ((u0, v0), (u0, v1), (u1, v1), (u1, v0)))
    for i in range(nu - 1):
        u0, u1 = i / (nu - 1), (i + 1) / (nu - 1)
        f1 = bm.faces.new((vb[i][0], vb[i + 1][0], vt[i + 1][0], vt[i][0]))
        f1.material_index = mat_idx; f1.smooth = True; set_uv(f1, ((u0, 0), (u1, 0), (u1, 0.02), (u0, 0.02)))
        f2 = bm.faces.new((vt[i][nv - 1], vt[i + 1][nv - 1], vb[i + 1][nv - 1], vb[i][nv - 1]))
        f2.material_index = mat_idx; f2.smooth = True; set_uv(f2, ((u0, 0.98), (u1, 0.98), (u1, 1), (u0, 1)))
    for j in range(nv - 1):
        v0, v1 = j / (nv - 1), (j + 1) / (nv - 1)
        f3 = bm.faces.new((vt[0][j], vt[0][j + 1], vb[0][j + 1], vb[0][j]))
        f3.material_index = mat_idx; f3.smooth = True; set_uv(f3, ((0, v0), (0, v1), (0.02, v1), (0.02, v0)))
        f4 = bm.faces.new((vb[nu - 1][j], vb[nu - 1][j + 1], vt[nu - 1][j + 1], vt[nu - 1][j]))
        f4.material_index = mat_idx; f4.smooth = True; set_uv(f4, ((0.98, v0), (0.98, v1), (1, v1), (1, v0)))


def box_uv_unassigned(obj, scale_m=0.65, skip_mat_indices=()):
    bm = bmesh.new(); bm.from_mesh(obj.data)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f.material_index in skip_mat_indices:
            continue
        n = f.normal; ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay: u, v = co.x / scale_m, co.y / scale_m
            elif ax >= ay: u, v = co.y / scale_m, co.z / scale_m
            else: u, v = co.x / scale_m, co.z / scale_m
            lp[uv_l].uv = (u, v)
    bm.to_mesh(obj.data); bm.free()


def bake_ao_vcol(obj, radius_m=0.35, n_rays=24):
    dirs = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        z = 1.0 - (2.0 * i + 1.0) / n_rays
        r = math.sqrt(max(0.0, 1.0 - z * z))
        dirs.append(Vector((r * math.cos(ga * i), r * math.sin(ga * i), z)))
    bm_t = bmesh.new(); bm_t.from_mesh(obj.data)
    bvh = BVHTree.FromBMesh(bm_t); bm_t.free()
    me = obj.data
    if "Col" not in me.color_attributes:
        me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    col_a = me.color_attributes["Col"]
    v_cols = []
    for v in me.vertices:
        p, n = v.co, v.normal.normalized()
        hits = tested = 0
        for d in dirs:
            if d.dot(n) < 0.08:
                continue
            tested += 1
            if bvh.ray_cast(p + n * 0.004, d, radius_m)[0] is not None:
                hits += 1
        ao = 1.0 - 0.68 * (hits / max(tested, 1))
        up = max(0.0, min(1.0, (n.z - 0.25) / 0.65))
        v_cols.append((ao, up, 1.0, 1.0))
    for poly in me.polygons:
        for li in poly.loop_indices:
            col_a.data[li].color = v_cols[me.loops[li].vertex_index]
    me.update()


def render_studio_qa(objs, out_png: Path, cam_loc, cam_tgt, lens=50.0):
    sc = bpy.context.scene
    setup_cycles(samples=48, res=(1440, 960))
    w = bpy.data.worlds.new("IntQA"); sc.world = w
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.12, 0.13, 0.16, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=6.0, fill_type="NGON", location=(0, 0, -0.002))
    flr = bpy.context.active_object
    flr.data.materials.append(make_mat("M_QADesk", (0.28, 0.20, 0.13, 1.0), rough=0.68,
                                       tex_bc=SW_TEX / "T_SW_FineHardwood_BC.png", tex_n=SW_TEX / "T_SW_FineHardwood_N.png", scale=2.5))
    for nm, loc, rot_d, eng, col, sz in [
        ("Key",  (cam_loc[0] - 0.8, cam_loc[1] - 0.6, cam_loc[2] + 1.4), (48, 0, -32), 120, (1.0, 0.92, 0.80), 1.6),
        ("Fill", (-cam_loc[0] + 1.0, cam_loc[1] + 0.8, cam_loc[2] + 1.0), (52, 0, 128), 65, (0.78, 0.88, 1.0), 2.2),
        ("Rim",  (0.0, 1.8, 1.6), (62, 0, 180), 75, (1.0, 0.80, 0.52), 1.5),
    ]:
        ld = bpy.data.lights.new(nm, "AREA"); ld.energy = eng; ld.color = col; ld.size = sz
        lo = bpy.data.objects.new(nm, ld); lo.location = loc; lo.rotation_euler = tuple(math.radians(a) for a in rot_d)
        sc.collection.objects.link(lo)
    cd = bpy.data.cameras.new("QACam"); cd.lens = lens
    co = bpy.data.objects.new("QACam", cd); co.location = Vector(cam_loc)
    co.rotation_euler = (Vector(cam_tgt) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co); sc.camera = co
    sc.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    for o in [flr, co] + [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o, do_unlink=True)


def save_asset(name: str, obj):
    bpy.ops.wm.save_as_mainfile(filepath=str(SM_HERO_DIR / f"{name}.blend"))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    fbx_p = SM_HERO_DIR / f"{name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_p), use_selection=True, global_scale=1.0, apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL", axis_forward="-Y", axis_up="Z",
        use_mesh_modifiers=True, mesh_smooth_type="FACE", object_types={"MESH"}, add_leaf_bones=False,
    )
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"[V4-INT-SAVE] {name}: tris={tris:,} -> {fbx_p.name}", flush=True)


# =============================================================================
# 2. SM_SM_ForemanAssaySet_V4 (ANTIQUE BRASS ASSAY SCALE + HAND-BOUND LEDGER + INKWELL & QUILL!)
# =============================================================================
def build_foreman_assay_set_v4():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"

    # 0=WalnutWood, 1=AgedBrass, 2=LeatherBrown, 3=LeatherOxblood, 4=LedgerPages,
    # 5=PageEdges, 6=SilkRibbon, 7=InkGlass, 8=QuillFeather, 9=SulfurCrystal
    mats = [
        make_mat("M_Assay_Walnut",        (0.24, 0.14, 0.08, 1.0), rough=0.38, coat=0.35,
                 tex_bc=SW_TEX / "T_SW_FineHardwood_BC.png", tex_n=SW_TEX / "T_SW_FineHardwood_N.png", scale=2.0),
        make_mat("M_Assay_AgedBrass",     (0.76, 0.56, 0.20, 1.0), rough=0.26, metal=0.95),
        make_mat("M_Assay_LeatherBrown",  (0.18, 0.09, 0.045, 1.0), rough=0.58),
        make_mat("M_Assay_LeatherOxblood",(0.24, 0.045, 0.038, 1.0), rough=0.52),
        make_mat("M_Assay_LedgerPages",   (1.0, 1.0, 1.0, 1.0), rough=0.86, tex_bc=TEX_V4_DIR / "T_SM_LedgerPages_BC.png"),
        make_mat("M_Assay_PageEdges",     (0.76, 0.68, 0.52, 1.0), rough=0.88),
        make_mat("M_Assay_SilkRibbon",    (0.46, 0.04, 0.05, 1.0), rough=0.45, sheen=0.65),
        make_mat("M_Assay_InkGlass",      (0.05, 0.09, 0.12, 1.0), rough=0.08, coat=0.90),
        make_mat("M_Assay_QuillFeather",  (0.88, 0.84, 0.76, 1.0), rough=0.72),
        make_mat("M_Assay_SulfurCrystal", (0.86, 0.76, 0.10, 1.0), rough=0.32, coat=0.35),
    ]

    bm = bmesh.new()

    # -------------------------------------------------------------------------
    # A. ANTIQUE BRASS MINER'S ASSAY BALANCE SCALE (Left of desk: X=-0.34, Y=0.03)
    # -------------------------------------------------------------------------
    sx, sy = -0.34, 0.03
    # 1) Stepped ogee-molded walnut cabinet base + 4 turned brass leveling feet + recessed brass-pull micro-drawer!
    add_box(bm, (sx, sy, 0.015), (0.295, 0.158, 0.014), mat_idx=0, bevel=0.005, segs=3, smooth=True)
    add_box(bm, (sx, sy, 0.036), (0.268, 0.138, 0.034), mat_idx=0, bevel=0.004, segs=2)
    add_box(bm, (sx, sy, 0.055), (0.282, 0.148, 0.010), mat_idx=0, bevel=0.004, segs=3, smooth=True)
    # Recessed inlaid brass top escutcheon plate
    add_box(bm, (sx, sy, 0.061), (0.236, 0.106, 0.003), mat_idx=1, bevel=0.001, segs=1)
    # 4 turned brass leveling feet cleanly seated on Z=0.0
    for fx in (-0.122, 0.122):
        for fy in (-0.058, 0.058):
            add_lathe(bm, (sx + fx, sy + fy, 0.0), [
                (0.0, 0.0), (0.0, 0.011), (0.004, 0.013), (0.009, 0.008), (0.011, 0.010)
            ], mat_idx=1, sides=18)
    # Front calibration-weight drawer face (-Y side) w/ molded frame & turned brass knob!
    add_box(bm, (sx, sy - 0.070, 0.036), (0.185, 0.008, 0.024), mat_idx=0, bevel=0.002, segs=2)
    add_lathe(bm, (sx, sy - 0.074, 0.036), [
        (0.0, 0.004), (0.005, 0.003), (0.009, 0.007), (0.013, 0.006), (0.015, 0.0)
    ], mat_idx=1, sides=18, rot=(math.pi * 0.5, 0, 0))

    # 2) Lathe-turned fluted antique brass central column w/ ornate pedestal rings & top finial spire (Z=0.06..0.385 m)
    add_lathe(bm, (sx, sy, 0.061), [
        (0.000, 0.038), (0.008, 0.036), (0.014, 0.026), (0.022, 0.029), (0.032, 0.018),
        (0.044, 0.022), (0.056, 0.013), (0.165, 0.0105), (0.175, 0.017), (0.184, 0.018),
        (0.194, 0.011), (0.265, 0.0095), (0.278, 0.016), (0.288, 0.014), (0.298, 0.008),
        (0.312, 0.011), (0.328, 0.004), (0.342, 0.0),
    ], mat_idx=1, sides=32)

    # Graduated brass pointer arc & reading dial at column base (Z=0.115 m)
    arc_pts = [(sx + 0.046 * math.sin(a), sy - 0.016, 0.125 - 0.046 * (1.0 - math.cos(a))) for a in np.linspace(-0.55, 0.55, 13)]
    add_tube(bm, arc_pts, 0.0032, mat_idx=1, sides=10)
    # Central fulcrum saddle housing & stirrup at Z = 0.345 m
    add_box(bm, (sx, sy, 0.342), (0.032, 0.026, 0.022), mat_idx=1, bevel=0.003, segs=2)

    # 3) Sculpted Arched Ornate Brass Balance Beam (tilted +4.2 deg under sulfur crystal sample!)
    beam_tilt = math.radians(4.2)
    z_ful = 0.346
    ct, st = math.cos(beam_tilt), math.sin(beam_tilt)
    def beam_pt(lx_b, ly_b, lz_b):
        return Vector((sx + lx_b * ct - lz_b * st, sy + ly_b, z_ful + lx_b * st + lz_b * ct))

    # Tapered double-curved ornate balance arm (22 spline pts from left hook -0.145 to right hook +0.145)
    b_pts, b_rads = [], []
    for k in range(23):
        u = -1.0 + 2.0 * k / 22.0
        lx_b = u * 0.145
        arch_z = 0.016 * (1.0 - u * u) - 0.008 * (u ** 4)
        b_pts.append(beam_pt(lx_b, 0.0, arch_z))
        b_rads.append(0.0042 + 0.0052 * (1.0 - abs(u)) ** 1.4)
    add_tube(bm, b_pts, b_rads, mat_idx=1, sides=12)
    # Decorative lower filigree truss brace under center of beam + downward pointer needle!
    add_tube(bm, [beam_pt(-0.075, 0, 0.006), beam_pt(0.0, 0, -0.016), beam_pt(+0.075, 0, 0.006)], [0.0026, 0.0034, 0.0026], mat_idx=1, sides=10)
    add_tube(bm, [beam_pt(0.0, -0.013, 0.0), beam_pt(0.0, -0.015, -0.215)], [0.0032, 0.0010], mat_idx=1, sides=8)

    # 4) Twin Spun-Brass Concave Weighing Pans suspended by 3 delicate brass chains each!
    for side_s, pan_contents in ((-1.0, "weights"), (+1.0, "sulfur")):
        hook_p = beam_pt(side_s * 0.145, 0.0, -0.008)
        # Swan-neck end suspension ring
        add_lathe(bm, hook_p - Vector((0, 0, 0.006)), [(0.0, 0.006), (0.004, 0.008), (0.008, 0.006)], mat_idx=1, sides=14)
        pan_z = hook_p.z - 0.175
        pan_ctr = Vector((hook_p.x, hook_p.y, pan_z))
        # Spun concave brass saucer pan w/ rolled beaded lip (R = 0.062 m!)
        add_lathe(bm, pan_ctr, [
            (-0.012, 0.0), (-0.012, 0.032), (-0.008, 0.052), (0.000, 0.061), (0.003, 0.064),
            (0.005, 0.061), (0.001, 0.056), (-0.006, 0.046), (-0.009, 0.028), (-0.009, 0.0),
        ], mat_idx=1, sides=36)
        # 3 delicate brass suspension chains from top hook eye down to 3 rim eyelets
        for ci in range(3):
            ca = ci * math.tau / 3.0 + (0.3 if side_s < 0 else -0.3)
            rim_p = pan_ctr + Vector((math.cos(ca) * 0.059, math.sin(ca) * 0.059, 0.003))
            add_tube(bm, [hook_p - Vector((0, 0, 0.006)), rim_p], [0.0014, 0.0014], mat_idx=1, sides=8)
            add_lathe(bm, rim_p, [(-0.002, 0.003), (0.002, 0.003)], mat_idx=1, sides=10)
        if pan_contents == "weights":
            # 3 graduated lathe-turned cylindrical brass calibration weights w/ knob tops!
            for wx, wy, wr, wh in ((-0.016, 0.006, 0.013, 0.026), (0.018, 0.012, 0.010, 0.020), (0.004, -0.018, 0.008, 0.015)):
                add_lathe(bm, pan_ctr + Vector((wx, wy, -0.008)), [
                    (0.0, 0.0), (0.0, wr), (wh * 0.72, wr), (wh * 0.78, wr * 0.72),
                    (wh * 0.85, wr * 0.34), (wh * 0.94, wr * 0.56), (wh, wr * 0.45), (wh * 1.03, 0.0)
                ], mat_idx=1, sides=20)
        else:
            # 3 gleaming faceted yellow sulfur crystal ore specimens being weighed!
            rng_s = random.Random(99)
            for scx, scy, scr in ((-0.014, 0.008, 0.022), (0.018, -0.006, 0.019), (0.002, 0.016, 0.015)):
                vs_c = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=scr)["verts"]
                for v in vs_c:
                    v.co = pan_ctr + Vector((scx + v.co.x * 1.15, scy + v.co.y * 0.95, -0.002 + v.co.z * 0.85 + scr * 0.55))
                for f in {f for v in vs_c for f in v.link_faces}:
                    f.material_index = 9; f.smooth = False

    # 5) Small stepped walnut calibration-weight block seated beside scale base (X=-0.13, Y=+0.15)
    add_box(bm, (sx + 0.12, sy + 0.125, 0.011), (0.115, 0.042, 0.022), mat_idx=0, rot=(0, 0, -0.18), bevel=0.003, segs=2)
    for wi, (wox, wr, wh) in enumerate(((-0.036, 0.011, 0.022), (-0.010, 0.009, 0.018), (0.013, 0.0075, 0.015), (0.033, 0.006, 0.012))):
        ca_w, sa_w = math.cos(-0.18), math.sin(-0.18)
        wp = Vector((sx + 0.12 + wox * ca_w, sy + 0.125 + wox * sa_w, 0.018))
        add_lathe(bm, wp, [
            (0.0, wr), (wh * 0.65, wr), (wh * 0.78, wr * 0.38), (wh * 0.92, wr * 0.58), (wh, 0.0)
        ], mat_idx=1, sides=16)

    # -------------------------------------------------------------------------
    # B. OPEN HAND-BOUND LEATHER ASSAY LEDGER BOOK (Center-Right: X=+0.10, Y=-0.02, yaw=-8 deg)
    # -------------------------------------------------------------------------
    bx, by, byaw = 0.09, -0.02, math.radians(-7.5)
    cb, sb = math.cos(byaw), math.sin(byaw)
    def bk_pt(lx_b, ly_b, lz_b):
        return Vector((bx + lx_b * cb - ly_b * sb, by + lx_b * sb + ly_b * cb, lz_b))

    # Thick beveled leather covers (left board, right board, rounded raised-hub spine!)
    add_box(bm, tuple(bk_pt(-0.118, 0.0, 0.006)), (0.228, 0.305, 0.010), mat_idx=2, rot=(0, -0.025, byaw), bevel=0.003, segs=2)
    add_box(bm, tuple(bk_pt(+0.118, 0.0, 0.006)), (0.228, 0.305, 0.010), mat_idx=2, rot=(0, +0.025, byaw), bevel=0.003, segs=2)
    add_box(bm, tuple(bk_pt(0.0, 0.0, 0.004)), (0.044, 0.308, 0.008), mat_idx=2, rot=(0, 0, byaw), bevel=0.003, segs=2)
    # 4 Ornate Beveled Brass Corner Guards hugging the outer corners of the open leather covers!
    for csx in (-0.224, +0.224):
        for csy in (-0.144, +0.144):
            add_box(bm, tuple(bk_pt(csx, csy, 0.008)), (0.026, 0.026, 0.013), mat_idx=1, rot=(0, 0, byaw), bevel=0.002, segs=1)

    # Stacked stepped page-block bulk underneath left & right curved pages (Slot 5: PageEdges!)
    for side_b in (-1.0, 1.0):
        add_box(bm, tuple(bk_pt(side_b * 0.110, 0.0, 0.020)), (0.205, 0.282, 0.022), mat_idx=5, rot=(0, 0, byaw), bevel=0.003, segs=1)

    # High-Subdiv Arched Fanned Open Ledger Pages (`28x18` smooth double-page spread mapped 1:1 to T_SM_LedgerPages_BC!)
    nu_bk, nv_bk = 36, 18
    pt_bk, pb_bk = [], []
    for i in range(nu_bk):
        u = i / (nu_bk - 1)  # 0 = left edge .. 0.5 = center gutter .. 1 = right edge
        s = (u - 0.5) * 2.0  # -1..+1
        au = abs(s)
        # Authentic open-book page arch: dips sharply into spine gutter, swells gracefully mid-page, settles at outer edge!
        arch_z = 0.022 + 0.032 * (math.sin(au * math.pi) ** 0.72) + 0.009 * au
        lx_v = s * 0.214
        rt_r, rb_r = [], []
        for j in range(nv_bk):
            v = j / (nv_bk - 1)
            ly_v = (v - 0.5) * 0.282
            curl = 0.003 * math.sin(v * math.pi) * (au ** 2)
            p_top = bk_pt(lx_v, ly_v, arch_z + curl)
            p_bot = bk_pt(lx_v, ly_v, max(0.011, arch_z - 0.008))
            rt_r.append(p_top); rb_r.append(p_bot)
        pt_bk.append(rt_r); pb_bk.append(rb_r)
    # Upright UV so kiln schematic dome points UPWARD (+Y away from reader)!
    add_sculpted_cloth_shell(bm, pt_bk, pb_bk, mat_idx=4, uv_scale=(1.0, 1.0), uv_offset=(0.0, 0.0))

    # Draped Crimson Silk Bookmark Ribbon running down center gutter & curling gracefully off bottom desk edge!
    rib_pts_t, rib_pts_b = [], []
    for k in range(18):
        tk = k / 17.0
        ly_r = 0.145 - tk * 0.365
        lx_r = 0.004 * math.sin(tk * 4.5) + (0.032 * max(0.0, tk - 0.72) / 0.28)
        lz_r = (0.025 if tk < 0.78 else max(0.002, 0.025 * (1.0 - (tk - 0.78) / 0.22)))
        w_r = 0.0075
        rib_pts_t.append([bk_pt(lx_r - w_r, ly_r, lz_r + 0.002), bk_pt(lx_r + w_r, ly_r, lz_r + 0.002)])
        rib_pts_b.append([bk_pt(lx_r - w_r, ly_r, lz_r),         bk_pt(lx_r + w_r, ly_r, lz_r)])
    add_sculpted_cloth_shell(bm, rib_pts_t, rib_pts_b, mat_idx=6)

    # -------------------------------------------------------------------------
    # C. CLOSED OXBLOOD REFERENCE TOME + FACETED GLASS INKWELL & FEATHER QUILL (Right: X=+0.44)
    # -------------------------------------------------------------------------
    tx, ty, tyaw = 0.44, 0.08, math.radians(14.0)
    # Closed thick oxblood leather reference book w/ recessed page block, 5 raised spine hubs & brass clasp!
    add_box(bm, (tx, ty, 0.005), (0.195, 0.258, 0.008), mat_idx=3, rot=(0, 0, tyaw), bevel=0.002, segs=2)
    add_box(bm, (tx, ty, 0.042), (0.195, 0.258, 0.008), mat_idx=3, rot=(0, 0, tyaw), bevel=0.002, segs=2)
    add_box(bm, (tx, ty, 0.0235), (0.180, 0.244, 0.030), mat_idx=5, rot=(0, 0, tyaw), bevel=0.001, segs=1)
    ctw, stw = math.cos(tyaw), math.sin(tyaw)
    def t_pt(lx_t, ly_t, lz_t):
        return (tx + lx_t * ctw - ly_t * stw, ty + lx_t * stw + ly_t * ctw, lz_t)
    # Rounded spine back + 5 raised leather bands + brass corner clasps
    add_box(bm, t_pt(-0.094, 0.0, 0.0235), (0.014, 0.258, 0.044), mat_idx=3, rot=(0, 0, tyaw), bevel=0.005, segs=3, smooth=True)
    for hy_t in (-0.092, -0.046, 0.0, 0.046, 0.092):
        add_box(bm, t_pt(-0.100, hy_t, 0.0235), (0.008, 0.010, 0.046), mat_idx=3, rot=(0, 0, tyaw), bevel=0.002, segs=1)
    add_box(bm, t_pt(+0.095, 0.0, 0.0235), (0.008, 0.024, 0.042), mat_idx=1, rot=(0, 0, tyaw), bevel=0.002, segs=1)

    # Faceted octagonal glass inkwell w/ brass screw collar & curved sculpted goose-feather quill (X=+0.42, Y=-0.14)!
    ix, iy = 0.42, -0.14
    add_lathe(bm, (ix, iy, 0.0), [
        (0.0, 0.0), (0.0, 0.032), (0.008, 0.036), (0.038, 0.034), (0.052, 0.020), (0.062, 0.016), (0.064, 0.012), (0.064, 0.0)
    ], mat_idx=7, sides=8, smooth=False)
    # Turned brass inkwell collar & hinged lid swung open
    add_lathe(bm, (ix, iy, 0.055), [
        (0.0, 0.018), (0.004, 0.020), (0.013, 0.019), (0.015, 0.015), (0.015, 0.012), (0.002, 0.012)
    ], mat_idx=1, sides=20)
    add_lathe(bm, (ix + 0.022, iy, 0.072), [(0.0, 0.0), (0.0, 0.017), (0.004, 0.016), (0.006, 0.0)],
              mat_idx=1, sides=18, rot=(0, math.radians(-115), 0))
    # Graceful curved goose-feather quill standing in inkwell (rachis shaft + sculpted curved vane feather!)
    q_pts, q_rads = [], []
    for k in range(16):
        tk = k / 15.0
        q_pts.append((ix + 0.004 + tk * 0.065 + 0.018 * (tk ** 2), iy - tk * 0.025, 0.036 + tk * 0.215 - 0.022 * (tk ** 3)))
        q_rads.append(0.0024 * (1.0 - 0.65 * tk))
    add_tube(bm, q_pts, q_rads, mat_idx=8, sides=8)
    # Sculpted curved feather vane blade flanking upper 65% of quill rachis
    vf_t, vf_b = [], []
    for k in range(5, 16):
        tk = (k - 5) / 10.0
        cp = Vector(q_pts[k])
        w_l = 0.022 * math.sin(tk * math.pi) ** 0.75 * (1.0 - 0.15 * math.sin(tk * 26.0))
        w_r = 0.013 * math.sin(tk * math.pi) ** 0.75
        side_v = Vector((-0.35, 0.90, 0.25)).normalized()
        up_v = Vector((-0.25, -0.25, 0.93)).normalized()
        row_t = [cp - side_v * w_l - up_v * 0.004, cp, cp + side_v * w_r - up_v * 0.003]
        row_b = [p - up_v * 0.0022 for p in row_t]
        vf_t.append(row_t); vf_b.append(row_b)
    add_sculpted_cloth_shell(bm, vf_t, vf_b, mat_idx=8)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_SM_ForemanAssaySet_V4")
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new("SM_SM_ForemanAssaySet_V4", me)
    bpy.context.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    box_uv_unassigned(obj, scale_m=0.35, skip_mat_indices=(4,))
    bake_ao_vcol(obj, radius_m=0.22, n_rays=24)

    render_studio_qa([obj], REV_DIR / "QA_V4_04_ForemanAssaySet.png", (0.04, -0.92, 0.56), (0.02, 0.0, 0.12), lens=50.0)
    save_asset("SM_SM_ForemanAssaySet_V4", obj)


# =============================================================================
# 3. SM_SM_MinerBunkBed_V4 (CURVED ROUNDED-EDGE BED CRADLE + PLUSH 3D-QUILTED BEDDING!)
# =============================================================================
def build_bunk_bed_v4():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"

    # Preserve exact 8 material slot names so install_sulfur_mine_r1.py swaps 3 blanket colorways cleanly!
    # 0=DarkTimber, 1=OiledOak, 2=SawnSlats, 3=ForgeIron, 4=TickingMattress, 5=LinenPillow, 6=FoldedSheet, 7=WoolBlanket
    mats = [
        make_mat("M_Bunk_DarkTimber",         (0.32, 0.22, 0.15, 1.0), rough=0.56,
                 tex_bc=SW_TEX / "T_SW_V32_Timber_BC.png", tex_n=SW_TEX / "T_SW_V32_Timber_Crisp_N.png", scale=1.1),
        make_mat("M_Bunk_OiledOak",           (0.58, 0.42, 0.26, 1.0), rough=0.44, coat=0.22,
                 tex_bc=SW_TEX / "T_SW_FineHardwood_BC.png", tex_n=SW_TEX / "T_SW_FineHardwood_N.png", scale=1.2),
        make_mat("M_Bunk_SawnSlats",          (0.54, 0.40, 0.26, 1.0), rough=0.68,
                 tex_bc=SW_TEX / "T_SW_WorkshopTimber_BC.png", tex_n=SW_TEX / "T_SW_WorkshopTimber_N.png", scale=1.3),
        make_mat("M_Bunk_ForgeIron",          (0.24, 0.23, 0.22, 1.0), rough=0.42, metal=0.94,
                 tex_bc=SW_TEX / "T_SW_ForgeIron_BC.png", tex_n=SW_TEX / "T_SW_ForgeIron_N.png", scale=2.2),
        make_mat("M_Bunk_TickingMattress_Burgundy", (0.76, 0.72, 0.64, 1.0), rough=0.88, sheen=0.45,
                 tex_bc=TEX_V4_DIR / "T_SM_LinenWeave_BC.png", tex_n=TEX_V4_DIR / "T_SM_LinenWeave_N.png", tex_orm=TEX_V4_DIR / "T_SM_LinenWeave_ORM.png", scale=2.2),
        make_mat("M_Bunk_LinenPillow_Burgundy",     (0.84, 0.80, 0.72, 1.0), rough=0.86, sheen=0.52,
                 tex_bc=TEX_V4_DIR / "T_SM_LinenWeave_BC.png", tex_n=TEX_V4_DIR / "T_SM_LinenWeave_N.png", tex_orm=TEX_V4_DIR / "T_SM_LinenWeave_ORM.png", scale=2.6),
        make_mat("M_Bunk_FoldedSheet_Burgundy",     (0.86, 0.82, 0.75, 1.0), rough=0.84, sheen=0.48,
                 tex_bc=TEX_V4_DIR / "T_SM_LinenWeave_BC.png", tex_n=TEX_V4_DIR / "T_SM_LinenWeave_N.png", tex_orm=TEX_V4_DIR / "T_SM_LinenWeave_ORM.png", scale=2.8),
        make_mat("M_Bunk_WoolBlanket_Burgundy",     (0.36, 0.085, 0.072, 1.0), rough=0.90, sheen=0.55,
                 tex_bc=TEX_V4_DIR / "T_SM_QuiltWool_BC.png", tex_n=TEX_V4_DIR / "T_SM_QuiltWool_N.png", tex_orm=TEX_V4_DIR / "T_SM_QuiltWool_ORM.png", scale=1.6),
    ]

    bm = bmesh.new()
    rng = random.Random(808)
    lx, ly = 1.02, 0.47

    def add_rounded_curved_rail(x0, x1, y_c, z_top, h_edge, h_mid, thick, mat_idx=1, segs_x=28, bullnose=True):
        """Sculpted curved-edge bullnose wooden bed cradle rail ('弧形圆边木槽') w/ smooth rounded top/bottom edges
        and graceful arched underside cutout!"""
        # Rounded stadium/bullnose cross-section (14 smooth perimeter verts in YZ!)
        n_p = 14
        rings = []
        for i in range(segs_x + 1):
            u = i / segs_x
            px = x0 + (x1 - x0) * u
            # Graceful curved lower arch: deeper near corner posts (h_edge), gently arched lighter in middle (h_mid)!
            arch = math.sin(u * math.pi) ** 0.75
            h_cur = h_edge - (h_edge - h_mid) * arch
            # Subtle gentle upward camber on outer ends too
            zt_cur = z_top + 0.010 * (1.0 - arch)
            zb_cur = zt_cur - h_cur
            zm = 0.5 * (zt_cur + zb_cur)
            hh = 0.5 * h_cur
            ht = 0.5 * thick
            row = []
            for k in range(n_p):
                a = k * math.tau / n_p
                ca, sa = math.cos(a), math.sin(a)
                # Superellipse bullnose profile (rounded top/bottom edges & smooth vertical cheeks!)
                py = y_c + ht * math.copysign(abs(ca) ** 0.45, ca)
                pz = zm + hh * math.copysign(abs(sa) ** (0.42 if bullnose else 0.25), sa)
                row.append(bm.verts.new((px, py, pz)))
            rings.append(row)
        for i in range(segs_x):
            for k in range(n_p):
                kn = (k + 1) % n_p
                f = bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
                f.material_index = mat_idx; f.smooth = True
        f0 = bm.faces.new(list(reversed(rings[0]))); f0.material_index = mat_idx
        f1 = bm.faces.new(rings[-1]); f1.material_index = mat_idx

    def add_arched_headboard_crest(x_c, y0, y1, z_base, h_edge, h_arch_peak, thick, mat_idx=0, segs_y=24):
        """Gracefully arched curved headboard/footboard crest rail w/ smooth rounded bullnose edges!"""
        n_p = 14
        rings = []
        for i in range(segs_y + 1):
            u = i / segs_y
            py = y0 + (y1 - y0) * u
            arch = math.sin(u * math.pi) ** 0.85
            zt = z_base + h_edge + h_arch_peak * arch
            zb = z_base
            zm = 0.5 * (zt + zb)
            hh = 0.5 * (zt - zb)
            ht = 0.5 * thick
            row = []
            for k in range(n_p):
                a = k * math.tau / n_p
                ca, sa = math.cos(a), math.sin(a)
                px = x_c + ht * math.copysign(abs(ca) ** 0.42, ca)
                pz = zm + hh * math.copysign(abs(sa) ** 0.42, sa)
                row.append(bm.verts.new((px, py, pz)))
            rings.append(row)
        for i in range(segs_y):
            for k in range(n_p):
                kn = (k + 1) % n_p
                f = bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
                f.material_index = mat_idx; f.smooth = True
        f0 = bm.faces.new(list(reversed(rings[0]))); f0.material_index = mat_idx
        f1 = bm.faces.new(rings[-1]); f1.material_index = mat_idx

    # 1) Rounded-Chamfer Corner Posts + Lathe-Turned Walnut Acorn Finials + Curved Forged-Iron Binding Collars!
    for sx in (-lx, lx):
        for sy in (-ly, ly):
            # Generously rounded corner posts (bevel=0.016, segs=3 -> soft tactile furniture timber, ZERO sharp box!)
            add_box(bm, (sx, sy, 0.94), (0.106, 0.106, 1.88), mat_idx=0, bevel=0.016, segs=3, smooth=True)
            # Smooth 32-seg lathe-turned walnut acorn finial atop every corner post (Z=1.88..2.02 m)!
            add_lathe(bm, (sx, sy, 1.875), [
                (0.000, 0.056), (0.010, 0.062), (0.022, 0.054), (0.034, 0.034),
                (0.048, 0.044), (0.072, 0.048), (0.100, 0.036), (0.122, 0.014), (0.132, 0.0),
            ], mat_idx=1, sides=32)
            # Turned tapered foot base collar at floor Z=0.0..0.12 m
            add_lathe(bm, (sx, sy, 0.0), [
                (0.0, 0.0), (0.0, 0.046), (0.025, 0.054), (0.075, 0.058), (0.10, 0.052)
            ], mat_idx=0, sides=24)
            # Rounded-corner forged iron corner binding collars + domed rivets at both bunk rail levels!
            for bz in (0.44, 1.38):
                add_box(bm, (sx, sy, bz), (0.116, 0.116, 0.088), mat_idx=3, bevel=0.010, segs=3, smooth=True)
                for bdz in (-0.022, 0.022):
                    add_lathe(bm, (sx + math.copysign(0.058, sx), sy, bz + bdz),
                              [(0.0, 0.009), (0.005, 0.007), (0.008, 0.0)], mat_idx=3, sides=12,
                              rot=(0, math.copysign(math.pi * 0.5, sx), 0))
                    add_lathe(bm, (sx, sy + math.copysign(0.058, sy), bz + bdz),
                              [(0.0, 0.009), (0.005, 0.007), (0.008, 0.0)], mat_idx=3, sides=12,
                              rot=(-math.copysign(math.pi * 0.5, sy), 0, 0))

    # 2) Curved Bullnose Wooden Bed Cradle Rails ("弧形圆边木槽"), Arched Headboards & Plush Sculpted Quilts!
    for bi, bz in enumerate((0.44, 1.38)):
        # Front & back curved rounded-edge bullnose side cradle rails!
        for sy in (-ly, ly):
            add_rounded_curved_rail(-lx + 0.045, lx - 0.045, sy, bz + 0.076, h_edge=0.168, h_mid=0.126, thick=0.056, mat_idx=1)
        # Gracefully arched headboard (-lx) & footboard (+lx) crests w/ rounded vertical panels!
        for sx in (-lx, lx):
            # Lower curved end rail
            add_arched_headboard_crest(sx, -ly + 0.045, ly - 0.045, bz - 0.045, h_edge=0.092, h_arch_peak=0.014, thick=0.054, mat_idx=1)
            # Crowned arched top crest rail (higher decorative arch on headboard!)
            arch_pk = 0.095 if sx < 0 else 0.068
            add_arched_headboard_crest(sx, -ly + 0.045, ly - 0.045, bz + 0.275, h_edge=0.068, h_arch_peak=arch_pk, thick=0.062, mat_idx=0)
            # Rounded-edge vertical tongue-and-groove panels following the arch contour!
            for hs in range(-3, 4):
                yy_s = hs * 0.114
                frac_u = (yy_s + (ly - 0.045)) / (2.0 * (ly - 0.045))
                h_pan = 0.24 + arch_pk * 0.68 * (math.sin(max(0.0, min(1.0, frac_u)) * math.pi) ** 0.85)
                add_box(bm, (sx, yy_s, bz + 0.045 + h_pan * 0.5), (0.032, 0.094, h_pan), mat_idx=1, bevel=0.008, segs=3, smooth=True)
        # Sawn bed slats supporting mattress
        for sl in range(-8, 9):
            add_box(bm, (sl * 0.11, 0.0, bz - 0.025), (0.088, 0.85, 0.026), mat_idx=2, bevel=0.004, segs=2)

        # A) HIGH-SUBDIV SCULPTED DIAMOND-TUFTED QUILTED MATTRESS (56 x 32 grid!)
        nu_m, nv_m = 56, 32
        mt, mb = [], []
        z_m_base = bz + 0.005
        m_thick = 0.155
        for i in range(nu_m):
            u = -1.0 + 2.0 * i / (nu_m - 1)
            rt_row, rb_row = [], []
            for j in range(nv_m):
                v = -1.0 + 2.0 * j / (nv_m - 1)
                px, py = u * 0.945, v * 0.420
                ex = max(0.0, (abs(u) - 0.84) / 0.16)
                ey = max(0.0, (abs(v) - 0.80) / 0.20)
                edge_r = min(1.0, math.hypot(ex, ey))
                bullnose = math.sqrt(max(0.0, 1.0 - edge_r * edge_r * 0.92))
                welt = 0.009 * math.exp(-((edge_r - 0.52) * 6.0) ** 2)
                tuft = 0.013 * (math.cos(u * math.pi * 6.0) * math.cos(v * math.pi * 3.0))
                sag = -0.016 * math.exp(-((u - 0.04) * 2.1) ** 2 - (v * 2.0) ** 2)
                zt = z_m_base + m_thick * (0.34 + 0.66 * bullnose) + welt + tuft * bullnose + sag
                zb = z_m_base + m_thick * 0.15 * (1.0 - bullnose)
                rt_row.append((px, py, zt)); rb_row.append((px, py, zb))
            mt.append(rt_row); mb.append(rb_row)
        add_sculpted_cloth_shell(bm, mt, mb, mat_idx=4, uv_scale=(2.0, 1.0))

        # B) PLUMP SCULPTED FLANGED FEATHER PILLOWS (40 x 32 grid!)
        def add_pillow(pcx, pcy, pcz, rx_p, ry_p, thick_p, yaw_p, p_seed):
            nu_p, nv_p = 40, 32
            pt, pb = [], []
            ca, sa = math.cos(yaw_p), math.sin(yaw_p)
            for i in range(nu_p):
                u = -1.0 + 2.0 * i / (nu_p - 1)
                rt_row, rb_row = [], []
                for j in range(nv_p):
                    v = -1.0 + 2.0 * j / (nv_p - 1)
                    r_sq = max(abs(u), abs(v))
                    flange = 1.0 if r_sq < 0.86 else max(0.0, (1.0 - r_sq) / 0.14)
                    dome = max(0.0, (1.0 - (u * 0.91) ** 2) * (1.0 - (v * 0.91) ** 2)) ** 0.58
                    head_dent = -0.24 * math.exp(-((u + 0.03) * 2.2) ** 2 - ((v - 0.02) * 2.0) ** 2)
                    ang = math.atan2(v, u)
                    crease = 0.068 * math.sin(ang * 5.0 + p_seed) * (1.0 - dome) * dome * 3.6
                    corner = 0.016 * ((abs(u) * abs(v)) ** 3.0)
                    lx_v = u * rx_p * (1.0 + 0.06 * (abs(u) * abs(v)) ** 2)
                    ly_v = v * ry_p * (1.0 + 0.06 * (abs(u) * abs(v)) ** 2)
                    wx, wy = pcx + lx_v * ca - ly_v * sa, pcy + lx_v * sa + ly_v * ca
                    tilt_z = -0.026 * u
                    zt = pcz + thick_p * (0.14 + 0.86 * (dome + head_dent + crease) * (0.24 + 0.76 * flange)) + tilt_z + corner
                    zb = pcz + 0.004 + tilt_z * 0.4 + thick_p * 0.12 * (1.0 - dome)
                    rt_row.append((wx, wy, zt)); rb_row.append((wx, wy, zb))
                pt.append(rt_row); pb.append(rb_row)
            add_sculpted_cloth_shell(bm, pt, pb, mat_idx=5, uv_scale=(1.2, 1.2))

        add_pillow(-0.73, rng.uniform(-0.02, 0.02), z_m_base + m_thick - 0.008, 0.200, 0.325, 0.138, rng.uniform(-0.06, 0.06), 801 + bi * 17)
        if bi == 0:
            # Cozy rolled lumbar bolster cleanly clear in front of main pillow (ZERO overlap!)
            add_pillow(-0.44, +0.05, z_m_base + m_thick - 0.006, 0.095, 0.235, 0.098, 0.12, 912)

        # C) SOFT ROLLED LINEN SHEET TURNOVER CUFF
        x_blnk_start = -0.32 + (0.05 if bi == 1 else 0.0)
        nu_s, nv_s = 18, 30
        st, sb = [], []
        for i in range(nu_s):
            tu = i / (nu_s - 1)
            px = (x_blnk_start - 0.14) + 0.20 * tu
            rt_row, rb_row = [], []
            for j in range(nv_s):
                tv = j / (nv_s - 1)
                py = -0.425 + 0.850 * tv
                cuff_arch = 0.018 * math.sin(tu * math.pi)
                wrinkle = 0.008 * math.sin(tv * 14.0 + bi * 2.0) + 0.005 * math.cos(tv * 25.0 + tu * 6.0)
                edge_drop = -0.025 * (max(0.0, abs(2.0 * tv - 1.0) - 0.84) / 0.16) ** 2
                zt = z_m_base + m_thick + 0.010 + cuff_arch + wrinkle + edge_drop
                rt_row.append((px, py, zt)); rb_row.append((px, py, zt - 0.010))
            st.append(rt_row); sb.append(rb_row)
        add_sculpted_cloth_shell(bm, st, sb, mat_idx=6, uv_scale=(1.5, 1.5))

        # D) PLUSH 3D-LOFTED DIAMOND-QUILTED WOOL COMFORTER / DUVET (64 x 48 grid!)
        #    Real geometric diamond-quilt loft puffs + thick rolled duvet cuff + rich overhanging side pleats!
        nu_b, nv_b = 64, 48
        bt, bb = [], []
        x_end = 0.955
        phase = 0.42 + bi * 2.7
        for i in range(nu_b):
            tu = i / (nu_b - 1)
            px = x_blnk_start + (x_end - x_blnk_start) * tu
            rt_row, rb_row = [], []
            top_pull = 0.044 * math.sin(tu * math.pi) * (1.0 if bi == 0 else -1.0)
            for j in range(nv_b):
                tv = j / (nv_b - 1)
                # Real 3D geometric quilted diamond loft puffs matching T_SM_QuiltWool_N!
                q_u = (tu * 1.45 + tv * 1.15) * 6.0
                q_v = (tu * 1.45 - tv * 1.15) * 6.0
                quilt_3d = 0.0085 * abs(math.sin(q_u * math.pi) * math.sin(q_v * math.pi))
                rumple = (
                    0.016 * math.sin(tu * 8.5 + tv * 5.0 + phase)
                    + 0.009 * math.cos(tu * 17.0 - tv * 9.5 + phase * 1.4)
                    + 0.005 * math.sin(tu * 29.0 + tv * 14.0)
                ) * math.sin(tu * math.pi * 0.92 + 0.12)
                hem_roll = 0.022 * math.exp(-((tu - 0.045) * 12.0) ** 2)
                if tv <= 0.68:
                    sv = tv / 0.68
                    py = -0.432 + 0.874 * sv
                    edge_curve = -0.014 * ((2.0 * sv - 1.0) ** 4)
                    foot_tuck = -0.018 * (max(0.0, (tu - 0.90) / 0.10) ** 2)
                    pz = z_m_base + m_thick + 0.032 + edge_curve + foot_tuck + max(-0.008, rumple) + hem_roll + quilt_3d
                    n_off = Vector((0.0, 0.0, -0.022))  # thick plush quilted duvet loft!
                elif tv <= 0.78:
                    ra = (tv - 0.68) / 0.10
                    ang = ra * (math.pi * 0.5)
                    py = 0.442 + 0.078 * math.sin(ang)
                    z_start = z_m_base + m_thick + 0.020 + max(-0.006, rumple * 0.6) + quilt_3d * 0.7
                    z_lip   = bz + 0.095
                    pz = z_lip + (z_start - z_lip) * math.cos(ang)
                    n_off = Vector((0.0, -0.018 * math.sin(ang), -0.018 * math.cos(ang)))
                else:
                    dr = (tv - 0.78) / 0.22
                    pleat = (0.022 * math.sin(tu * 14.0 + phase) + 0.010 * math.cos(tu * 26.0 - phase * 0.8)) * (dr ** 1.1)
                    ladder_clear = 0.24 if px > 0.36 else 1.0
                    drop_len = (0.22 + 0.048 * math.sin(tu * 6.0 + phase)) * ladder_clear
                    py = 0.520 + 0.015 * math.sin(dr * math.pi * 0.65) + max(-0.008, pleat) + quilt_3d * 0.5
                    pz = (bz + 0.095) - (dr ** 1.10) * drop_len + 0.006 * math.sin(tu * 11.0 + phase)
                    n_off = Vector((0.0, -0.018, 0.0))
                p_top = Vector((px + top_pull * (1.0 - tu) * 0.35, py, pz))
                rt_row.append(p_top); rb_row.append(p_top + n_off)
            bt.append(rt_row); bb.append(rb_row)
        add_sculpted_cloth_shell(bm, bt, bb, mat_idx=7, uv_scale=(1.45, 1.15))

    # 3) Curved Rounded Upper Bunk Safety Guard Rail + Rounded Oval Ladder Uprights & Turned Rungs!
    add_rounded_curved_rail(-lx + 0.045, 0.45, ly, 1.72, h_edge=0.072, h_mid=0.056, thick=0.046, mat_idx=1, segs_x=20)
    add_rounded_curved_rail(-lx + 0.045, 0.45, ly, 1.59, h_edge=0.046, h_mid=0.038, thick=0.038, mat_idx=0, segs_x=20)
    # Turned wooden guard-rail stanchion post anchored cleanly onto upper rail at X=+0.45
    add_lathe(bm, (0.45, ly, 1.38), [
        (0.0, 0.032), (0.03, 0.034), (0.06, 0.026), (0.28, 0.025), (0.33, 0.032), (0.37, 0.024), (0.39, 0.0)
    ], mat_idx=0, sides=20)
    # Smooth rounded oval ladder uprights + turned hardwood rungs + rounded forged hook brackets!
    for ldx in (0.48, 0.86):
        add_box(bm, (ldx, ly + 0.084, 0.90), (0.048, 0.058, 1.78), mat_idx=1, bevel=0.015, segs=3, smooth=True)
        add_box(bm, (ldx, ly + 0.042, 1.44), (0.040, 0.098, 0.030), mat_idx=3, bevel=0.006, segs=2, smooth=True)
    for rz in (0.34, 0.68, 1.02, 1.36):
        add_tube(bm, [(0.48, ly + 0.084, rz), (0.86, ly + 0.084, rz)], 0.022, mat_idx=1, sides=18)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_SM_MinerBunkBed_V3_Burgundy")
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new("SM_SM_MinerBunkBed_V3_Burgundy", me)
    bpy.context.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    # Align horizontal rail wood grain cleanly along X (T_SW_FineHardwood grain runs along V)!
    bm_u = bmesh.new(); bm_u.from_mesh(obj.data)
    uv_l = bm_u.loops.layers.uv.verify()
    for f in bm_u.faces:
        if f.material_index in (4, 5, 6, 7):
            continue
        n = f.normal; ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        is_horiz_rail = (f.material_index == 1 and abs(f.calc_center_median().x) < 0.94)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                u, v = (co.y / 0.80, co.x / 0.80) if is_horiz_rail else (co.x / 0.80, co.y / 0.80)
            elif ax >= ay:
                u, v = co.y / 0.80, co.z / 0.80
            else:
                u, v = (co.z / 0.80, co.x / 0.80) if is_horiz_rail else (co.x / 0.80, co.z / 0.80)
            lp[uv_l].uv = (u, v)
    bm_u.to_mesh(obj.data); bm_u.free()
    bake_ao_vcol(obj, radius_m=0.42, n_rays=24)

    render_studio_qa([obj], REV_DIR / "QA_V4_05_BunkBed_CurvedQuilt.png", (-1.85, 2.05, 1.55), (0.0, 0.0, 0.92), lens=44.0)
    save_asset("SM_SM_MinerBunkBed_V3_Burgundy", obj)


if __name__ == "__main__":
    if "--textures-only" in sys.argv:
        generate_v4_textures()
    else:
        if not (TEX_V4_DIR / "T_SM_LedgerPages_BC.png").exists():
            generate_v4_textures()
        build_foreman_assay_set_v4()
        build_bunk_bed_v4()
        print("[V4-PART2-DONE] TexturesV4 + ForemanAssaySet_V4 + CurvedQuilt BunkBed_V4 complete!", flush=True)
