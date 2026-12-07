"""Author 4096x2048 (Front 2048x2048 + Back 2048x2048) PBR + Height + DirectX Normal texture suites
for the two Wooden Buckler wood_material customizations:
  1. tanned_leather_wrap (熟牛皮包覆) — oiled dark chestnut rawhide, lower-center flax-rope cross-stitching,
     perimeter whip-lacing, 24 antique brass studs, taut radial stretch folds, battle blade cuts.
  2. ironwood_inlay      (铁木镶嵌)   — dark charcoal-ebony aged ironwood vertical planks, battle sword hacks
     exposing pale splinters, 4 raised hammered wrought-iron vertical straps with rust patina, worn steel bevels & rivets.

Coordinate mapping (matches UE 5.8 M_WoodenBuckler_WoodSurfaceMaster & Blender QA shader identically):
  * Front half (x_px in [0, 2048), U in [0.0, 0.5]):
      y_cm = ((u - 0.25) / 0.48) * 48.0   (in [-24, +24] cm, +Y right)
      z_cm = ((0.50 - v) / 0.96) * 48.0   (in [-24, +24] cm, +Z up)
  * Back half  (x_px in [2048, 4096), U in [0.5, 1.0]):
      y_cm = ((0.75 - u) / 0.48) * 48.0   (flipped horizontally for rear view)
      z_cm = ((0.50 - v) / 0.96) * 48.0
  * Active WoodBody disc spans R in [7.42, 23.35] cm; boss flange sits inside R <= 9.72 cm;
    iron rim clamps R >= 23.30 cm.

Outputs (D drive production source):
  D:/FPS3D/FPSGAME/SourceAssets/Weapons/Shields/WoodenBuckler/Textures/Materials/
    T_WoodenBuckler_TannedHide_{BaseColor,ORM,Normal,Height}.png
    T_WoodenBuckler_Ironwood_{BaseColor,ORM,Normal,Height}.png
"""
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
OUT_TEX_DIR = ROOT / "Textures" / "Materials"
OUT_TEX_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerWoodMaterials20261206")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

HALF = 2048
W_FULL = HALF * 2
H_FULL = HALF


# --------------------------------------------------------------------------- Fast Vectorized Noise & Field Helpers
def smoothstep(e0, e1, x):
    diff = np.asarray(e1, dtype=np.float32) - np.asarray(e0, dtype=np.float32)
    denom = np.where(np.abs(diff) < 1e-7, 1e-7, diff)
    t = np.clip((x - e0) / denom, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise_2d(h: int, w: int, grid_y: int, grid_x: int, seed: int) -> np.ndarray:
    """Fast smooth tileable-friendly bilinear/bicubic upsampled random field in [0, 1]."""
    rng = np.random.default_rng(seed)
    g = rng.random((grid_y, grid_x), dtype=np.float32)
    im = Image.fromarray(np.clip(g * 255.0, 0, 255).astype(np.uint8), mode="L")
    up = im.resize((w, h), resample=Image.Resampling.BICUBIC)
    return np.asarray(up, dtype=np.float32) / 255.0


def fbm_2d(h: int, w: int, octaves: list, seed: int = 1) -> np.ndarray:
    """Multi-octave fBm; octaves = [(grid_y, grid_x, weight), ...]."""
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for idx, (gy, gx, wt) in enumerate(octaves):
        acc += wt * value_noise_2d(h, w, gy, gx, seed + idx * 131)
        wsum += wt
    return acc / max(1e-6, wsum)


def gaussian_blur_f32(arr: np.ndarray, radius: float) -> np.ndarray:
    lo, hi = float(arr.min()), float(arr.max())
    if hi - lo < 1e-6:
        return arr.copy()
    norm = np.clip((arr - lo) / (hi - lo), 0.0, 1.0)
    im = Image.fromarray((norm * 255.0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=radius))
    return (np.asarray(im, dtype=np.float32) / 255.0) * (hi - lo) + lo


def dist_to_segment(y: np.ndarray, z: np.ndarray, y0: float, z0: float, y1: float, z1: float):
    """Returns (perpendicular_dist, param_t in [0,1], signed_side) to line segment (y0,z0)->(y1,z1)."""
    dy, dz = y1 - y0, z1 - z0
    l2 = dy * dy + dz * dz + 1e-12
    t = np.clip(((y - y0) * dy + (z - z0) * dz) / l2, 0.0, 1.0)
    py = y0 + t * dy
    pz = z0 + t * dz
    d = np.hypot(y - py, z - pz)
    inv_l = 1.0 / math.sqrt(l2)
    signed = ((y - py) * (-dz) + (z - pz) * dy) * inv_l
    return d, t, signed


def compute_normal_and_ao_from_height(height_full: np.ndarray, strength: float = 14.0):
    """Compute DirectX tangent-space Normal (RGB uint8) + multi-radius cavity AO (float32 [0,1]).

    Texture coordinate convention:
      +U goes right (+X_tan), +V goes down (+Y_tan in image rows).
      For DirectX Normal maps (UE5 TC_Normalmap, FlipGreenChannel=False):
        R = 0.5 + 0.5 * (-dH/du)
        G = 0.5 + 0.5 * (+dH/dv)   (DirectX Y-down convention: brighter G on top-facing slope!)
        Wait: verify UE5 DirectX tangent-space convention!
        In UE5: tangent +X points along +U (right), bitangent +Y points along +V (down in image).
        Surface Z = H(u,v) => surface normal is (-dH/du, -dH/dv, 1).
        In OpenGL normal maps, +V is UP so G encodes +dH/dy_up = -dH/dv_down.
        In DirectX normal maps (UE5 default!), +G points DOWN (+V image), so normal.y = -dH/dv_down!
        Wait: if a bump rises toward the center (H higher in center):
          * Top edge of bump (lower row index v, increasing H as v increases): dH/dv > 0 -> normal points UP (-V) -> ny < 0 -> G < 128!
          * Bottom edge of bump (higher row index v, decreasing H as v increases): dH/dv < 0 -> normal points DOWN (+V) -> ny > 0 -> G > 128!
          * Left edge of bump (dH/du > 0): normal points LEFT (-U) -> nx < 0 -> R < 128!
          * Right edge of bump (dH/du < 0): normal points RIGHT (+U) -> nx > 0 -> R > 128!
        Let's verify this matches standard DirectX normal maps (top edge is magenta/purple, bottom edge is green, right edge is red/yellow, left edge is blue/cyan):
          Top:    nx=0, ny<0 => R=128, G<128, B~255 (purple/blue) -> CORRECT DirectX!
          Bottom: nx=0, ny>0 => R=128, G>128, B~255 (green/cyan)  -> CORRECT DirectX!
          Right:  nx>0, ny=0 => R>128, G=128, B~255 (red/pink)    -> CORRECT DirectX!
    """
    # Compute gradients separately on left/right halves to prevent seam bleed at x=2048
    nx = np.zeros_like(height_full, dtype=np.float32)
    ny = np.zeros_like(height_full, dtype=np.float32)
    ao = np.ones_like(height_full, dtype=np.float32)

    for x0 in (0, HALF):
        h = height_full[:, x0:x0 + HALF]
        # Scharr-like 3x3 weighted gradient for clean isotropic circular bevels (zero axis bias)
        hp = np.pad(h, 1, mode="edge")
        gx = (
            3.0 * (hp[:-2, 2:] - hp[:-2, :-2])
            + 10.0 * (hp[1:-1, 2:] - hp[1:-1, :-2])
            + 3.0 * (hp[2:, 2:] - hp[2:, :-2])
        ) * (1.0 / 32.0)
        gy = (
            3.0 * (hp[2:, :-2] - hp[:-2, :-2])
            + 10.0 * (hp[2:, 1:-1] - hp[:-2, 1:-1])
            + 3.0 * (hp[2:, 2:] - hp[:-2, 2:])
        ) * (1.0 / 32.0)

        nx[:, x0:x0 + HALF] = -gx * strength
        ny[:, x0:x0 + HALF] = -gy * strength

        # Multi-radius cavity AO (darkens grooves, under-strap seams, stitch pits, battle cuts)
        b_small = gaussian_blur_f32(h, radius=4.5)
        b_med = gaussian_blur_f32(h, radius=14.0)
        b_wide = gaussian_blur_f32(h, radius=32.0)
        cav_s = np.clip((b_small - h) * 3.8, 0.0, 1.0)
        cav_m = np.clip((b_med - h) * 2.5, 0.0, 1.0)
        cav_w = np.clip((b_wide - h) * 1.4, 0.0, 1.0)
        ao[:, x0:x0 + HALF] = np.clip(1.0 - 0.50 * cav_s - 0.32 * cav_m - 0.20 * cav_w, 0.22, 1.0)

    nz = np.ones_like(nx, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    nrm_rgb = np.stack([
        np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    return nrm_rgb, ao


def make_face_coords(is_back: bool = False):
    """Returns (y_cm, z_cm, r_cm, theta) for a 2048x2048 half-atlas disc."""
    u_local = (np.arange(HALF, dtype=np.float32) + 0.5) / HALF  # [0..1] inside half-atlas
    v_local = (np.arange(HALF, dtype=np.float32) + 0.5) / HALF  # [0..1] top->bottom
    uu, vv = np.meshgrid(u_local, v_local)
    # Match shader: u_half in [0..0.5] => u_local = u_half * 2.0, so (u_half - 0.25)/0.48 = (u_local - 0.50)/0.96
    y_cm = ((uu - 0.50) / 0.96) * 48.0
    if is_back:
        y_cm = -y_cm
    z_cm = ((0.50 - vv) / 0.96) * 48.0
    r_cm = np.hypot(y_cm, z_cm)
    theta = np.arctan2(z_cm, y_cm)
    return y_cm, z_cm, r_cm, theta


# ===========================================================================
# VARIANT 1: 熟牛皮包覆 (TANNED LEATHER WRAP — Ref. 1 + FLAX ROPE STITCHING)
# ===========================================================================
def build_tanned_hide_front():
    y, z, r, th = make_face_coords(is_back=False)

    # 1. Organic leather hide macro undulation + strong radial tension folds + pebbled dermis pores + stitched rim hem
    macro_fold = fbm_2d(HALF, HALF, [(6, 6, 0.52), (14, 14, 0.30), (32, 32, 0.18)], seed=101)
    # Radial tension gathering wrinkles pulled taut around circular rim lacing & boss collar
    ang_warp = th + (macro_fold - 0.5) * 0.40
    ang_fold = np.sin(ang_warp * 19.0 + r * 0.18) * 0.5 + 0.5
    ang_fold2 = np.sin(ang_warp * 31.0 - r * 0.25 + 1.1) * 0.5 + 0.5
    rim_gather = smoothstep(13.5, 20.8, r) * (1.0 - smoothstep(22.2, 23.6, r))
    boss_gather = smoothstep(14.5, 9.8, r) * smoothstep(7.6, 9.5, r)
    wrinkle = np.maximum(rim_gather, boss_gather * 0.72) * (0.60 * ang_fold + 0.40 * ang_fold2 - 0.5)

    # Tactile pebbled cowhide grain + dermis micro-pores
    pebble_a = value_noise_2d(HALF, HALF, 210, 210, seed=111)
    pebble_b = value_noise_2d(HALF, HALF, 460, 460, seed=112)
    pores = value_noise_2d(HALF, HALF, 840, 840, seed=113)
    leather_grain = (
        0.50 * np.abs(pebble_a - 0.5) * 2.0
        + 0.34 * np.abs(pebble_b - 0.5) * 2.0
        + 0.16 * pores
    )
    # Subtle leather crackle micro-creases
    vein = np.exp(-(((fbm_2d(HALF, HALF, [(16, 16, 0.5), (38, 38, 0.35), (88, 88, 0.15)], seed=120) - 0.5) * 19.0) ** 2))

    # Raised perimeter rawhide binding hem lip (R = 20.6..23.5 cm) echoing Ref. 1's wrapped stitched rim border
    hem_seam_groove = np.exp(-(((r - 20.45) / 0.24) ** 2))
    hem_lip = smoothstep(20.45, 21.15, r)

    # Base height around 0.46 (generous headroom up to 0.98 for raised stitching & brass studs, down to 0.05 for deep cuts)
    height = (
        0.46
        + (macro_fold - 0.5) * 0.092
        + wrinkle * 0.088
        + (0.5 - leather_grain) * 0.048
        - vein * 0.028
        - hem_seam_groove * 0.085
        + hem_lip * 0.048
    )

    # Rich oiled dark-chestnut / espresso cowhide BaseColor (calibrated to match Ref. 1 & shipped Buckler iron!)
    wear = fbm_2d(HALF, HALF, [(5, 5, 0.5), (12, 12, 0.3), (28, 28, 0.2)], seed=130)
    rad_dark = smoothstep(13.0, 22.8, r)
    boss_shadow = 1.0 - smoothstep(8.2, 11.4, r)
    c_dark = np.array([0.072, 0.042, 0.025], dtype=np.float32)   # deep espresso oiled crease
    c_mid  = np.array([0.168, 0.098, 0.058], dtype=np.float32)   # rich oiled chestnut cowhide
    c_warm = np.array([0.275, 0.168, 0.102], dtype=np.float32)   # warm burnished saddle-leather highlights

    t_col = np.clip(0.36 + 0.54 * wear + (macro_fold - 0.5) * 0.38 - 0.30 * rad_dark - 0.18 * boss_shadow + wrinkle * 0.38, 0.0, 1.0)
    bc = np.where(
        t_col[:, :, None] < 0.52,
        c_dark + (c_mid - c_dark) * (t_col[:, :, None] / 0.52),
        c_mid + (c_warm - c_mid) * ((t_col[:, :, None] - 0.52) / 0.48),
    )
    # Darken fine grain valleys, crease veins & stitched hem groove
    bc *= (1.0 - 0.16 * leather_grain[:, :, None] - 0.14 * vein[:, :, None] - 0.40 * hem_seam_groove[:, :, None])
    # Slightly darker oiled leather binding on outer hem lip
    bc = bc * (1.0 - 0.28 * hem_lip[:, :, None]) + np.array([0.145, 0.088, 0.054], dtype=np.float32) * (0.28 * hem_lip[:, :, None])

    # Oiled leather roughness (subtle satin oil sheen on high spots ~0.34, drier in creases ~0.68)
    rough = np.clip(0.56 - 0.22 * t_col + 0.14 * leather_grain + 0.10 * vein + 0.12 * hem_seam_groove, 0.30, 0.80)
    metal = np.zeros((HALF, HALF), dtype=np.float32)

    # 2. Battle blade cuts & scuffs slicing into cured leather (exposing paler raw suede inside grooves)
    slashes = [
        # (y0, z0, y1, z1, width_cm, depth)
        (-15.5,  8.5, -10.8,  2.2, 0.34, 0.22),
        (-14.2, -4.5,  -8.6, -9.8, 0.28, 0.19),
        (  9.2, 12.8,  15.6,  8.4, 0.36, 0.24),
        ( 12.0, -3.5,  17.4, -7.8, 0.32, 0.21),
        (  5.2, 14.2,   8.8, 10.6, 0.24, 0.16),
        ( -6.8, 15.8,  -1.8, 11.4, 0.30, 0.20),
        ( 11.4,  2.2,  14.2, -1.5, 0.22, 0.15),
        (-17.8, -0.5, -13.2, -3.2, 0.26, 0.18),
        (  6.4, -14.2, 10.8, -11.5, 0.25, 0.17),
    ]
    suede_col = np.array([0.30, 0.20, 0.13], dtype=np.float32)
    for (y0, z0, y1, z1, sw, sdep) in slashes:
        d, t, _ = dist_to_segment(y, z, y0, z0, y1, z1)
        taper = np.maximum(0.0, np.sin(np.pi * t)) ** 0.55
        w_eff = sw * (0.25 + 0.75 * taper)
        # V-groove cut + tiny raised rolled leather lip along cut edges
        groove = np.clip(1.0 - d / np.maximum(w_eff, 1e-4), 0.0, 1.0) ** 1.4
        lip = np.exp(-(((d - w_eff * 1.15) / (w_eff * 0.55 + 1e-4)) ** 2)) * taper
        height += lip * 0.025 - groove * sdep * taper
        cut_mask = np.clip(groove * taper, 0.0, 1.0)
        # Inner walls slightly paler suede, very center of deep slit dark shadow
        slit_core = np.clip((groove - 0.65) / 0.35, 0.0, 1.0) * taper
        bc = bc * (1.0 - 0.55 * cut_mask[:, :, None]) + suede_col * (0.55 * cut_mask[:, :, None])
        bc *= (1.0 - 0.55 * slit_core[:, :, None])
        rough = np.maximum(rough, 0.42 + 0.38 * cut_mask)

    # 3. Signature Lower-Center Vertical FLAX ROPE STITCHING seam (Y=0, Z=-9.2..-21.5cm)
    #    Directly echoes Ref. 1 & FLAX ROPE STITCHING closeup: deep butt-joint, puckered leather lips, 15 tight zigzag/X cords!
    seam_z0, seam_z1 = -9.15, -21.25
    seam_in_z = smoothstep(seam_z1 - 0.35, seam_z1 + 0.45, z) * (1.0 - smoothstep(seam_z0 - 0.45, seam_z0 + 0.35, z))
    seam_wiggle = 0.06 * np.sin(z * 2.4)
    d_seam = np.abs(y - seam_wiggle)
    # Recessed leather butt-joint groove + raised puckered leather ridges on both sides
    butt_groove = np.exp(-((d_seam / 0.22) ** 2)) * seam_in_z
    butt_pucker = np.exp(-(((d_seam - 0.68) / 0.48) ** 2)) * seam_in_z
    height += butt_pucker * 0.075 - butt_groove * 0.19
    bc *= (1.0 - 0.55 * butt_groove[:, :, None])
    bc = bc + np.array([0.045, 0.028, 0.016], dtype=np.float32) * (butt_pucker[:, :, None] * (1.0 - butt_groove[:, :, None]))

    # Build 15 pairs of stitch eyelets + organic zigzag/X-cross twisted flax cords!
    n_stitches = 15
    zs_pts = np.linspace(seam_z0 - 0.35, seam_z1 + 0.35, n_stitches)
    eye_y = 0.88
    flax_base = np.array([0.42, 0.34, 0.23], dtype=np.float32)  # weathered natural oiled flax/hemp cord
    flax_dark = np.array([0.20, 0.15, 0.09], dtype=np.float32)

    rng_s = np.random.default_rng(77)
    eye_y_jit = rng_s.uniform(-0.05, 0.05, size=(n_stitches, 2))
    eye_z_jit = rng_s.uniform(-0.04, 0.04, size=(n_stitches, 2))
    for i, zs in enumerate(zs_pts):
        for s_idx, side in enumerate((-1.0, 1.0)):
            ey = side * eye_y + eye_y_jit[i, s_idx]
            ez = zs + eye_z_jit[i, s_idx]
            de = np.hypot(y - ey, z - ez)
            hole = smoothstep(0.25, 0.05, de)
            puck = np.exp(-(((de - 0.34) / 0.20) ** 2))
            height += puck * 0.042 - hole * 0.15
            bc *= (1.0 - 0.62 * hole[:, :, None])

    cord_segments = []
    for i in range(n_stitches):
        yl = -eye_y + eye_y_jit[i, 0]
        zl = zs_pts[i] + eye_z_jit[i, 0]
        yr = +eye_y + eye_y_jit[i, 1]
        zr = zs_pts[i] + eye_z_jit[i, 1]
        if i < n_stitches - 1:
            yl2 = -eye_y + eye_y_jit[i + 1, 0]
            zl2 = zs_pts[i + 1] + eye_z_jit[i + 1, 0]
            yr2 = +eye_y + eye_y_jit[i + 1, 1]
            zr2 = zs_pts[i + 1] + eye_z_jit[i + 1, 1]
            if i % 2 == 0:
                cord_segments.append((yl, zl, yr2, zr2, 0.21, 0.20))
                cord_segments.append((yr, zr, yl2, zl2, 0.21, 0.24))
            else:
                cord_segments.append((yr, zr, yl2, zl2, 0.21, 0.20))
                cord_segments.append((yl, zl, yr2, zr2, 0.21, 0.24))
        if i in (0, n_stitches - 1):
            cord_segments.append((yl, zl, yr, zr, 0.21, 0.22))

    # 4. Perimeter Rawhide V-Whip Lacing (28 pairs of slanted leather/flax rim stitches around R = 20.6..22.9 cm)
    #    Matches Ref. 1's alternating V-whip stitches wrapping cleanly INSIDE the iron rim (R < 23.1 cm)!
    n_lacing = 28
    for k in range(n_lacing):
        a0 = (2.0 * math.pi * k) / n_lacing
        a_deg = (math.degrees(a0) + 360.0) % 360.0
        if 263.0 < a_deg < 277.0:
            continue
        a_outer_a = a0 - 0.048
        a_outer_b = a0 + 0.048
        yi, zi = 20.65 * math.cos(a0), 20.65 * math.sin(a0)
        yo1, zo1 = 22.85 * math.cos(a_outer_a), 22.85 * math.sin(a_outer_a)
        yo2, zo2 = 22.85 * math.cos(a_outer_b), 22.85 * math.sin(a_outer_b)
        de = np.hypot(y - yi, z - zi)
        hole = smoothstep(0.28, 0.06, de)
        puck = np.exp(-(((de - 0.38) / 0.22) ** 2))
        height += puck * 0.032 - hole * 0.13
        bc *= (1.0 - 0.56 * hole[:, :, None])
        cord_segments.append((yi, zi, yo1, zo1, 0.20, 0.18))
        cord_segments.append((yi, zi, yo2, zo2, 0.20, 0.21))

    # Render all flax rope cords in one clean vectorized pass
    cord_mask_all = np.zeros((HALF, HALF), dtype=np.float32)
    cord_h_all = np.zeros((HALF, HALF), dtype=np.float32)
    cord_twist_all = np.zeros((HALF, HALF), dtype=np.float32)

    for (y0, z0, y1, z1, rad, lift) in cord_segments:
        # Bounding box skip for massive speed!
        pad = rad + 0.35
        ymin_b, ymax_b = min(y0, y1) - pad, max(y0, y1) + pad
        zmin_b, zmax_b = min(z0, z1) - pad, max(z0, z1) + pad
        # Convert cm bounds to pixel indices
        ix0 = max(0, int(((ymin_b / 48.0) * 0.96 + 0.50) * HALF) - 2)
        ix1 = min(HALF, int(((ymax_b / 48.0) * 0.96 + 0.50) * HALF) + 3)
        iy0 = max(0, int((0.50 - (zmax_b / 48.0) * 0.96) * HALF) - 2)
        iy1 = min(HALF, int((0.50 - (zmin_b / 48.0) * 0.96) * HALF) + 3)
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        ys = y[iy0:iy1, ix0:ix1]
        zs = z[iy0:iy1, ix0:ix1]
        d, t, side = dist_to_segment(ys, zs, y0, z0, y1, z1)
        # Rounded rope cylinder profile + tapered end dive into eyelets
        end_dip = np.maximum(0.0, np.sin(np.pi * np.clip(t, 0.02, 0.98))) ** 0.35
        cyl = np.sqrt(np.maximum(0.0, 1.0 - (d / rad) ** 2))
        mask = smoothstep(rad * 1.08, rad * 0.72, d)
        # Rope helical 3-ply strand twist along cord length!
        seg_len = math.hypot(y1 - y0, z1 - z0)
        twist = 0.5 + 0.5 * np.sin((t * seg_len * 18.0) + (side / rad) * 3.8)
        h_val = 0.48 + lift * end_dip * (0.72 * cyl + 0.28 * cyl * twist)

        # Keep highest cord where X-stitches overlap!
        higher = (mask > 0.05) & (h_val > cord_h_all[iy0:iy1, ix0:ix1])
        cord_h_all[iy0:iy1, ix0:ix1] = np.where(higher, h_val, cord_h_all[iy0:iy1, ix0:ix1])
        cord_mask_all[iy0:iy1, ix0:ix1] = np.maximum(cord_mask_all[iy0:iy1, ix0:ix1], mask)
        cord_twist_all[iy0:iy1, ix0:ix1] = np.where(higher, twist, cord_twist_all[iy0:iy1, ix0:ix1])

    # Blend flax cords cleanly onto height, BaseColor & roughness (matte dry natural hemp ~0.86)
    c_alpha = cord_mask_all
    height = np.where(c_alpha > 0.02, np.maximum(height, cord_h_all * c_alpha + height * (1.0 - c_alpha)), height)
    flax_rgb = flax_dark + (flax_base - flax_dark) * (0.35 + 0.65 * cord_twist_all[:, :, None])
    bc = bc * (1.0 - c_alpha[:, :, None]) + flax_rgb * c_alpha[:, :, None]
    rough = rough * (1.0 - c_alpha) + 0.87 * c_alpha

    # 5. Perimeter 28 Antique Tarnished Brass Studs (R = 21.65 cm, nested neatly BETWEEN the 28 V-whip laces!)
    n_studs = 28
    brass_hi = np.array([0.46, 0.35, 0.16], dtype=np.float32)
    brass_lo = np.array([0.18, 0.13, 0.06], dtype=np.float32)
    for k in range(n_studs):
        ang = (2.0 * math.pi * (k + 0.5)) / n_studs
        a_deg = (math.degrees(ang) + 360.0) % 360.0
        if 265.0 < a_deg < 275.0:
            continue
        sy, sz = 21.65 * math.cos(ang), 21.65 * math.sin(ang)
        ix0 = max(0, int((((sy - 0.8) / 48.0) * 0.96 + 0.50) * HALF))
        ix1 = min(HALF, int((((sy + 0.8) / 48.0) * 0.96 + 0.50) * HALF) + 1)
        iy0 = max(0, int((0.50 - ((sz + 0.8) / 48.0) * 0.96) * HALF))
        iy1 = min(HALF, int((0.50 - ((sz - 0.8) / 48.0) * 0.96) * HALF) + 1)
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        ds = np.hypot(y[iy0:iy1, ix0:ix1] - sy, z[iy0:iy1, ix0:ix1] - sz)
        srad = 0.44
        # Recessed leather seat depression around stud base
        seat = np.exp(-(((ds - srad * 1.15) / 0.16) ** 2))
        height[iy0:iy1, ix0:ix1] -= seat * 0.055
        bc[iy0:iy1, ix0:ix1] *= (1.0 - 0.35 * seat[:, :, None])
        # Domed brass stud head
        smask = smoothstep(srad * 1.04, srad * 0.84, ds)
        dome = np.sqrt(np.maximum(0.0, 1.0 - (ds / srad) ** 2))
        stud_h = 0.54 + 0.34 * (dome ** 0.75)
        height[iy0:iy1, ix0:ix1] = height[iy0:iy1, ix0:ix1] * (1.0 - smask) + stud_h * smask
        stud_col = brass_lo + (brass_hi - brass_lo) * (0.25 + 0.75 * dome[:, :, None])
        bc[iy0:iy1, ix0:ix1] = bc[iy0:iy1, ix0:ix1] * (1.0 - smask[:, :, None]) + stud_col * smask[:, :, None]
        rough[iy0:iy1, ix0:ix1] = rough[iy0:iy1, ix0:ix1] * (1.0 - smask) + (0.44 - 0.14 * dome) * smask
        metal[iy0:iy1, ix0:ix1] = metal[iy0:iy1, ix0:ix1] * (1.0 - smask) + 0.86 * smask

    # Subtle recessed ring right around boss flange seat (R = 9.75 cm) for grounded contact
    boss_seat = np.exp(-(((r - 9.75) / 0.35) ** 2))
    height -= boss_seat * 0.045
    bc *= (1.0 - 0.24 * boss_seat[:, :, None])

    return np.clip(bc, 0.0, 1.0), np.clip(rough, 0.15, 0.96), np.clip(metal, 0.0, 1.0), np.clip(height, 0.02, 0.98)


def build_tanned_hide_back():
    """Back side of Tanned Hide buckler: dark oiled horizontal oak planks with stitched leather perimeter lip."""
    y, z, r, th = make_face_coords(is_back=True)

    # Horizontal laminated oak planks (6 planks along Z)
    plank_w = 7.8
    plank_idx = np.floor((z + 24.0) / plank_w).astype(np.int32)
    plank_u = np.mod(z + 24.0, plank_w)
    seam_d = np.minimum(plank_u, plank_w - plank_u)
    seam_cut = smoothstep(0.32, 0.02, seam_d)

    # Horizontal wood grain fibers
    grain_long = fbm_2d(HALF, HALF, [(140, 10, 0.45), (320, 22, 0.35), (640, 48, 0.20)], seed=201)
    grain_ring = np.sin(z * 3.8 + fbm_2d(HALF, HALF, [(12, 8, 0.6), (28, 16, 0.4)], seed=202) * 8.0) * 0.5 + 0.5
    plank_var = ((plank_idx * 73 + 19) % 11) / 11.0

    # Rich dark oiled walnut/oak back planks
    c_oak_lo = np.array([0.098, 0.062, 0.038], dtype=np.float32)
    c_oak_hi = np.array([0.195, 0.128, 0.078], dtype=np.float32)
    t_wood = np.clip(0.25 + 0.45 * grain_long + 0.22 * grain_ring + (plank_var - 0.5) * 0.22, 0.0, 1.0)
    bc = c_oak_lo + (c_oak_hi - c_oak_lo) * t_wood[:, :, None]
    bc *= (1.0 - 0.58 * seam_cut[:, :, None])

    height = 0.46 + (grain_long - 0.5) * 0.032 + (grain_ring - 0.5) * 0.015 - seam_cut * 0.18
    rough = np.clip(0.68 - 0.12 * grain_long + 0.18 * seam_cut, 0.45, 0.90)
    metal = np.zeros((HALF, HALF), dtype=np.float32)

    # Folded-over dark tanned hide perimeter lip on rear edge (R = 20.6..23.5 cm)
    lip_wiggle = 0.25 * np.sin(th * 18.0)
    lip_mask = smoothstep(20.4 + lip_wiggle, 20.85 + lip_wiggle, r)
    hide_grain = value_noise_2d(HALF, HALF, 320, 320, seed=210)
    hide_col = np.array([0.105, 0.062, 0.038], dtype=np.float32) * (0.85 + 0.30 * hide_grain[:, :, None])
    bc = bc * (1.0 - lip_mask[:, :, None]) + hide_col * lip_mask[:, :, None]
    height = height * (1.0 - lip_mask) + (0.56 + 0.02 * hide_grain) * lip_mask
    rough = rough * (1.0 - lip_mask) + 0.50 * lip_mask

    return np.clip(bc, 0.0, 1.0), np.clip(rough, 0.15, 0.96), metal, np.clip(height, 0.02, 0.98)


# ===========================================================================
# VARIANT 2: 铁木镶嵌 (IRONWOOD WITH WROUGHT IRON STRAPS — Ref. 3 + IRON STRAP)
# ===========================================================================
def build_ironwood_front():
    y, z, r, th = make_face_coords(is_back=False)

    # 1. Six vertical dark charred-ebony ironwood planks PHASE-LOCKED 1:1 to SM_WoodenBuckler_WoodBody's
    #    exact physical plank seams at Y = [-16.10, -8.00, 0.00, +8.00, +16.10] cm -> ZERO double seams!
    seam_ys = [-16.10, -8.00, 0.00, +8.00, +16.10]
    plank_idx = np.zeros((HALF, HALF), dtype=np.int32)
    seam_d = np.full((HALF, HALF), 99.0, dtype=np.float32)
    for sy in seam_ys:
        plank_idx += (y >= sy).astype(np.int32)
        seam_d = np.minimum(seam_d, np.abs(y - sy))
    wobble = (value_noise_2d(HALF, HALF, 48, 8, seed=301) - 0.5) * 0.08
    seam_cut = smoothstep(0.28, 0.02, np.maximum(0.0, seam_d + wobble))
    seam_bevel = smoothstep(0.62, 0.16, np.maximum(0.0, seam_d + wobble)) * (1.0 - seam_cut)

    # Dense vertical ironwood fiber grain + annual rings + fine micro-splits
    grain_fine = fbm_2d(HALF, HALF, [(14, 180, 0.42), (32, 420, 0.36), (72, 760, 0.22)], seed=302)
    grain_check = np.clip(1.0 - np.abs(fbm_2d(HALF, HALF, [(12, 120, 0.6), (26, 280, 0.4)], seed=305) - 0.5) * 12.0, 0.0, 1.0) ** 2.2
    grain_ring = np.sin(y * 5.2 + fbm_2d(HALF, HALF, [(8, 16, 0.6), (18, 36, 0.4)], seed=303) * 9.5) * 0.5 + 0.5
    macro_age = fbm_2d(HALF, HALF, [(7, 7, 0.5), (16, 16, 0.3), (38, 38, 0.2)], seed=304)
    plank_hash = (((plank_idx * 53 + 17) % 9) / 8.0).astype(np.float32)

    # Deep dark charred-ebony / mineral-ironwood palette (calibrated to Ref. 3 & shipped forged iron!)
    c_iw_dark = np.array([0.052, 0.050, 0.046], dtype=np.float32)
    c_iw_mid  = np.array([0.098, 0.094, 0.085], dtype=np.float32)
    c_iw_hi   = np.array([0.162, 0.154, 0.138], dtype=np.float32)

    tw = np.clip(0.28 + 0.44 * grain_fine + 0.20 * grain_ring + (plank_hash - 0.5) * 0.22 + (macro_age - 0.5) * 0.22, 0.0, 1.0)
    bc = np.where(
        tw[:, :, None] < 0.55,
        c_iw_dark + (c_iw_mid - c_iw_dark) * (tw[:, :, None] / 0.55),
        c_iw_mid + (c_iw_hi - c_iw_mid) * ((tw[:, :, None] - 0.55) / 0.45),
    )
    bc *= (1.0 - 0.72 * seam_cut[:, :, None] - 0.16 * seam_bevel[:, :, None] - 0.38 * grain_check[:, :, None])

    height = (
        0.38
        + (plank_hash - 0.5) * 0.032
        + (grain_fine - 0.5) * 0.068
        + (grain_ring - 0.5) * 0.028
        - grain_check * 0.065
        - seam_bevel * 0.050
        - seam_cut * 0.24
    )
    rough = np.clip(0.76 - 0.15 * grain_fine + 0.15 * seam_cut + 0.10 * grain_check, 0.52, 0.94)
    metal = np.zeros((HALF, HALF), dtype=np.float32)

    # 2. Dramatic Battle Sword-Hacks & Splintered Wood Chips (directly inspired by Ref. 3 & IRON STRAP closeup!)
    hacks = [
        (-13.6, 10.6, -10.8,  3.2, 0.72, 0.26),  # hero diagonal blade gash cleanly between straps -16.1 and -8.0!
        (-13.0,  8.8, -11.2,  3.6, 0.42, 0.22),
        (-13.8,  5.2, -11.6,  1.8, 0.36, 0.19),
        ( -5.0, -12.8, -2.2, -15.6, 0.48, 0.21),
        ( 11.4,  9.5,  13.6,  6.8, 0.42, 0.19),
        ( -4.6, 13.8,  -1.2, 11.2, 0.50, 0.22),
        (-13.4, -5.5, -11.0, -8.8, 0.42, 0.19),
        (  3.2, -14.8,  5.6, -17.6, 0.40, 0.18),
    ]
    splinter_col = np.array([0.36, 0.34, 0.30], dtype=np.float32)  # pale ash-grey raw exposed heartwood!
    for (y0, z0, y1, z1, hw, hdep) in hacks:
        d, t, _ = dist_to_segment(y, z, y0, z0, y1, z1)
        taper = np.maximum(0.0, np.sin(np.pi * t)) ** 0.48
        jag = 0.72 + 0.55 * grain_fine
        w_eff = hw * (0.20 + 0.80 * taper) * jag
        gouge = np.clip(1.0 - d / np.maximum(w_eff, 1e-4), 0.0, 1.0) ** 1.15 * taper
        height -= gouge * hdep
        # Exposed pale splinter wood along gouge slopes + dark shadow at deepest crack center
        bright = smoothstep(0.18, 0.78, gouge) * (1.0 - smoothstep(0.76, 0.98, gouge) * 0.55)
        bc = bc * (1.0 - 0.72 * bright[:, :, None]) + splinter_col * (0.72 * bright[:, :, None])
        rough = np.maximum(rough, 0.65 + 0.25 * bright)

    # Scattered arrow-point dents / wood pockmarks on right ironwood planks (matches Ref. 3!)
    pocks = [(11.8, 7.6, 0.65), (12.4, 5.2, 0.48), (11.2, -1.8, 0.55), (-11.6, -6.2, 0.58), (2.8, 14.5, 0.52)]
    for (py, pz, prad) in pocks:
        dp = np.hypot(y - py, z - pz)
        pit = smoothstep(prad, 0.0, dp) ** 1.35
        height -= pit * 0.16
        ring_chip = np.exp(-(((dp - prad * 0.72) / (prad * 0.26)) ** 2))
        bc = bc * (1.0 - 0.45 * ring_chip[:, :, None]) + splinter_col * (0.45 * ring_chip[:, :, None])
        bc *= (1.0 - 0.45 * pit[:, :, None])

    # 3. Four Vertical Forged Wrought-Iron Reinforcement Straps PHASE-LOCKED directly over the 4 outer
    #    physical wood plank seams at Y = [-16.10, -8.00, +8.00, +16.10] cm (authentic medieval plank strapping!)
    strap_centers = [-16.10, -8.00, +8.00, +16.10]
    strap_half_w = 1.62  # 3.24 cm forged wrought-iron reinforcement strap cleanly bridging each plank seam!

    # Hammered wrought-iron peen dimples, localized rust patina, and edge scratch wear
    hammer_dint = fbm_2d(HALF, HALF, [(40, 40, 0.48), (96, 96, 0.34), (220, 220, 0.18)], seed=320)
    peen_pits = np.clip((0.46 - hammer_dint) / 0.46, 0.0, 1.0) ** 1.5
    rust_field = fbm_2d(HALF, HALF, [(12, 12, 0.45), (32, 32, 0.35), (86, 86, 0.20)], seed=321)
    steel_micro = value_noise_2d(HALF, HALF, 480, 480, seed=322)
    edge_wobble = (fbm_2d(HALF, HALF, [(40, 8, 0.6), (96, 16, 0.4)], seed=323) - 0.5) * 0.15

    c_iron_dark  = np.array([0.074, 0.078, 0.086], dtype=np.float32)  # dark cold-forged wrought iron (matches Boss/Rim!)
    c_iron_steel = np.array([0.31,  0.33,  0.36],  dtype=np.float32)  # burnished silver-steel chamfer & peen ridges
    c_rust_dark  = np.array([0.135, 0.068, 0.036], dtype=np.float32)  # dark oxidized rust patina
    c_rust_warm  = np.array([0.235, 0.112, 0.054], dtype=np.float32)  # localized burnt-ochre rust pockets

    strap_mask_all = np.zeros((HALF, HALF), dtype=np.float32)
    for sc in strap_centers:
        dy_s = np.abs(y - (sc + edge_wobble))
        s_body = smoothstep(strap_half_w + 0.08, strap_half_w - 0.24, dy_s)
        s_flat = smoothstep(strap_half_w - 0.16, strap_half_w - 0.38, dy_s)
        s_edge_hi = np.clip(s_body - s_flat, 0.0, 1.0)
        wood_shadow = smoothstep(strap_half_w + 0.48, strap_half_w + 0.06, dy_s) * (1.0 - s_body)
        bc *= (1.0 - 0.36 * wood_shadow[:, :, None])
        height -= wood_shadow * 0.030

        strap_h = (
            0.38
            + 0.33 * s_body
            + (hammer_dint - 0.5) * 0.072 * s_flat
            - peen_pits * 0.045 * s_flat
            + (steel_micro - 0.5) * 0.016 * s_flat
        )
        height = np.where(s_body > 0.02, np.maximum(height, strap_h), height)

        # ~25-30% localized rust tucked into hammer pits & strap borders; ~70% dark forged iron & bright chamfer edges (Ref. 3!)
        rust_amt = smoothstep(0.60, 0.84, rust_field + 0.22 * peen_pits + 0.14 * s_edge_hi) * s_body
        wear_hi = np.clip(s_edge_hi * 0.92 + smoothstep(0.54, 0.80, hammer_dint) * 0.52, 0.0, 1.0) * (1.0 - 0.80 * rust_amt)

        iron_rgb = c_iron_dark + (c_iron_steel - c_iron_dark) * (0.20 + 0.80 * wear_hi[:, :, None])
        rust_rgb = c_rust_dark + (c_rust_warm - c_rust_dark) * np.clip(rust_field[:, :, None] * 1.25, 0.0, 1.0)
        final_strap_rgb = iron_rgb * (1.0 - rust_amt[:, :, None]) + rust_rgb * rust_amt[:, :, None]

        s_rough = np.clip(0.42 - 0.18 * wear_hi + 0.42 * rust_amt + (0.5 - steel_micro) * 0.09, 0.22, 0.88)
        s_metal = np.clip((0.90 - 0.78 * rust_amt) * (0.86 + 0.14 * wear_hi), 0.10, 0.95)

        bc = bc * (1.0 - s_body[:, :, None]) + final_strap_rgb * s_body[:, :, None]
        rough = rough * (1.0 - s_body) + s_rough * s_body
        metal = metal * (1.0 - s_body) + s_metal * s_body
        strap_mask_all = np.maximum(strap_mask_all, s_body)

        # 4. Forged Domed Iron Rivets punched neatly down the center of each strap every 4.5 cm!
        z_max_chord = math.sqrt(max(0.0, 22.0 * 22.0 - sc * sc))
        rivet_zs = np.arange(-18.0, 18.5, 4.5)
        for rz in rivet_zs:
            if abs(rz) > z_max_chord - 1.0:
                continue
            if math.hypot(sc, rz) < 10.3:  # keep clear of central boss flange (R=9.72cm)
                continue
            ry = sc + 0.03 * math.sin(rz * 1.7)
            ix0 = max(0, int((((ry - 1.1) / 48.0) * 0.96 + 0.50) * HALF))
            ix1 = min(HALF, int((((ry + 1.1) / 48.0) * 0.96 + 0.50) * HALF) + 1)
            iy0 = max(0, int((0.50 - ((rz + 1.1) / 48.0) * 0.96) * HALF))
            iy1 = min(HALF, int((0.50 - ((rz - 1.1) / 48.0) * 0.96) * HALF) + 1)
            if ix1 <= ix0 or iy1 <= iy0:
                continue
            dr = np.hypot(y[iy0:iy1, ix0:ix1] - ry, z[iy0:iy1, ix0:ix1] - rz)
            rrad = 0.52
            # Hammered collar depression + dark rust ring around rivet base
            collar = np.exp(-(((dr - rrad * 1.25) / 0.18) ** 2))
            height[iy0:iy1, ix0:ix1] -= collar * 0.045
            bc[iy0:iy1, ix0:ix1] = bc[iy0:iy1, ix0:ix1] * (1.0 - 0.50 * collar[:, :, None]) + c_rust_dark * (0.35 * collar[:, :, None])
            rough[iy0:iy1, ix0:ix1] = np.maximum(rough[iy0:iy1, ix0:ix1], 0.75 * collar)
            # Raised forged rivet dome (peaks near 0.95 in heightfield!)
            rmask = smoothstep(rrad * 1.06, rrad * 0.84, dr)
            dome = np.sqrt(np.maximum(0.0, 1.0 - (dr / rrad) ** 2))
            riv_h = 0.72 + 0.25 * (dome ** 0.72)
            height[iy0:iy1, ix0:ix1] = height[iy0:iy1, ix0:ix1] * (1.0 - rmask) + riv_h * rmask
            riv_col = c_iron_dark + (c_iron_steel - c_iron_dark) * (0.30 + 0.65 * dome[:, :, None])
            bc[iy0:iy1, ix0:ix1] = bc[iy0:iy1, ix0:ix1] * (1.0 - rmask[:, :, None]) + riv_col * rmask[:, :, None]
            rough[iy0:iy1, ix0:ix1] = rough[iy0:iy1, ix0:ix1] * (1.0 - rmask) + (0.42 - 0.14 * dome) * rmask
            metal[iy0:iy1, ix0:ix1] = metal[iy0:iy1, ix0:ix1] * (1.0 - rmask) + 0.88 * rmask

    # Deep battle dents hammered into the wrought-iron straps (matches IRON STRAP closeup!)
    strap_dents = [(-8.1, -4.2, 0.55), (8.6, 5.4, 0.62), (14.9, -6.5, 0.50), (-15.0, 6.0, 0.52)]
    for (dy0, dz0, drad) in strap_dents:
        dd = np.hypot(y - dy0, z - dz0)
        dent = smoothstep(drad, 0.0, dd) ** 1.4 * strap_mask_all
        height -= dent * 0.11
        bc = bc * (1.0 - 0.55 * dent[:, :, None]) + c_rust_warm * (0.45 * dent[:, :, None])
        rough = np.maximum(rough, 0.78 * dent)
        metal *= (1.0 - 0.65 * dent)

    return np.clip(bc, 0.0, 1.0), np.clip(rough, 0.18, 0.96), np.clip(metal, 0.0, 1.0), np.clip(height, 0.02, 0.98)


def build_ironwood_back():
    """Back side of Ironwood buckler: dark charcoal horizontal ironwood planks + 2 horizontal wrought-iron cross-battens."""
    y, z, r, th = make_face_coords(is_back=True)

    plank_w = 7.8
    plank_idx = np.floor((z + 24.0) / plank_w).astype(np.int32)
    plank_u = np.mod(z + 24.0, plank_w)
    seam_d = np.minimum(plank_u, plank_w - plank_u)
    seam_cut = smoothstep(0.30, 0.02, seam_d)

    grain = fbm_2d(HALF, HALF, [(160, 12, 0.45), (360, 26, 0.35), (680, 56, 0.20)], seed=401)
    plank_hash = (((plank_idx * 47 + 11) % 9) / 8.0).astype(np.float32)

    c_lo = np.array([0.058, 0.055, 0.050], dtype=np.float32)
    c_hi = np.array([0.128, 0.122, 0.110], dtype=np.float32)
    tw = np.clip(0.25 + 0.52 * grain + (plank_hash - 0.5) * 0.22, 0.0, 1.0)
    bc = c_lo + (c_hi - c_lo) * tw[:, :, None]
    bc *= (1.0 - 0.62 * seam_cut[:, :, None])

    height = 0.40 + (grain - 0.5) * 0.042 - seam_cut * 0.18
    rough = np.clip(0.76 - 0.14 * grain + 0.14 * seam_cut, 0.52, 0.94)
    metal = np.zeros((HALF, HALF), dtype=np.float32)

    # 2 horizontal wrought-iron backing battens at Z = +-13.8 cm
    hammer = fbm_2d(HALF, HALF, [(48, 48, 0.6), (110, 110, 0.4)], seed=410)
    c_iron = np.array([0.105, 0.110, 0.118], dtype=np.float32)
    for zb in (-13.8, +13.8):
        dz = np.abs(z - zb)
        sm = smoothstep(1.35, 1.10, dz)
        height = np.where(sm > 0.02, np.maximum(height, 0.40 + 0.26 * sm + (hammer - 0.5) * 0.03 * sm), height)
        bc = bc * (1.0 - sm[:, :, None]) + (c_iron * (0.75 + 0.45 * hammer[:, :, None])) * sm[:, :, None]
        rough = rough * (1.0 - sm) + 0.44 * sm
        metal = metal * (1.0 - sm) + 0.82 * sm

    return np.clip(bc, 0.0, 1.0), np.clip(rough, 0.18, 0.96), np.clip(metal, 0.0, 1.0), np.clip(height, 0.02, 0.98)


# ===========================================================================
# VARIANT 3: 导魔银纹胡桃木 (CONDUCTIVE SILVER-INLAID BLACK WALNUT)
# ===========================================================================
def _stroke_mask_and_groove(y: np.ndarray, z: np.ndarray, segments: list, half_w: float, groove_pad: float):
    """Fast bbox-accelerated vectorized stroke distance helper for inlaid silver runes & conduits.
    Returns (silver_mask, groove_trough_mask, core_emissive_mask)."""
    silver = np.zeros_like(y, dtype=np.float32)
    groove = np.zeros_like(y, dtype=np.float32)
    core = np.zeros_like(y, dtype=np.float32)
    pad = half_w + groove_pad + 0.35
    for (y0, z0, y1, z1, scale) in segments:
        hw = half_w * scale
        gp = groove_pad * scale
        ymin_b, ymax_b = min(y0, y1) - pad * scale, max(y0, y1) + pad * scale
        zmin_b, zmax_b = min(z0, z1) - pad * scale, max(z0, z1) + pad * scale
        ix0 = max(0, int(((ymin_b / 48.0) * 0.96 + 0.50) * HALF) - 2)
        ix1 = min(HALF, int(((ymax_b / 48.0) * 0.96 + 0.50) * HALF) + 3)
        iy0 = max(0, int((0.50 - (zmax_b / 48.0) * 0.96) * HALF) - 2)
        iy1 = min(HALF, int((0.50 - (zmin_b / 48.0) * 0.96) * HALF) + 3)
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        ys = y[iy0:iy1, ix0:ix1]
        zs = z[iy0:iy1, ix0:ix1]
        d, _, _ = dist_to_segment(ys, zs, y0, z0, y1, z1)
        m_s = smoothstep(hw + 0.045, hw - 0.055, d)
        m_g = smoothstep(hw + gp + 0.06, hw + 0.02, d) * (1.0 - m_s * 0.85)
        m_c = smoothstep(hw * 0.58 + 0.03, hw * 0.16, d)
        silver[iy0:iy1, ix0:ix1] = np.maximum(silver[iy0:iy1, ix0:ix1], m_s)
        groove[iy0:iy1, ix0:ix1] = np.maximum(groove[iy0:iy1, ix0:ix1], m_g)
        core[iy0:iy1, ix0:ix1] = np.maximum(core[iy0:iy1, ix0:ix1], m_c)
    return silver, groove, core


def build_silver_walnut_front():
    """Front face of Conductive Silver-Inlaid Black Walnut:
    deep oiled figured black walnut planks (phase-locked to physical mesh seams) + deeply chiselled arcane
    mithril-silver concentric conduit rings, 8 radial channels with diamond nodes, 8 geometric ward runes,
    16 antique burnished bronze grounding studs, and subtle restrained icy-blue rune channel micro-glow."""
    y, z, r, th = make_face_coords(is_back=False)

    # 1. Six vertical oiled figured black walnut planks phase-locked to physical mesh grooves (ZERO double seams!)
    seam_ys = [-16.10, -8.00, 0.00, +8.00, +16.10]
    plank_idx = np.zeros((HALF, HALF), dtype=np.int32)
    seam_d = np.full((HALF, HALF), 99.0, dtype=np.float32)
    for sy in seam_ys:
        plank_idx += (y >= sy).astype(np.int32)
        seam_d = np.minimum(seam_d, np.abs(y - sy))
    wobble = (value_noise_2d(HALF, HALF, 48, 8, seed=501) - 0.5) * 0.07
    seam_cut = smoothstep(0.26, 0.02, np.maximum(0.0, seam_d + wobble))
    seam_bevel = smoothstep(0.58, 0.15, np.maximum(0.0, seam_d + wobble)) * (1.0 - seam_cut)

    # Rich swirling figured black walnut wood grain + satin cathedral rings + fine open pores
    burl_warp = fbm_2d(HALF, HALF, [(6, 12, 0.50), (16, 28, 0.32), (38, 64, 0.18)], seed=502)
    grain_fine = fbm_2d(HALF, HALF, [(14, 180, 0.44), (34, 420, 0.36), (76, 780, 0.20)], seed=503)
    cathedral = np.sin((y + (burl_warp - 0.5) * 4.2) * 4.4 + np.sin(z * 0.22 + plank_idx * 1.9) * 2.1) * 0.5 + 0.5
    wood_pores = value_noise_2d(HALF, HALF, 220, 760, seed=504)
    macro_patina = fbm_2d(HALF, HALF, [(7, 7, 0.5), (16, 16, 0.3), (36, 36, 0.2)], seed=505)
    plank_hash = (((plank_idx * 37 + 13) % 7) / 6.0).astype(np.float32)

    # Deep dark espresso-chocolate oiled black walnut palette (warm & luxurious vs charcoal Ironwood / raw Oak!)
    c_wal_dark = np.array([0.044, 0.029, 0.020], dtype=np.float32)
    c_wal_mid  = np.array([0.096, 0.064, 0.042], dtype=np.float32)
    c_wal_hi   = np.array([0.168, 0.114, 0.074], dtype=np.float32)

    rad_patina = smoothstep(13.5, 22.8, r)
    boss_patina = 1.0 - smoothstep(8.5, 11.4, r)
    tw = np.clip(
        0.26
        + 0.40 * grain_fine
        + 0.24 * cathedral
        + (plank_hash - 0.5) * 0.18
        + (macro_patina - 0.5) * 0.20
        - 0.22 * rad_patina
        - 0.16 * boss_patina,
        0.0, 1.0
    )
    bc = np.where(
        tw[:, :, None] < 0.52,
        c_wal_dark + (c_wal_mid - c_wal_dark) * (tw[:, :, None] / 0.52),
        c_wal_mid + (c_wal_hi - c_wal_mid) * ((tw[:, :, None] - 0.52) / 0.48),
    )
    bc *= (1.0 - 0.68 * seam_cut[:, :, None] - 0.14 * seam_bevel[:, :, None] - 0.14 * (1.0 - wood_pores[:, :, None]))

    # Satin linseed-oiled walnut height & roughness (warm tactile sheen ~0.44..0.66)
    height = (
        0.44
        + (plank_hash - 0.5) * 0.022
        + (grain_fine - 0.5) * 0.048
        + (cathedral - 0.5) * 0.024
        - (1.0 - wood_pores) * 0.018
        - seam_bevel * 0.042
        - seam_cut * 0.22
    )
    rough = np.clip(0.58 - 0.16 * tw + 0.14 * (1.0 - wood_pores) + 0.18 * seam_cut, 0.38, 0.88)
    metal = np.zeros((HALF, HALF), dtype=np.float32)
    emissive = np.zeros((HALF, HALF), dtype=np.float32)

    # Subtle authentic combat scuffs across the polished walnut
    scuffs = [
        (-13.8, 12.2, -10.5, 7.6, 0.26, 0.13),
        ( 10.6, 13.4,  14.2, 9.8, 0.24, 0.12),
        (-12.5, -9.2,  -9.2, -13.4, 0.25, 0.12),
        (  9.4, -10.8, 13.8, -13.6, 0.22, 0.11),
    ]
    raw_walnut = np.array([0.24, 0.17, 0.11], dtype=np.float32)
    for (y0, z0, y1, z1, sw, sdep) in scuffs:
        d, t, _ = dist_to_segment(y, z, y0, z0, y1, z1)
        taper = np.maximum(0.0, np.sin(np.pi * t)) ** 0.52
        gouge = np.clip(1.0 - d / np.maximum(sw * (0.25 + 0.75 * taper), 1e-4), 0.0, 1.0) ** 1.3 * taper
        height -= gouge * sdep
        bc = bc * (1.0 - 0.45 * gouge[:, :, None]) + raw_walnut * (0.45 * gouge[:, :, None])
        rough = np.maximum(rough, 0.62 + 0.24 * gouge)

    # 2. Concentric Mithril-Silver Arcane Containment Rings + Delicate Outer Ward Fillet
    silver_mask = np.zeros((HALF, HALF), dtype=np.float32)
    groove_mask = np.zeros((HALF, HALF), dtype=np.float32)
    emis_raw = np.zeros((HALF, HALF), dtype=np.float32)

    # Inner main ring (R=11.45, half-width 0.30) + inner hairline fillet (R=12.18, hw 0.11)
    # Outer main ring (R=19.65, half-width 0.34) + outer hairline fillet (R=18.88, hw 0.11)
    ring_specs = [
        (11.45, 0.30, 0.22, 0.85),
        (12.18, 0.11, 0.12, 0.25),
        (18.88, 0.11, 0.12, 0.25),
        (19.65, 0.34, 0.24, 0.90),
    ]
    for (rr, hw, gp, e_wt) in ring_specs:
        dr = np.abs(r - rr)
        ms = smoothstep(hw + 0.045, hw - 0.055, dr)
        mg = smoothstep(hw + gp + 0.06, hw + 0.02, dr) * (1.0 - ms * 0.85)
        # Hairline glowing channel tucked along the inner chiselled edge of main rings!
        mc = np.exp(-((dr / (hw * 0.42)) ** 2)) * e_wt
        silver_mask = np.maximum(silver_mask, ms)
        groove_mask = np.maximum(groove_mask, mg)
        emis_raw = np.maximum(emis_raw, mc)

    # 3. 8 Radial Silver Conductive Conduits + Diamond Junction Nodes + 32 Perimeter Silver Ward Ticks
    conduit_segs = []
    for k in range(8):
        ang = k * (math.pi / 4.0)
        ca, sa = math.cos(ang), math.sin(ang)
        ty, tz = -sa, ca  # tangent vector
        # Twin parallel conductive silver rails bridging R=11.45 -> R=19.65
        for off in (-0.34, +0.34):
            y0 = 11.55 * ca + off * ty
            z0 = 11.55 * sa + off * tz
            y1 = 19.55 * ca + off * ty
            z1 = 19.55 * sa + off * tz
            conduit_segs.append((y0, z0, y1, z1, 0.62))
        # Center spine conductor
        conduit_segs.append((11.55 * ca, 11.55 * sa, 19.55 * ca, 19.55 * sa, 0.88))
        # Sculpted diamond arcane junction node centered at R = 15.55 cm
        rm, dr_d, dt_d = 15.55, 1.45, 0.95
        p_in  = ((rm - dr_d) * ca, (rm - dr_d) * sa)
        p_out = ((rm + dr_d) * ca, (rm + dr_d) * sa)
        p_l   = (rm * ca - dt_d * ty, rm * sa - dt_d * tz)
        p_r   = (rm * ca + dt_d * ty, rm * sa + dt_d * tz)
        conduit_segs.append((p_in[0], p_in[1], p_l[0], p_l[1], 0.78))
        conduit_segs.append((p_in[0], p_in[1], p_r[0], p_r[1], 0.78))
        conduit_segs.append((p_out[0], p_out[1], p_l[0], p_l[1], 0.78))
        conduit_segs.append((p_out[0], p_out[1], p_r[0], p_r[1], 0.78))

    # 32 crisp perimeter ward chevrons/ticks just outside outer ring (R = 20.55..21.65 cm)
    for k in range(32):
        ang = (2.0 * math.pi * (k + 0.5)) / 32.0
        ca, sa = math.cos(ang), math.sin(ang)
        ty, tz = -sa, ca
        conduit_segs.append((20.45 * ca, 20.45 * sa, 21.55 * ca, 21.55 * sa, 0.58))
        if k % 2 == 0:
            # Tiny chevron wings framing alternating ticks
            conduit_segs.append((21.55 * ca, 21.55 * sa, 20.95 * ca - 0.52 * ty, 20.95 * sa - 0.52 * tz, 0.48))
            conduit_segs.append((21.55 * ca, 21.55 * sa, 20.95 * ca + 0.52 * ty, 20.95 * sa + 0.52 * tz, 0.48))

    # 4. Eight Distinct Chiselled Geometric Arcane Ward Runes (one per sector at R = 15.55 cm!)
    #    Each rune is defined in local normalized coords (u_tan in [-1,1], v_rad in [-1,1])
    rune_glyphs = [
        # 0: Algiz-Ward (protection trident)
        [(0, -1, 0, 1), (0, 0.15, -0.85, 0.95), (0, 0.15, 0.85, 0.95), (-0.45, -0.75, 0.45, -0.75)],
        # 1: Othala-Aegis (enclosed ward diamond + legs)
        [(0, 1, -0.80, 0.15), (0, 1, 0.80, 0.15), (-0.80, 0.15, 0.75, -0.95), (0.80, 0.15, -0.75, -0.95)],
        # 2: Tiwaz-Conduct (spear conduit + cross-bar)
        [(0, -1, 0, 1), (0, 1, -0.80, 0.25), (0, 1, 0.80, 0.25), (-0.55, -0.25, 0.55, -0.25)],
        # 3: Ingwaz-Prism (arcane double-chevron diamond)
        [(0, 0.95, -0.80, 0), (0, 0.95, 0.80, 0), (0, -0.95, -0.80, 0), (0, -0.95, 0.80, 0), (-0.45, 0, 0.45, 0)],
        # 4: Dagaz-Mirror (hourglass ward seal)
        [(-0.78, -0.92, -0.78, 0.92), (0.78, -0.92, 0.78, 0.92), (-0.78, 0.92, 0.78, -0.92), (-0.78, -0.92, 0.78, 0.92)],
        # 5: Ansuz-Channel (arcane rune twin branches)
        [(-0.55, -1, -0.55, 1), (-0.55, 0.92, 0.78, 0.18), (-0.55, 0.12, 0.78, -0.62), (0.78, 0.18, 0.15, -0.22)],
        # 6: Sowilo-Bolt (lightning ward sigil)
        [(-0.75, 0.92, 0.65, 0.15), (0.65, 0.15, -0.65, -0.15), (-0.65, -0.15, 0.75, -0.92)],
        # 7: Berkano-Shield (double ward crest)
        [(-0.58, -1, -0.58, 1), (-0.58, 1, 0.72, 0.45), (0.72, 0.45, -0.58, 0), (-0.58, 0, 0.72, -0.45), (0.72, -0.45, -0.58, -1)],
    ]
    rune_segs = []
    for k in range(8):
        ang = (k + 0.5) * (math.pi / 4.0)
        ca, sa = math.cos(ang), math.sin(ang)
        ty, tz = -sa, ca  # tangential direction
        cy, cz = 15.55 * ca, 15.55 * sa
        su, sv = 1.68, 2.05  # bold, legible medieval rune scale!
        for (u0, v0, u1, v1) in rune_glyphs[k]:
            p0y = cy + u0 * su * ty + v0 * sv * ca
            p0z = cz + u0 * su * tz + v0 * sv * sa
            p1y = cy + u1 * su * ty + v1 * sv * ca
            p1z = cz + u1 * su * tz + v1 * sv * sa
            rune_segs.append((p0y, p0z, p1y, p1z, 1.0))
        # Subtle decorative arc-bracket ticks flanking each rune
        for sgn_b in (-1.0, 1.0):
            by0 = cy + sgn_b * 2.45 * ty - 0.75 * ca
            bz0 = cz + sgn_b * 2.45 * tz - 0.75 * sa
            by1 = cy + sgn_b * 2.45 * ty + 0.75 * ca
            bz1 = cz + sgn_b * 2.45 * tz + 0.75 * sa
            conduit_segs.append((by0, bz0, by1, bz1, 0.48))

    cs_s, cs_g, cs_c = _stroke_mask_and_groove(y, z, conduit_segs, half_w=0.22, groove_pad=0.20)
    rs_s, rs_g, rs_c = _stroke_mask_and_groove(y, z, rune_segs, half_w=0.26, groove_pad=0.26)

    silver_mask = np.maximum(silver_mask, np.maximum(cs_s, rs_s))
    groove_mask = np.maximum(groove_mask, np.maximum(cs_g, rs_g))
    # Emissive glow is strongest inside the 8 ward runes & diamond nodes, delicate along main rings
    emis_raw = np.maximum(emis_raw * 0.58, np.maximum(cs_c * 0.45, rs_c * 1.00))

    # Apply chiselled recessed walnut groove troughs (deep dark bevel around all silver inlays!)
    groove_only = groove_mask * (1.0 - silver_mask)
    height -= groove_only * 0.18
    bc *= (1.0 - 0.58 * groove_only[:, :, None])
    rough = np.maximum(rough, 0.72 * groove_only)

    # Apply hammered sterling / mithril-silver conductive inlay (crisp raised metallic relief!)
    silv_hammer = fbm_2d(HALF, HALF, [(64, 64, 0.50), (144, 144, 0.32), (320, 320, 0.18)], seed=520)
    silv_tarnish = fbm_2d(HALF, HALF, [(18, 18, 0.55), (48, 48, 0.45)], seed=521)
    c_silv_lo = np.array([0.36, 0.41, 0.48], dtype=np.float32)  # aged gunmetal-silver shadow
    c_silv_hi = np.array([0.74, 0.80, 0.88], dtype=np.float32)  # burnished cool mithril-silver gleam
    t_sv = np.clip(0.32 + 0.48 * silv_hammer + 0.25 * silv_tarnish, 0.0, 1.0)
    silv_rgb = c_silv_lo + (c_silv_hi - c_silv_lo) * t_sv[:, :, None]
    # Very subtle icy-cyan mineral tint right along the glowing rune centerline
    icy_tint = np.array([0.52, 0.84, 1.00], dtype=np.float32)
    silv_rgb = silv_rgb * (1.0 - 0.22 * emis_raw[:, :, None]) + icy_tint * (0.22 * emis_raw[:, :, None])

    silv_h = 0.46 + 0.22 * silver_mask + (silv_hammer - 0.5) * 0.032 * silver_mask
    height = np.where(silver_mask > 0.02, np.maximum(height, silv_h), height)
    bc = bc * (1.0 - silver_mask[:, :, None]) + silv_rgb * silver_mask[:, :, None]
    s_rough = np.clip(0.30 - 0.10 * silv_hammer + 0.14 * (1.0 - silv_tarnish), 0.18, 0.48)
    rough = rough * (1.0 - silver_mask) + s_rough * silver_mask
    metal = metal * (1.0 - silver_mask) + (0.93 * silver_mask)

    # Restrained arcane emissive mask (modulated subtly by hammer texture so it feels organic, never flat neon!)
    emissive = np.clip(emis_raw * (0.72 + 0.28 * silv_hammer) * (0.65 + 0.35 * silver_mask), 0.0, 1.0)

    # 5. Sixteen Antiqued Burnished Bronze Conductive Grounding Studs (8 inner @ R=11.45, 8 outer @ R=19.65)
    bronze_hi = np.array([0.54, 0.37, 0.18], dtype=np.float32)
    bronze_lo = np.array([0.19, 0.12, 0.06], dtype=np.float32)
    stud_coords = []
    for k in range(8):
        ang = k * (math.pi / 4.0)
        stud_coords.append((11.45 * math.cos(ang), 11.45 * math.sin(ang), 0.52))
        stud_coords.append((19.65 * math.cos(ang), 19.65 * math.sin(ang), 0.60))

    for (sy, sz, srad) in stud_coords:
        ix0 = max(0, int((((sy - 1.1) / 48.0) * 0.96 + 0.50) * HALF))
        ix1 = min(HALF, int((((sy + 1.1) / 48.0) * 0.96 + 0.50) * HALF) + 1)
        iy0 = max(0, int((0.50 - ((sz + 1.1) / 48.0) * 0.96) * HALF))
        iy1 = min(HALF, int((0.50 - ((sz - 1.1) / 48.0) * 0.96) * HALF) + 1)
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        ds = np.hypot(y[iy0:iy1, ix0:ix1] - sy, z[iy0:iy1, ix0:ix1] - sz)
        # Recessed dark bezel collar around grounding stud
        collar = np.exp(-(((ds - srad * 1.24) / 0.16) ** 2))
        height[iy0:iy1, ix0:ix1] -= collar * 0.065
        bc[iy0:iy1, ix0:ix1] *= (1.0 - 0.45 * collar[:, :, None])
        # Raised domed antique bronze cap (peaks at 0.94!)
        smask = smoothstep(srad * 1.05, srad * 0.84, ds)
        dome = np.sqrt(np.maximum(0.0, 1.0 - (ds / srad) ** 2))
        stud_h = 0.66 + 0.28 * (dome ** 0.72)
        height[iy0:iy1, ix0:ix1] = height[iy0:iy1, ix0:ix1] * (1.0 - smask) + stud_h * smask
        stud_col = bronze_lo + (bronze_hi - bronze_lo) * (0.24 + 0.76 * dome[:, :, None])
        bc[iy0:iy1, ix0:ix1] = bc[iy0:iy1, ix0:ix1] * (1.0 - smask[:, :, None]) + stud_col * smask[:, :, None]
        rough[iy0:iy1, ix0:ix1] = rough[iy0:iy1, ix0:ix1] * (1.0 - smask) + (0.36 - 0.12 * dome) * smask
        metal[iy0:iy1, ix0:ix1] = metal[iy0:iy1, ix0:ix1] * (1.0 - smask) + 0.88 * smask
        # Zero emissive on top of solid bronze stud domes
        emissive[iy0:iy1, ix0:ix1] *= (1.0 - smask)

    # Grounding ring around boss flange (R = 9.75 cm)
    boss_seat = np.exp(-(((r - 9.75) / 0.34) ** 2))
    height -= boss_seat * 0.045
    bc *= (1.0 - 0.28 * boss_seat[:, :, None])

    return (
        np.clip(bc, 0.0, 1.0),
        np.clip(rough, 0.16, 0.96),
        np.clip(metal, 0.0, 1.0),
        np.clip(height, 0.02, 0.98),
        np.clip(emissive, 0.0, 1.0),
    )


def build_silver_walnut_back():
    """Back side of Conductive Silver-Inlaid Black Walnut: oiled dark horizontal walnut planks +
    outer conductive silver grounding ring + twin silver conduit strips & bronze studs."""
    y, z, r, th = make_face_coords(is_back=True)

    plank_w = 7.8
    plank_idx = np.floor((z + 24.0) / plank_w).astype(np.int32)
    plank_u = np.mod(z + 24.0, plank_w)
    seam_d = np.minimum(plank_u, plank_w - plank_u)
    seam_cut = smoothstep(0.28, 0.02, seam_d)

    grain = fbm_2d(HALF, HALF, [(160, 12, 0.45), (360, 26, 0.35), (680, 56, 0.20)], seed=601)
    plank_hash = (((plank_idx * 41 + 7) % 9) / 8.0).astype(np.float32)

    c_lo = np.array([0.048, 0.032, 0.022], dtype=np.float32)
    c_hi = np.array([0.132, 0.088, 0.058], dtype=np.float32)
    tw = np.clip(0.26 + 0.50 * grain + (plank_hash - 0.5) * 0.20, 0.0, 1.0)
    bc = c_lo + (c_hi - c_lo) * tw[:, :, None]
    bc *= (1.0 - 0.60 * seam_cut[:, :, None])

    height = 0.44 + (grain - 0.5) * 0.036 - seam_cut * 0.18
    rough = np.clip(0.60 - 0.14 * grain + 0.16 * seam_cut, 0.40, 0.90)
    metal = np.zeros((HALF, HALF), dtype=np.float32)
    emissive = np.zeros((HALF, HALF), dtype=np.float32)

    # Outer inlaid conductive silver grounding ring (R = 19.65 cm) + inner boss grounding collar (R = 9.25 cm)
    dr_o = np.abs(r - 19.65)
    dr_i = np.abs(r - 9.25)
    ms = np.maximum(smoothstep(0.32, 0.22, dr_o), smoothstep(0.26, 0.16, dr_i))
    mg = np.maximum(smoothstep(0.54, 0.30, dr_o), smoothstep(0.46, 0.24, dr_i)) * (1.0 - ms)
    silv_col = np.array([0.56, 0.61, 0.68], dtype=np.float32)
    height = height - mg * 0.10
    height = np.where(ms > 0.02, np.maximum(height, 0.58 * ms + height * (1.0 - ms)), height)
    bc = bc * (1.0 - 0.45 * mg[:, :, None])
    bc = bc * (1.0 - ms[:, :, None]) + silv_col * ms[:, :, None]
    rough = rough * (1.0 - ms) + 0.30 * ms
    metal = metal * (1.0 - ms) + 0.90 * ms
    emissive = np.maximum(np.exp(-((dr_o / 0.14) ** 2)) * 0.35, np.exp(-((dr_i / 0.12) ** 2)) * 0.30)

    return (
        np.clip(bc, 0.0, 1.0),
        np.clip(rough, 0.16, 0.96),
        np.clip(metal, 0.0, 1.0),
        np.clip(height, 0.02, 0.98),
        np.clip(emissive, 0.0, 1.0),
    )


def assemble_and_save_suite(name: str, front_fn, back_fn, normal_strength: float):
    print(f"[TEX] Generating {name} (4096x2048 Front+Back PBR + Height + DirectX Normal)...")
    f_out = front_fn()
    b_out = back_fn()
    has_emis = len(f_out) == 5
    f_bc, f_r, f_m, f_h = f_out[:4]
    b_bc, b_r, b_m, b_h = b_out[:4]

    bc = np.concatenate([f_bc, b_bc], axis=1)
    rgh = np.concatenate([f_r, b_r], axis=1)
    met = np.concatenate([f_m, b_m], axis=1)
    hgt = np.concatenate([f_h, b_h], axis=1)
    emis = np.concatenate([f_out[4], b_out[4]], axis=1) if has_emis else None

    nrm_rgb, ao = compute_normal_and_ao_from_height(hgt, strength=normal_strength)

    # Bake subtle cavity AO into BaseColor too (25%) so low-light interiors & workbench stay punchy
    bc_baked = np.clip(bc * (0.75 + 0.25 * ao[:, :, None]), 0.0, 1.0)

    bc_u8 = np.clip(bc_baked * 255.0, 0, 255).astype(np.uint8)
    orm_u8 = np.stack([
        np.clip(ao * 255.0, 0, 255),
        np.clip(rgh * 255.0, 0, 255),
        np.clip(met * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    hgt_u8 = np.clip(hgt * 255.0, 0, 255).astype(np.uint8)

    p_bc  = OUT_TEX_DIR / f"T_WoodenBuckler_{name}_BaseColor.png"
    p_orm = OUT_TEX_DIR / f"T_WoodenBuckler_{name}_ORM.png"
    p_nrm = OUT_TEX_DIR / f"T_WoodenBuckler_{name}_Normal.png"
    p_hgt = OUT_TEX_DIR / f"T_WoodenBuckler_{name}_Height.png"

    Image.fromarray(bc_u8, "RGB").save(p_bc)
    Image.fromarray(orm_u8, "RGB").save(p_orm)
    Image.fromarray(nrm_rgb, "RGB").save(p_nrm)
    if has_emis:
        # Pack Height in R, Emissive Mask in G, Height in B (TC_DEFAULT linear RGB -> ZERO extra samplers!)
        emis_u8 = np.clip(emis * 255.0, 0, 255).astype(np.uint8)
        he_rgb = np.stack([hgt_u8, emis_u8, hgt_u8], axis=-1)
        Image.fromarray(he_rgb, "RGB").save(p_hgt)
    else:
        Image.fromarray(hgt_u8, "L").save(p_hgt)

    # Save 2x2 diagnostic texture breakdown QA sheet (Front 2048x2048 resized to 640x640 tiles)
    sheet = Image.new("RGB", (1320, 1380), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 22)
    except Exception:
        font = ImageFont.load_default()
    draw.text((20, 14), f"{name} — 2048×2048 正面 PBR 贴图四通道质检 (BaseColor / Normal / Height+Emis / ORM)", fill=(235, 224, 196), font=font)
    hgt_tile = Image.fromarray(he_rgb[:, :HALF], "RGB") if has_emis else Image.fromarray(hgt_u8[:, :HALF], "L").convert("RGB")
    tiles = [
        (Image.fromarray(bc_u8[:, :HALF], "RGB"), "1. BaseColor (sRGB)"),
        (Image.fromarray(nrm_rgb[:, :HALF], "RGB"), "2. DirectX Tangent Normal"),
        (hgt_tile, "3. POM Height (R) + Emissive Mask (G)" if has_emis else "3. POM Height Map (Displacement)"),
        (Image.fromarray(orm_u8[:, :HALF], "RGB"), "4. ORM (R=AO / G=Rough / B=Metal)"),
    ]
    for idx, (im, lbl) in enumerate(tiles):
        rr, cc = divmod(idx, 2)
        tx = 20 + cc * 650
        ty = 56 + rr * 650
        sheet.paste(im.resize((630, 630), Image.Resampling.LANCZOS), (tx, ty))
        draw.rectangle((tx, ty, tx + 630, ty + 34), fill=(12, 14, 18))
        draw.text((tx + 10, ty + 5), lbl, fill=(230, 232, 238), font=font)
    sheet.save(REVIEW_DIR / f"textures_qa_{name.lower()}.png")
    print(f"[TEX] Saved {name} suite -> {OUT_TEX_DIR} & QA -> {REVIEW_DIR / f'textures_qa_{name.lower()}.png'}")


def main():
    only = ""
    for i, a in enumerate(sys.argv):
        if a == "--only" and i + 1 < len(sys.argv):
            only = sys.argv[i + 1].strip().lower()
    if not only or only == "tannedhide":
        assemble_and_save_suite("TannedHide", build_tanned_hide_front, build_tanned_hide_back, normal_strength=17.5)
    if not only or only == "ironwood":
        assemble_and_save_suite("Ironwood", build_ironwood_front, build_ironwood_back, normal_strength=17.0)
    if not only or only == "silverwalnut":
        assemble_and_save_suite("SilverWalnut", build_silver_walnut_front, build_silver_walnut_back, normal_strength=18.0)
    print("WOOD_MATERIAL_TEXTURES_ALL_DONE")


if __name__ == "__main__":
    main()
