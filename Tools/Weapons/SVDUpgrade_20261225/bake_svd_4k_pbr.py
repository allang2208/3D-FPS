r"""SVD Dragunov AAA Upgrade (SVDUpgrade_20261225) — 4-Set Orthogonal MaxRects 4K UV + MikkTSpace + Embree 4 10-Map PBR Baker.

Executes full production baking pipeline for all 4 independent 4K texture sets:
  1. ReceiverMetal (19,672 LP / 20,844 HP tris) — cross-occluded against Furniture/high.npz
     + World-space 4K Cyrillic receiver markings (СВД, 7,62×54R, Izhmash ▲, 1994, ГН 4729, П/О safety detents,
       rear tangent sight ladder П 1..12)
  2. Furniture (28,420 LP / 74,116 HP tris) — cross-occluded against ReceiverMetal/high.npz
     + True matte glass-filled PA66 micro-grain, pebbled oiled saddle-brown leather cheek cushion, waxed linen stitching, EPDM rubber
  3. Magazines (4,612 LP / 4,612 HP tris) — shared 4K atlas for 10-rd Factory Mag, SM_DropMag_svd & 20-rd SM_SVD_ext_mag!
     (Mag20 shifted +250mm X during bake -> zero cross-AO shadow; clean self-AO for dropped ground mag!)
  4. OpticBridge (5,104 LP / 5,104 HP tris) — dedicated 4K CNC 7075-T6 hard-anodized bridge + laser T2..T22 rail markings!

Outputs:
  - 4 x 10 = 40 archival 4K PBR PNGs on F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1\Textures\<Set>\
  - 4 x 2K UV Layout Proof PNGs on F:\FPSGAMEData\ArtReviews\Weapons\SVDUpgrade_20261225\Model_R1\UV_01..04_*.png
  - pbr_bake_manifest.json on F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1\
"""
import json, math, subprocess, sys, time
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt

sys.dont_write_bytecode = True
LMG_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
sys.path.insert(0, str(LMG_TOOLS))
sys.path.insert(0, r"F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py")

from lmg201_v3_uv_packer import unwrap_and_pack_npz
from lmg201_v3_baker import unit, vec, blur, srgb, raster_uv, make_embree_scene, mix3, raycast

cv2.setNumThreads(6)

BL = r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\SVDUpgrade_20261225\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\SVDUpgrade_20261225\Model_R1")
REV_ROOT.mkdir(parents=True, exist_ok=True)

# ==============================================================================
# 1. PHYSICALLY CALIBRATED IZHMASH SVD MODERN POLYMER PBR PALETTE (14 Material IDs)
#    Synced 1:1 with build_svd_model_r1_hilo.py MAT_NAME_TO_ID!
#    [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
# ==============================================================================
PALETTE = np.array([
    [0.0000, 0.0000, 0.0000, 0.00, 0.50, 0.0000],  # 00 unused
    [0.0155, 0.0170, 0.0200, 0.88, 0.37, 0.0072],  # 01 MAT_RECEIVER_STEEL  (Milled Izhmash Black-Oxide Steel)
    [0.0115, 0.0126, 0.0152, 0.85, 0.41, 0.0082],  # 02 MAT_STAMPED_STEEL   (Ribbed Stamped Dust Cover / Mag / Saddle)
    [0.0185, 0.0202, 0.0242, 0.91, 0.33, 0.0056],  # 03 MAT_BARREL_STEEL    (Blued Chrome-Lined Heavy Barrel)
    [0.1180, 0.1250, 0.1360, 0.95, 0.25, 0.0044],  # 04 MAT_MACHINED_STEEL  (Satin Brushed Bolt / Handle / Sling / Rivets)
    [0.0075, 0.0085, 0.0102, 0.86, 0.34, 0.0052],  # 05 MAT_BLACK_OXIDE     (Deep Oxide Controls / Fasteners)
    [0.0022, 0.0025, 0.0030, 0.15, 0.88, 0.0020],  # 06 MAT_CAVITY_DARK     (Bore / Inner Receiver / Recess)
    [0.0040, 0.0043, 0.0050, 0.00, 0.62, 0.0082],  # 07 MAT_POLYAMIDE       (Sleek Matte Black Glass-Filled PA66 Furniture)
    [0.0026, 0.0028, 0.0033, 0.00, 0.76, 0.0150],  # 08 MAT_POLY_CHECKERED  (Stippled Grip Panel & Cut Interface Cap)
    [0.0235, 0.0066, 0.0024, 0.00, 0.58, 0.0320],  # 09 MAT_LEATHER_CHEEK   (Matte Full-Grain Saddle-Brown Leather)
    [0.1550, 0.1020, 0.0520, 0.00, 0.82, 0.0140],  # 10 MAT_STITCH_THREAD   (Waxed Cream Linen Saddle Stitching)
    [0.0038, 0.0041, 0.0047, 0.00, 0.85, 0.0105],  # 11 MAT_EPDM_RUBBER     (Vulcanized Matte Black Recoil Pad)
    [0.0195, 0.0215, 0.0255, 0.82, 0.35, 0.0068],  # 12 MAT_BRIDGE_ALU      (CNC 7075-T6 Hard-Anodized Optic Bridge)
    [0.3150, 0.2180, 0.0740, 0.93, 0.26, 0.0036],  # 13 MAT_BRASS_CASE      (7.62x54R Rimmed Brass Cartridge Case)
    [0.3550, 0.1360, 0.0540, 0.94, 0.24, 0.0034],  # 14 MAT_COPPER_BULLET   (7.62x54R Copper-Jacketed Spire Bullet)
], dtype=np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 00
    [0.24, 0.34, 0.46],  # 01 Receiver Steel
    [0.18, 0.24, 0.34],  # 02 Stamped Steel
    [0.36, 0.44, 0.54],  # 03 Barrel Steel
    [0.78, 0.82, 0.86],  # 04 Machined Steel
    [0.14, 0.16, 0.22],  # 05 Black Oxide
    [0.08, 0.08, 0.08],  # 06 Cavity Dark
    [0.22, 0.52, 0.34],  # 07 Polyamide
    [0.14, 0.36, 0.22],  # 08 Poly Checkered
    [0.64, 0.30, 0.12],  # 09 Leather Cheek
    [0.95, 0.84, 0.54],  # 10 Stitch Thread
    [0.32, 0.26, 0.42],  # 11 EPDM Rubber
    [0.44, 0.54, 0.64],  # 12 Bridge Alu
    [0.90, 0.74, 0.22],  # 13 Brass Case
    [0.92, 0.42, 0.16],  # 14 Copper Bullet
], dtype=np.float32)


def load_font(sz, cyrillic=False):
    cands = (
        ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/consolab.ttf")
        if cyrillic else
        ("C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/consolab.ttf")
    )
    for p in cands:
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def build_svd_world_masks():
    """Pre-rasterize crisp 2K Cyrillic Izhmash arsenal markings, safety detents, sight ladder & 1913 T-numbers."""
    # 1) Port (+X) Forward Receiver Pocket (cleanly ABOVE Z=18 pin!): ▲ СВД · 7,62×54R / ИЖМАШ · 1994 · ГН 4729
    im_pf = Image.new("L", (1280, 440), 0)
    dr = ImageDraw.Draw(im_pf)
    tri = [(132, 44), (56, 186), (208, 186)]
    dr.polygon(tri, outline=245, width=9)
    dr.line([(132, 76), (132, 168)], fill=245, width=9)
    dr.polygon([(132, 64), (110, 110), (154, 110)], fill=245)
    dr.line([(112, 154), (132, 172), (152, 154)], fill=230, width=6)
    dr.text((254, 38),  "СВД", fill=255, font=load_font(148, cyrillic=True))
    dr.text((624, 86),  "7,62×54R", fill=232, font=load_font(88, cyrillic=True))
    dr.line([(56, 224), (1216, 224)], fill=175, width=5)
    dr.text((64, 260),  "ИЖМАШ  ·  1994  ·  ГН 4729", fill=232, font=load_font(78, cyrillic=True))
    arr_pf = np.asarray(im_pf, dtype=np.float32) / 255.0

    # 2) Port (+X) Rear Pocket (cleanly ABOVE Y=48/Z=14 pin!): СВД № ГН 4729
    im_pr = Image.new("L", (960, 400), 0)
    dr = ImageDraw.Draw(im_pr)
    dr.text((64, 48),  "СВД", fill=245, font=load_font(138, cyrillic=True))
    dr.line([(64, 212), (888, 212)], fill=165, width=5)
    dr.text((66, 246), "№ ГН 4729", fill=224, font=load_font(88, cyrillic=True))
    arr_pr = np.asarray(im_pr, dtype=np.float32) / 255.0

    # 3) Starboard (-X) Rear Pocket (cleanly clear of takedown latch & Z=14 pin!): СВД · 7,62×54R · 1994
    im_sr = Image.new("L", (920, 440), 0)
    dr = ImageDraw.Draw(im_sr)
    dr.text((58, 44),  "СВД", fill=250, font=load_font(142, cyrillic=True))
    dr.text((60, 204), "7,62×54R · 1994", fill=226, font=load_font(74, cyrillic=True))
    dr.line([(58, 304), (860, 304)], fill=160, width=5)
    dr.text((60, 330), "ИЖМАШ  ГН 4729", fill=215, font=load_font(60, cyrillic=True))
    arr_sr = np.asarray(im_sr, dtype=np.float32) / 255.0

    # 4) Starboard Safety Selector Detent Marks: П (Safe) and О (Fire)
    im_p = Image.new("L", (220, 180), 0)
    ImageDraw.Draw(im_p).text((52, 16), "П", fill=255, font=load_font(132, cyrillic=True))
    arr_p = np.asarray(im_p, dtype=np.float32) / 255.0

    im_o = Image.new("L", (220, 180), 0)
    ImageDraw.Draw(im_o).text((46, 16), "О", fill=255, font=load_font(132, cyrillic=True))
    arr_o = np.asarray(im_o, dtype=np.float32) / 255.0

    # 5) Rear Tangent Iron Sight Elevation Ladder (П, 1..12)
    im_rs = Image.new("L", (320, 1120), 0)
    dr = ImageDraw.Draw(im_rs)
    f_rs = load_font(56, cyrillic=True)
    # Bottom (rear, +Y) = П (battle zero), moving forward (-Y) = 1 .. 12!
    labels = ["12", "11", "10", "9", "8", "7", "6", "5", "4", "3", "2", "1", "П"]
    for idx_l, lab in enumerate(labels):
        yy = 48 + idx_l * 82
        dr.line([(36, yy + 28), (112, yy + 28)], fill=210, width=5)
        dr.line([(208, yy + 28), (284, yy + 28)], fill=210, width=5)
        x_t = 128 if len(lab) == 2 else 144
        dr.text((x_t, yy - 4), lab, fill=255, font=f_rs)
    arr_rs = np.asarray(im_rs, dtype=np.float32) / 255.0

    # 6) Optic Bridge Top 1913 Rail T-Numbers (T2..T22)
    t_masks = {}
    f_tn = load_font(36, cyrillic=False)
    for num in range(2, 24, 2):
        im_n = Image.new("L", (96, 48), 0)
        ImageDraw.Draw(im_n).text((12, 5), f"T{num}", fill=235, font=f_tn)
        t_masks[num] = np.asarray(im_n, dtype=np.float32) / 255.0

    return arr_pf, arr_pr, arr_sr, arr_p, arr_o, arr_rs, t_masks


M_PF, M_PR, M_SR, M_SAFE_P, M_FIRE_O, M_REARSIGHT, M_TNUM = build_svd_world_masks()


def stamp_yz_side(mask_2d, pos, wn_x, side_sign, y0, y1, z0, z1, x_lo, x_hi, mat_mask):
    """Project 2D PIL mask cleanly onto +X (Port, side_sign=+1) or -X (Starboard, side_sign=-1) flat face!
    SVD WPN_root convention: -Y=Muzzle(forward), +Y=Stock(rear), +X=Port(left), -X=Starboard(right), +Z=Up.
      - Looking at Port (+X): Left = -Y (y0), Right = +Y (y1) -> u = (py - y0)/(y1 - y0)
      - Looking at Stbd (-X): Left = +Y (y1), Right = -Y (y0) -> u = (y1 - py)/(y1 - y0)
    """
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
    sel = (
        mat_mask
        & ((wn_x * side_sign) > 0.78)
        & (px >= x_lo) & (px <= x_hi)
        & (py >= y0) & (py <= y1)
        & (pz >= z0) & (pz <= z1)
    )
    if not np.any(sel):
        return np.zeros(pos.shape[:2], dtype=np.float32)
    mh, mw = mask_2d.shape
    u = ((py - y0) / (y1 - y0)) if side_sign > 0 else ((y1 - py) / (y1 - y0))
    v = (z1 - pz) / (z1 - z0)
    ix = np.clip((u[sel] * (mw - 1)).astype(np.int32), 0, mw - 1)
    iy = np.clip((v[sel] * (mh - 1)).astype(np.int32), 0, mh - 1)
    out = np.zeros(pos.shape[:2], dtype=np.float32)
    out[sel] = mask_2d[iy, ix]
    return out


def stamp_top_xy(mask_2d, pos, wn_z, x0, x1, y0, y1, z_lo, z_hi, mat_mask):
    """Project 2D PIL mask upright from shooter POV looking forward (-Y=top, +Y=bottom, +X=left, -X=right)."""
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
    sel = (
        mat_mask
        & (wn_z > 0.85)
        & (pz >= z_lo) & (pz <= z_hi)
        & (px >= x0) & (px <= x1)
        & (py >= y0) & (py <= y1)
    )
    if not np.any(sel):
        return np.zeros(pos.shape[:2], dtype=np.float32)
    mh, mw = mask_2d.shape
    u = (x1 - px) / (x1 - x0)  # +X = left (u=0), -X = right (u=1)
    v = (py - y0) / (y1 - y0)  # -Y = top (v=0), +Y = bottom (v=1)
    ix = np.clip((u[sel] * (mw - 1)).astype(np.int32), 0, mw - 1)
    iy = np.clip((v[sel] * (mh - 1)).astype(np.int32), 0, mh - 1)
    out = np.zeros(pos.shape[:2], dtype=np.float32)
    out[sel] = mask_2d[iy, ix]
    return out


def apply_stamped_mark(rgb, rough, metal, micro_h, mask_f, strength=0.76, paint_rgb=(0.36, 0.37, 0.39), depth_h=0.022):
    if not np.any(mask_f > 0.02):
        return rgb, rough, metal, micro_h
    e = np.clip(mask_f * strength, 0.0, 1.0)
    p_rgb = np.array(paint_rgb, dtype=np.float32)
    rgb = rgb * (1.0 - e[:, :, None]) + p_rgb * e[:, :, None]
    rough = rough * (1.0 - e * 0.45) + 0.46 * (e * 0.45)
    metal = metal * (1.0 - e * 0.55) + 0.22 * (e * 0.55)
    micro_h = micro_h - e * np.float32(depth_h)
    return rgb, rough, metal, micro_h


def post_receiver_metal(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    wn_x, wn_z = S[:, :, 3], S[:, :, 5]
    is_recv = (M == 1)
    # 1) Port (+X) Forward Receiver Pocket (Z=[21.5..37.5], 100% clear above Z=18.0 pin & sleek pocket floor Z=13.8!):
    m_pf = stamp_yz_side(M_PF, pos, wn_x, +1.0, -180.5, -129.5, 21.5, 37.5, 13.5, 15.6, is_recv)
    rgb, rough, metal, micro_h = apply_stamped_mark(rgb, rough, metal, micro_h, m_pf, strength=0.78, paint_rgb=(0.39, 0.40, 0.42), depth_h=0.026)

    # 2) Port (+X) Rear Receiver Pocket (Z=[21.2..37.0], 100% clear above Y=48/Z=16.5 pin!):
    m_pr = stamp_yz_side(M_PR, pos, wn_x, +1.0, 34.5, 70.5, 21.2, 37.0, 13.5, 15.6, is_recv)
    rgb, rough, metal, micro_h = apply_stamped_mark(rgb, rough, metal, micro_h, m_pr, strength=0.72, paint_rgb=(0.37, 0.38, 0.40), depth_h=0.024)

    # 3) Starboard (-X) Rear Receiver Pocket (Y=[14.5..44.5], Z=[20.5..36.8], 100% clear of takedown latch & pin!):
    m_sr = stamp_yz_side(M_SR, pos, wn_x, -1.0, 14.5, 44.5, 20.5, 36.8, -15.6, -13.5, is_recv)
    rgb, rough, metal, micro_h = apply_stamped_mark(rgb, rough, metal, micro_h, m_sr, strength=0.72, paint_rgb=(0.37, 0.38, 0.40), depth_h=0.024)

    # 4) Starboard (-X) Safety Selector Detents: П (upper rail Z=[39.4..45.4]) & О (lower rail Z=[1.5..8.5]!)
    m_sp = stamp_yz_side(M_SAFE_P, pos, wn_x, -1.0, -82.0, -70.0, 39.4, 45.4, -16.8, -15.0, is_recv)
    m_fo = stamp_yz_side(M_FIRE_O, pos, wn_x, -1.0, -82.0, -70.0,  1.5,  8.5, -16.8, -15.0, is_recv)
    rgb, rough, metal, micro_h = apply_stamped_mark(rgb, rough, metal, micro_h, m_sp, strength=0.88, paint_rgb=(0.48, 0.49, 0.51), depth_h=0.030)
    rgb, rough, metal, micro_h = apply_stamped_mark(rgb, rough, metal, micro_h, m_fo, strength=0.88, paint_rgb=(0.48, 0.49, 0.51), depth_h=0.030)

    # 5) Rear Tangent Iron Sight Elevation Ladder (П, 1..12) on Z = +73.60 mm flat leaf deck (Y=[-261..-212], X=[-5.2..+5.2]!)
    m_rs = stamp_top_xy(M_REARSIGHT, pos, wn_z, -5.2, 5.2, -261.0, -212.0, 73.1, 74.1, is_recv)
    rgb, rough, metal, micro_h = apply_stamped_mark(rgb, rough, metal, micro_h, m_rs, strength=0.92, paint_rgb=(0.64, 0.65, 0.66), depth_h=0.022)
    return rgb, rough, metal, micro_h, M


def post_furniture(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]

    # 1) Authentic full-grain pebbled Russian saddle leather micro-texture on Cheek Pad (M == 9)!
    is_leather = (M == 9)
    if np.any(is_leather):
        # Multi-scale organic pebble cells in world space (seam-free across leather dome!)
        p1 = np.sin(px * 4.2 + py * 3.8 + pz * 2.1 + lobes * 0.65)
        p2 = np.cos(px * 3.5 - py * 4.4 + pz * 3.0 - lobes * 0.55)
        p3 = np.sin(py * 9.5 + px * 8.2 + lobes * 0.90)
        pebble = (0.50 * p1 * p2 + 0.30 * p3 + 0.20 * np.clip(lobes * 0.45, -1.0, 1.0)).astype(np.float32)
        micro_h = np.where(is_leather, micro_h + pebble * np.float32(0.028), micro_h)
        # Subtle warm saddle-oil patina on top crown (high Z) & darker creasing near welt/stitch line!
        crown_t = np.clip((pz - 46.0) / 13.0, 0.0, 1.0)
        rgb = np.where(
            is_leather[:, :, None],
            rgb * (0.86 + 0.28 * crown_t[:, :, None]) + (crown_t * 0.0045)[:, :, None] * np.array([1.2, 0.55, 0.20], dtype=np.float32),
            rgb,
        )
        # Slight satin cheek-rub polish on crown (0.52), drier matte in creases (0.66)
        rough = np.where(is_leather, np.clip(rough - crown_t * 0.07 + (1.0 - ao_full) * 0.12, 0.44, 0.78), rough)

    # 2) Subtle fine cross-checkering micro-bump strictly on Retained Grip texture panel (M == 8)
    is_chk = (M == 8)
    if np.any(is_chk):
        chk = (np.sin((py + pz) * (math.tau / 1.45)) * np.cos((py - pz) * (math.tau / 1.45))).astype(np.float32)
        micro_h = np.where(is_chk, micro_h + chk * np.float32(0.020), micro_h)

    return rgb, rough, metal, micro_h, M


def post_optic_bridge(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
    wn_z = S[:, :, 5]
    is_alu = (M == 12)
    # Stamp laser T2..T22 slot numbers along MIL-STD-1913 top rail (Z = +86.00 mm, Y in [-150..+75])!
    sel_all = is_alu & (wn_z > 0.85) & (pz >= 84.2) & (pz <= 86.4) & (np.abs(px) <= 3.0)
    if np.any(sel_all):
        etch = np.zeros(pos.shape[:2], dtype=np.float32)
        for slot_idx in range(2, 24, 2):
            # Recoil slots spaced every 10.0 mm starting from rear (+65 -> -145)
            yc = 70.0 - slot_idx * 10.0
            m = sel_all & (np.abs(py - yc) <= 2.3) & (np.abs(px) <= 2.1)
            if not np.any(m):
                continue
            mk = M_TNUM[slot_idx]
            mh, mw = mk.shape
            u = (2.1 - px[m]) / 4.2
            v = (py[m] - (yc - 2.3)) / 4.6
            ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
            iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
            etch[m] = mk[iy, ix]
        rgb, rough, metal, micro_h = apply_stamped_mark(rgb, rough, metal, micro_h, etch, strength=0.62, paint_rgb=(0.40, 0.41, 0.43), depth_h=0.015)
    return rgb, rough, metal, micro_h, M


def write_png(out_dir, prefix, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype("uint16" if bits == 16 else "uint8")
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = Path(out_dir) / f"T_SVD_Upgraded_{prefix}_{name}_4K.png"
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    return loc


def bake_svd_set(work_dir, out_tex_dir, prefix, N=4096, ao_dist=18.0, ao_samples=20, seed=25001,
                 custom_post_fn=None, neighbor_high_npz=None):
    t0 = time.time()
    work_dir = Path(work_dir)
    out_tex_dir = Path(out_tex_dir)
    out_tex_dir.mkdir(parents=True, exist_ok=True)

    L = dict(np.load(work_dir / "low.npz"))
    B = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy")
    low_meta  = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))
    H = dict(np.load(work_dir / "high.npz"))
    high_meta = json.loads((work_dir / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}

    print(f"\n=== EMBREE 4 FULL 10-MAP 4K PBR BAKE [{prefix}] ({N}x{N}) ===", flush=True)

    # Cross-set AO scene
    if neighbor_high_npz and Path(neighbor_high_npz).exists():
        nb = np.load(neighbor_high_npz)
        ao_p = np.concatenate([H["p"], nb["p"]], axis=0)
        ao_f = np.concatenate([H["f"], nb["f"] + len(H["p"])], axis=0)
    else:
        ao_p, ao_f = H["p"], H["f"]
    ao_scene, _ao_m = make_embree_scene(ao_p, ao_f, np.arange(len(ao_f), dtype=np.int32))

    # Rasterize UV triangles
    uv_px = (UV * N - 0.5).astype("float32")
    ids, ab = raster_uv(uv_px, N)
    pixels = np.flatnonzero(ids.ravel() >= 0)
    fid = ids.ravel()[pixels]
    order = np.argsort(fid, kind="stable")
    pixels = pixels[order]
    fid = fid[order]
    groups = L["i"][fid]
    ab_flat = ab.reshape(-1, 2)[pixels]

    buf = np.zeros((N * N, 12), dtype=np.float32)

    for oi_idx, rec in enumerate(low_meta):
        lo_i, hi_i = np.searchsorted(groups, [oi_idx, oi_idx + 1])
        if lo_i == hi_i:
            continue
        name = rec["name"]
        cage = float(rec.get("cage", 0.70))
        depth = float(rec.get("depth", 2.60))
        h_ids = [high_by_name[name]] if name in high_by_name else []
        chosen = np.flatnonzero(np.isin(H["i"], h_ids)) if h_ids else np.empty(0, dtype=np.int32)
        part_sc, _pm = make_embree_scene(H["p"], H["f"], chosen) if len(chosen) else (None, None)

        for a in range(lo_i, hi_i, 240000):
            q = slice(a, min(a + 240000, hi_i))
            fi = fid[q]
            u, v = ab_flat[q].T
            pos = mix3(L["p"][L["f"]], fi, u, v)
            normal = unit(mix3(B["n"], fi, u, v))
            t = mix3(B["t"], fi, u, v)
            t = unit(t - normal * np.sum(t * normal, axis=1)[:, None])
            b = np.cross(normal, t) * B["s"][fi, 0]

            hn = normal.copy()
            col_id = L["m"][fi].copy()
            h_val = np.zeros(len(fi), dtype="f")

            if len(chosen):
                hit, j, nn, dh = raycast(part_sc, H["n"], chosen, pos, normal, cage, depth)
                if len(j):
                    align = np.sum(normal[hit] * nn, axis=1) > -0.10
                    h_idx = np.flatnonzero(hit)[align]
                    j_ok = j[align]
                    hn[h_idx] = nn[align]
                    h_val[h_idx] = dh[align]
                    col_id[h_idx] = H["m"][j_ok]

            local_n = unit(np.stack([
                (t * hn).sum(1),
                (b * hn).sum(1),
                np.maximum(0.18, (normal * hn).sum(1)),
            ], axis=1))
            out_px = pixels[q]
            buf[out_px, :3] = pos + h_val[:, None] * normal
            buf[out_px, 3:6] = hn
            buf[out_px, 6:9] = local_n
            buf[out_px, 9] = h_val
            buf[out_px, 10] = col_id
            buf[out_px, 11] = oi_idx

    print(f"  High->Low raycast transfer done ({time.time()-t0:.1f}s)", flush=True)

    # 20-sample stratified cosine-hemisphere Embree 4 AO (2K -> smooth valid upsample to 4K!)
    rng_ao = np.random.default_rng(seed)
    full = (ids >= 0)
    base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
    for d_off in (1, N, N + 1):
        cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
        base_idx = np.where((~full.ravel()[base_idx]) & full.ravel()[cand], cand, base_idx)
    valid_half = np.flatnonzero(full.ravel()[base_idx.ravel()])
    ao_half = np.zeros(base_idx.size, dtype="f")
    for a in range(0, len(valid_half), 160000):
        grp = valid_half[a:a + 160000]
        vals = buf[base_idx.ravel()[grp]]
        p_ao = vals[:, :3]
        n_ao = vals[:, 3:6]
        ori = vec(p_ao + n_ao * 0.04)
        ax_ref = np.zeros_like(p_ao)
        ax_ref[:, 2] = 1.0
        ax_ref[np.abs(n_ao[:, 2]) > 0.87] = (0.0, 1.0, 0.0)
        t_ao = unit(np.cross(n_ao, ax_ref))
        b_ao = np.cross(n_ao, t_ao)
        theta = rng_ao.uniform(0.0, math.tau, len(p_ao)).astype("f")
        hits_acc = np.zeros(len(p_ao), dtype="f")
        for j in range(ao_samples):
            r2 = (j + rng_ao.random(len(p_ao), dtype=np.float32)) / ao_samples
            phi = theta + 2.3999632 * j
            zz = np.sqrt(1.0 - r2)
            rr = np.sqrt(r2)
            dirs = t_ao * (rr * np.cos(phi))[:, None] + b_ao * (rr * np.sin(phi))[:, None] + n_ao * zz[:, None]
            dist = ao_scene.run(ori, vec(dirs), query="DISTANCE")
            hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.35) * (dist > 0)
        ao_half[grp] = 1.0 - 0.82 * hits_acc / ao_samples
    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype("f")
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f"  {ao_samples}-sample Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    # Multi-scale organic micro-grain & subtle gun-oil patina
    rng = np.random.default_rng(seed + 91)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_peb = blur(raw, 0.52)
    mid_peb  = blur(raw, 1.45) * 3.2
    coarse_p = blur(rng.standard_normal((N, N), dtype=np.float32), 3.6) * 4.8
    lobes = np.clip(0.55 * fine_peb + 0.50 * mid_peb + 0.22 * coarse_p, -2.5, 2.5)

    macro_oil = cv2.resize(rng.standard_normal((48, 48), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((128, 128), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.45, -1.0, 1.0)

    is_metal = np.isin(M, [1, 2, 3, 4, 5, 12, 13, 14])
    is_poly  = np.isin(M, [7, 8, 11])
    tool = (np.sin(S[:, :, 1] * 8.5 + S[:, :, 2] * 3.4 + mid_peb * 0.22) * 0.72
            + np.sin(S[:, :, 0] * 14.0 + S[:, :, 1] * 1.8) * 0.28) * is_metal

    # Curvature from High-Poly world normal gradient + AO cavity
    wn_pad = S[:, :, 3:6][ij]
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    tilt = np.clip((1.0 - S[:, :, 8]) * 3.0, 0.0, 1.0)
    convex = np.clip((np.maximum(tilt * 0.80, np.clip(grad_mag * 1.45, 0.0, 1.0))) * np.clip((ao_full - 0.48) / 0.36, 0.0, 1.0), 0.0, 1.0)
    cavity = np.clip((0.72 - ao_full) / 0.54, 0.0, 1.0)
    curv_map = np.clip(0.50 + 0.48 * convex - 0.46 * cavity, 0.0, 1.0)

    # Restrained organic edge burnish (zero chalky cartoon outlines!)
    wear_break = np.clip(0.45 + 0.45 * (lobes * 0.40 + 0.5) + 0.28 * macro_oil, 0.0, 1.0)
    edge_wear_m = np.clip(convex * wear_break * np.isin(M, [1, 2, 3, 4, 5, 12]), 0.0, 1.0)
    edge_wear_p = np.clip(convex * wear_break * is_poly, 0.0, 1.0)

    rgb    = PALETTE[M, :3].copy()
    metal  = PALETTE[M, 3].copy()
    rough  = PALETTE[M, 4].copy()
    height = S[:, :, 9].copy()
    normal = S[:, :, 6:9].copy()

    micro_amp  = PALETTE[M, 5]
    # Fine stealth injection-molded micro-bead on PA66/EPDM (zero coarse stucco orange-peel!), lush grain on leather!
    fine_poly  = (fine_peb * 0.85 + mid_peb * 0.15)
    leath_g    = (fine_peb * 0.55 + mid_peb * 0.45)
    poly_grain = np.where(M == 9, leath_g, np.where(is_poly, fine_poly, fine_poly * 0.35))
    micro_h    = (poly_grain + tool * 0.22) * micro_amp

    speck = np.where(M == 9, 0.068, np.where(is_poly, 0.036, 0.022)) * np.clip(fine_peb * 0.65 + mid_peb * 0.35, -1.8, 1.8)
    rgb *= (1.0 + speck + tool * 0.014 + macro_oil * np.where(is_poly, 0.028, 0.026))[:, :, None]
    rgb += edge_wear_m[:, :, None] * np.array([0.019, 0.020, 0.022], dtype=np.float32)
    rgb += edge_wear_p[:, :, None] * np.array([0.003, 0.0032, 0.0036], dtype=np.float32)
    grime = np.clip((0.55 - ao_full) / 0.44, 0.0, 1.0) * (~np.isin(M, [10, 13, 14]))
    rgb *= (1.0 - grime * 0.34)[:, :, None]

    rough += (lobes * np.where(is_poly | (M == 9), 0.045, 0.022) + tool * 0.012 + macro_oil * np.where(is_poly, 0.065, 0.042))
    rough -= edge_wear_m * 0.095
    rough -= edge_wear_p * 0.095
    rough += grime * 0.14

    metal += edge_wear_m * 0.035
    metal -= grime * is_metal * 0.07

    if custom_post_fn is not None:
        rgb, rough, metal, micro_h, M = custom_post_fn(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes)

    # Nearest-valid EDT dilation across UV gutters (zero dark mip bleeding!)
    height_pad = (height + micro_h)[ij]
    ao_pad     = np.clip(ao_full[ij], 0.16, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.32), 0.08, 0.96)
    metal_pad  = np.clip(blur(metal[ij], 0.32), 0.0, 0.98)
    curv_pad   = np.clip(blur(curv_map[ij], 0.35), 0.0, 1.0)
    bc_pad     = srgb(blur(rgb[ij], 0.32))
    id_pad     = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    # Tangent NormalGL (+Y) & DirectX NormalDX (-Y) combining High-Poly baked normal + micro-height Sobel!
    nrm_pad = normal[ij].copy()
    gh = blur(micro_h[ij].astype("f"), 0.48)
    nrm_pad[:, :, 0] -= cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=2.05)
    nrm_pad[:, :, 1] -= cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=2.05)
    nrm_pad = blur(nrm_pad, 0.28)
    nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

    write_png(out_tex_dir, prefix, "BaseColor",  bc_pad, bits=8)
    write_png(out_tex_dir, prefix, "NormalGL",   nrm_pad * 0.5 + 0.5, bits=8)
    nrm_dx = nrm_pad.copy()
    nrm_dx[:, :, 1] *= -1.0
    write_png(out_tex_dir, prefix, "NormalDX",   nrm_dx * 0.5 + 0.5, bits=8)
    write_png(out_tex_dir, prefix, "Roughness",  rough_pad, bits=8)
    write_png(out_tex_dir, prefix, "Metallic",   metal_pad, bits=8)
    write_png(out_tex_dir, prefix, "AO",         ao_pad, bits=8)
    write_png(out_tex_dir, prefix, "Height16",   0.50 + height_pad / 3.20, bits=16)
    write_png(out_tex_dir, prefix, "Curvature",  curv_pad, bits=8)
    write_png(out_tex_dir, prefix, "MaterialID", id_pad, bits=8)
    write_png(out_tex_dir, prefix, "ORM",        np.stack([ao_pad, rough_pad, metal_pad], axis=2), bits=8)

    dt = time.time() - t0
    print(f"  10_MAPS_SAVED [{prefix}] in {dt:.1f}s | sRGB_mean={bc_pad[valid].mean()*255:.1f} "
          f"AO={ao_pad[valid].mean():.3f} Rgh={rough_pad[valid].mean():.3f} Met={metal_pad[valid].mean():.3f}", flush=True)
    return {
        "prefix": prefix, "res": N, "seconds": round(dt, 1),
        "srgb_mean": round(float(bc_pad[valid].mean() * 255), 1),
        "ao_mean": round(float(ao_pad[valid].mean()), 3),
        "rgh_mean": round(float(rough_pad[valid].mean()), 3),
        "met_mean": round(float(metal_pad[valid].mean()), 3),
    }


def run_mikk(work_dir):
    cmd = [BL, "--background", "--factory-startup", "--python", str(LMG_TOOLS / "lmg201_v3_mikk.py"), "--", str(work_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1200:], r.stderr[-1200:])
        raise RuntimeError(f"MikkTSpace extraction failed on {work_dir}")
    for line in r.stdout.splitlines():
        if "MIKK_OK" in line:
            print(" ", line, flush=True)


def relabel_uv_proof(png_p, label, uv_dict):
    im = Image.open(png_p).convert("RGB")
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, im.width, 46], fill=(16, 18, 22))
    fill = uv_dict.get("util_pct", uv_dict.get("util", 0.0))
    rate = uv_dict.get("rate_px_mm", uv_dict.get("rate", uv_dict.get("texel_px_mm", 0.0)))
    title = (
        f"SVD Model R1 UV0 [{label}]  |  4096x4096  |  Fill: {fill:.2f}%  |  Texel: {rate:.2f} px/mm"
        if rate else f"SVD Model R1 UV0 [{label}]  |  4096x4096  |  Fill: {fill:.2f}%"
    )
    dr.text((18, 10), title, fill=(232, 224, 206), font=load_font(24))
    im.save(png_p)


def main():
    t_all = time.time()
    only_sets = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    configs = [
        ("ReceiverMetal", "UV_01_SVD_ReceiverMetal_4K.png", 25101, post_receiver_metal, WORK_ROOT / "Furniture" / "high.npz"),
        ("Furniture",     "UV_02_SVD_Furniture_4K.png",     25102, post_furniture,      WORK_ROOT / "ReceiverMetal" / "high.npz"),
        ("Magazines",     "UV_03_SVD_Magazines_4K.png",     25103, None,                None),
        ("OpticBridge",   "UV_04_SVD_OpticBridge_4K.png",   25104, post_optic_bridge,   None),
    ]
    man_p = PROD_ROOT / "pbr_bake_manifest.json"
    stats = json.loads(man_p.read_text(encoding="utf-8")) if (only_sets and man_p.exists()) else {}
    for set_name, uv_png, seed, post_fn, nb_high in configs:
        if only_sets and set_name not in only_sets:
            continue
        wd = WORK_ROOT / set_name
        uv_out = REV_ROOT / uv_png
        if not (only_sets and (wd / "uv.npy").exists() and (wd / "mikk.npz").exists()):
            uv_info = unwrap_and_pack_npz(wd, f"SVD_{set_name}", gap=7, proof_png=uv_out, use_nest=True)
            relabel_uv_proof(uv_out, set_name, uv_info)
            run_mikk(wd)
        else:
            uv_info = stats.get(set_name, {}).get("uv", {})
        st = bake_svd_set(
            wd, TEX_ROOT / set_name, set_name,
            N=4096, ao_dist=18.0, ao_samples=20, seed=seed,
            custom_post_fn=post_fn, neighbor_high_npz=nb_high,
        )
        st["uv"] = uv_info
        stats[set_name] = st

    stats["total_seconds"] = round(time.time() - t_all, 1)
    man_p.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("\nSVD_40MAP_4K_PBR_BAKE_DONE " + json.dumps({"total_s": stats["total_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
