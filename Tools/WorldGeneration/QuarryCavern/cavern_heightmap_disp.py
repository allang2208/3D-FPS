"""Shared 2K Quixel Multi-Scale Non-Repeating Heightmap & Texture Displacement Engine
for Quarry Cavern (R8 Entry Camp, R9 Split Room, R10 Mine Room 01).

Loads real 2K photoscanned Quixel Displacement maps from F:/FPSGAMEData:
  - Coal_Mine_Floor_ud0nfezew_2K_Displacement.jpg  (stepped quarry floor shelves & stone grit)
  - Coal_Debris_pjBdz0_2K_Displacement.jpg         (sharp angular broken quarry rock chunks)
  - Cave_Rock_ud1ledrlw_2K_Displacement.jpg        (craggy karst subterranean bedrock ribs)
  - Icelandic_Rock_Cliff_ucdmcawdy_2K_Displacement.jpg (stratified cliff fractures)

Provides:
  1) Packed 2K 4-channel linear shader displacement atlas:
       F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto/Textures/T_CAV_R10_QuarryGroundDisp.png
       R = Coal_Mine_Floor (contrast-stretched 0..1)
       G = Coal_Debris     (contrast-stretched 0..1)
       B = Cave_Rock       (contrast-stretched 0..1)
       A = High-pass angular stone/pebble micro-relief (centered at 0.5)
  2) Fast NumPy-vectorized deterministic world-space (x_cm, y_cm) 3-scale non-repeating
     displacement evaluator with 2-octave domain warp & rotated tiling (ZERO square tiling,
     100% millimeter-identical across overlapping room terrain seams!).
  3) Archival baked terrain heightmap PNG exporter (elevation + shaded hillshade) under:
       F:/FPSGAMEData/ArtProduction/QuarryCavern/Heightmaps/
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
import bpy

FAB_R1 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R1/Fab")
DISP_PATHS = {
    "coal_floor":  FAB_R1 / "cavern_coal_floor/extracted/Coal_Mine_Floor_ud0nfezew_2K_Displacement.jpg",
    "coal_debris": FAB_R1 / "cavern_coal_debris/extracted/Coal_Debris_pjBdz0_2K_Displacement.jpg",
    "cave_rock":   FAB_R1 / "cavern_rock_raw/extracted/Cave_Rock_ud1ledrlw_2K_Displacement.jpg",
    "dark_cliff":  FAB_R1 / "cavern_dark_cliff/extracted/Icelandic_Rock_Cliff_ucdmcawdy_2K_Displacement.jpg",
}

PACKED_TEX_OUT = Path(
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/"
    "R8_CampGrotto/Textures/T_CAV_R10_QuarryGroundDisp.png"
)
HEIGHTMAP_ARCHIVE_DIR = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Heightmaps")

_CACHE: dict[str, np.ndarray] = {}


def _load_gray_2k(path: Path) -> np.ndarray:
    """Loads an image via Blender into a contiguous (H, W) float32 array in [0, 1]."""
    if not path.exists():
        raise FileNotFoundError(f"Missing Quixel 2K displacement source: {path}")
    img = bpy.data.images.load(str(path), check_existing=True)
    w, h = int(img.size[0]), int(img.size[1])
    ch = int(img.channels)
    raw = np.empty(w * h * ch, dtype=np.float32)
    img.pixels.foreach_get(raw)
    gray = raw.reshape((h, w, ch))[:, :, 0].copy()
    bpy.data.images.remove(img)
    return gray


def _stretch_percentile(arr: np.ndarray, p_lo: float = 1.5, p_hi: float = 98.5) -> np.ndarray:
    lo = float(np.percentile(arr, p_lo))
    hi = float(np.percentile(arr, p_hi))
    span = max(1e-4, hi - lo)
    return np.clip((arr - lo) / span, 0.0, 1.0).astype(np.float32)


def _box_blur_periodic(arr: np.ndarray, radius: int = 8) -> np.ndarray:
    """Fast separable periodic box blur via cumulative sums (zero edge seam!)."""
    if radius <= 0:
        return arr.copy()
    k = 2 * radius + 1
    # Horizontal pass
    pad_x = np.concatenate([arr[:, -radius:], arr, arr[:, :radius]], axis=1)
    cs_x = np.pad(np.cumsum(pad_x, axis=1, dtype=np.float64), ((0, 0), (1, 0)))
    blur_x = ((cs_x[:, k:] - cs_x[:, :-k]) / k).astype(np.float32)
    # Vertical pass
    pad_y = np.concatenate([blur_x[-radius:, :], blur_x, blur_x[:radius, :]], axis=0)
    cs_y = np.pad(np.cumsum(pad_y, axis=0, dtype=np.float64), ((1, 0), (0, 0)))
    blur_xy = ((cs_y[k:, :] - cs_y[:-k, :]) / k).astype(np.float32)
    return blur_xy


def load_disp_maps() -> dict[str, np.ndarray]:
    if _CACHE:
        return _CACHE
    for key, path in DISP_PATHS.items():
        g = _load_gray_2k(path)
        _CACHE[key] = _stretch_percentile(g, 1.5, 98.5)
    # High-pass micro stone/pebble bite (55% CoalDebris + 45% CoalFloor minus broad low-freq)
    combo = 0.58 * _CACHE["coal_debris"] + 0.42 * _CACHE["coal_floor"]
    low = _box_blur_periodic(combo, radius=16)
    hp = np.clip(0.5 + (combo - low) * 2.25, 0.0, 1.0).astype(np.float32)
    _CACHE["micro_stone"] = hp
    # Anti-aliased meso geometry copies (radius=5 px @ 2K -> ~5 cm footprint, eliminates spiky 11cm mesh pyramids!)
    _CACHE["coal_debris_geo"] = _box_blur_periodic(_CACHE["coal_debris"], radius=5)
    _CACHE["coal_floor_geo"] = _box_blur_periodic(_CACHE["coal_floor"], radius=4)
    _CACHE["cave_rock_geo"] = _box_blur_periodic(_CACHE["cave_rock"], radius=4)
    return _CACHE


def _bilinear_wrap(tex: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Fast vectorized periodic bilinear sampling on a (H, W) float32 array."""
    h, w = tex.shape
    uf = np.mod(u, 1.0) * w
    vf = np.mod(v, 1.0) * h
    x0 = np.floor(uf).astype(np.int32)
    y0 = np.floor(vf).astype(np.int32)
    tx = (uf - x0).astype(np.float32)
    ty = (vf - y0).astype(np.float32)
    x0 = np.mod(x0, w)
    y0 = np.mod(y0, h)
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    c00 = tex[y0, x0]
    c10 = tex[y0, x1]
    c01 = tex[y1, x0]
    c11 = tex[y1, x1]
    return (c00 * (1.0 - tx) + c10 * tx) * (1.0 - ty) + (c01 * (1.0 - tx) + c11 * tx) * ty


def _rot_uv(xm: np.ndarray, ym: np.ndarray, tile_m: float, deg: float, off_u: float, off_v: float):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    u = (xm * c - ym * s) / tile_m + off_u
    v = (xm * s + ym * c) / tile_m + off_v
    return u, v


def evaluate_world_height_relief_grid(
    x_cm: np.ndarray,
    y_cm: np.ndarray,
    amp_scale: np.ndarray | float = 1.0,
    rubble_bias: np.ndarray | float = 0.50,
    macro_cm: float = 7.8,
    meso_cm: float = 4.0,
    fine_cm: float = 1.1,
):
    """Evaluates deterministic, non-repeating 3-scale Quixel heightmap displacement in cm.

    Returns dict:
      'dz_cm'    : net vertical displacement in cm (zero-mean centered)
      'ridge01'  : 0..1 mask where protruding rocky ridges sit high (for rock albedo/roughness coupling)
      'pocket01' : 0..1 mask where recessed hollows sit low (for damp mud/seepage pooling)
      'rubble01' : 0..1 angular rubble density variation
    """
    maps = load_disp_maps()
    xm = x_cm.astype(np.float32) * 0.01
    ym = y_cm.astype(np.float32) * 0.01

    # 2-octave smooth irrational-frequency domain warp -> eliminates ALL straight grid/tile lines!
    wx = (
        0.72 * np.sin(xm * 0.29 + ym * 0.17 + 0.41)
        + 0.34 * np.cos(xm * 0.67 - ym * 0.53 + 1.83)
    ).astype(np.float32)
    wy = (
        0.72 * np.cos(xm * 0.23 - ym * 0.31 + 1.19)
        + 0.34 * np.sin(xm * 0.59 + ym * 0.71 - 0.77)
    ).astype(np.float32)

    x_w = xm + wx
    y_w = ym + wy

    # Slow organic selector blending CoalMineFloor strata vs CoalDebris angular rock clusters
    sel_raw = (
        0.50
        + 0.28 * np.sin(x_w * 0.37 - y_w * 0.24 + 0.9)
        + 0.22 * np.cos(x_w * 0.51 + y_w * 0.43 - 1.3)
    )
    sel_rubble = np.clip(sel_raw * 0.65 + np.asarray(rubble_bias, dtype=np.float32) * 0.55 - 0.12, 0.0, 1.0)

    # Scale 1: Broad subterranean karst bedrock undulations & stepped shelves (7.2 m + 4.8 m dual-rotated)
    u1a, v1a = _rot_uv(x_w, y_w, 7.20, 29.0, 0.13, 0.47)
    u1b, v1b = _rot_uv(x_w, y_w, 4.80, -43.0, 0.61, 0.29)
    h_cave = _bilinear_wrap(maps["cave_rock_geo"], u1a, v1a)
    h_cliff = _bilinear_wrap(maps["dark_cliff"], u1b, v1b)
    h_macro = (0.64 * h_cave + 0.36 * h_cliff - 0.50) * 2.0

    # Scale 2: Meso quarry rock shelves & natural rubble mounds (2.85 m CoalMineFloor & 2.15 m CoalDebris)
    u2a, v2a = _rot_uv(x_w, y_w, 2.85, -37.0, 0.31, 0.73)
    u2b, v2b = _rot_uv(x_w, y_w, 2.15, 53.0, 0.79, 0.17)
    h_floor = _bilinear_wrap(maps["coal_floor_geo"], u2a, v2a)
    h_debris = _bilinear_wrap(maps["coal_debris_geo"], u2b, v2b)
    h_meso_01 = h_floor * (1.0 - sel_rubble) + h_debris * sel_rubble
    h_meso = np.clip((h_meso_01 - 0.50) * 2.05, -1.05, 1.05)

    # Scale 3: Subtle organic micro-asymmetry on mesh (pixel-level 2K POM handles sharp stone chunks!)
    u3a, v3a = _rot_uv(xm + 0.28 * wx, ym + 0.28 * wy, 1.25, 17.0, 0.53, 0.41)
    h_fine = (_bilinear_wrap(maps["coal_debris_geo"], u3a, v3a) - 0.50) * 2.0

    scale = np.asarray(amp_scale, dtype=np.float32)
    dz_cm = scale * (macro_cm * h_macro + meso_cm * h_meso + fine_cm * h_fine)

    # Smooth geological coupling signals for vertex color rock-protrusion & mud-pooling
    comb = 0.52 * h_macro + 0.48 * h_meso
    ridge01 = np.clip((comb - 0.12) / 0.65, 0.0, 1.0)
    pocket01 = np.clip((-comb - 0.12) / 0.65, 0.0, 1.0)
    return {
        "dz_cm": dz_cm.astype(np.float32),
        "ridge01": ridge01.astype(np.float32),
        "pocket01": pocket01.astype(np.float32),
        "rubble01": sel_rubble.astype(np.float32),
    }


def build_packed_shader_displacement_png() -> Path:
    """Packs our 4 contrast-normalized 2K Quixel displacement channels into T_CAV_R10_QuarryGroundDisp.png."""
    maps = load_disp_maps()
    h, w = maps["coal_floor"].shape
    rgba = np.empty((h, w, 4), dtype=np.float32)
    rgba[:, :, 0] = maps["coal_floor"]
    rgba[:, :, 1] = maps["coal_debris"]
    rgba[:, :, 2] = maps["cave_rock"]
    rgba[:, :, 3] = maps["micro_stone"]

    PACKED_TEX_OUT.parent.mkdir(parents=True, exist_ok=True)
    img = bpy.data.images.new("T_CAV_R10_QuarryGroundDisp", width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(PACKED_TEX_OUT)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(
        f"[DISP-PACK] Wrote {PACKED_TEX_OUT} ({w}x{h} RGBA) | "
        f"R_mean={rgba[:,:,0].mean():.3f} G_mean={rgba[:,:,1].mean():.3f} "
        f"B_mean={rgba[:,:,2].mean():.3f} A_mean={rgba[:,:,3].mean():.3f}"
    )
    return PACKED_TEX_OUT


def save_terrain_heightmap_artifacts(
    name_prefix: str,
    z_grid_cm: np.ndarray,
    dz_relief_cm: np.ndarray,
    cell_cm_x: float,
    cell_cm_y: float,
) -> tuple[Path, Path]:
    """Archives both raw elevation heightmap PNG and crisp hillshade relief map PNG for visual inspection."""
    HEIGHTMAP_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    h, w = z_grid_cm.shape

    # 1) Grayscale Elevation + Relief Heightmap (normalized over walkable range so details pop!)
    z_lo = float(np.percentile(z_grid_cm, 5.0))
    z_hi = float(np.percentile(z_grid_cm, 98.0))
    z_norm = np.clip((z_grid_cm - z_lo) / max(1.0, z_hi - z_lo), 0.0, 1.0).astype(np.float32)
    hm_path = HEIGHTMAP_ARCHIVE_DIR / f"{name_prefix}_Heightmap.png"
    rgba_h = np.ones((h, w, 4), dtype=np.float32)
    rgba_h[:, :, 0] = z_norm
    rgba_h[:, :, 1] = z_norm
    rgba_h[:, :, 2] = z_norm
    img_h = bpy.data.images.new(f"{name_prefix}_hm", width=w, height=h, alpha=True)
    img_h.pixels.foreach_set(rgba_h.ravel())
    img_h.filepath_raw = str(hm_path)
    img_h.file_format = "PNG"
    img_h.save()
    bpy.data.images.remove(img_h)

    # 2) Directional Hillshade preview (makes micro-bumps, ruts, rock shelves immediately verifiable!)
    gx = np.gradient(z_grid_cm, cell_cm_x, axis=1)
    gy = np.gradient(z_grid_cm, cell_cm_y, axis=0)
    # Exaggerate local relief slope slightly (1.8x) for clear inspection preview
    nx_s = -gx * 1.8
    ny_s = -gy * 1.8
    nz_s = np.ones_like(nx_s)
    inv_l = 1.0 / np.sqrt(nx_s * nx_s + ny_s * ny_s + nz_s * nz_s)
    nx_s *= inv_l
    ny_s *= inv_l
    nz_s *= inv_l
    lx, ly, lz = 0.45, -0.52, 0.725
    shade = np.clip(0.18 + 0.82 * np.clip(nx_s * lx + ny_s * ly + nz_s * lz, 0.0, 1.0), 0.0, 1.0)
    # Tint with subtle relief delta (cool low crevices vs warm high rock ridges)
    r_sig = np.clip(dz_relief_cm / 14.0, -1.0, 1.0)
    hs_path = HEIGHTMAP_ARCHIVE_DIR / f"{name_prefix}_Hillshade.png"
    rgba_s = np.ones((h, w, 4), dtype=np.float32)
    rgba_s[:, :, 0] = np.clip(shade * (1.0 + 0.14 * r_sig), 0.0, 1.0)
    rgba_s[:, :, 1] = np.clip(shade * (1.0 + 0.04 * r_sig), 0.0, 1.0)
    rgba_s[:, :, 2] = np.clip(shade * (1.0 - 0.12 * r_sig), 0.0, 1.0)
    img_s = bpy.data.images.new(f"{name_prefix}_hs", width=w, height=h, alpha=True)
    img_s.pixels.foreach_set(rgba_s.ravel())
    img_s.filepath_raw = str(hs_path)
    img_s.file_format = "PNG"
    img_s.save()
    bpy.data.images.remove(img_s)

    print(
        f"[HEIGHTMAP-ARCHIVE] {name_prefix} ({w}x{h}, cell={cell_cm_x:.1f}x{cell_cm_y:.1f}cm) | "
        f"relief_dz=[{dz_relief_cm.min():.1f}, {dz_relief_cm.max():.1f}]cm "
        f"std={dz_relief_cm.std():.2f}cm -> {hs_path.name}"
    )
    return hm_path, hs_path


if __name__ == "__main__":
    build_packed_shader_displacement_png()
