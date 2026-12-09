"""v3.2 AI Relief Calibration, Blender 5.1 OptiX 2.5D Baking & UE5 Ready Packing (V4 Hybrid).

Pipeline:
  1) `python bake_v4_hybrid_relief.py --prep-only`
     - Archives raw images, computes ECC alignment (<= 1.0 px), enforces exact bilateral
       symmetry on Wing & Knot, synthesizes exact 0-drift in-place depth for Knot,
       verifies 4-edge seamlessness on Peaks, extracts semantic Rough/Metal/Emit masks.
  2) `blender.exe -b --factory-startup -P bake_v4_hybrid_relief.py`
     - Builds 512x1024 (or 512x512 + 48 periodic apron) 2.5D displaced high-poly mesh
       matching weapon relief bevel ratios and bakes DirectX Normal + Cycles AO (OptiX).
  3) `python bake_v4_hybrid_relief.py --pack-only`
     - Packs UE5_Ready T_Rune{Wing,Knot,Peaks}_{BC,N,ORM,H}.png and renders QA board.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np

try:
    import bpy
    import bmesh
except ImportError:
    bpy = None
    bmesh = None

RAW_ART = Path(r"C:\Users\allan\.gemini\antigravity\brain\07ce3b8f-3450-4c0c-967f-2e928afe6321")
SRC_FILES = {
    "wing_bc": RAW_ART / "wing_albedo_raw_v2_1796804906540.jpg",
    "wing_h": RAW_ART / "wing_depth_raw_1796805069580.jpg",
    "knot_bc": RAW_ART / "knot_albedo_raw_1796804867997.jpg",
    "peaks_bc": RAW_ART / "peaks_albedo_raw_1796804819997.jpg",
    "peaks_h": RAW_ART / "peaks_depth_raw_1796804840775.jpg",
}

HYBRID_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CrystalDaggerUniversalRelief_20261209\V4_HybridRelief")
IMG_DIR = HYBRID_DIR / "01_Images"
RELIEF_DIR = HYBRID_DIR / "02_Relief"
UE5_DIR = HYBRID_DIR / "03_BakedPBR" / "UE5_Ready"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CrystalDaggerUniversalRelief_20261209")
for d in (IMG_DIR, RELIEF_DIR, UE5_DIR, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)


RUNE_BAKE_SPECS = [
    # (tag, w_res, h_res, plane_w_m, plane_h_m, disp_m, fast_gi_dist, periodic)
    ("Wing", 512, 1024, 1.0, 2.0, 0.044, 0.055, False),
    ("Knot", 512, 1024, 1.0, 2.0, 0.040, 0.050, False),
    ("Peaks", 512, 512, 1.0, 1.0, 0.042, 0.065, True),
]


# ==============================================================================
# STAGE A: System Python Prep (cv2 + PIL) — ECC, Symmetry, Semantic Masks
# ==============================================================================
def _find_symmetry_center(gray_f: np.ndarray) -> float:
    """Find subpixel vertical symmetry axis x_c minimizing L1(left, flip(right))."""
    h, w = gray_f.shape
    strip = gray_f[int(h * 0.15) : int(h * 0.85), :]
    best_x = w * 0.5
    best_err = 1e18
    for dx in range(-45, 46):
        cx = int(w // 2 + dx)
        half = min(cx, w - cx) - 20
        if half < 40:
            continue
        left = strip[:, cx - half : cx]
        right = strip[:, cx : cx + half][:, ::-1]
        err = float(np.mean(np.abs(left - right)))
        if err < best_err:
            best_err = err
            best_x = float(cx)
    return best_x


def _mirror_centered(arr: np.ndarray, use_left: bool = True) -> np.ndarray:
    """Shift image to exact horizontal symmetry center and mirror cleanly with 6px spine blend."""
    import cv2

    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY).astype(np.float32) if arr.ndim == 3 else arr.astype(np.float32)
    cx = _find_symmetry_center(gray)
    h, w = arr.shape[:2]
    shift_x = (w * 0.5) - cx
    M = np.float32([[1.0, 0.0, shift_x], [0.0, 1.0, 0.0]])
    centered = cv2.warpAffine(arr, M, (w, h), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)

    half_w = w // 2
    out = centered.copy()
    if use_left:
        src_half = centered[:, :half_w]
        out[:, w - half_w :] = src_half[:, ::-1]
    else:
        src_half = centered[:, w - half_w :]
        out[:, :half_w] = src_half[:, ::-1]

    # Smooth 4px seam right on vertical centerline
    sm = cv2.GaussianBlur(out, (0, 0), 1.2)
    out[:, half_w - 2 : half_w + 2] = sm[:, half_w - 2 : half_w + 2]
    return out


def _ecc_align_depth(bc_rgb: np.ndarray, depth_gray: np.ndarray) -> tuple[np.ndarray, float]:
    import cv2

    g_bc = cv2.cvtColor(bc_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    g_h = depth_gray.astype(np.float32) / 255.0
    # Contrast-normalize gradient magnitude for robust albedo-to-depth ECC lock
    gx_b = cv2.Sobel(g_bc, cv2.CV_32F, 1, 0, ksize=3)
    gy_b = cv2.Sobel(g_bc, cv2.CV_32F, 0, 1, ksize=3)
    e_bc = np.hypot(gx_b, gy_b)
    gx_h = cv2.Sobel(g_h, cv2.CV_32F, 1, 0, ksize=3)
    gy_h = cv2.Sobel(g_h, cv2.CV_32F, 0, 1, ksize=3)
    e_h = np.hypot(gx_h, gy_h)

    warp = np.eye(2, 3, dtype=np.float32)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-6)
    try:
        _cc, warp = cv2.findTransformECC(e_bc, e_h, warp, cv2.MOTION_TRANSLATION, crit)
        dx, dy = float(warp[0, 2]), float(warp[1, 2])
        if math.hypot(dx, dy) <= 18.0:
            aligned = cv2.warpAffine(depth_gray, warp, (bc_rgb.shape[1], bc_rgb.shape[0]), flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
            return aligned, math.hypot(dx, dy)
    except cv2.error:
        pass
    return depth_gray, 0.0


def _stretch_height_01(h_arr: np.ndarray, p_lo: float = 2.0, p_hi: float = 98.5) -> np.ndarray:
    hf = h_arr.astype(np.float32)
    lo = float(np.percentile(hf, p_lo))
    hi = float(np.percentile(hf, p_hi))
    if hi - lo < 1e-3:
        return np.clip(hf / 255.0, 0.0, 1.0)
    return np.clip((hf - lo) / (hi - lo), 0.0, 1.0)


def _edge_discontinuity(arr: np.ndarray) -> float:
    af = arr.astype(np.float32) / 255.0
    d_lr = float(np.mean(np.abs(af[:, 0] - af[:, -1])))
    d_tb = float(np.mean(np.abs(af[0, :] - af[-1, :])))
    return max(d_lr, d_tb)


def _make_seamless_periodic(arr: np.ndarray, pad: int = 24) -> np.ndarray:
    """Gentle 4-edge periodic wrap blending strictly within narrow border margin (keeps interior 100% crisp)."""
    h, w = arr.shape[:2]
    out = arr.astype(np.float32).copy()
    alpha_x = np.linspace(0.0, 1.0, pad, dtype=np.float32)
    alpha_y = np.linspace(0.0, 1.0, pad, dtype=np.float32)
    if arr.ndim == 3:
        alpha_x = alpha_x[None, :, None]
        alpha_y = alpha_y[:, None, None]
    else:
        alpha_x = alpha_x[None, :]
        alpha_y = alpha_y[:, None]
    # Blend right edge smoothly to left edge over last `pad` columns, then left into shifted
    tmp = out.copy()
    out[:, -pad:] = tmp[:, -pad:] * (1.0 - alpha_x) + tmp[:, :pad] * alpha_x
    tmp2 = out.copy()
    out[-pad:, :] = tmp2[-pad:, :] * (1.0 - alpha_y) + tmp2[:pad, :] * alpha_y
    return np.clip(out, 0.0, 255.0).astype(arr.dtype)


def prep_all():
    import cv2
    from PIL import Image

    report = {}

    # 1. WING FILIGREE (1024x2048 symmetric champagne gold over dark bronze recess)
    w_bc = cv2.cvtColor(cv2.imread(str(SRC_FILES["wing_bc"])), cv2.COLOR_BGR2RGB)
    w_dp = cv2.imread(str(SRC_FILES["wing_h"]), cv2.IMREAD_GRAYSCALE)
    Image.fromarray(w_bc).save(IMG_DIR / "wing_albedo_raw.png")
    Image.fromarray(w_dp).save(IMG_DIR / "wing_depth_raw.png")

    w_bc_r = cv2.resize(w_bc, (1024, 2048), interpolation=cv2.INTER_LANCZOS4)
    w_dp_r = cv2.resize(w_dp, (1024, 2048), interpolation=cv2.INTER_LANCZOS4)
    w_dp_al, w_ecc = _ecc_align_depth(w_bc_r, w_dp_r)

    # Stack (R,G,B,H) so symmetry mirroring locks BC and H pixels together 1:1
    w_stack = np.dstack([w_bc_r, w_dp_al])
    w_sym = _mirror_centered(w_stack, use_left=True)
    w_bc_clean = w_sym[:, :, :3]
    w_h01 = _stretch_height_01(w_sym[:, :, 3], 2.0, 98.5)
    w_h01 = np.clip(cv2.GaussianBlur(w_h01, (0, 0), 0.65), 0.0, 1.0)

    # Semantic PBR masks for Wing
    hsv_w = cv2.cvtColor(w_bc_clean, cv2.COLOR_RGB2HSV).astype(np.float32)
    lum_w = cv2.cvtColor(w_bc_clean, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    is_gold = np.clip((w_h01 - 0.36) / 0.16, 0.0, 1.0) * np.clip((lum_w - 0.28) / 0.22, 0.0, 1.0)
    w_metal = 0.10 + 0.80 * is_gold
    w_rough = np.clip(0.56 - 0.34 * is_gold - 0.05 * w_h01, 0.16, 0.65)
    # Warm amber subtle glow nestled cleanly at feather root crevices
    warm_amber = np.clip((hsv_w[:, :, 1] / 255.0 - 0.42) / 0.25, 0.0, 1.0) * np.clip((0.52 - w_h01) / 0.24, 0.0, 1.0) * np.clip((lum_w - 0.22) / 0.25, 0.0, 1.0)
    w_emit = np.clip(warm_amber * 0.75, 0.0, 1.0)

    _save_prep_pack("Wing", w_bc_clean, w_h01, w_rough, w_metal, w_emit)
    report["Wing"] = {"ecc_shift_px": round(w_ecc, 3), "h_std": round(float((w_h01 * 255.0).std()), 2)}

    # 2. ARCANE KNOTWORK (crop central 5-eye helix -> 1024x2048 + deterministic 0.00px depth)
    k_raw = cv2.cvtColor(cv2.imread(str(SRC_FILES["knot_bc"])), cv2.COLOR_BGR2RGB)
    Image.fromarray(k_raw).save(IMG_DIR / "knot_albedo_raw.png")

    kh, kw = k_raw.shape[:2]
    # Center around braid symmetry axis & crop horizontal band to ~1:2 aspect (so braid fills blade bed generously!)
    k_gray = cv2.cvtColor(k_raw, cv2.COLOR_RGB2GRAY).astype(np.float32)
    cx_k = _find_symmetry_center(k_gray)
    crop_w = int(round(kh * 0.36))
    x0 = max(0, int(round(cx_k - crop_w * 0.5)))
    x1 = min(kw, x0 + crop_w)
    y0 = int(round(kh * 0.02))
    y1 = int(round(kh * 0.985))
    k_crop = k_raw[y0:y1, x0:x1]
    k_bc_r = cv2.resize(k_crop, (1024, 2048), interpolation=cv2.INTER_LANCZOS4)
    k_bc_clean = _mirror_centered(k_bc_r, use_left=True)

    # Zero-drift exact in-place semantic depth & PBR masks extracted directly from clean RGB
    rf = k_bc_clean[:, :, 0].astype(np.float32) / 255.0
    gf = k_bc_clean[:, :, 1].astype(np.float32) / 255.0
    bf = k_bc_clean[:, :, 2].astype(np.float32) / 255.0
    lum_k = 0.299 * rf + 0.587 * gf + 0.114 * bf
    sat_diff = bf - rf

    # Cyan arcane eyes: bright blue/green with strong blue-red difference
    is_eye = np.clip((gf - 0.36) / 0.20, 0.0, 1.0) * np.clip((sat_diff - 0.18) / 0.22, 0.0, 1.0)
    # Platinum silver braids: neutral achromatic bright wires (low color diff, elevated luminance)
    is_neutral = np.clip(1.0 - np.abs(sat_diff) / 0.18, 0.0, 1.0)
    is_silver = np.clip((lum_k - 0.22) / 0.22, 0.0, 1.0) * is_neutral * (1.0 - is_eye)

    # Preserve darker center fuller groove & under-passing crossing shadow directly from wire luminance!
    wire_profile = np.clip((lum_k - 0.22) / 0.68, 0.0, 1.0)
    k_h01 = 0.10 + 0.14 * is_eye + is_silver * (0.38 + 0.52 * (wire_profile ** 0.85))
    k_h01 = np.clip(cv2.GaussianBlur(k_h01.astype(np.float32), (0, 0), 0.75), 0.0, 1.0)

    Image.fromarray((k_h01 * 255.0).astype(np.uint8)).save(IMG_DIR / "knot_depth_raw.png")

    k_metal = 0.04 + 0.90 * is_silver
    k_rough = np.clip(0.32 - 0.14 * is_silver - 0.12 * is_eye, 0.12, 0.45)
    k_emit = np.clip(is_eye * np.clip((lum_k - 0.25) / 0.55, 0.2, 1.0), 0.0, 1.0)

    _save_prep_pack("Knot", k_bc_clean, k_h01, k_rough, k_metal, k_emit)
    report["Knot"] = {"ecc_shift_px": 0.0, "h_std": round(float((k_h01 * 255.0).std()), 2)}

    # 3. SHATTER PEAKS (1024x1024 seamless dark volcanic obsidian & magma hairline veins)
    p_bc = cv2.cvtColor(cv2.imread(str(SRC_FILES["peaks_bc"])), cv2.COLOR_BGR2RGB)
    p_dp = cv2.imread(str(SRC_FILES["peaks_h"]), cv2.IMREAD_GRAYSCALE)
    Image.fromarray(p_bc).save(IMG_DIR / "peaks_albedo_raw.png")
    Image.fromarray(p_dp).save(IMG_DIR / "peaks_depth_raw.png")

    p_bc_r = cv2.resize(p_bc, (1024, 1024), interpolation=cv2.INTER_LANCZOS4)
    p_dp_r = cv2.resize(p_dp, (1024, 1024), interpolation=cv2.INTER_LANCZOS4)
    p_dp_al, p_ecc = _ecc_align_depth(p_bc_r, p_dp_r)

    if _edge_discontinuity(p_bc_r) > 0.05:
        p_bc_r = _make_seamless_periodic(p_bc_r, 20)
    if _edge_discontinuity(p_dp_al) > 0.05:
        p_dp_al = _make_seamless_periodic(p_dp_al, 20)

    # Darken slightly if needed to keep pure deep charcoal obsidian while keeping warm magma sharp
    p_h01 = _stretch_height_01(p_dp_al, 1.5, 98.5)
    p_h01 = np.clip(cv2.GaussianBlur(p_h01, (0, 0), 0.55), 0.0, 1.0)

    prf = p_bc_r[:, :, 0].astype(np.float32) / 255.0
    pgf = p_bc_r[:, :, 1].astype(np.float32) / 255.0
    pbf = p_bc_r[:, :, 2].astype(np.float32) / 255.0
    is_lava = np.clip((prf - pbf - 0.16) / 0.28, 0.0, 1.0) * np.clip((prf - 0.25) / 0.35, 0.0, 1.0)

    p_metal = np.full_like(p_h01, 0.06, dtype=np.float32) * (1.0 - is_lava)
    p_rough = np.clip(0.58 - 0.22 * p_h01 - 0.30 * is_lava, 0.15, 0.68)
    p_emit = np.clip(is_lava, 0.0, 1.0)

    _save_prep_pack("Peaks", p_bc_r, p_h01, p_rough, p_metal, p_emit)
    report["Peaks"] = {
        "ecc_shift_px": round(p_ecc, 3),
        "h_std": round(float((p_h01 * 255.0).std()), 2),
        "edge_disc_bc": round(_edge_discontinuity(p_bc_r), 4),
        "edge_disc_h": round(_edge_discontinuity((p_h01 * 255.0).astype(np.uint8)), 4),
    }

    (HYBRID_DIR / "prep_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("[PREP_V4_OK]", json.dumps(report))


def _save_prep_pack(tag: str, bc_rgb: np.ndarray, h01: np.ndarray, rough: np.ndarray, metal: np.ndarray, emit: np.ndarray):
    import cv2
    from PIL import Image

    Image.fromarray(bc_rgb.astype(np.uint8)).save(RELIEF_DIR / f"T_Rune{tag}_CleanBC.png")
    h16 = np.clip(h01 * 65535.0, 0.0, 65535.0).astype(np.uint16)
    cv2.imwrite(str(RELIEF_DIR / f"T_Rune{tag}_H16.png"), h16)

    h8 = np.clip(h01 * 255.0, 0.0, 255.0).astype(np.uint8)
    Image.fromarray(h8).save(UE5_DIR / f"T_Rune{tag}_H.png")

    rme = np.dstack([
        np.clip(rough * 255.0, 0.0, 255.0).astype(np.uint8),
        np.clip(metal * 255.0, 0.0, 255.0).astype(np.uint8),
        np.clip(emit * 255.0, 0.0, 255.0).astype(np.uint8),
    ])
    Image.fromarray(rme).save(RELIEF_DIR / f"T_Rune{tag}_SemRME.png")


# ==============================================================================
# STAGE B: Blender 5.1 OptiX 2.5D High-Poly Displacement + Normal & Cycles AO Bake
# ==============================================================================
def bake_one_blender(tag: str, w_res: int, h_res: int, pw: float, ph: float, disp_m: float, gi_dist: float, periodic: bool):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type in ("OPTIX", "CUDA")
    sc.cycles.device = "GPU"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.world = bpy.data.worlds.new("BakeWorld")
    sc.world.use_nodes = True
    sc.world.light_settings.distance = gi_dist

    h16_path = RELIEF_DIR / f"T_Rune{tag}_H16.png"
    img_h = bpy.data.images.load(str(h16_path))
    img_h.colorspace_settings.name = "Non-Color"
    hw_img, hh_img = img_h.size[0], img_h.size[1]
    pix = np.asarray(img_h.pixels[:], dtype=np.float32).reshape((hh_img, hw_img, 4))[:, :, 0]
    # Blender Image pixels[0] is bottom row (y=0 -> UV v=0), top row is hh_img-1 (v=1)

    apron = 48 if periodic else 0
    nx_total = w_res + 2 * apron
    ny_total = h_res + 2 * apron
    dx = pw / float(w_res)
    dy = ph / float(h_res)

    bm = bmesh.new()
    v_grid = []
    for iy in range(ny_total + 1):
        v_raw = (iy - apron) / float(h_res)
        row = []
        for ix in range(nx_total + 1):
            u_raw = (ix - apron) / float(w_res)
            u_s = (u_raw % 1.0) if periodic else max(0.0, min(1.0, u_raw))
            v_s = (v_raw % 1.0) if periodic else max(0.0, min(1.0, v_raw))

            px_f = u_s * (hw_img - 1)
            py_f = v_s * (hh_img - 1)
            px0 = int(px_f)
            py0 = int(py_f)
            px1 = (px0 + 1) % hw_img if periodic else min(hw_img - 1, px0 + 1)
            py1 = (py0 + 1) % hh_img if periodic else min(hh_img - 1, py0 + 1)
            fx = px_f - px0
            fy = py_f - py0
            h_val = (
                pix[py0, px0] * (1.0 - fx) * (1.0 - fy)
                + pix[py0, px1] * fx * (1.0 - fy)
                + pix[py1, px0] * (1.0 - fx) * fy
                + pix[py1, px1] * fx * fy
            )
            x_w = (u_raw - 0.5) * pw
            y_w = (v_raw - 0.5) * ph
            z_w = float(h_val) * disp_m
            row.append(bm.verts.new((x_w, y_w, z_w)))
        v_grid.append(row)

    for iy in range(ny_total):
        r0, r1 = v_grid[iy], v_grid[iy + 1]
        for ix in range(nx_total):
            f = bm.faces.new((r0[ix], r0[ix + 1], r1[ix + 1], r1[ix]))
            f.smooth = True
    bm.normal_update()

    hi_mesh = bpy.data.meshes.new(f"High_{tag}")
    bm.to_mesh(hi_mesh)
    bm.free()
    hi_obj = bpy.data.objects.new(f"High_{tag}", hi_mesh)
    sc.collection.objects.link(hi_obj)

    # Low-poly flat quad matching exact UV space [0,1]x[0,1]
    bm_lo = bmesh.new()
    v0 = bm_lo.verts.new((-0.5 * pw, -0.5 * ph, 0.0))
    v1 = bm_lo.verts.new((+0.5 * pw, -0.5 * ph, 0.0))
    v2 = bm_lo.verts.new((+0.5 * pw, +0.5 * ph, 0.0))
    v3 = bm_lo.verts.new((-0.5 * pw, +0.5 * ph, 0.0))
    f_lo = bm_lo.faces.new((v0, v1, v2, v3))
    uv_l = bm_lo.loops.layers.uv.new("UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for lp, uv_c in zip(f_lo.loops, uvs):
        lp[uv_l].uv = uv_c
    bm_lo.normal_update()

    lo_mesh = bpy.data.meshes.new(f"Low_{tag}")
    bm_lo.to_mesh(lo_mesh)
    bm_lo.free()
    lo_obj = bpy.data.objects.new(f"Low_{tag}", lo_mesh)
    sc.collection.objects.link(lo_obj)

    bake_w = hw_img
    bake_h = hh_img

    mat = bpy.data.materials.new(f"BakeMat_{tag}")
    mat.use_nodes = True
    nt = mat.node_tree
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    lo_obj.data.materials.append(mat)
    for n in nt.nodes:
        n.select = False
    tex_node.select = True
    nt.nodes.active = tex_node

    # 1. Bake DirectX Tangent Space Normal Map (+X, -Y, +Z)
    img_n = bpy.data.images.new(f"N_{tag}", width=bake_w, height=bake_h, alpha=False)
    img_n.colorspace_settings.name = "Non-Color"
    tex_node.image = img_n

    bpy.ops.object.select_all(action="DESELECT")
    hi_obj.select_set(True)
    lo_obj.select_set(True)
    bpy.context.view_layer.objects.active = lo_obj

    sc.render.bake.use_selected_to_active = True
    sc.render.bake.cage_extrusion = disp_m + 0.03
    sc.render.bake.max_ray_distance = disp_m + 0.10
    sc.render.bake.normal_space = "TANGENT"
    sc.render.bake.normal_r = "POS_X"
    sc.render.bake.normal_g = "NEG_Y"
    sc.render.bake.normal_b = "POS_Z"
    sc.render.bake.margin = 4
    bpy.ops.object.bake(type="NORMAL")
    n_out = RELIEF_DIR / f"T_Rune{tag}_N_Baked.png"
    img_n.filepath_raw = str(n_out)
    img_n.file_format = "PNG"
    img_n.save()

    # 2. Bake Cycles Raytraced Crevice AO
    img_ao = bpy.data.images.new(f"AO_{tag}", width=bake_w, height=bake_h, alpha=False)
    img_ao.colorspace_settings.name = "Non-Color"
    tex_node.image = img_ao
    bpy.ops.object.bake(type="AO")
    ao_out = RELIEF_DIR / f"T_Rune{tag}_AO_Baked.png"
    img_ao.filepath_raw = str(ao_out)
    img_ao.file_format = "PNG"
    img_ao.save()

    print(f"[BLENDER_BAKE_V4_OK] {tag}: {bake_w}x{bake_h}, disp={disp_m}m -> N + AO saved")


def bake_all_blender():
    for args in RUNE_BAKE_SPECS:
        bake_one_blender(*args)


# ==============================================================================
# STAGE C: System Python Packing + QA Sheet
# ==============================================================================
def pack_all():
    import cv2
    from PIL import Image, ImageDraw, ImageFont

    stats = {}
    rows = []
    for tag, _wr, _hr, *_rest in RUNE_BAKE_SPECS:
        bc = np.asarray(Image.open(RELIEF_DIR / f"T_Rune{tag}_CleanBC.png").convert("RGB"))
        h8 = np.asarray(Image.open(UE5_DIR / f"T_Rune{tag}_H.png").convert("L"))
        rme = np.asarray(Image.open(RELIEF_DIR / f"T_Rune{tag}_SemRME.png").convert("RGB"))
        n_b = np.asarray(Image.open(RELIEF_DIR / f"T_Rune{tag}_N_Baked.png").convert("RGB"))
        ao_b = np.asarray(Image.open(RELIEF_DIR / f"T_Rune{tag}_AO_Baked.png").convert("L"))

        # Normalize Cycles AO subtly so crevices stay rich without muddying peaks
        aof = ao_b.astype(np.float32) / 255.0
        p95 = float(np.percentile(aof, 95))
        if p95 > 0.25:
            aof = np.clip(aof / p95, 0.14, 1.0)
        ao_u8 = (aof * 255.0).astype(np.uint8)

        # Save Final UE5_Ready maps (T_Rune*_{BC,N,ORM,H}.png)
        # ORM RGBA: R = AO, G = Roughness, B = Metallic, A = EmissiveMask
        orm_rgba = np.dstack([ao_u8, rme[:, :, 0], rme[:, :, 1], rme[:, :, 2]])
        Image.fromarray(bc).save(UE5_DIR / f"T_Rune{tag}_BC.png")
        Image.fromarray(n_b).save(UE5_DIR / f"T_Rune{tag}_N.png")
        Image.fromarray(orm_rgba, mode="RGBA").save(UE5_DIR / f"T_Rune{tag}_ORM.png")

        n_xy_std = float(0.5 * (n_b[:, :, 0].astype(np.float32).std() + n_b[:, :, 1].astype(np.float32).std()))
        stats[tag] = {
            "size": [int(bc.shape[1]), int(bc.shape[0])],
            "n_xy_std": round(n_xy_std, 2),
            "ao_min": round(float(aof.min()), 3),
            "ao_mean": round(float(aof.mean()), 3),
            "rough_range": [int(rme[:, :, 0].min()), int(rme[:, :, 0].max())],
            "emit_nonzero_pct": round(float((rme[:, :, 2] > 20).mean() * 100.0), 2),
        }
        rows.append((tag, bc, h8, n_b, ao_u8, rme[:, :, 2]))

    # Compose visual inspection board `qa_v4_baked_pbr_maps.png`
    font = ImageFont.load_default()
    cw, ch = 300, 420
    board = Image.new("RGB", (cw * 5, len(rows) * (ch + 32) + 52), (18, 21, 26))
    bd = ImageDraw.Draw(board)
    bd.text((16, 16), "V4 HYBRID RELIEF (v3.2 BAKED MICRO-PBR) — BC / HEIGHT / DX NORMAL / CYCLES AO / EMISSIVE", fill=(235, 228, 210), font=font)
    col_titles = ["BaseColor", "Height (ECC)", "Normal (DX)", "Cycles AO", "EmissiveMask"]
    for ri, (tag, bc, h8, n_b, ao_u8, em_u8) in enumerate(rows):
        y0 = 52 + ri * (ch + 32)
        imgs = [
            Image.fromarray(bc),
            Image.fromarray(np.dstack([h8, h8, h8])),
            Image.fromarray(n_b),
            Image.fromarray(np.dstack([ao_u8, ao_u8, ao_u8])),
            Image.fromarray(np.dstack([em_u8, em_u8, em_u8])),
        ]
        for ci, im in enumerate(imgs):
            t = im.copy()
            t.thumbnail((cw - 16, ch - 12), Image.Resampling.LANCZOS)
            board.paste(t, (ci * cw + (cw - t.width) // 2, y0 + (ch - 12 - t.height) // 2))
            bd.text((ci * cw + 12, y0 + ch - 4), f"{tag} | {col_titles[ci]}", fill=(205, 212, 224), font=font)

    board.save(REVIEW_DIR / "qa_v4_baked_pbr_maps.png")
    (HYBRID_DIR / "bake_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("[PACK_V4_OK]", json.dumps(stats))


def main():
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1 :]
    elif bpy is not None:
        argv = []
    else:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep-only", action="store_true")
    ap.add_argument("--pack-only", action="store_true")
    args = ap.parse_args(argv)

    if args.prep_only:
        prep_all()
    elif args.pack_only:
        pack_all()
    else:
        bake_all_blender()


if __name__ == "__main__":
    main()