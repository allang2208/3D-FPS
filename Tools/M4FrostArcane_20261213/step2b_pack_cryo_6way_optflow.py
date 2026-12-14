"""
Step 2b: OpenCV Dense Optical Flow + 6-Way Volumetric Lightmap Dual-Atlas Packer (2048x2048, 8x8 = 64 frames)

Inputs (from Step 1c Cycles OptiX Bake on F:):
  F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/VFX/CryoFluid6Way/frames/passA_00..63.exr
  F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/VFX/CryoFluid6Way/frames/passB_00..63.exr

Outputs (on F:, WORKFLOW.md §4.1):
  F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/Textures/T_M4Frost_CryoMist_6WayA.png
    R = +X Right scatter, G = +Z Top scatter, B = -Y Front + subtle +Y Back rim, A = True Optical Density Alpha
  F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/Textures/T_M4Frost_CryoMist_6WayB.png
    R = -X Left scatter, G = -Z Bottom (Cryo-Core Underlight), B = Optical Flow Motion Vector X, A = Motion Vector Y
  F:/FPSGAMEData/ArtReviews/M4FrostArcane_20261213/CryoFluid_6Way_Preview.png
    4-quadrant visual verification sheet (Simulated 6-Way Lit Liquid-Nitrogen Vapor + Channels + Optical Flow)
"""

import os
os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"

import json
import math
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw

FRAME_DIR = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213\VFX\CryoFluid6Way\frames")
TEX_OUT = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213\Textures")
REV_OUT = Path(r"F:\FPSGAMEData\ArtReviews\M4FrostArcane_20261213")
TEX_OUT.mkdir(parents=True, exist_ok=True)
REV_OUT.mkdir(parents=True, exist_ok=True)

GRID = 8
CELL = 256
ATLAS = GRID * CELL  # 2048x2048
N_FRAMES = GRID * GRID  # 64
MAX_FLOW_PX = 14.0  # ±14 px per frame interval on 256px cell => UV scale = 14 / 256 = 0.0546875


def load_linear_rgba(path: Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise RuntimeError(f"Failed loading frame: {path}")
    if img.dtype == np.uint16:
        arr = img.astype(np.float32) / 65535.0
    elif img.dtype == np.uint8:
        arr = img.astype(np.float32) / 255.0
    else:
        arr = img.astype(np.float32)
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr, np.ones_like(arr)], axis=-1)
    if arr.shape[2] == 3:
        rgba = np.concatenate([arr[:, :, ::-1], np.ones((*arr.shape[:2], 1), dtype=np.float32)], axis=-1)
    else:
        rgba = arr[:, :, [2, 1, 0, 3]].astype(np.float32)
    rgba = np.nan_to_num(rgba, nan=0.0, posinf=4.0, neginf=0.0)
    return np.clip(rgba, 0.0, 10.0)


def make_soft_edge_guard(size: int) -> np.ndarray:
    """Wide organic elliptical-octagonal edge taper (starts at r=0.62 -> 0 at r=0.96)
    so billowing plumes NEVER reveal any hard polygonal or rectangular card boundary!"""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (x + 0.5) / size * 2.0 - 1.0
    v = (y + 0.5) / size * 2.0 - 1.0
    d_rad = np.hypot(u, v)
    d_oct = (np.abs(u) + np.abs(v)) / 1.54
    d = np.maximum(d_rad * 0.96, d_oct)
    guard = np.clip((0.96 - d) / 0.36, 0.0, 1.0)
    return guard * guard * (3.0 - 2.0 * guard)


def main():
    frames_a = []
    frames_b = []
    for i in range(N_FRAMES):
        fa = load_linear_rgba(FRAME_DIR / f"passA_{i:02d}.png")
        fb = load_linear_rgba(FRAME_DIR / f"passB_{i:02d}.png")
        if fa.shape[0] != CELL or fa.shape[1] != CELL:
            fa = cv2.resize(fa, (CELL, CELL), interpolation=cv2.INTER_AREA)
            fb = cv2.resize(fb, (CELL, CELL), interpolation=cv2.INTER_AREA)
        frames_a.append(fa)
        frames_b.append(fb)

    raw_a = np.stack(frames_a, axis=0)  # [64, 256, 256, 4]
    raw_b = np.stack(frames_b, axis=0)  # [64, 256, 256, 4]

    # Auto-trim trailing empty frames (keep active fluid evolution up to last frame where max alpha >= 0.14)
    # and smoothly resample onto all 64 atlas slots so 100% of the 8x8 sheet is active rolling vapor!
    raw_alpha = 0.5 * (raw_a[..., 3] + raw_b[..., 3])
    active_end = N_FRAMES - 1
    for i in range(N_FRAMES - 1, 20, -1):
        if float(np.percentile(raw_alpha[i], 99.5)) >= 0.16:
            active_end = min(N_FRAMES - 1, i + 2)
            break

    src_t = np.linspace(0.0, float(active_end), N_FRAMES, dtype=np.float32)
    arr_a = np.zeros_like(raw_a)
    arr_b = np.zeros_like(raw_b)
    for out_i, st in enumerate(src_t):
        i0 = int(math.floor(st))
        i1 = min(i0 + 1, N_FRAMES - 1)
        f = float(st - i0)
        arr_a[out_i] = raw_a[i0] * (1.0 - f) + raw_a[i1] * f
        arr_b[out_i] = raw_b[i0] * (1.0 - f) + raw_b[i1] * f

    guard = make_soft_edge_guard(CELL)[None, :, :]  # [1, 256, 256]

    # Optical alpha: crisp wispy detail with wide seamless edge taper (zero polygon clip!)
    alpha = np.clip(0.5 * (arr_a[..., 3] + arr_b[..., 3]), 0.0, 1.0) * guard
    # Gentle edge denoise on alpha (sigma=0.75 preserves fine curls while killing Monte Carlo grain)
    for i in range(N_FRAMES):
        alpha[i] = cv2.GaussianBlur(alpha[i], (0, 0), 0.75) * guard[0]
    for i in range(2):
        alpha[i] *= (i + 1) / 2.5
    for k in range(5):
        alpha[N_FRAMES - 1 - k] *= (k / 5.0)

    # Denoise raw volumetric directional radiance BEFORE un-premultiplying (eliminates 100% of Monte Carlo fireflies!)
    r_right  = np.empty_like(alpha)
    g_top    = np.empty_like(alpha)
    b_front  = np.empty_like(alpha)
    r_left   = np.empty_like(alpha)
    g_bottom = np.empty_like(alpha)
    b_back   = np.empty_like(alpha)
    a_smooth = np.empty_like(alpha)
    for i in range(N_FRAMES):
        r_right[i]  = cv2.GaussianBlur(arr_a[i, ..., 0], (0, 0), 1.45)
        g_top[i]    = cv2.GaussianBlur(arr_a[i, ..., 1], (0, 0), 1.45)
        b_front[i]  = cv2.GaussianBlur(arr_a[i, ..., 2], (0, 0), 1.45)
        r_left[i]   = cv2.GaussianBlur(arr_b[i, ..., 0], (0, 0), 1.45)
        g_bottom[i] = cv2.GaussianBlur(arr_b[i, ..., 1], (0, 0), 1.45)
        b_back[i]   = cv2.GaussianBlur(arr_b[i, ..., 2], (0, 0), 1.45)
        a_smooth[i] = cv2.GaussianBlur(np.clip(0.5 * (arr_a[i, ..., 3] + arr_b[i, ..., 3]), 0.0, 1.0), (0, 0), 1.45)

    # Stable denoised un-premultiply (uses matched smoothed alpha so thin edges NEVER spike or speckle!)
    inv_a = np.where(a_smooth > 0.025, 1.0 / np.maximum(a_smooth, 0.14), 0.0)

    c_right  = r_right  * inv_a
    c_top    = g_top    * inv_a
    c_front  = (b_front * 0.78 + b_back * 0.28) * inv_a
    c_left   = r_left   * inv_a
    c_bottom = g_bottom * inv_a

    # Joint 98.8th percentile normalization across active volume (silky highlights + sculptural shadows!)
    all_lit = np.stack([c_right, c_top, c_front, c_left, c_bottom], axis=0)
    mask_active = alpha > 0.14
    if np.any(mask_active):
        p99 = float(np.percentile(all_lit[:, mask_active], 98.8))
    else:
        p99 = 1.0
    p99 = max(p99, 1e-4)

    def norm_ch(ch):
        v = np.clip(ch / p99, 0.0, 1.0)
        return np.power(v, 0.80) * (a_smooth > 0.015)

    n_right  = norm_ch(c_right)
    n_top    = norm_ch(c_top)
    n_front  = norm_ch(c_front)
    n_left   = norm_ch(c_left)
    n_bottom = norm_ch(c_bottom)

    # Compute TRUE Dense Optical Flow (Farneback) on perceptual density+detail sequence
    # Guide image combines alpha + top/front sculptural detail so internal vortex folds track accurately!
    guide = np.clip(alpha * 0.55 + (n_top + n_front) * 0.25 * alpha, 0.0, 1.0)
    guide_u8 = (guide * 255.0).astype(np.uint8)

    flow_x = np.zeros((N_FRAMES, CELL, CELL), dtype=np.float32)
    flow_y = np.zeros((N_FRAMES, CELL, CELL), dtype=np.float32)
    peak_flow = 0.0

    for i in range(N_FRAMES):
        nxt = min(i + 1, N_FRAMES - 1)
        if i == nxt:
            flow_x[i] = flow_x[i - 1] * 0.5
            flow_y[i] = flow_y[i - 1] * 0.5
            continue
        fl = cv2.calcOpticalFlowFarneback(
            guide_u8[i], guide_u8[nxt], None,
            pyr_scale=0.5, levels=4, winsize=19, iterations=5, poly_n=7, poly_sigma=1.5, flags=0
        )
        # Smooth flow field slightly so sub-pixel UV warp is silky-smooth with zero tearing
        fx = cv2.GaussianBlur(fl[..., 0], (0, 0), 1.6)
        fy = cv2.GaussianBlur(fl[..., 1], (0, 0), 1.6)
        # Attenuate flow cleanly in empty air
        w_air = np.clip(alpha[i] * 4.0, 0.0, 1.0)
        fx *= w_air
        fy *= w_air
        peak_flow = max(peak_flow, float(np.max(np.hypot(fx, fy))))
        flow_x[i] = np.clip(fx / MAX_FLOW_PX, -1.0, 1.0)
        flow_y[i] = np.clip(fy / MAX_FLOW_PX, -1.0, 1.0)

    # Dilate RGB channels slightly into alpha==0 margin (3px) to prevent dark bilinear fringe on mipmaps
    def dilate_into_empty(ch_3d, a_3d):
        out = ch_3d.copy()
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        for i in range(N_FRAMES):
            dil = cv2.dilate(out[i], kernel)
            out[i] = np.where(a_3d[i] > 0.008, out[i], dil * 0.85)
        return out

    n_right  = dilate_into_empty(n_right, alpha)
    n_top    = dilate_into_empty(n_top, alpha)
    n_front  = dilate_into_empty(n_front, alpha)
    n_left   = dilate_into_empty(n_left, alpha)
    n_bottom = dilate_into_empty(n_bottom, alpha)

    # Pack into 2048x2048 8x8 atlases!
    atlas_a = np.zeros((ATLAS, ATLAS, 4), dtype=np.uint8)
    atlas_b = np.zeros((ATLAS, ATLAS, 4), dtype=np.uint8)

    for idx in range(N_FRAMES):
        row = idx // GRID
        col = idx % GRID
        y0, y1 = row * CELL, (row + 1) * CELL
        x0, x1 = col * CELL, (col + 1) * CELL

        atlas_a[y0:y1, x0:x1, 0] = np.clip(n_right[idx] * 255.0, 0, 255).astype(np.uint8)
        atlas_a[y0:y1, x0:x1, 1] = np.clip(n_top[idx]   * 255.0, 0, 255).astype(np.uint8)
        atlas_a[y0:y1, x0:x1, 2] = np.clip(n_front[idx] * 255.0, 0, 255).astype(np.uint8)
        atlas_a[y0:y1, x0:x1, 3] = np.clip(alpha[idx]   * 255.0, 0, 255).astype(np.uint8)

        atlas_b[y0:y1, x0:x1, 0] = np.clip(n_left[idx]   * 255.0, 0, 255).astype(np.uint8)
        atlas_b[y0:y1, x0:x1, 1] = np.clip(n_bottom[idx] * 255.0, 0, 255).astype(np.uint8)
        atlas_b[y0:y1, x0:x1, 2] = np.clip((flow_x[idx] * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
        atlas_b[y0:y1, x0:x1, 3] = np.clip((flow_y[idx] * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

    p_a = TEX_OUT / "T_M4Frost_CryoMist_6WayA.png"
    p_b = TEX_OUT / "T_M4Frost_CryoMist_6WayB.png"
    Image.fromarray(atlas_a, mode="RGBA").save(p_a, optimize=True)
    Image.fromarray(atlas_b, mode="RGBA").save(p_b, optimize=True)

    # Render a 4-panel visual QA sheet simulating our exact UE 5.8 6-Way Lit Liquid-Nitrogen shading!
    prev = np.zeros((1024, 1024, 3), dtype=np.uint8)
    # Quadrant 1 (Top-Left 512x512): 4x4 grid of 16 key frames shaded with REAL 6-Way lighting + bottom cryo-core glow!
    sample_16 = np.linspace(3, 59, 16).astype(int)
    bg_dark = np.array([14, 18, 26], dtype=np.float32) / 255.0
    for k, fi in enumerate(sample_16):
        rr, cc = k // 4, k % 4
        # Simulate upper-left cool daylight + dark slate self-shadow + bottom-lit electric glacial blue cryo core!
        lit_white = (
            0.55 * n_top[fi] + 0.35 * n_left[fi] + 0.16 * n_right[fi] + 0.28 * n_front[fi]
        )
        # Authentic cold-white liquid-nitrogen vapor with slate-blue volumetric shadow folds
        vapor_r = 0.24 + 0.68 * lit_white
        vapor_g = 0.34 + 0.62 * lit_white
        vapor_b = 0.48 + 0.52 * lit_white
        # Bottom-lit cryo core subsurface transmission (stronger in early birth frames near vent!)
        core_w = max(0.0, 1.0 - (fi / 44.0)) * 0.85
        core_glow = n_bottom[fi] * core_w
        vapor_r += 0.05 * core_glow
        vapor_g += 0.52 * core_glow
        vapor_b += 0.92 * core_glow

        a = np.clip(alpha[fi] * 1.15, 0.0, 1.0)
        rgb = np.stack([vapor_r, vapor_g, vapor_b], axis=-1)
        comp = rgb * a[..., None] + bg_dark[None, None, :] * (1.0 - a[..., None])
        tile = cv2.resize(np.clip(comp * 255.0, 0, 255).astype(np.uint8), (128, 128), interpolation=cv2.INTER_AREA)
        prev[rr * 128:(rr + 1) * 128, cc * 128:(cc + 1) * 128] = tile

    # Quadrant 2 (Top-Right 512x512): 6WayA RGB (Right=R, Top=G, Front=B)
    prev[0:512, 512:1024] = cv2.resize(atlas_a[..., :3], (512, 512), interpolation=cv2.INTER_AREA)

    # Quadrant 3 (Bottom-Left 512x512): 6WayB RG (Left=R, Bottom=G) + Alpha in B
    q3 = np.stack([atlas_b[..., 0], atlas_b[..., 1], atlas_a[..., 3]], axis=-1)
    prev[512:1024, 0:512] = cv2.resize(q3, (512, 512), interpolation=cv2.INTER_AREA)

    # Quadrant 4 (Bottom-Right 512x512): Dense Optical Flow Motion Vectors (R=FlowX, G=FlowY, B=Speed)
    fx_vis = atlas_b[..., 2]
    fy_vis = atlas_b[..., 3]
    spd = np.clip(np.hypot((fx_vis.astype(np.float32) - 127.5) / 127.5, (fy_vis.astype(np.float32) - 127.5) / 127.5) * 255.0, 0, 255).astype(np.uint8)
    q4 = np.stack([fx_vis, fy_vis, spd], axis=-1)
    prev[512:1024, 512:1024] = cv2.resize(q4, (512, 512), interpolation=cv2.INTER_AREA)

    im_prev = Image.fromarray(prev, mode="RGB")
    dr = ImageDraw.Draw(im_prev)
    for (tx, ty, txt) in [
        (10, 10, "1. Simulated 6-Way Lit Liquid-Nitrogen Vapor (16/64 frames)"),
        (522, 10, "2. 6WayA Atlas (R:+X Right, G:+Z Top, B:Front+Rim)"),
        (10, 522, "3. 6WayB Atlas (R:-X Left, G:-Z Bottom Core, B:Alpha)"),
        (522, 522, f"4. OpenCV Optical Flow Vectors (peak={peak_flow:.1f}px, max={MAX_FLOW_PX:.0f}px)"),
    ]:
        dr.rectangle([tx - 4, ty - 2, tx + len(txt) * 7 + 8, ty + 16], fill=(8, 12, 18))
        dr.text((tx, ty), txt, fill=(140, 228, 255))
    preview_path = REV_OUT / "CryoFluid_6Way_Preview.png"
    im_prev.save(preview_path)

    meta = {
        "grid": GRID,
        "cell_px": CELL,
        "atlas_px": ATLAS,
        "frames": N_FRAMES,
        "max_flow_px": MAX_FLOW_PX,
        "flow_uv_scale": MAX_FLOW_PX / float(CELL),
        "measured_peak_flow_px": round(peak_flow, 3),
        "norm_p99": round(p99, 4),
        "alpha_mean_mid": round(float(alpha[16:48].mean()), 4),
        "alpha_max": round(float(alpha.max()), 4),
        "atlas_a": str(p_a),
        "atlas_b": str(p_b),
        "preview": str(preview_path),
    }
    (TEX_OUT / "cryo_fluid_6way_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("PACKED_CRYO_6WAY_OPTFLOW_OK:", json.dumps(meta))


if __name__ == "__main__":
    main()
