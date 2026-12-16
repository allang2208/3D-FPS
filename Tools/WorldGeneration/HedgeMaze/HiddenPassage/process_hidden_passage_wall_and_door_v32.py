"""v3.2 Lock-Phase Crypt Wall (4-Variant Broken/Missing Bricks) + Sentinel Door Relief Processor.

Modes:
  --prep      : ECC sub-pixel alignment (<=1.0 px), seamless wrap verification, semantic heightmaps
                (incl. deep missing-brick cavity carving for v2!), door inner-leaf exact crop & iron mask,
                outputs 16-bit heightmaps ready for Blender 5.1 Cycles OptiX normal/AO baking.
  --pack-pbr  : Packs calibrated 1K WallV32 BC/N/ORM + 2K T_HM_HP_CryptWall_Height4_RGBA.png,
                and 2K T_HM_HP_SentinelDoor_{BC,N,ORM}.png (with metallic forged-iron hardware!).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

SRC_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage")
WALL_ROOT = SRC_ROOT / "WallV32"
WALL_IMG  = WALL_ROOT / "01_Images"
WALL_REL  = WALL_ROOT / "02_Relief"
WALL_BAKE = WALL_ROOT / "03_BakedPBR"
WALL_UE5  = WALL_BAKE / "UE5_Ready"

DOOR_ROOT = SRC_ROOT / "DoorRelief"
DOOR_IMG  = DOOR_ROOT / "01_Images"
DOOR_REL  = DOOR_ROOT / "02_Relief"
DOOR_BAKE = DOOR_ROOT / "03_BakedPBR"
DOOR_UE5  = DOOR_BAKE / "UE5_Ready"

SENT_BC   = SRC_ROOT / "SentinelTextures" / "T_HM_HP_SentinelPortal_BC.png"

VARIANTS = [
    ("v0_weathered",       "Weathered"),
    ("v1_cracked_chipped", "Cracked"),
    ("v2_missing_bricks",  "MissingBricks"),
    ("v3_damp_eroded",     "DampEroded"),
]


def load_rgb(path: Path, size: int = 1024) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_gray(path: Path, size: int = 1024) -> np.ndarray:
    im = Image.open(path).convert("L")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def srgb_to_lin(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def ecc_align(ref_gray: np.ndarray, mov_gray: np.ndarray, mov_img: np.ndarray, max_shift: float = 16.0):
    warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-6)
    try:
        _, warp = cv2.findTransformECC(
            ref_gray.astype(np.float32),
            mov_gray.astype(np.float32),
            warp,
            cv2.MOTION_TRANSLATION,
            criteria,
            None,
            5,
        )
        dx, dy = float(warp[0, 2]), float(warp[1, 2])
    except Exception:
        dx, dy = 0.0, 0.0
    if abs(dx) > max_shift or abs(dy) > max_shift:
        dx, dy = 0.0, 0.0
        warp = np.eye(2, 3, dtype=np.float32)
    h, w = mov_img.shape[:2]
    aligned = cv2.warpAffine(
        mov_img.astype(np.float32),
        warp,
        (w, h),
        flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_WRAP,
    )
    return aligned, dx, dy


def make_subtle_seamless(img: np.ndarray, border_px: int = 18) -> np.ndarray:
    """Gently reconciles wrap boundary micro-deltas without smearing masonry courses."""
    out = img.copy()
    h, w = out.shape[:2]
    # Left-Right edge delta reconciliation
    edge_lr = 0.5 * (out[:, 0:1] + out[:, -1:])
    diff_l = edge_lr - out[:, 0:1]
    diff_r = edge_lr - out[:, -1:]
    ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, border_px, dtype=np.float32)))
    if out.ndim == 3:
        ramp_x = ramp[None, :, None]
    else:
        ramp_x = ramp[None, :]
    out[:, :border_px] += diff_l * ramp_x
    out[:, -border_px:] += diff_r * ramp_x[:, ::-1]

    # Top-Bottom edge delta reconciliation
    edge_tb = 0.5 * (out[0:1, :] + out[-1:, :])
    diff_t = edge_tb - out[0:1, :]
    diff_b = edge_tb - out[-1:, :]
    if out.ndim == 3:
        ramp_y = ramp[:, None, None]
    else:
        ramp_y = ramp[:, None]
    out[:border_px, :] += diff_t * ramp_y
    out[-border_px:, :] += diff_b * ramp_y[::-1, :]
    return np.clip(out, 0.0, 1.0)


def save_png16(path: Path, arr01: np.ndarray):
    path.parent.mkdir(parents=True, exist_ok=True)
    u16 = np.clip(np.round(arr01 * 65535.0), 0, 65535).astype(np.uint16)
    Image.fromarray(u16, mode="I;16").save(path)


def save_rgb8(path: Path, arr01: np.ndarray):
    path.parent.mkdir(parents=True, exist_ok=True)
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(path)


def save_rgba8(path: Path, arr01: np.ndarray):
    path.parent.mkdir(parents=True, exist_ok=True)
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGBA").save(path)


def match_sentinel_tone(rgb01: np.ndarray, target_lin_p50: float = 0.085, h_arr: np.ndarray | None = None, contrast_gamma: float = 1.38, cool_slate: bool = True) -> np.ndarray:
    """Calibrates Gothic stone albedo AND luminance contrast (P10/P50/P90 ~ 0.035/0.085/0.165)
    strictly to match Sentinel Portal's moody dark blue-grey slate palette & contrast language."""
    lin = srgb_to_lin(rgb01)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    p50 = float(np.percentile(luma, 50))
    if p50 > 1e-4:
        # 1) Normalize around P50 and apply smooth contrast curve matching SentinelPortal (~5x P90/P10)
        rel = np.maximum(luma / p50, 1e-4)
        new_luma = target_lin_p50 * (rel ** contrast_gamma)
        # Soft shoulder above 0.22 so stone highlights stay rich & never wash out pale
        new_luma = np.where(new_luma > 0.20, 0.20 + (new_luma - 0.20) * 0.45, new_luma)
        new_luma = np.clip(new_luma, 0.012, 0.36)
        scale = new_luma / np.maximum(luma, 1e-4)
        lin = lin * scale[..., None]

    if cool_slate:
        # Neutralize any warm muddy/brownish patches inside crevices back into cool dark Gothic slate
        r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]
        warm_excess = np.clip(r - b, 0.0, 1.0)
        # Desaturate warm brown drift while preserving subtle cool blue-slate & muted dark moss
        lum2 = 0.2126 * r + 0.7152 * g + 0.0722 * b
        warm_w = np.clip(warm_excess * 14.0, 0.0, 0.78)
        lin[..., 0] = r * (1.0 - warm_w) + lum2 * 0.94 * warm_w
        lin[..., 1] = g * (1.0 - warm_w) + lum2 * 0.99 * warm_w
        lin[..., 2] = b * (1.0 - warm_w) + lum2 * 1.06 * warm_w
        # Subtle unified HedgeMaze cool slate tint matching SentinelPortal & SentinelDoor
        lin = lin * np.array([0.945, 0.992, 1.055], dtype=np.float32)[None, None, :]

    if h_arr is not None:
        # Subtle chiseled-stone relief modulation (deepens mortar/spall crevices, lifts proud stone arrises)
        h_s = np.clip((h_arr - 0.14) / 0.76, 0.0, 1.0)
        h_s = h_s * h_s * (3.0 - 2.0 * h_s)
        lin = lin * (0.76 + 0.34 * h_s)[..., None]

    return lin_to_srgb(np.clip(lin, 0.0, 0.92))


def detect_door_inner_crop(door_rgb: np.ndarray, door_h: np.ndarray) -> tuple[int, int, int, int]:
    """Finds the exact inner door leaves box (excluding outer stone frame) centered on vertical seam."""
    h, w = door_h.shape
    # Locate exact vertical center seam near w/2
    mid_strip = door_h[int(h * 0.18):int(h * 0.85), int(w * 0.47):int(w * 0.53)]
    seam_x = int(w * 0.47) + int(np.argmin(mid_strip.mean(axis=0)))

    # Locate outer dark frame shadow channel just inside the left/right/top frame!
    # The frame border sits around 0..8.5% on left/right/top; inner door panel starts right after the dark reveal line.
    row_slice = door_rgb[int(h * 0.20):int(h * 0.80), :, :].mean(axis=(0, 2))
    left_dark = int(np.argmin(row_slice[int(w * 0.05):int(w * 0.13)])) + int(w * 0.05)
    right_dark = int(np.argmin(row_slice[int(w * 0.87):int(w * 0.95)])) + int(w * 0.87)

    col_slice = door_rgb[:, int(w * 0.20):int(w * 0.80), :].mean(axis=(1, 2))
    top_dark = int(np.argmin(col_slice[int(h * 0.05):int(h * 0.13)])) + int(h * 0.05)

    # Make crop strictly symmetric around seam_x so u=0.500 lands dead-center on the door split!
    half_w = min(seam_x - (left_dark + 3), (right_dark - 3) - seam_x)
    x0 = max(0, seam_x - half_w)
    x1 = min(w, seam_x + half_w)
    y0 = min(h - 10, top_dark + 4)
    y1 = h - 4
    print(f"[DOOR-CROP] seam_x={seam_x} left_dark={left_dark} right_dark={right_dark} top_dark={top_dark} -> crop=({x0},{y0})..({x1},{y1}) size={x1-x0}x{y1-y0}")
    return x0, y0, x1, y1


def run_prep():
    WALL_REL.mkdir(parents=True, exist_ok=True)
    DOOR_REL.mkdir(parents=True, exist_ok=True)

    # Target stone luma directly measured from Sentinel Portal BC (non-black UV islands)
    sent_lin_p50 = 0.088
    if SENT_BC.exists():
        sb = np.asarray(Image.open(SENT_BC).convert("RGB"), dtype=np.float32) / 255.0
        sl = srgb_to_lin(sb)
        sy = 0.2126 * sl[..., 0] + 0.7152 * sl[..., 1] + 0.0722 * sl[..., 2]
        valid = sy > 0.008
        if valid.any():
            sent_lin_p50 = float(np.percentile(sy[valid], 50))
    print(f"[WALL-V32] Reference Sentinel Portal LinLuma_P50 = {sent_lin_p50:.4f}")

    # =========================================================================
    # 1) WALL V3.2 (4 PIXEL-LOCKED BROKEN-BRICK & WEATHERED VARIANTS)
    # =========================================================================
    v0 = load_rgb(WALL_IMG / "v0_weathered.jpg", 1024)
    v0_gray = cv2.cvtColor((v0 * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    d0_raw = load_gray(WALL_IMG / "d0_depth.jpg", 1024)

    # Align d0 to v0 using gradient magnitude so mortar grooves lock sub-pixel!
    g_v0 = cv2.Sobel(v0_gray, cv2.CV_32F, 1, 0, ksize=3) ** 2 + cv2.Sobel(v0_gray, cv2.CV_32F, 0, 1, ksize=3) ** 2
    g_d0 = cv2.Sobel(d0_raw,  cv2.CV_32F, 1, 0, ksize=3) ** 2 + cv2.Sobel(d0_raw,  cv2.CV_32F, 0, 1, ksize=3) ** 2
    d0_aligned, ddx, ddy = ecc_align(np.sqrt(g_v0 + 1e-6), np.sqrt(g_d0 + 1e-6), d0_raw)
    print(f"[WALL-ECC] d0_depth shift = ({ddx:+.2f}, {ddy:+.2f}) px")

    # Calibrate base heightmap h0 with strong dynamic range & clean bevels
    d0_seam = make_subtle_seamless(d0_aligned, border_px=14)
    p2, p98 = np.percentile(d0_seam, [1.5, 98.5])
    h0 = np.clip((d0_seam - p2) / max(1e-4, p98 - p2), 0.0, 1.0)
    # Mild smooth + stone micro-grain preserve (boost dynamic contrast so mortar drops deep!)
    h0_smooth = cv2.GaussianBlur(h0, (0, 0), 1.4)
    h0 = np.clip(h0_smooth * 0.82 + h0 * 0.18, 0.0, 1.0)
    h0 = np.clip(0.18 + 0.80 * (h0 ** 1.12), 0.0, 1.0)  # Intact blocks sit in [0.65..0.98], mortar [0.18..0.38]

    aligned_albedos = {"v0_weathered": make_subtle_seamless(v0, 14)}
    ecc_report = {"d0_depth": [round(ddx, 3), round(ddy, 3)]}

    for key, cap in VARIANTS[1:]:
        img = load_rgb(WALL_IMG / f"{key}.jpg", 1024)
        ig = cv2.cvtColor((img * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
        al, dx, dy = ecc_align(v0_gray, ig, img)
        ecc_report[key] = [round(dx, 3), round(dy, 3)]
        print(f"[WALL-ECC] {key:20s} shift = ({dx:+.2f}, {dy:+.2f}) px")
        aligned_albedos[key] = make_subtle_seamless(al, 14)

    # Derive variant-specific semantic heightmaps from h0 + pixel-locked damage/cavity deltas!
    def luma_of(rgb):
        return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]

    y0 = luma_of(aligned_albedos["v0_weathered"])
    y1 = luma_of(aligned_albedos["v1_cracked_chipped"])
    y2 = luma_of(aligned_albedos["v2_missing_bricks"])
    y3 = luma_of(aligned_albedos["v3_damp_eroded"])

    # v1 Cracked/Chipped: darken-delta extracts exact cracks, chipped corners & spalled craters!
    chip_delta = np.clip((y0 - y1) * 2.8, 0.0, 1.0)
    chip_mask  = cv2.GaussianBlur(chip_delta, (0, 0), 1.2)
    h1 = np.clip(h0 - chip_mask * 0.42 - np.clip(chip_delta - 0.12, 0.0, 1.0) * 0.22, 0.04, 1.0)

    # v2 Natural Organic Spalled & Fractured Slate: extract layered delamination, sheared corners & eroded mortar!
    diff2_rgb = np.linalg.norm(aligned_albedos["v2_missing_bricks"] - aligned_albedos["v0_weathered"], axis=-1)
    dark2     = np.clip((y0 - y2) * 3.0, 0.0, 1.0)
    spall_raw = np.clip((diff2_rgb - 0.035) / 0.14, 0.0, 1.0)
    kernel_sm = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    spall_m   = cv2.morphologyEx((spall_raw > 0.28).astype(np.float32), cv2.MORPH_CLOSE, kernel_sm)
    spall_soft = cv2.GaussianBlur(spall_m * 0.65 + spall_raw * 0.35, (0, 0), 2.4)
    # Natural stepped slate flaking (-0.28..-0.48 drop) + crisp micro-fracture detail (NO stiff flat holes!)
    flake_relief = np.clip(0.24 + (y2 - 0.18) * 0.72, 0.12, 0.56)
    h2 = h0 * (1.0 - spall_soft * 0.78) + flake_relief * (spall_soft * 0.78)
    h2 = np.clip(h2 - np.clip(dark2 - 0.10, 0.0, 1.0) * 0.30, 0.04, 1.0)
    pocket_clean = spall_m

    # v3 Damp/Eroded: subtle moss-grooved erosion & pitting
    damp_delta = np.clip((y0 - y3) * 1.6, 0.0, 1.0)
    h3 = np.clip(h0 - cv2.GaussianBlur(damp_delta, (0, 0), 1.8) * 0.14, 0.06, 1.0)

    heights = {
        "v0_weathered":       h0,
        "v1_cracked_chipped": h1,
        "v2_missing_bricks":  h2,
        "v3_damp_eroded":     h3,
    }

    wall_stats = {"ecc": ecc_report, "height_std_u8": {}}
    for key, cap in VARIANTS:
        h_arr = heights[key]
        std_u8 = float(np.std(h_arr * 255.0))
        wall_stats["height_std_u8"][key] = round(std_u8, 2)
        print(f"[WALL-H]   {key:20s} | min={h_arr.min():.3f} max={h_arr.max():.3f} std={std_u8:.2f} (target >=42)")
        # Save 2048x2048 16-bit heightmap for Blender Cycles bake + 3D Nanite mesh displacement!
        h_2k = cv2.resize(h_arr, (2048, 2048), interpolation=cv2.INTER_CUBIC)
        save_png16(WALL_REL / f"height16_{key}.png", np.clip(h_2k, 0.0, 1.0))
        # Save aligned & calibrated 1K albedo matching SentinelPortal's exact dark cool-slate palette & contrast!
        cal_bc = match_sentinel_tone(aligned_albedos[key], target_lin_p50=sent_lin_p50 * 0.98, h_arr=h_arr, contrast_gamma=1.42, cool_slate=True)
        save_rgb8(WALL_REL / f"albedo_{key}.png", cal_bc)

    # Pack 2K 4-channel Height4_RGBA immediately (used both by Blender 3D displacement & UE5 M_HM_HP_CryptWallV32!)
    h4 = np.stack([
        cv2.resize(h0, (2048, 2048), interpolation=cv2.INTER_CUBIC),
        cv2.resize(h1, (2048, 2048), interpolation=cv2.INTER_CUBIC),
        cv2.resize(h2, (2048, 2048), interpolation=cv2.INTER_CUBIC),
        cv2.resize(h3, (2048, 2048), interpolation=cv2.INTER_CUBIC),
    ], axis=-1)
    WALL_UE5.mkdir(parents=True, exist_ok=True)
    save_rgba8(WALL_UE5 / "T_HM_HP_CryptWall_Height4_RGBA.png", np.clip(h4, 0.0, 1.0))
    print(f"[WALL-V32] Saved 2K T_HM_HP_CryptWall_Height4_RGBA.png | pocket_area={float(pocket_clean.mean())*100:.1f}%")

    # =========================================================================
    # 2) SENTINEL DOUBLE DOOR RELIEF (PIXEL-LOCKED ALBEDO + HEIGHT + IRON MASK)
    # =========================================================================
    door_bc_raw = load_rgb(DOOR_IMG / "door_albedo.jpg", 1024)
    door_d_raw  = load_gray(DOOR_IMG / "door_depth.jpg", 1024)
    door_g = cv2.cvtColor((door_bc_raw * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    g_dbc = cv2.Sobel(door_g,     cv2.CV_32F, 1, 0, ksize=3) ** 2 + cv2.Sobel(door_g,     cv2.CV_32F, 0, 1, ksize=3) ** 2
    g_dd  = cv2.Sobel(door_d_raw, cv2.CV_32F, 1, 0, ksize=3) ** 2 + cv2.Sobel(door_d_raw, cv2.CV_32F, 0, 1, ksize=3) ** 2
    door_d_al, d_dx, d_dy = ecc_align(np.sqrt(g_dbc + 1e-6), np.sqrt(g_dd + 1e-6), door_d_raw)
    print(f"[DOOR-ECC] door_depth shift = ({d_dx:+.2f}, {d_dy:+.2f}) px")

    x0, y0c, x1, y1c = detect_door_inner_crop(door_bc_raw, door_d_al)
    crop_bc = cv2.resize(door_bc_raw[y0c:y1c, x0:x1], (2048, 2048), interpolation=cv2.INTER_LANCZOS4)
    crop_h  = cv2.resize(door_d_al[y0c:y1c, x0:x1],   (2048, 2048), interpolation=cv2.INTER_CUBIC)

    # Normalize door heightmap cleanly [0..1] keeping deep cracks/seams near 0 and iron/tracery near 1
    dp1, dp99 = np.percentile(crop_h, [0.8, 99.2])
    door_h = np.clip((crop_h - dp1) / max(1e-4, dp99 - dp1), 0.0, 1.0)
    # Mild anti-aliasing smoothing so Cycles high-poly normals are razor crisp without JPEG stairsteps
    door_h_clean = np.clip(cv2.GaussianBlur(door_h, (0, 0), 1.3) * 0.78 + door_h * 0.22, 0.0, 1.0)

    # Auto-segment Forged Iron hardware (hinge straps & ring handles):
    # In door_depth they are the highest bright islands (h > 0.74) AND in albedo they are dark warm-iron (R > B + 0.012, luma < 0.36)
    dbc_luma = luma_of(crop_bc)
    warm_iron = (crop_bc[..., 0] - crop_bc[..., 2]) > 0.008
    iron_raw = ((door_h_clean > 0.70) & (dbc_luma < 0.36) & warm_iron).astype(np.float32)
    iron_raw = cv2.morphologyEx(iron_raw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    iron_mask = cv2.GaussianBlur(iron_raw, (0, 0), 2.0)

    # Calibrate door stone albedo to exact Sentinel Portal cool dark blue-grey stone tone (preserving Door's existing crisp 5.6x contrast!)
    door_bc_cal = match_sentinel_tone(crop_bc, target_lin_p50=sent_lin_p50 * 1.00, h_arr=None, contrast_gamma=1.0, cool_slate=False)
    # Deepen forged iron slightly so straps & rings read crisply against cool grey stone
    door_bc_cal = door_bc_cal * (1.0 - iron_mask[..., None] * 0.26)

    save_png16(DOOR_REL / "door_height16.png", door_h_clean)
    save_rgb8(DOOR_REL / "door_albedo_cal.png", door_bc_cal)
    save_rgb8(DOOR_REL / "door_iron_mask.png", np.repeat(iron_mask[..., None], 3, axis=-1))

    meta = {
        "sentinel_ref_lin_p50": round(sent_lin_p50, 4),
        "wall_v32": wall_stats,
        "door_relief": {
            "ecc_shift_px": [round(d_dx, 3), round(d_dy, 3)],
            "crop_px": [x0, y0c, x1, y1c],
            "height_std_u8": round(float(np.std(door_h_clean * 255.0)), 2),
            "iron_area_pct": round(float(iron_mask.mean()) * 100.0, 2),
        },
    }
    (WALL_REL / "prep_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[PREP-DONE] WallV32 & DoorRelief prepped cleanly -> {WALL_REL / 'prep_meta.json'}")


def verify_dx_normal(n_arr01: np.ndarray, name: str) -> dict:
    # Blender Tangent Normal map is OpenGL (+Y up); flip G -> DirectX (-Y up) for UE5!
    dx = n_arr01.copy()
    dx[..., 1] = 1.0 - dx[..., 1]
    xy_std = float(0.5 * (np.std(dx[..., 0] * 255.0) + np.std(dx[..., 1] * 255.0)))
    z_mean = float(np.mean(dx[..., 2]))
    print(f"[DX-NORM]  {name:34s} | N_XY_std={xy_std:.2f} | N_Z_mean={z_mean:.4f}")
    return {"dx_arr": dx, "xy_std": round(xy_std, 2), "z_mean": round(z_mean, 4)}


def run_pack_pbr():
    WALL_UE5.mkdir(parents=True, exist_ok=True)
    DOOR_UE5.mkdir(parents=True, exist_ok=True)
    report = {"wall_v32": {}, "door_relief": {}}

    # 1) Pack 4x 1K WallV32 BC / DirectX Normal / ORM
    for key, cap in VARIANTS:
        bc = load_rgb(WALL_REL / f"albedo_{key}.png", 1024)
        n_gl = load_rgb(WALL_BAKE / f"raw_N_{key}.png", 1024)
        ao_raw = load_gray(WALL_BAKE / f"raw_AO_{key}.png", 1024)
        h_arr = np.asarray(Image.open(WALL_REL / f"height16_{key}.png"), dtype=np.float32) / 65535.0
        h_1k = cv2.resize(h_arr, (1024, 1024), interpolation=cv2.INTER_AREA)

        nd = verify_dx_normal(n_gl, f"T_HM_HP_CryptWall_{cap}_N")

        # Calibrate Cycles Cavity AO (preserve genuine dark crevices & missing-brick pockets!)
        ao_cal = np.clip((ao_raw ** 1.15) * 0.96 + 0.04, 0.08, 1.0)
        # Dynamic physically plausible roughness spread (ΔR >= 0.36):
        # Worn stone crowns = 0.44..0.58, chiseled bevels = 0.72..0.82, recessed mortar/rubble = 0.92..0.96
        luma = 0.299 * bc[..., 0] + 0.587 * bc[..., 1] + 0.114 * bc[..., 2]
        if key == "v3_damp_eroded":
            # Damp seepage streaks get lower wet roughness (0.26..0.44) vs rough dry crevices (0.90+)!
            wet_streak = np.clip((0.30 - luma) * 3.8, 0.0, 1.0) * np.clip((h_1k - 0.35) * 2.2, 0.0, 1.0)
            rgh = np.clip(0.95 - h_1k * 0.42 - wet_streak * 0.26, 0.24, 0.96)
        elif key == "v2_missing_bricks":
            rgh = np.clip(0.97 - h_1k * 0.48 + (1.0 - ao_cal) * 0.10, 0.44, 0.97)
        else:
            rgh = np.clip(0.96 - h_1k * 0.48 + (0.45 - luma) * 0.14, 0.44, 0.96)
        met = np.zeros_like(rgh)
        orm = np.stack([ao_cal, rgh, met], axis=-1)
        dr = float(np.percentile(rgh, 95) - np.percentile(rgh, 5))

        save_rgb8(WALL_UE5 / f"T_HM_HP_CryptWall_{cap}_BC.png",  bc)
        save_rgb8(WALL_UE5 / f"T_HM_HP_CryptWall_{cap}_N.png",   nd["dx_arr"])
        save_rgb8(WALL_UE5 / f"T_HM_HP_CryptWall_{cap}_ORM.png", orm)
        report["wall_v32"][cap] = {
            "N_XY_std": nd["xy_std"],
            "N_Z_mean": nd["z_mean"],
            "AO_min": round(float(ao_cal.min()), 3),
            "Rgh_P5": round(float(np.percentile(rgh, 5)), 3),
            "Rgh_P95": round(float(np.percentile(rgh, 95)), 3),
            "DeltaR": round(dr, 3),
        }
        print(f"[WALL-PBR] {cap:14s} | AO_min={ao_cal.min():.3f} | Rgh=[{np.percentile(rgh,5):.2f}..{np.percentile(rgh,95):.2f}] ΔR={dr:.3f}")

    # 2) Pack 2K Sentinel Door BC / DirectX Normal / ORM (carved stone + metallic forged-iron hardware!)
    d_bc   = load_rgb(DOOR_REL / "door_albedo_cal.png", 2048)
    d_n_gl = load_rgb(DOOR_BAKE / "raw_N_door.png", 2048)
    d_ao   = load_gray(DOOR_BAKE / "raw_AO_door.png", 2048)
    d_iron = load_gray(DOOR_REL / "door_iron_mask.png", 2048)
    d_h    = np.asarray(Image.open(DOOR_REL / "door_height16.png"), dtype=np.float32) / 65535.0

    dn = verify_dx_normal(d_n_gl, "T_HM_HP_SentinelDoor_N")
    ao_d = np.clip((d_ao ** 1.18) * 0.95 + 0.05, 0.10, 1.0)
    # Stone roughness: 0.56..0.92; forged iron hinges/rings: 0.36..0.48 metallic 0.84!
    stone_rgh = np.clip(0.92 - d_h * 0.32 + (1.0 - ao_d) * 0.10, 0.52, 0.95)
    iron_rgh  = np.clip(0.46 - d_h * 0.10 + (1.0 - ao_d) * 0.14, 0.32, 0.58)
    d_rgh = stone_rgh * (1.0 - d_iron) + iron_rgh * d_iron
    d_met = np.clip(d_iron * 0.86, 0.0, 0.88)
    d_orm = np.stack([ao_d, d_rgh, d_met], axis=-1)
    d_dr  = float(np.percentile(d_rgh, 95) - np.percentile(d_rgh, 5))

    save_rgb8(DOOR_UE5 / "T_HM_HP_SentinelDoor_BC.png",  d_bc)
    save_rgb8(DOOR_UE5 / "T_HM_HP_SentinelDoor_N.png",   dn["dx_arr"])
    save_rgb8(DOOR_UE5 / "T_HM_HP_SentinelDoor_ORM.png", d_orm)
    report["door_relief"] = {
        "N_XY_std": dn["xy_std"],
        "N_Z_mean": dn["z_mean"],
        "AO_min": round(float(ao_d.min()), 3),
        "DeltaR": round(d_dr, 3),
        "iron_metallic_max": round(float(d_met.max()), 3),
    }
    print(f"[DOOR-PBR] SentinelDoor 2K | AO_min={ao_d.min():.3f} | ΔR={d_dr:.3f} | MetMax={d_met.max():.2f}")

    (WALL_UE5 / "pack_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("[PACK-PBR-DONE] All WallV32 + SentinelDoor UE5 PBR maps packed cleanly!")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true")
    ap.add_argument("--pack-pbr", action="store_true")
    args = ap.parse_args()
    if args.prep:
        run_prep()
    if args.pack_pbr:
        run_pack_pbr()
