"""Generate 2K realistic PBR textures (BaseColor, Normal [OpenGL +Y], ORM) for modular pickaxe grips (V2).

Physically calibrated albedos for weathered frontier/dark-fantasy tools (AgX / ACES ready):
- T_PickaxeGrip_Leather: Deep oiled chestnut/saddle cognac leather (rich grain + pull-up highlights)
- T_PickaxeGrip_Bronze: Aged dark antique bronze with recessed patina & lathe burnishing
- T_PickaxeGrip_Linen: Dedicated helical grip-tape strip (V in [0,1] = 1 full ribbon width with
  woven selvedge border, dark overlap-tuck shadow, and gritty weathered ash-khaki herringbone twill)
- T_PickaxeGrip_Braided: Deep charcoal-ebony diamond-braided oxhide with warm dark-umber wear crowns
- T_PickaxeGrip_ForgedIron: Authentic blackened hand-forged iron with peened scale highlights
"""
from pathlib import Path
import json
import math
import numpy as np
from PIL import Image

OUT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220/Textures")
OUT_DIR.mkdir(parents=True, exist_ok=True)
SIZE = 2048


def linear_to_srgb(arr: np.ndarray) -> np.ndarray:
    a = np.clip(arr, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1.0 / 2.4) - 0.055)


def fft_blur(img: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0.0:
        return img.copy()
    h, w = img.shape
    fy = np.fft.fftfreq(h)
    fx = np.fft.rfftfreq(w)
    g = np.exp(-2.0 * (math.pi ** 2) * (sigma ** 2) * (fy[:, None] ** 2 + fx[None, :] ** 2))
    return np.fft.irfft2(np.fft.rfft2(img) * g, s=(h, w)).astype(np.float32)


def periodic_fbm(size: int, seed: int, octaves: list[tuple[float, float]]) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    weight_sum = 0.0
    for sigma, weight in octaves:
        white = rng.standard_normal((size, size)).astype(np.float32)
        layer = fft_blur(white, sigma)
        std = float(layer.std())
        if std > 1e-6:
            layer /= std
        acc += layer * weight
        weight_sum += weight
    acc /= max(weight_sum, 1e-6)
    return np.clip(acc * 0.25 + 0.5, 0.0, 1.0).astype(np.float32)


def periodic_voronoi_pebble(size: int, grid_n: int, seed: int, jitter: float = 0.78) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    pts_x = (np.arange(grid_n)[:, None] + 0.5 + (rng.random((grid_n, grid_n)) - 0.5) * jitter) % grid_n
    pts_y = (np.arange(grid_n)[None, :] + 0.5 + (rng.random((grid_n, grid_n)) - 0.5) * jitter) % grid_n

    coords = np.linspace(0.0, float(grid_n), size, endpoint=False, dtype=np.float32)
    gx, gy = np.meshgrid(coords, coords, indexing="ij")
    ix = np.floor(gx).astype(np.int32)
    iy = np.floor(gy).astype(np.int32)

    f1 = np.full((size, size), 1e9, dtype=np.float32)
    f2 = np.full((size, size), 1e9, dtype=np.float32)
    cell_hash = np.zeros((size, size), dtype=np.float32)
    hashes = rng.random((grid_n, grid_n)).astype(np.float32)

    for dx in (-1, 0, 1):
        nx = (ix + dx) % grid_n
        for dy in (-1, 0, 1):
            ny = (iy + dy) % grid_n
            px = pts_x[nx, ny]
            py = pts_y[nx, ny]
            ddx = px - gx
            ddx -= grid_n * np.round(ddx / grid_n)
            ddy = py - gy
            ddy -= grid_n * np.round(ddy / grid_n)
            d2 = ddx * ddx + ddy * ddy
            better1 = d2 < f1
            better2 = (~better1) & (d2 < f2)
            f2 = np.where(better1, f1, np.where(better2, d2, f2))
            f1 = np.where(better1, d2, f1)
            cell_hash = np.where(better1, hashes[nx, ny], cell_hash)

    d1 = np.sqrt(np.maximum(f1, 0.0))
    d2 = np.sqrt(np.maximum(f2, 0.0))
    edge = np.clip((d2 - d1) * 2.2, 0.0, 1.0)
    return edge.astype(np.float32), cell_hash.astype(np.float32)


def height_to_normal(height: np.ndarray, strength: float, smooth_sigma: float = 0.85) -> tuple[np.ndarray, float]:
    h = fft_blur(height.astype(np.float32), smooth_sigma)
    dhdx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dhdy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    nx = -dhdx * strength
    ny = dhdy * strength
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    nz_mean = float(nz.mean())
    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8), nz_mean


def save_texture_set(prefix: str, base_linear: np.ndarray, height: np.ndarray, ao: np.ndarray,
                     roughness: np.ndarray, metallic: np.ndarray, normal_strength: float,
                     smooth_sigma: float = 0.9) -> dict:
    bc_srgb = np.clip(linear_to_srgb(base_linear) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    nrm_u8, nz_mean = height_to_normal(height, strength=normal_strength, smooth_sigma=smooth_sigma)
    orm_u8 = np.stack([
        np.clip(ao * 255.0 + 0.5, 0, 255),
        np.clip(roughness * 255.0 + 0.5, 0, 255),
        np.clip(metallic * 255.0 + 0.5, 0, 255),
    ], axis=-1).astype(np.uint8)

    Image.fromarray(bc_srgb, mode="RGB").save(OUT_DIR / f"{prefix}_BaseColor.png", optimize=False)
    Image.fromarray(nrm_u8, mode="RGB").save(OUT_DIR / f"{prefix}_Normal.png", optimize=False)
    Image.fromarray(orm_u8, mode="RGB").save(OUT_DIR / f"{prefix}_ORM.png", optimize=False)

    assert nz_mean >= 0.90, f"{prefix} normal Z-mean too low ({nz_mean:.4f} < 0.90)"
    return {
        "prefix": prefix,
        "base_color_mean_srgb": [round(float(bc_srgb[..., c].mean()), 1) for c in range(3)],
        "normal_nz_mean": round(nz_mean, 4),
        "ao_mean": round(float(ao.mean()), 3),
        "roughness_mean": round(float(roughness.mean()), 3),
        "metallic_mean": round(float(metallic.mean()), 3),
    }


def build_saddle_leather() -> dict:
    """Rich deep oiled chestnut/saddle cognac leather for cushion_wrap."""
    pebble, cell_h = periodic_voronoi_pebble(SIZE, 96, seed=101, jitter=0.82)
    fine_pebble, _ = periodic_voronoi_pebble(SIZE, 224, seed=102, jitter=0.85)
    macro = periodic_fbm(SIZE, seed=103, octaves=[(90.0, 0.55), (30.0, 0.30), (10.0, 0.15)])
    creases = periodic_fbm(SIZE, seed=104, octaves=[(16.0, 0.5), (5.5, 0.5)])
    crease_lines = np.clip(1.0 - np.abs(creases - 0.5) * 8.5, 0.0, 1.0) ** 2

    pebble_dome = np.power(np.clip(pebble, 0.0, 1.0), 0.52)
    fine_dome = np.power(np.clip(fine_pebble, 0.0, 1.0), 0.65)
    height = (0.58 * pebble_dome + 0.18 * fine_dome + 0.16 * macro - 0.22 * crease_lines).astype(np.float32)

    # Rich oiled dark chestnut-cognac linear albedo (dramatically richer than washed-out tan!)
    deep_col = np.array([0.022, 0.008, 0.003], dtype=np.float32)
    mid_col = np.array([0.072, 0.026, 0.009], dtype=np.float32)
    pull_col = np.array([0.135, 0.052, 0.018], dtype=np.float32)

    t_tone = np.clip(0.50 * pebble_dome + 0.38 * macro + 0.12 * cell_h - 0.30 * crease_lines, 0.0, 1.0)
    bc = np.where(
        t_tone[..., None] < 0.5,
        deep_col + (mid_col - deep_col) * (t_tone[..., None] * 2.0),
        mid_col + (pull_col - mid_col) * ((t_tone[..., None] - 0.5) * 2.0),
    )
    ao = np.clip(0.45 + 0.55 * pebble_dome - 0.28 * crease_lines, 0.22, 1.0)
    rough = np.clip(0.56 - 0.18 * pebble_dome - 0.08 * macro + 0.14 * crease_lines, 0.32, 0.74)
    metal = np.zeros_like(rough)
    return save_texture_set("T_PickaxeGrip_Leather", bc, height, ao, rough, metal, normal_strength=7.5, smooth_sigma=1.0)


def build_antique_bronze() -> dict:
    """Aged dark burnished bronze with warm brass highlights and recessed dark patina."""
    macro = periodic_fbm(SIZE, seed=201, octaves=[(72.0, 0.5), (22.0, 0.3), (7.0, 0.2)])
    rng = np.random.default_rng(202)
    streaks = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    h_idx = np.fft.fftfreq(SIZE)
    w_idx = np.fft.rfftfreq(SIZE)
    aniso = np.exp(-2.0 * (math.pi ** 2) * ((1.5 * h_idx[:, None]) ** 2 + (36.0 * w_idx[None, :]) ** 2))
    brush = np.fft.irfft2(np.fft.rfft2(streaks) * aniso, s=(SIZE, SIZE)).astype(np.float32)
    brush = np.clip(brush / (brush.std() + 1e-6) * 0.22 + 0.5, 0.0, 1.0)

    pitting, _ = periodic_voronoi_pebble(SIZE, 48, seed=203, jitter=0.9)
    height = (0.55 * macro + 0.30 * brush + 0.15 * pitting).astype(np.float32)

    dark_patina = np.array([0.085, 0.055, 0.025], dtype=np.float32)
    bright_bronze = np.array([0.32, 0.22, 0.105], dtype=np.float32)
    t = np.clip(0.52 * macro + 0.36 * brush + 0.12 * pitting, 0.0, 1.0)
    bc = dark_patina + (bright_bronze - dark_patina) * t[..., None]
    ao = np.clip(0.65 + 0.35 * t, 0.45, 1.0)
    rough = np.clip(0.48 - 0.20 * t + 0.08 * (1.0 - brush), 0.24, 0.62)
    metal = np.clip(0.86 + 0.10 * t, 0.80, 0.96)
    return save_texture_set("T_PickaxeGrip_Bronze", bc, height, ao, rough, metal, normal_strength=4.8, smooth_sigma=1.1)


def build_woven_linen_tape() -> dict:
    """Dedicated helical linen grip-tape strip (V in [0,1] = 1 full ribbon width!).

    Features:
    - Gritty weathered olive-khaki / ash-canvas color (not bleached white!)
    - Bold woven herringbone/twill yarn texture running along the tape (U)
    - Tight stitched selvedge edges along V near 0.08 and 0.92
    - Realistic contact-shadow darkening along the overlap tuck line (V < 0.10 and V > 0.92)
    """
    u = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    # Row 0 is top (V=1 in OpenGL); row SIZE-1 is bottom (V=0)
    v = np.linspace(1.0, 0.0, SIZE, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # Strong herringbone twill weave (160 warp along tape U, 64 weft across ribbon V)
    n_u = 160.0
    n_v = 64.0
    chevron = np.where((np.floor(vv * 8.0) % 2) == 0, 1.0, -1.0)
    twill_phase = (uu * n_u) + chevron * (vv * n_v)

    warp = 0.5 + 0.5 * np.cos(2.0 * math.pi * uu * n_u)
    weft = 0.5 + 0.5 * np.cos(2.0 * math.pi * vv * n_v)
    over = 0.5 + 0.5 * np.sin(2.0 * math.pi * twill_phase * 0.5)
    weave = over * (0.35 + 0.65 * warp) + (1.0 - over) * (0.35 + 0.65 * weft)

    # Ribbon cross-profile across V: subtle raised selvedge edge rib + recessed overlap seam shadow!
    # Overlap seam sits at V=0 / V=1 (where next helical turn overlaps this turn!)
    edge_dist = np.minimum(vv, 1.0 - vv)
    tuck_shadow = np.clip(edge_dist / 0.13, 0.0, 1.0)
    tuck_shadow = tuck_shadow * tuck_shadow * (3.0 - 2.0 * tuck_shadow)
    # Raised woven selvedge border stripe running parallel to tape edge at V ~ 0.12 and V ~ 0.88
    selvedge_stripe = np.exp(-((np.abs(edge_dist - 0.12) / 0.025) ** 2))
    center_crown = np.power(np.maximum(np.sin(math.pi * vv), 0.0), 0.35)

    macro = periodic_fbm(SIZE, seed=301, octaves=[(95.0, 0.55), (30.0, 0.30), (10.0, 0.15)])
    grime = periodic_fbm(SIZE, seed=303, octaves=[(48.0, 0.6), (14.0, 0.4)])
    height = (0.48 * weave + 0.24 * center_crown + 0.14 * selvedge_stripe + 0.14 * macro).astype(np.float32)

    # Weathered tactical khaki-olive / warm stone canvas (clearly reads as gritty cloth tape!)
    seam_col = np.array([0.028, 0.025, 0.020], dtype=np.float32)
    mid_col = np.array([0.115, 0.104, 0.082], dtype=np.float32)
    highlight_col = np.array([0.185, 0.168, 0.132], dtype=np.float32)
    selvedge_col = np.array([0.075, 0.062, 0.044], dtype=np.float32)

    t = np.clip(0.46 * weave + 0.34 * macro + 0.20 * grime, 0.0, 1.0)
    cloth = np.where(
        t[..., None] < 0.5,
        seam_col + (mid_col - seam_col) * (t[..., None] * 2.0),
        mid_col + (highlight_col - mid_col) * ((t[..., None] - 0.5) * 2.0),
    )
    # Blend woven darker selvedge border line along ribbon edge
    cloth = cloth * (1.0 - 0.45 * selvedge_stripe[..., None]) + selvedge_col * (0.45 * selvedge_stripe[..., None])
    # Darken overlap tuck shadow at ribbon edges so every diagonal wrap pops crisply!
    bc = seam_col + (cloth - seam_col) * (0.28 + 0.72 * tuck_shadow[..., None])

    ao = np.clip((0.38 + 0.62 * weave) * (0.35 + 0.65 * tuck_shadow), 0.18, 1.0)
    rough = np.clip(0.90 - 0.10 * macro - 0.06 * weave, 0.74, 0.95)
    metal = np.zeros_like(rough)
    return save_texture_set("T_PickaxeGrip_Linen", bc, height, ao, rough, metal, normal_strength=8.5, smooth_sigma=1.15)


def build_diamond_braided_oxhide() -> dict:
    """Deep charcoal-ebony diamond cross-braided oxhide for firm_hands."""
    u = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    n_straps = 12.0
    a = (uu + vv) * n_straps
    b = (uu - vv) * n_straps
    ia = np.floor(a).astype(np.int32)
    ib = np.floor(b).astype(np.int32)
    fa = a - ia
    fb = b - ib

    def strap_profile(f: np.ndarray) -> np.ndarray:
        d = np.abs(f - 0.5) * 2.0
        return np.clip(1.0 - np.power(np.clip((d - 0.12) / 0.88, 0.0, 1.0), 2.2), 0.0, 1.0)

    pa = strap_profile(fa)
    pb = strap_profile(fb)
    a_over = ((ia + ib) & 1) == 0
    arch_a = 0.80 + 0.20 * np.sin(math.pi * fb)
    arch_b = 0.80 + 0.20 * np.sin(math.pi * fa)

    h_a = pa * np.where(a_over, arch_a, 0.45 * (1.0 - 0.40 * pb))
    h_b = pb * np.where(~a_over, arch_b, 0.45 * (1.0 - 0.40 * pa))
    braid = np.maximum(h_a, h_b)

    pebble, _ = periodic_voronoi_pebble(SIZE, 128, seed=401, jitter=0.80)
    macro = periodic_fbm(SIZE, seed=402, octaves=[(64.0, 0.6), (18.0, 0.4)])
    height = (0.78 * braid + 0.12 * np.power(pebble, 0.6) + 0.10 * macro).astype(np.float32)

    # Rich dark charcoal-ebony bullhide (physically dark linear albedo with warm dark-brown rub highlights!)
    seam_col = np.array([0.004, 0.004, 0.004], dtype=np.float32)
    body_col = np.array([0.015, 0.013, 0.012], dtype=np.float32)
    wear_col = np.array([0.042, 0.032, 0.025], dtype=np.float32)
    t = np.clip(0.72 * braid + 0.16 * pebble + 0.12 * macro, 0.0, 1.0)
    bc = np.where(
        t[..., None] < 0.62,
        seam_col + (body_col - seam_col) * (t[..., None] / 0.62),
        body_col + (wear_col - body_col) * ((t[..., None] - 0.62) / 0.38),
    )
    ao = np.clip(0.22 + 0.78 * np.power(braid, 0.75), 0.16, 1.0)
    rough = np.clip(0.74 - 0.26 * braid - 0.08 * macro, 0.38, 0.82)
    metal = np.zeros_like(rough)
    return save_texture_set("T_PickaxeGrip_Braided", bc, height, ao, rough, metal, normal_strength=9.2, smooth_sigma=1.4)


def build_forged_iron() -> dict:
    """Authentic blackened hand-forged iron for firm_hands riveted collars & flanges."""
    hammer, cell_h = periodic_voronoi_pebble(SIZE, 32, seed=501, jitter=0.85)
    fine_scale = periodic_fbm(SIZE, seed=502, octaves=[(36.0, 0.45), (12.0, 0.35), (4.0, 0.20)])
    dimple = 1.0 - 0.48 * np.power(np.clip(hammer, 0.0, 1.0), 0.82)
    height = (0.55 * dimple + 0.45 * fine_scale).astype(np.float32)

    # Dark mill-scale forged iron with subtle gunmetal burnished peaks
    scale_col = np.array([0.024, 0.025, 0.028], dtype=np.float32)
    peen_col = np.array([0.110, 0.115, 0.126], dtype=np.float32)
    t = np.clip(0.45 * dimple + 0.45 * fine_scale + 0.10 * cell_h, 0.0, 1.0)
    bc = scale_col + (peen_col - scale_col) * t[..., None]
    ao = np.clip(0.56 + 0.44 * t, 0.40, 1.0)
    rough = np.clip(0.64 - 0.28 * t, 0.28, 0.70)
    metal = np.clip(0.84 + 0.12 * t, 0.78, 0.96)
    return save_texture_set("T_PickaxeGrip_ForgedIron", bc, height, ao, rough, metal, normal_strength=6.0, smooth_sigma=1.2)


def main():
    report = [
        build_saddle_leather(),
        build_antique_bronze(),
        build_woven_linen_tape(),
        build_diamond_braided_oxhide(),
        build_forged_iron(),
    ]
    (OUT_DIR / "textures_manifest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"Saved V2 5x3=15 2K PBR textures to {OUT_DIR}")


if __name__ == "__main__":
    main()
