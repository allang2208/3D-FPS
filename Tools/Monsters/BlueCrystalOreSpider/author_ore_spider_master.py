"""Blender 5.1 Modular Master Authoring Script (V3 — 1:1 Concept Fidelity Overhaul)
for Blue Crystal Ore Spider (蓝晶矿石蜘蛛).

Directly matches BlueCrystalOreSpider_Concept_3View.png & Anatomy Sheet:
  1. Host Rock Core: reuses OreVeinRocks_V2.blend meshes + sculpts 24 interlocked CHISELED angular
     dark basalt/slate boulder blocks with sharp planar cleavage cuts, beveled fracture edges,
     deep shadowed crevices, per-vertex EdgeWear (R) / CreviceAO (G) / BlockSeed (B) / Dust (A),
     and dedicated 2K Voronoi-fractured basalt PBR maps (T_OreSpider_HostRock_{BC,N,ORM}).
  2. Massive Chunky Royal Sapphire Crystal Blocks: replaces thin sea-urchin cones with broad, thick,
     asymmetric gem-cut polyhedral sapphire masses hugging the boulder silhouette (Front ~65% massive
     interlocking sapphire slabs incl. central crowning peak & diagonal brow slab overhanging the head;
     Side cascading crystal-rock wall gripped by stacked arms; Back exposed chiseled dark basalt plates
     with 3 dramatic fissure eruption pockets). Each facet gets planar-projected non-stretched UVs,
     crisp beveled edges, and dedicated 2K internal spider-web fracture & cleavage maps
     (T_OreSpider_Crystal_{BC,N,ORM,Fracture}).
  3. Miner Zombie Limbs, Head & Helmet: reuses MinerZombie_Master_V2.blend & MineProps_Master.blend
     with zero-twist articulated FK transfer, tighter concept-faithful stance & organically wrapped
     throwing/clutching arms, recessed cold-blue eyes, and exact Z=0.00 cm grounding.
  4. Preserves all 50 exact semantic bone names for 100% compatibility with C++ & 60fps animations.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
from sculpt_and_bake_crystals_v7 import (
    build_crystal_shell_v7,
    sculpt_single_crystal_hp_lp,
    unwrap_and_bake_crystals_4k,
)

ROCK_BLEND    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Production\OreVeinUpgrade20261204\OreVeinRocks_V2.blend")
MINER_BLEND   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\BlenderMaster\MinerZombie_Master_V2.blend")
PROPS_BLEND   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Props\MineProps_Master.blend")
MINER_TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\BlenderMaster\Textures")

SRC_ROOT      = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider")
MASTER_DIR    = SRC_ROOT / "BlenderMaster"
TEX_DIR       = SRC_ROOT / "Textures"
EXP_CHAR_DIR  = SRC_ROOT / "Exports" / "Character"
EXP_PROP_DIR  = SRC_ROOT / "Exports" / "Props"
QA_DIR        = Path(r"F:\FPSGAMEData\ArtReviews\BlueCrystalOreSpider\V3_20261207")

for d in (MASTER_DIR, TEX_DIR, EXP_CHAR_DIR, EXP_PROP_DIR, QA_DIR):
    d.mkdir(parents=True, exist_ok=True)


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# 1. Procedural 2K Photoreal PBR Textures (HostRock, Sapphire Crystal, Boot, Seam)
# ---------------------------------------------------------------------------
def _tile_noise(shape, freq: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    h, w = shape
    gh, gw = max(2, freq), max(2, freq)
    grid = rng.random((gh, gw), dtype=np.float32)
    ys = np.linspace(0, gh, h, endpoint=False)
    xs = np.linspace(0, gw, w, endpoint=False)
    yi = np.floor(ys).astype(np.int32) % gh
    xi = np.floor(xs).astype(np.int32) % gw
    yi1, xi1 = (yi + 1) % gh, (xi + 1) % gw
    fy = (ys - np.floor(ys)).astype(np.float32)
    fx = (xs - np.floor(xs)).astype(np.float32)
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    v0 = grid[yi[:, None], xi[None, :]] * (1.0 - fx[None, :]) + grid[yi[:, None], xi1[None, :]] * fx[None, :]
    v1 = grid[yi1[:, None], xi[None, :]] * (1.0 - fx[None, :]) + grid[yi1[:, None], xi1[None, :]] * fx[None, :]
    return v0 * (1.0 - fy[:, None]) + v1 * fy[:, None]


def _fbm(N: int, freqs, weights, seed_base: int) -> np.ndarray:
    acc = np.zeros((N, N), dtype=np.float32)
    wsum = 0.0
    for i, (f, wt) in enumerate(zip(freqs, weights)):
        acc += _tile_noise((N, N), f, seed_base + i * 37) * wt
        wsum += wt
    return acc / max(1e-6, wsum)


def _voronoi_tile(N: int, cells: int, seed: int, warp_x: np.ndarray | None = None, warp_y: np.ndarray | None = None):
    """Fast vectorized tileable 2D Voronoi returning (f1, f2_minus_f1, cell_id_norm)."""
    rng = np.random.default_rng(seed)
    px = rng.uniform(0.12, 0.88, (cells, cells)).astype(np.float32)
    py = rng.uniform(0.12, 0.88, (cells, cells)).astype(np.float32)
    cid = rng.uniform(0.0, 1.0, (cells, cells)).astype(np.float32)

    gy = np.linspace(0.0, cells, N, endpoint=False, dtype=np.float32)[:, None]
    gx = np.linspace(0.0, cells, N, endpoint=False, dtype=np.float32)[None, :]
    if warp_x is not None:
        gx = (gx + warp_x * cells) % cells
    if warp_y is not None:
        gy = (gy + warp_y * cells) % cells

    ix = np.floor(gx).astype(np.int32) % cells
    iy = np.floor(gy).astype(np.int32) % cells
    fx = gx - np.floor(gx)
    fy = gy - np.floor(gy)

    d1 = np.full((N, N), 1e6, dtype=np.float32)
    d2 = np.full((N, N), 1e6, dtype=np.float32)
    best_id = np.zeros((N, N), dtype=np.float32)

    for oy in (-1, 0, 1):
        ny = (iy + oy) % cells
        for ox in (-1, 0, 1):
            nx = (ix + ox) % cells
            dx = (ox + px[ny, nx]) - fx
            dy = (oy + py[ny, nx]) - fy
            dist = np.sqrt(dx * dx + dy * dy + 1e-8)
            m1 = dist < d1
            m2 = (~m1) & (dist < d2)
            d2 = np.where(m1, d1, np.where(m2, dist, d2))
            best_id = np.where(m1, cid[ny, nx], best_id)
            d1 = np.where(m1, dist, d1)

    return d1, (d2 - d1), best_id


def _height_to_normal_dx(height: np.ndarray, strength: float = 4.0) -> np.ndarray:
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def _save_rgb_png_bpy(arr_uint8: np.ndarray, path: Path, is_srgb: bool = True):
    h, w, _ = arr_uint8.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = arr_uint8[::-1, :, :].astype(np.float32) / 255.0
    img = bpy.data.images.new(name=path.stem, width=w, height=h, alpha=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def generate_all_textures():
    print("[TEX V4] Generating 2K Matte Quarry Granite HostRock + 2K Raw Deep-Sapphire Crystal (ZERO Voronoi caustics!) + 1K Boot/Seam...")

    # =======================================================================
    # A. 2K Matte Weathered Dark-Grey Quarry Granite/Slate (T_OreSpider_HostRock_*)
    #    IMPORTANT: Saved as sRGB PNG -> values MUST be in sRGB space (0.18..0.36),
    #    matching Concept Art dark charcoal-grey granite (#2B2F34 .. #585D63)!
    # =======================================================================
    NR = 2048
    wx = (_fbm(NR, [4, 12, 28], [0.55, 0.30, 0.15], 1101) - 0.5) * 0.065
    wy = (_fbm(NR, [4, 12, 28], [0.55, 0.30, 0.15], 1207) - 0.5) * 0.065
    # Broad chunky quarried granite fractures ONLY (no dense crumpled-foil micro-Voronoi!)
    _, edge_lg, id_lg = _voronoi_tile(NR, 4, 1301, wx, wy)
    _, edge_md, id_md = _voronoi_tile(NR, 10, 1409, wx * 0.55, wy * 0.55)

    med_stone  = _fbm(NR, [8, 24, 64], [0.46, 0.34, 0.20], 1551)
    fine_grain = _fbm(NR, [48, 128, 320], [0.42, 0.36, 0.22], 1601)
    yy_r, xx_r = np.mgrid[0:NR, 0:NR].astype(np.float32) / NR
    strata = 0.5 + 0.5 * np.sin((xx_r * 7.0 + yy_r * 13.0 + wx * 12.0) * math.tau)
    strata_step = np.power(strata, 1.5) * 0.55 + np.clip((strata - 0.52) * 3.0, 0.0, 1.0) * 0.45

    # Clean geological fracture seams (sparse & grounded, not noisy cobwebs)
    crack_lg = np.exp(-edge_lg * 26.0) * 0.90
    crack_md = np.exp(-edge_md * 24.0) * 0.45
    crack_all = np.clip(crack_lg + crack_md, 0.0, 1.0)

    # Subtle weathered lighter-grey stone edge wear beside major fractures
    rim_wear = np.clip(np.exp(-((edge_lg - 0.065) ** 2) / 0.0018) * 0.72
                       + np.exp(-((edge_md - 0.080) ** 2) / 0.0026) * 0.32, 0.0, 1.0) * (1.0 - crack_lg * 0.88)

    # Stepped granite slab height (smooth broad stone faces + sharp deep fracture seams + matte mineral grain)
    rock_h = (
        id_lg * 0.26 + id_md * 0.14
        + np.clip(edge_lg * 2.2, 0.0, 1.0) * 0.26
        + strata_step * 0.14
        + med_stone * 0.14
        + fine_grain * 0.06
        - crack_lg * 0.42 - crack_md * 0.18
    )
    rock_h = (rock_h - rock_h.min()) / max(1e-5, rock_h.max() - rock_h.min())

    # True sRGB dark quarry granite/slate (0.19..0.35 sRGB -> natural readable matte charcoal stone in UE5 ACES!)
    dust_patch = np.clip((med_stone - 0.48) * 2.2, 0.0, 1.0)
    base_srgb = 0.195 + id_lg * 0.075 + id_md * 0.035 + (med_stone - 0.5) * 0.065 + (fine_grain - 0.5) * 0.040 + strata_step * 0.022
    rock_r = base_srgb * 0.99 + dust_patch * 0.022 + rim_wear * 0.115
    rock_g = base_srgb * 1.00 + dust_patch * 0.020 + rim_wear * 0.118
    rock_b = base_srgb * 1.01 + dust_patch * 0.016 + rim_wear * 0.120
    # Dark crevices with subtle dusty earthy tint (still readable, not crushed black void)
    cr_dark = 1.0 - crack_all * 0.72
    rock_bc = np.stack([
        rock_r * cr_dark + crack_all * 0.060,
        rock_g * cr_dark + crack_all * 0.058,
        rock_b * cr_dark + crack_all * 0.056,
    ], axis=-1)

    rock_ao = np.clip(0.95 - crack_lg * 0.68 - crack_md * 0.34 + fine_grain * 0.06, 0.18, 1.0)
    # AUTHENTIC MATTE QUARRY GRANITE ROUGHNESS (0.76..0.95 — ZERO shiny black coal/foil speckles!)
    rock_rough = np.clip(0.80 + (1.0 - id_lg) * 0.08 + crack_all * 0.12 - rim_wear * 0.08 + (fine_grain - 0.5) * 0.10, 0.74, 0.96)
    rock_metal = np.full((NR, NR), 0.02, dtype=np.float32)

    _save_rgb_png_bpy(np.clip(rock_bc * 255.0, 0, 255).astype(np.uint8), TEX_DIR / "T_OreSpider_HostRock_BC.png", True)
    _save_rgb_png_bpy(_height_to_normal_dx(rock_h, 5.2), TEX_DIR / "T_OreSpider_HostRock_N.png", False)
    _save_rgb_png_bpy(np.clip(np.stack([rock_ao, rock_rough, rock_metal], axis=-1) * 255.0, 0, 255).astype(np.uint8),
                      TEX_DIR / "T_OreSpider_HostRock_ORM.png", False)

    # =======================================================================
    # B. 2K V5 Semi-Translucent Raw Sapphire Internal Geology Maps (T_OreSpider_Crystal_*)
    #    ZERO Voronoi pool nets, ZERO fluid marble swirls, ZERO stripes!
    #    Crisp angular crystalline cleavage fault sheets, localized glacial frost veils,
    #    deep crystal-clear dark-indigo windows, and internal sparkling mica inclusions!
    # =======================================================================
    NC = 2048
    yy_c, xx_c = np.mgrid[0:NC, 0:NC].astype(np.float32) / NC

    # Low-frequency crystal stress warping (gentle angular geological distortion, NOT swirly marble!)
    warp_x = (_fbm(NC, [2, 5, 12], [0.58, 0.28, 0.14], 2101) - 0.5) * 0.09
    warp_y = (_fbm(NC, [2, 5, 12], [0.58, 0.28, 0.14], 2207) - 0.5) * 0.09
    ux = xx_c + warp_x
    uy = yy_c + warp_y

    # 1) Crisp ANGULAR internal crystal cleavage fault sheets (4 intersecting geological crystal axes!)
    #    Produces authentic straight/jagged shattered sapphire internal planes instead of wavy fluid curls!
    def _cleavage_sheet(coord: np.ndarray, freq: float, sharp: float, gate_seed: int, gate_thr: float):
        # Triangle wave peaked sharply on crystalline fault planes
        frac = (coord * freq) % 1.0
        dist = np.minimum(frac, 1.0 - frac) * 2.0  # 0 at fault plane, 1 at midpoint
        line = np.power(np.clip(1.0 - dist, 0.0, 1.0), sharp)
        halo = np.power(np.clip(1.0 - dist, 0.0, 1.0), 3.4)
        gate = np.clip((_fbm(NC, [2, 5, 11], [0.55, 0.30, 0.15], gate_seed) - gate_thr) * 3.8, 0.0, 1.0)
        return line * gate, halo * gate

    # 4 oblique mineral axes (integer tileable projections so wrap-around is 100% seamless!)
    f1, h1 = _cleavage_sheet(ux * 2.0 + uy * 3.0, 1.0, 26.0, 2811, 0.44)
    f2, h2 = _cleavage_sheet(ux * 3.0 - uy * 2.0, 1.0, 30.0, 2861, 0.48)
    f3, h3 = _cleavage_sheet(ux * 1.0 + uy * 4.0, 1.0, 34.0, 2909, 0.54)
    f4, h4 = _cleavage_sheet(ux * 4.0 - uy * 1.0, 1.0, 38.0, 2953, 0.58)
    fracture_sharp = np.clip(f1 * 1.05 + f2 * 0.90 + f3 * 0.65 + f4 * 0.50, 0.0, 1.0)
    cleave_halo    = np.clip(h1 * 0.65 + h2 * 0.55 + h3 * 0.38 + h4 * 0.28, 0.0, 1.0)

    # 2) Internal translucent frosty quartz veil pockets (leaves 55-65% crystal-clear dark glassy windows!)
    cloud_macro = _fbm(NC, [2, 4, 10], [0.52, 0.30, 0.18], 2609)
    cloud_fine  = _fbm(NC, [16, 48, 128], [0.46, 0.34, 0.20], 2657)
    frost_pockets = np.clip((cloud_macro - 0.47) * 2.7, 0.0, 1.0) ** 1.35
    frost_veil = np.clip(frost_pockets * (0.58 + 0.55 * cloud_fine) + cleave_halo * 0.58, 0.0, 1.0)

    # 3) Sharp angular internal facet glint & tiny sparkling mineral inclusions (rutile/mica glints!)
    #    Use crisp Voronoi cell IDs ONLY for subtle flat angular internal sub-facet tilt & micro-sparkle (NO cell outlines!)
    _, _, sub_facet_id = _voronoi_tile(NC, 6, 3109, warp_x * 0.35, warp_y * 0.35)
    spark_raw = _fbm(NC, [48, 128, 256], [0.25, 0.35, 0.40], 3203)
    sparkle_flecks = np.power(np.clip((spark_raw - 0.62) * 3.8, 0.0, 1.0), 3.0)
    internal_detail = np.clip(sub_facet_id * 0.55 + sparkle_flecks * 0.95 + cloud_fine * 0.18, 0.0, 1.0)

    # R = crisp angular internal cleavage planes, G = translucent frosty quartz veil & fault halos, B = angular sub-facets + sparkle flecks
    cry_frac_rgb = np.stack([
        fracture_sharp,
        frost_veil,
        internal_detail,
    ], axis=-1)

    # 4) V6.1 Authentic Geological Crystal Weathering (T_OreSpider_Crystal_Wear.png)
    #    Replaces straight graphic hairlines with:
    #    - R: organic jagged mineral scrapes, rock-impact scuff patches & conchoidal surface chip pits
    #    - G: multi-scale mine soot / clay grime / chalky weathered patina breaking up glossy faces
    #    - B: high-contrast irregular mineral edge chipping (breaks straight CAD bevels into battered stone corners)
    rng_w = np.random.default_rng(202612077)
    scratches = np.zeros((NC, NC), dtype=np.float32)
    gouges    = np.zeros((NC, NC), dtype=np.float32)

    def _draw_jagged_scrapes(canvas: np.ndarray, count: int, len_range, width_px: float, amp_range, kink_px: float = 2.0):
        # Piecewise-angular mineral scratches (crisp stone-on-crystal cleavage scrapes — ZERO wavy sine squiggles!)
        for _ in range(count):
            x0 = rng_w.uniform(0.0, NC)
            y0 = rng_w.uniform(0.0, NC)
            ang = rng_w.uniform(0.0, math.tau)
            length = rng_w.uniform(*len_range)
            amp = rng_w.uniform(*amp_range)
            # 2..4 piecewise straight segments with slight mineral-cleavage angle kinks + broken pressure gaps
            n_segs = int(rng_w.integers(2, 5))
            n_steps = max(16, int(length * 1.2))
            ts = np.linspace(0.0, 1.0, n_steps, dtype=np.float32)
            # Slow natural pressure variation + sharp entry/exit taper
            p_freq = rng_w.uniform(1.2, 3.2)
            p_ph = rng_w.uniform(0.0, math.tau)
            pressure = np.clip(0.62 + 0.38 * np.sin(ts * p_freq * math.pi + p_ph), 0.12, 1.0)
            taper = (np.maximum(0.0, np.sin(ts * math.pi)) ** 0.50)
            prof = taper * pressure * amp

            # Piecewise kinked lateral offset (smoothly interpolated between random control knots — sharp & natural!)
            knot_t = np.linspace(0.0, 1.0, n_segs + 1, dtype=np.float32)
            knot_off = rng_w.uniform(-kink_px, kink_px, size=n_segs + 1).astype(np.float32)
            knot_off[0] = 0.0
            knot_off[-1] = rng_w.uniform(-kink_px * 0.5, kink_px * 0.5)
            lat = np.interp(ts, knot_t, knot_off)

            dx, dy = math.cos(ang), math.sin(ang)
            nx, ny = -dy, dx
            xs = (x0 + dx * (ts * length) + nx * lat).astype(np.int32) % NC
            ys = (y0 + dy * (ts * length) + ny * lat).astype(np.int32) % NC
            rad = max(1, int(math.ceil(width_px)))
            for oy in range(-rad, rad + 1):
                for ox in range(-rad, rad + 1):
                    d2 = (ox * ox + oy * oy) / max(0.55, width_px * width_px)
                    if d2 <= 1.0:
                        w = math.exp(-d2 * 2.1)
                        np.maximum.at(canvas, ((ys + oy) % NC, (xs + ox) % NC), prof * w)

    # Crisp angular rock-scrape scratches (clustered mineral abrasion, natural cleavage kinks, zero wavy worms!)
    _draw_jagged_scrapes(scratches, 95, (38, 195), 1.8, (0.35, 0.78), kink_px=2.2)
    # Deeper battered rock-impact gouges & chipped mineral grooves
    _draw_jagged_scrapes(gouges, 42, (28, 150), 3.6, (0.55, 1.00), kink_px=3.4)

    # Natural conchoidal fracture pits, rugged abraded patches & cloudy weathered stone scuffs
    pit_macro = _fbm(NC, [6, 18, 48, 128], [0.36, 0.30, 0.22, 0.12], 3307)
    pit_fine  = _fbm(NC, [28, 84, 210], [0.42, 0.36, 0.22], 3343)
    micro_pits = np.power(np.clip((pit_macro - 0.50) * 2.9, 0.0, 1.0), 1.8) * (0.45 + 0.55 * pit_fine)
    # Broad organic weathered scuff clouds (where cave rubble rubbed facets matte & cloudy)
    scuff_patch = np.clip((_fbm(NC, [4, 11, 28, 72], [0.46, 0.28, 0.16, 0.10], 3361) - 0.42) * 2.45, 0.0, 1.0)
    scuff_patch = scuff_patch * (0.50 + 0.50 * pit_fine)
    scratch_all = np.clip(scratches * 0.78 + gouges * 0.95 + micro_pits * 0.80 + scuff_patch * 0.52, 0.0, 1.0)

    # Multi-scale mine soot / damp clay grime / mineral crust mask (breaks up glassy shine naturally!)
    grime_macro = _fbm(NC, [3, 8, 22, 56], [0.46, 0.28, 0.16, 0.10], 3409)
    grime_fine  = _fbm(NC, [18, 56, 168], [0.44, 0.34, 0.22], 3457)
    grime_mask  = np.clip((grime_macro - 0.30) * 2.25, 0.0, 1.0) * (0.45 + 0.65 * grime_fine)
    grime_mask  = np.clip(grime_mask + gouges * 0.48 + micro_pits * 0.42, 0.0, 1.0)
    # Jagged high-contrast edge-chip noise for battered mineral corners
    edge_chip   = np.clip((_fbm(NC, [4, 14, 42, 112], [0.38, 0.30, 0.20, 0.12], 3511) - 0.30) * 2.45, 0.0, 1.0)

    cry_wear_rgb = np.stack([scratch_all, grime_mask, edge_chip], axis=-1)

    # Concept Art sRGB Moody Dusty Slate-Sapphire BaseColor (grounded cave mineral, NOT neon blue!)
    depth_var = 0.56 + 0.44 * sub_facet_id + (cloud_fine - 0.5) * 0.12
    sap_r = 0.082 * depth_var
    sap_g = 0.128 * depth_var
    sap_b = 0.245 * depth_var
    cry_bc = np.stack([
        sap_r + frost_veil * 0.155 + fracture_sharp * 0.220 + scratch_all * 0.165,
        sap_g + frost_veil * 0.205 + fracture_sharp * 0.275 + scratch_all * 0.185,
        sap_b + frost_veil * 0.260 + fracture_sharp * 0.330 + scratch_all * 0.210,
    ], axis=-1)
    cry_bc = cry_bc * (1.0 - grime_mask[..., None] * 0.58) + np.array([0.14, 0.15, 0.165], dtype=np.float32) * (grime_mask[..., None] * 0.58)

    # Natural raw-mineral stepped micro-grain + engraved jagged gouges, conchoidal pits & pitted roughness!
    rock_grain = _fbm(NC, [16, 48, 128, 256], [0.34, 0.28, 0.22, 0.16], 3613)
    cry_h = (
        sub_facet_id * 0.18
        + cloud_macro * 0.16
        + rock_grain * 0.18
        - f1 * 0.28 - f2 * 0.22 - f3 * 0.15 - f4 * 0.09
        - scratches * 0.24 - gouges * 0.46 - micro_pits * 0.36 - grime_mask * 0.16
    )
    cry_ao = np.clip(0.95 - fracture_sharp * 0.14 - gouges * 0.36 - micro_pits * 0.26 - grime_mask * 0.28, 0.42, 1.0)
    # Aged raw mineral roughness: worn dark sapphire (0.28..0.44), weathered patina/pits/grime (0.58..0.92)!
    cry_rough = np.clip(0.28 + frost_veil * 0.26 + fracture_sharp * 0.20 + scratch_all * 0.44 + grime_mask * 0.44, 0.26, 0.94)
    cry_metal = np.full((NC, NC), 0.02, dtype=np.float32)

    _save_rgb_png_bpy(np.clip(cry_frac_rgb * 255.0, 0, 255).astype(np.uint8), TEX_DIR / "T_OreSpider_Crystal_Fracture.png", False)
    _save_rgb_png_bpy(np.clip(cry_wear_rgb * 255.0, 0, 255).astype(np.uint8), TEX_DIR / "T_OreSpider_Crystal_Wear.png", False)
    _save_rgb_png_bpy(np.clip(cry_bc * 255.0, 0, 255).astype(np.uint8), TEX_DIR / "T_OreSpider_Crystal_BC.png", True)
    _save_rgb_png_bpy(_height_to_normal_dx(cry_h, 6.8), TEX_DIR / "T_OreSpider_Crystal_N.png", False)
    _save_rgb_png_bpy(np.clip(np.stack([cry_ao, cry_rough, cry_metal], axis=-1) * 255.0, 0, 255).astype(np.uint8),
                      TEX_DIR / "T_OreSpider_Crystal_ORM.png", False)

    # =======================================================================
    # C. 1K Weathered Muddy Miner Boot & Dark Necrotic Sinew Seam
    # =======================================================================
    N = 1024
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
    grain = _fbm(N, [16, 48, 128], [0.45, 0.35, 0.20], 7101)
    scuff = _fbm(N, [6, 18, 42], [0.55, 0.30, 0.15], 7207)
    mud_mask = np.clip((0.40 - yy) * 3.0 + (scuff - 0.50) * 1.3, 0.0, 1.0)
    leather = np.stack([
        0.18 + grain * 0.10 + (scuff - 0.5) * 0.06,
        0.115 + grain * 0.065 + (scuff - 0.5) * 0.04,
        0.068 + grain * 0.04 + (scuff - 0.5) * 0.025,
    ], axis=-1)
    mud = np.stack([0.11 + grain * 0.05, 0.095 + grain * 0.045, 0.08 + grain * 0.035], axis=-1)
    sole = np.clip((0.14 - yy) * 18.0, 0.0, 1.0)
    tread = 0.5 + 0.5 * np.sin(xx * 90.0) * np.cos(yy * 70.0)
    boot_bc = leather * (1.0 - mud_mask[..., None] * 0.68) + mud * (mud_mask[..., None] * 0.68)
    boot_bc = boot_bc * (1.0 - sole[..., None]) + (0.055 + 0.025 * tread[..., None]) * sole[..., None]
    boot_h = grain * 0.45 + scuff * 0.25 + mud_mask * 0.20 + sole * tread * 0.35
    boot_ao = np.clip(0.72 + grain * 0.28 - mud_mask * 0.15, 0.35, 1.0)
    boot_r  = np.clip(0.62 + mud_mask * 0.26 + sole * 0.16 + (0.5 - grain) * 0.14, 0.36, 0.96)
    boot_m  = np.full((N, N), 0.03, dtype=np.float32)

    _save_rgb_png_bpy(np.clip(boot_bc * 255.0, 0, 255).astype(np.uint8), TEX_DIR / "T_OreSpider_Boot_BC.png", True)
    _save_rgb_png_bpy(_height_to_normal_dx(boot_h, 3.8), TEX_DIR / "T_OreSpider_Boot_N.png", False)
    _save_rgb_png_bpy(np.clip(np.stack([boot_ao, boot_r, boot_m], axis=-1) * 255.0, 0, 255).astype(np.uint8),
                      TEX_DIR / "T_OreSpider_Boot_ORM.png", False)

    # Realistic dark necrotic zombie-flesh to damp charcoal cave-basalt fusion texture (ZERO purple/neon cloth stripes!)
    flesh = _fbm(N, [6, 18, 48, 128], [0.42, 0.30, 0.18, 0.10], 8301)
    grit  = _fbm(N, [16, 48, 128], [0.45, 0.35, 0.20], 8353)
    vein_n = _fbm(N, [10, 28, 72], [0.55, 0.30, 0.15], 8419)
    vein_mask = np.clip(1.0 - np.abs(vein_n * 2.0 - 1.0) * 16.0, 0.0, 1.0) ** 3.0
    # Dark dead olive-grey skin bruising seamlessly into damp charcoal quarry basalt
    seam_bc = np.stack([
        0.072 + flesh * 0.055 + grit * 0.022,
        0.074 + flesh * 0.054 + grit * 0.020,
        0.064 + flesh * 0.044 + grit * 0.022,
    ], axis=-1)
    # Subtle muted slate-mineral crystallization veins (dark mineral blue-grey, NEVER bright neon purple!)
    seam_bc[..., 0] = seam_bc[..., 0] * (1.0 - vein_mask * 0.65) + 0.042 * (vein_mask * 0.65)
    seam_bc[..., 1] = seam_bc[..., 1] * (1.0 - vein_mask * 0.65) + 0.068 * (vein_mask * 0.65)
    seam_bc[..., 2] = seam_bc[..., 2] * (1.0 - vein_mask * 0.65) + 0.115 * (vein_mask * 0.65)
    seam_h = flesh * 0.52 + grit * 0.38 - vein_mask * 0.18
    seam_ao = np.clip(0.46 + flesh * 0.42 - vein_mask * 0.12, 0.22, 1.0)
    seam_r  = np.clip(0.72 + (1.0 - grit) * 0.18 - vein_mask * 0.20, 0.42, 0.94)
    seam_m  = np.full((N, N), 0.02, dtype=np.float32)

    _save_rgb_png_bpy(np.clip(seam_bc * 255.0, 0, 255).astype(np.uint8), TEX_DIR / "T_OreSpider_Seam_BC.png", True)
    _save_rgb_png_bpy(_height_to_normal_dx(seam_h, 5.2), TEX_DIR / "T_OreSpider_Seam_N.png", False)
    _save_rgb_png_bpy(np.clip(np.stack([seam_ao, seam_r, seam_m], axis=-1) * 255.0, 0, 255).astype(np.uint8),
                      TEX_DIR / "T_OreSpider_Seam_ORM.png", False)


# ---------------------------------------------------------------------------
# 2. Materials (9 clean slots — Blender QA shaders mirror UE 5.8 look!)
# ---------------------------------------------------------------------------
MAT_NAMES = [
    "Mat_HostRock",          # 0
    "Mat_BlueCrystal",       # 1
    "Mat_MinerBody",         # 2
    "Mat_MinerHead",         # 3
    "Mat_MinerHand",         # 4
    "Mat_MinerBoot",         # 5
    "Mat_FleshCrystalSeam",  # 6
    "Mat_BlueCrystalEye",    # 7
    "Mat_DentedHelmet",      # 8
]


def setup_materials():
    mats = {}

    def make_tex_mat(name, bc_path=None, n_path=None, orm_path=None,
                     base_col=(0.2, 0.2, 0.2, 1.0), rough=0.75, metal=0.0,
                     emissive=None, em_str=0.0, n_strength=0.95):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Base Color"].default_value = base_col
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal

        if bc_path and Path(bc_path).exists():
            img_n = nt.nodes.new("ShaderNodeTexImage")
            img_n.image = bpy.data.images.load(str(bc_path), check_existing=True)
            nt.links.new(img_n.outputs["Color"], bsdf.inputs["Base Color"])
        if n_path and Path(n_path).exists():
            img_n = nt.nodes.new("ShaderNodeTexImage")
            img_n.image = bpy.data.images.load(str(n_path), check_existing=True)
            img_n.image.colorspace_settings.name = "Non-Color"
            nrm = nt.nodes.new("ShaderNodeNormalMap")
            nrm.inputs["Strength"].default_value = n_strength
            nt.links.new(img_n.outputs["Color"], nrm.inputs["Color"])
            nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
        if orm_path and Path(orm_path).exists():
            img_n = nt.nodes.new("ShaderNodeTexImage")
            img_n.image = bpy.data.images.load(str(orm_path), check_existing=True)
            img_n.image.colorspace_settings.name = "Non-Color"
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(img_n.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        if emissive is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emissive, 1.0)
            bsdf.inputs["Emission Strength"].default_value = em_str
        return m

    # Host Rock preview material: 2K fractured basalt modulated by baked VC EdgeWear (R) & CreviceAO (G)
    m_rock = bpy.data.materials.new("Mat_HostRock")
    m_rock.use_nodes = True
    nt = m_rock.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(TEX_DIR / "T_OreSpider_HostRock_BC.png"), check_existing=True)
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(str(TEX_DIR / "T_OreSpider_HostRock_N.png"), check_existing=True)
    t_n.image.colorspace_settings.name = "Non-Color"
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(TEX_DIR / "T_OreSpider_HostRock_ORM.png"), check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"

    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    sep_vc = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vc.outputs["Color"], sep_vc.inputs["Color"])

    # Mix subtle pale-grey chipped stone wear along sharp fracture ridges (VC.R)
    mix_wear = nt.nodes.new("ShaderNodeMix")
    mix_wear.data_type = "RGBA"
    mix_wear.inputs["B"].default_value = (0.145, 0.152, 0.162, 1.0)
    mul_w = nt.nodes.new("ShaderNodeMath")
    mul_w.operation = "MULTIPLY"
    mul_w.inputs[1].default_value = 0.45
    nt.links.new(sep_vc.outputs["Red"], mul_w.inputs[0])
    nt.links.new(mul_w.outputs["Value"], mix_wear.inputs["Factor"])
    nt.links.new(t_bc.outputs["Color"], mix_wear.inputs["A"])

    # Darken crevices via CreviceAO (VC.G)
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.72
    nt.links.new(mix_wear.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(sep_vc.outputs["Green"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep_orm.inputs["Color"])
    nt.links.new(sep_orm.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep_orm.outputs["Blue"], bsdf.inputs["Metallic"])

    nrm_r = nt.nodes.new("ShaderNodeNormalMap")
    nrm_r.inputs["Strength"].default_value = 0.85
    nt.links.new(t_n.outputs["Color"], nrm_r.inputs["Color"])
    nt.links.new(nrm_r.outputs["Normal"], bsdf.inputs["Normal"])
    mats["Mat_HostRock"] = m_rock

    # Deep Royal Sapphire Crystal preview material: DARK glossy royal blue + icy chipped bevel ridges + rich depth!
    m_cry = bpy.data.materials.new("Mat_BlueCrystal")
    m_cry.use_nodes = True
    nt = m_cry.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    c_bc = nt.nodes.new("ShaderNodeTexImage")
    c_bc.image = bpy.data.images.load(str(TEX_DIR / "T_OreSpider_Crystal_BC.png"), check_existing=True)
    c_n = nt.nodes.new("ShaderNodeTexImage")
    c_n.image = bpy.data.images.load(str(TEX_DIR / "T_OreSpider_Crystal_N.png"), check_existing=True)
    c_n.image.colorspace_settings.name = "Non-Color"
    c_orm = nt.nodes.new("ShaderNodeTexImage")
    c_orm.image = bpy.data.images.load(str(TEX_DIR / "T_OreSpider_Crystal_ORM.png"), check_existing=True)
    c_orm.image.colorspace_settings.name = "Non-Color"

    cvc = nt.nodes.new("ShaderNodeVertexColor")
    cvc.layer_name = "Col"
    csep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(cvc.outputs["Color"], csep.inputs["Color"])

    # Deepen crystal interior toward rich midnight-navy using VC.A (CreviceAO)
    c_darken = nt.nodes.new("ShaderNodeMix")
    c_darken.data_type = "RGBA"
    c_darken.blend_type = "MULTIPLY"
    c_darken.inputs["Factor"].default_value = 0.85
    nt.links.new(c_bc.outputs["Color"], c_darken.inputs["A"])
    nt.links.new(cvc.outputs["Alpha"], c_darken.inputs["B"])

    # Frost/chip highlight ONLY along razor-sharp beveled crystal ridges (VC.G)
    cmix = nt.nodes.new("ShaderNodeMix")
    cmix.data_type = "RGBA"
    cmix.inputs["B"].default_value = (0.04, 0.19, 0.68, 1.0)
    mul_g = nt.nodes.new("ShaderNodeMath")
    mul_g.operation = "MULTIPLY"
    mul_g.inputs[1].default_value = 0.26
    nt.links.new(csep.outputs["Green"], mul_g.inputs[0])
    nt.links.new(mul_g.outputs["Value"], cmix.inputs["Factor"])
    nt.links.new(c_darken.outputs["Result"], cmix.inputs["A"])
    nt.links.new(cmix.outputs["Result"], bsdf.inputs["Base Color"])

    c_sorm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(c_orm.outputs["Color"], c_sorm.inputs["Color"])
    nt.links.new(c_sorm.outputs["Green"], bsdf.inputs["Roughness"])
    bsdf.inputs["IOR"].default_value = 1.544
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.48
    if "Specular Tint" in bsdf.inputs:
        bsdf.inputs["Specular Tint"].default_value = (0.35, 0.62, 1.0, 1.0)
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.35
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    if "Coat Tint" in bsdf.inputs:
        bsdf.inputs["Coat Tint"].default_value = (0.45, 0.72, 1.0, 1.0)
    if "Emission Color" in bsdf.inputs:
        nt.links.new(cmix.outputs["Result"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.14
    cnrm = nt.nodes.new("ShaderNodeNormalMap")
    cnrm.inputs["Strength"].default_value = 0.90
    nt.links.new(c_n.outputs["Color"], cnrm.inputs["Color"])
    nt.links.new(cnrm.outputs["Normal"], bsdf.inputs["Normal"])
    mats["Mat_BlueCrystal"] = m_cry

    mats["Mat_MinerBody"] = make_tex_mat(
        "Mat_MinerBody",
        bc_path=MINER_TEX_DIR / "T_MinerZombie_Body_BC.png",
        n_path=MINER_TEX_DIR / "T_MinerZombie_Body_N.png",
        orm_path=MINER_TEX_DIR / "T_MinerZombie_Body_ORM.png",
    )
    mats["Mat_MinerHead"] = make_tex_mat(
        "Mat_MinerHead",
        bc_path=MINER_TEX_DIR / "T_MinerZombie_Head_BC.png",
        n_path=MINER_TEX_DIR / "T_MinerZombie_Head_N.png",
        orm_path=MINER_TEX_DIR / "T_MinerZombie_Head_ORM.png",
    )
    mats["Mat_MinerHand"] = make_tex_mat(
        "Mat_MinerHand",
        bc_path=MINER_TEX_DIR / "T_MinerZombie_Hand_BC.png",
        n_path=MINER_TEX_DIR / "T_MinerZombie_Hand_N.png",
        orm_path=MINER_TEX_DIR / "T_MinerZombie_Hand_ORM.png",
    )
    mats["Mat_MinerBoot"] = make_tex_mat(
        "Mat_MinerBoot",
        bc_path=TEX_DIR / "T_OreSpider_Boot_BC.png",
        n_path=TEX_DIR / "T_OreSpider_Boot_N.png",
        orm_path=TEX_DIR / "T_OreSpider_Boot_ORM.png",
    )
    mats["Mat_FleshCrystalSeam"] = make_tex_mat(
        "Mat_FleshCrystalSeam",
        bc_path=TEX_DIR / "T_OreSpider_Seam_BC.png",
        n_path=TEX_DIR / "T_OreSpider_Seam_N.png",
        orm_path=TEX_DIR / "T_OreSpider_Seam_ORM.png",
    )
    mats["Mat_BlueCrystalEye"] = make_tex_mat(
        "Mat_BlueCrystalEye",
        base_col=(0.22, 0.76, 1.0, 1.0), rough=0.06, metal=0.0,
        emissive=(0.24, 0.78, 1.0), em_str=4.5,
    )
    mats["Mat_DentedHelmet"] = make_tex_mat("Mat_DentedHelmet", base_col=(0.13, 0.125, 0.12, 1.0), rough=0.52, metal=0.74)
    return mats


# ---------------------------------------------------------------------------
# 3. Geometry Helpers (Planar Facet UVs, Chiseled Basalt Blocks, Chunky Sapphire)
# ---------------------------------------------------------------------------
def ensure_box_uv(bm, scale: float = 0.016):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                lp[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                lp[uv_layer].uv = (co.x * scale, co.z * scale)


def assign_planar_facet_uv(bm, uv_scale: float = 0.022, seed_offset=(0.0, 0.0)):
    """Projects UVs orthogonally onto each crystal face's own plane -> zero stretching on angled facets!"""
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal.normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.90 else Vector((1.0, 0.0, 0.0))
        tx = up.cross(n).normalized()
        ty = n.cross(tx).normalized()
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_layer].uv = (co.dot(tx) * uv_scale + seed_offset[0], co.dot(ty) * uv_scale + seed_offset[1])


def fill_default_vc(bm, rgba=(1.0, 1.0, 1.0, 1.0)):
    col = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
    for f in bm.faces:
        for lp in f.loops:
            lp[col] = rgba


def seal_all_boundary_loops(bm: bmesh.types.BMesh):
    for _ in range(8):
        b_edges = [e for e in bm.edges if e.is_boundary]
        if not b_edges:
            break
        visited_e = set()
        for start_e in b_edges:
            if start_e in visited_e:
                continue
            loop_verts = []
            cur_e = start_e
            cur_v = start_e.verts[0]
            while True:
                visited_e.add(cur_e)
                loop_verts.append(cur_v)
                nxt_v = cur_e.other_vert(cur_v)
                nxt_e = None
                for cand in nxt_v.link_edges:
                    if cand.is_boundary and cand not in visited_e:
                        nxt_e = cand
                        break
                if nxt_e is None:
                    if nxt_v not in loop_verts:
                        loop_verts.append(nxt_v)
                    break
                cur_e = nxt_e
                cur_v = nxt_v
            if len(loop_verts) >= 3:
                ctr = sum((v.co for v in loop_verts), Vector()) / len(loop_verts)
                v_c = bm.verts.new(ctr)
                n_lv = len(loop_verts)
                for i in range(n_lv):
                    v0 = loop_verts[i]
                    v1 = loop_verts[(i + 1) % n_lv]
                    if v0 != v1:
                        try:
                            bm.faces.new((v0, v1, v_c))
                        except ValueError:
                            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def append_objects_from_blend(blend_path: Path, obj_names: list[str]) -> dict[str, bpy.types.Object]:
    out = {}
    with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
        data_to.objects = [n for n in obj_names if n in data_from.objects]
    for obj in data_to.objects:
        if obj is not None:
            bpy.context.scene.collection.objects.link(obj)
            out[obj.name] = obj
    return out


# ---------------------------------------------------------------------------
# 3A. Chiseled Fractured Basalt Rock Block Generator (Reuses OreVeinRocks_V2!)
# ---------------------------------------------------------------------------
def _sculpt_chiseled_basalt_block(
    src_obj: bpy.types.Object,
    dims_cm: tuple[float, float, float],
    center_cm: tuple[float, float, float],
    rot_deg: tuple[float, float, float],
    torso_center: Vector,
    rng: random.Random,
    decimate_ratio: float = 0.24,
    n_planes: int = 16,
    carve_face_recess: bool = True,
) -> bmesh.types.BMesh:
    """Takes a reused OreVeinRocks_V2 rock shell and chisels hard intersecting basalt cleavage planes,
       stepped mineral strata, crisp beveled fracture edges, and baked EdgeWear/CreviceAO vertex colors!
    """
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    bpy.context.scene.collection.objects.link(dup)
    if decimate_ratio < 0.99:
        dec = dup.modifiers.new("RockDec", "DECIMATE")
        dec.ratio = decimate_ratio
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier="RockDec")

    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bpy.data.objects.remove(dup, do_unlink=True)

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx, cy, cz = (min(xs)+max(xs))*0.5, (min(ys)+max(ys))*0.5, (min(zs)+max(zs))*0.5
    sx, sy, sz = max(1e-4, max(xs)-min(xs)), max(1e-4, max(ys)-min(ys)), max(1e-4, max(zs)-min(zs))

    # Build 14..18 well-distributed hard basalt cleavage planes (Voronoi-polyhedral faceted boulder!)
    planes = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_planes):
        y = 1.0 - (i / max(1, n_planes - 1)) * 2.0
        r = math.sqrt(max(0.0, 1.0 - y * y))
        theta = golden * i + rng.uniform(-0.32, 0.32)
        n = Vector((math.cos(theta) * r, math.sin(theta) * r, y)).normalized()
        d = rng.uniform(0.37, 0.50)
        planes.append((n, d))

    rot_m = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix()
    c_vec = Vector(center_cm)
    phase = rng.uniform(0.0, 20.0)

    for v in bm.verts:
        nx = (v.co.x - cx) / sx
        ny = (v.co.y - cy) / sy
        nz = (v.co.z - cz) / sz
        # Eliminate flat bottom outcrop skirt completely by spherizing underside before faceting
        if nz < -0.18:
            r_xy = math.hypot(nx, ny)
            nz -= max(0.0, 0.36 - r_xy * 0.45) * 0.72
        p = Vector((nx, ny, nz))

        # Hard planar cleavage projection (carves bold flat quarry granite boulder faces like concept art!)
        for pn, pd in planes:
            proj = p.dot(pn)
            if proj > pd:
                p -= pn * (proj - pd) * 0.96

        # Subtle granite surface relief (keeps broad flat boulder slabs clean and readable!)
        strata = 0.015 * math.sin(p.x * 11.0 + p.z * 15.0 + phase) + 0.009 * math.cos(p.y * 16.0 - p.x * 10.0)
        p += p.normalized() * strata if p.length > 1e-4 else Vector()

        q = Vector((p.x * dims_cm[0], p.y * dims_cm[1], p.z * dims_cm[2]))
        world_p = rot_m @ q + c_vec
        if carve_face_recess and world_p.z > 61.0:
            # Carve a cozy rocky brow/face alcove framing eyes & forehead, while keeping solid basalt INTACT under jaw & neck (Z <= 61.0)!
            niche = Vector((3.5, -40.5, 69.0))
            dist = (world_p - niche).length
            if dist < 16.5:
                world_p += Vector((0.0, 1.0, 0.10)).normalized() * smoothstep(16.5, 4.0, dist) * 11.5
        v.co = world_p

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    # Bake per-vertex EdgeWear (R), CreviceAO (G), BlockSeed (B), UpDust (A) directly from geometry!
    block_seed = rng.uniform(0.18, 0.92)
    uv_layer = bm.loops.layers.uv.verify()
    col_layer = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
    uv_off = (rng.uniform(0.0, 2.0), rng.uniform(0.0, 2.0))

    vert_wear = {}
    vert_ao = {}
    for v in bm.verts:
        # Sharp dihedral angles across incident faces -> EdgeWear ONLY on sharp ridges (>42 deg)!
        max_ang = 0.0
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                dot_n = max(-1.0, min(1.0, e.link_faces[0].normal.dot(e.link_faces[1].normal)))
                ang = math.acos(dot_n)
                if ang > max_ang:
                    max_ang = ang
        wear = smoothstep(math.radians(42.0), math.radians(78.0), max_ang)
        # Convex protrusion relative to torso center -> outer face bright, inner crevice pitch dark!
        radial = (v.co - torso_center)
        out_dist = Vector((radial.x / 52.0, radial.y / 48.0, radial.z / 54.0)).length
        ao = smoothstep(0.54, 1.02, out_dist)
        vert_wear[v] = wear
        vert_ao[v] = max(0.08, min(1.0, 0.12 + 0.88 * ao))

    # Continuous dominant-axis Box UV projection (ZERO per-triangle UV seam discontinuities!) + smooth-weighted normals
    # Split only razor-sharp basalt cleavage corners (>44 deg) so flat slabs stay crisp while rock curves have ZERO low-poly triangulation!
    sharp_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < math.cos(math.radians(44.0))
    ]
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)
        bm.normal_update()

    # Recompute vert_wear/vert_ao for any newly split vertices using position lookup
    pos_wear = {(round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3)): vert_wear[v] for v in vert_wear}
    pos_ao   = {(round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3)): vert_ao[v]   for v in vert_ao}

    for f in bm.faces:
        f.smooth = True  # Smooth within cleavage slabs, razor-hard across split >44 deg boulder edges!
        f.material_index = 0
        n = f.normal.normalized()
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        up_dust = max(0.0, min(1.0, (n.z - 0.15) * 1.4))
        for lp in f.loops:
            v = lp.vert
            co = v.co
            if az >= ax and az >= ay:
                lp[uv_layer].uv = (co.x * 0.011 + uv_off[0], co.y * 0.011 + uv_off[1])
            elif ax >= ay:
                lp[uv_layer].uv = (co.y * 0.011 + uv_off[0], co.z * 0.011 + uv_off[1])
            else:
                lp[uv_layer].uv = (co.x * 0.011 + uv_off[0], co.z * 0.011 + uv_off[1])
            key = (round(co.x, 3), round(co.y, 3), round(co.z, 3))
            lp[col_layer] = (pos_wear.get(key, 0.0), pos_ao.get(key, 0.75), block_seed, up_dust)

    return bm


def build_rock_core_v3(rng: random.Random):
    """Builds a 24-block chiseled fractured basalt boulder cluster matching all 3 views of the concept art."""
    loaded = append_objects_from_blend(
        ROCK_BLEND,
        ["SM_LS_Rock_00A_Stone", "SM_LS_Rock_01A_Stone", "SM_LS_Rock_02A_Stone", "SM_LS_Rock_03A_Stone"],
    )
    rock_names = ["SM_LS_Rock_00A_Stone", "SM_LS_Rock_01A_Stone", "SM_LS_Rock_02A_Stone", "SM_LS_Rock_03A_Stone"]
    torso_center = Vector((0.0, 0.0, 102.0))

    parts = []
    # Core interior structural boulder blocks (Body_Core) — compact tall oval boulder silhouette!
    core_specs = [
        ("SM_LS_Rock_01A_Stone", (94.0, 88.0, 98.0), (  0.0,   1.0, 102.0), (  8.0,  -6.0,  15.0), 0.24, 14, True),
        # Exposed Front-Center & Upper-Front granite rock ribs visibly cradling the giant sapphire masses!
        ("SM_LS_Rock_02A_Stone", (48.0, 44.0, 44.0), (  0.0, -29.0, 127.0), ( 22.0,  14.0, -25.0), 0.16, 12, True),
        ("SM_LS_Rock_00A_Stone", (46.0, 44.0, 44.0), ( -6.0, -31.0,  96.0), (-18.0,  32.0,  42.0), 0.16, 12, True),
        # Solid Lower-Belly & Under-Chin Basalt Cradle (engulfs neck/throat, bridges front arms & eliminates floating arch!)
        ("SM_LS_Rock_03A_Stone", (58.0, 46.0, 34.0), (  2.0, -22.5,  55.0), (168.0,  10.0,  24.0), 0.16, 13, False),
        # Tight chiseled basalt collar stone directly cradling the zombie's lower throat/chin (replaces artificial flared collar!)
        ("SM_LS_Rock_02A_Stone", (28.0, 24.0, 20.0), (  3.5, -34.5,  53.5), ( 22.0,  -8.0,  14.0), 0.14, 11, False),
        ("SM_LS_Rock_01A_Stone", (46.0, 42.0, 35.0), (-18.0, -25.0,  58.0), (154.0, -18.0, -28.0), 0.16, 12, False),
        ("SM_LS_Rock_00A_Stone", (46.0, 42.0, 36.0), ( 22.5, -24.5,  57.5), (162.0,  20.0,  32.0), 0.16, 12, False),
        ("SM_LS_Rock_01A_Stone", (52.0, 48.0, 42.0), (  0.0,  16.0,  64.0), (172.0, -14.0, -32.0), 0.18, 13, True),
        # Top-back crown granite boulder plate (visible right under the top clutching arms!)
        ("SM_LS_Rock_02A_Stone", (56.0, 50.0, 46.0), (  0.0,  21.0, 135.0), (-26.0,   8.0, 165.0), 0.18, 12, True),
    ]
    for rname, dims, ctr, rot, dec_r, npl, do_carve in core_specs:
        parts.append(("Body_Core", _sculpt_chiseled_basalt_block(
            loaded[rname], dims, ctr, rot, torso_center, rng, decimate_ratio=dec_r, n_planes=npl, carve_face_recess=do_carve
        )))

    # 6 destructible shatter cluster zones — each has 2..3 overlapping chiseled basalt boulder plates!
    # Especially sculpted on ClusterChunk_05 & 06 (Back view) to match the dramatic dark fractured rock back!
    chunk_blocks = {
        "ClusterChunk_01": [  # Front-Left (+X, -Y)
            ((48.0, 42.0, 46.0), ( 28.0, -20.0, 108.0), ( 20.0, -22.0, -34.0)),
            ((40.0, 36.0, 38.0), ( 32.0, -26.0,  82.0), ( 14.0,  28.0, -18.0)),
        ],
        "ClusterChunk_02": [  # Front-Right (-X, -Y)
            ((48.0, 42.0, 46.0), (-28.0, -20.0, 110.0), ( 22.0,  20.0,  38.0)),
            ((40.0, 36.0, 38.0), (-30.0, -25.0,  80.0), (-16.0, -24.0,  22.0)),
        ],
        "ClusterChunk_03": [  # Left Flank (+X)
            ((46.0, 48.0, 50.0), ( 38.0,   2.0, 102.0), ( 16.0,  58.0,  14.0)),
            ((40.0, 42.0, 40.0), ( 36.0,  16.0,  78.0), (-22.0,  46.0,  35.0)),
        ],
        "ClusterChunk_04": [  # Right Flank (-X)
            ((46.0, 48.0, 50.0), (-38.0,   2.0, 102.0), ( 14.0, -60.0, -16.0)),
            ((40.0, 42.0, 40.0), (-36.0,  16.0,  78.0), (-20.0, -48.0, -35.0)),
        ],
        "ClusterChunk_05": [  # Back-Left (+X, +Y) — BOLD EXPOSED CHISELED BASALT BACK PLATES!
            ((54.0, 46.0, 52.0), ( 14.0,  28.0, 114.0), (-24.0, -18.0, 146.0)),
            ((50.0, 44.0, 46.0), ( 26.0,  26.0,  84.0), ( 18.0, -34.0, 162.0)),
            ((42.0, 40.0, 40.0), (  6.0,  34.0,  96.0), (-14.0,  24.0, 175.0)),
        ],
        "ClusterChunk_06": [  # Back-Right (-X, +Y) — BOLD EXPOSED CHISELED BASALT BACK PLATES!
            ((56.0, 46.0, 52.0), (-16.0,  28.0, 112.0), (-22.0,  20.0, -142.0)),
            ((52.0, 46.0, 48.0), (-22.0,  28.0,  82.0), ( 16.0,  32.0, -160.0)),
            ((44.0, 40.0, 42.0), ( -8.0,  35.0,  68.0), ( 26.0, -18.0, -172.0)),
        ],
    }
    chunk_centers = {}
    idx_r = 0
    for bname, blist in chunk_blocks.items():
        chunk_centers[bname] = sum((Vector(c) for _, c, _ in blist), Vector()) / len(blist)
        for dims, ctr, rot in blist:
            rname = rock_names[idx_r % len(rock_names)]
            idx_r += 1
            parts.append((bname, _sculpt_chiseled_basalt_block(
                loaded[rname], dims, ctr, rot, torso_center, rng, decimate_ratio=0.15, n_planes=12, carve_face_recess=True
            )))

    for obj in loaded.values():
        bpy.data.objects.remove(obj, do_unlink=True)
    return parts, chunk_centers


# ---------------------------------------------------------------------------
# 3B. Massive Chunky Polyhedral Royal Sapphire Crystal Generator (Concept 1:1!)
# ---------------------------------------------------------------------------
def add_chunky_sapphire_block_cm(
    bm: bmesh.types.BMesh,
    base_pos: Vector,
    direction: Vector,
    radius_cm: float,
    length_cm: float,
    seed_val: float,
    ao_base: float,
    rng: random.Random,
    aspect_xy: tuple[float, float] = (1.0, 0.86),
    crown_flatness: float = 0.62,
    bevel_width_cm: float | None = None,
    add_shoulder_bud: bool = True,
    mat_idx: int = 1,
):
    """Creates a heavy, broad-shouldered, asymmetric gem-cut polyhedral sapphire crystal block
       matching BlueCrystalOreSpider_Concept_3View.png:
       - Thick faceted 6-or-7-sided prism (NOT skinny needle cones!)
       - Broad tilted rhombohedral / truncated multi-facet crown planes that catch dramatic sky reflections
       - Crisp chamfer bevel along EVERY crystal ridge (painted icy white-blue in shader via VC.G!)
       - Planar per-facet UV projection -> razor-sharp non-stretched 2K spider-web internal fracture veins!
    """
    def _build_single_gem(r_cm: float, l_cm: float, local_offset: Vector, local_rot: Matrix, ax_xy):
        bm_tmp = bmesh.new()
        n_sides = 6 if rng.random() < 0.72 else 7
        angles = [i * math.tau / n_sides + rng.uniform(-0.14, 0.14) for i in range(n_sides)]
        side_r = [rng.uniform(0.76, 1.24) for _ in range(n_sides)]

        # 5 vertical rings (2 colinear lower rings for crisp ~7cm BVH rock-crystal seam precision — ZERO silhouette change!)
        z_root = -l_cm * 0.18
        z_mid  = l_cm * rng.uniform(0.42, 0.54)
        z_shd  = l_cm * rng.uniform(0.70, 0.80)
        z_r1   = z_root + (z_mid - z_root) * 0.36
        z_r2   = z_root + (z_mid - z_root) * 0.70
        tilt_x = rng.uniform(-0.24, 0.24)
        tilt_y = rng.uniform(-0.24, 0.24)

        rings = []
        for z_val, scale_t in [
            (z_root, 0.94),
            (z_r1,   0.94 + (1.06 - 0.94) * 0.36),
            (z_r2,   0.94 + (1.06 - 0.94) * 0.70),
            (z_mid,  1.06),
            (z_shd,  0.88),
        ]:
            ring = []
            for i in range(n_sides):
                rx = r_cm * side_r[i] * scale_t * ax_xy[0]
                ry = r_cm * side_r[i] * scale_t * ax_xy[1]
                vx = rx * math.cos(angles[i])
                vy = ry * math.sin(angles[i])
                vz = z_val + (vx * tilt_x + vy * tilt_y) * (0.18 if z_val < z_shd else 0.72)
                ring.append(bm_tmp.verts.new((vx, vy, vz)))
            rings.append(ring)

        # Sharp geometric rhombohedral/truncated crystal termination (broad gem facets OR sharp spear points!)
        cap_scale = rng.uniform(0.18, 0.36) * crown_flatness
        cap_off_x = rng.uniform(-0.16, 0.16) * r_cm
        cap_off_y = rng.uniform(-0.16, 0.16) * r_cm
        cap_ring = []
        for i in range(n_sides):
            vx = cap_off_x + r_cm * side_r[i] * cap_scale * ax_xy[0] * math.cos(angles[i] + 0.14)
            vy = cap_off_y + r_cm * side_r[i] * cap_scale * ax_xy[1] * math.sin(angles[i] + 0.14)
            vz = l_cm * rng.uniform(0.90, 0.98) + (vx * tilt_x + vy * tilt_y) * 0.50
            cap_ring.append(bm_tmp.verts.new((vx, vy, vz)))
        rings.append(cap_ring)

        # Bottom cap
        bm_tmp.faces.new(list(reversed(rings[0])))
        for ir in range(len(rings) - 1):
            r0, r1 = rings[ir], rings[ir + 1]
            for i in range(n_sides):
                j = (i + 1) % n_sides
                bm_tmp.faces.new((r0[i], r0[j], r1[j], r1[i]))
        top_ctr = sum((v.co for v in cap_ring), Vector()) / n_sides
        top_ctr.z += l_cm * rng.uniform(0.08, 0.18)
        v_top = bm_tmp.verts.new(top_ctr)
        for i in range(n_sides):
            j = (i + 1) % n_sides
            bm_tmp.faces.new((cap_ring[i], cap_ring[j], v_top))

        bmesh.ops.recalc_face_normals(bm_tmp, faces=bm_tmp.faces)
        bm_tmp.normal_update()

        # Razor-sharp jewel chamfer bevel (0.20..0.46 cm — crisp specular glint, NEVER blunted/rounded!)
        edges_to_bevel = [
            e for e in bm_tmp.edges
            if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < math.cos(math.radians(18.0))
        ]
        bevel_faces, bevel_verts = set(), set()
        bw = bevel_width_cm if bevel_width_cm is not None else max(0.20, min(0.46, r_cm * 0.028))
        if edges_to_bevel and bw > 0.0:
            ret = bmesh.ops.bevel(
                bm_tmp, geom=edges_to_bevel, offset=bw, segments=1,
                profile=0.5, affect="EDGES", clamp_overlap=True,
            )
            bevel_faces = set(ret.get("faces", []))
            bevel_verts = set(ret.get("verts", []))

        ngons = [f for f in bm_tmp.faces if len(f.verts) > 4]
        if ngons:
            tri_ret = bmesh.ops.triangulate(bm_tmp, faces=ngons)
            for nf in tri_ret.get("faces", []):
                if all(v in bevel_verts for v in nf.verts):
                    bevel_faces.add(nf)

        bmesh.ops.recalc_face_normals(bm_tmp, faces=bm_tmp.faces)
        bm_tmp.normal_update()

        # Flat crisp gemstone planes, smooth only across narrow bevel glints
        for f in bm_tmp.faces:
            f.smooth = (f in bevel_faces)

        # Planar per-facet UV projection -> ZERO stretching across broad crown & side planes!
        assign_planar_facet_uv(bm_tmp, uv_scale=0.024, seed_offset=(rng.uniform(0.0, 2.0), rng.uniform(0.0, 2.0)))

        # Bake 4-channel Vertex Color: R=height01, G=crisp_bevel_only (ZERO flat-face stripe bleed!), B=crystal_seed, A=base_AO (refined by BVH rock proximity!)
        col_tmp = bm_tmp.loops.layers.color.new("Col")
        for f in bm_tmp.faces:
            is_bev = f in bevel_faces
            for lp in f.loops:
                co = lp.vert.co
                h01 = max(0.0, min(1.0, (co.z - z_root * 0.4) / max(1e-4, l_cm - z_root * 0.4)))
                ridge_g = 0.92 if is_bev else 0.0
                ridge_g = max(ridge_g, smoothstep(0.90, 1.0, h01) * 0.42)
                ao_a = max(0.18, min(1.0, ao_base + (1.0 - ao_base) * smoothstep(0.10, 0.62, h01)))
                lp[col_tmp] = (h01, ridge_g, seed_val, ao_a)

        d = direction.normalized()
        q_rot = Vector((0.0, 0.0, 1.0)).rotation_difference(d)
        spin = Matrix.Rotation(rng.uniform(0.0, math.tau), 4, "Z")
        full_m = Matrix.Translation(base_pos) @ q_rot.to_matrix().to_4x4() @ spin @ Matrix.Translation(local_offset) @ local_rot
        bmesh.ops.transform(bm_tmp, matrix=full_m, verts=bm_tmp.verts)

        dst_uv = bm.loops.layers.uv.verify()
        dst_col = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
        src_uv = bm_tmp.loops.layers.uv.active
        v_map = {v: bm.verts.new(v.co) for v in bm_tmp.verts}
        for f in bm_tmp.faces:
            nf = bm.faces.new([v_map[v] for v in f.verts])
            nf.smooth = f.smooth
            nf.material_index = mat_idx
            for ls, ld in zip(f.loops, nf.loops):
                ld[dst_uv].uv = ls[src_uv].uv
                ld[dst_col] = ls[col_tmp]
        bm_tmp.free()

    _build_single_gem(radius_cm, length_cm, Vector((0.0, 0.0, 0.0)), Matrix.Identity(4), aspect_xy)

    # Add 1..2 fused parasitic step-crystal shoulders hugging the hero gem (natural mineral twinning!)
    if add_shoulder_bud and radius_cm >= 10.0:
        n_buds = 2 if radius_cm >= 15.0 else 1
        for k in range(n_buds):
            ang = k * math.pi + rng.uniform(-0.6, 0.6)
            off = Vector((math.cos(ang) * radius_cm * 0.62, math.sin(ang) * radius_cm * 0.62, length_cm * rng.uniform(-0.05, 0.14)))
            tilt_m = Euler((rng.uniform(-0.34, 0.34), rng.uniform(-0.34, 0.34), rng.uniform(0.0, math.tau)), "XYZ").to_matrix().to_4x4()
            _build_single_gem(
                radius_cm * rng.uniform(0.42, 0.58),
                length_cm * rng.uniform(0.54, 0.72),
                off, tilt_m, (1.0, rng.uniform(0.75, 0.95)),
            )


def build_crystal_shell_v3(rng: random.Random):
    """Exact 1:1 concept-art sapphire crystal architecture across Front, Side, and Back views:
       - Tightly interlocked broad chunky gem slabs hugging the boulder silhouette (ZERO spiky hedgehog!)
       - Front: massive crowning peak, broad upper-left/right slabs, huge diagonal brow slab over head
       - Back: exposed chiseled dark basalt plates + 3 sharp sapphire fissure eruption pockets!
    """
    bone_bms = {
        "Body_Core": bmesh.new(),
        **{f"ClusterChunk_0{i}": bmesh.new() for i in range(1, 7)},
    }

    def add_chunks(bname, specs):
        bm = bone_bms[bname]
        for pos, dvec, rad, ln, ao, flat, ax_xy, bud in specs:
            add_chunky_sapphire_block_cm(
                bm, Vector(pos), Vector(dvec), rad, ln,
                seed_val=rng.uniform(0.12, 0.94),
                ao_base=ao, rng=rng,
                aspect_xy=ax_xy,
                crown_flatness=flat,
                add_shoulder_bud=bud,
                mat_idx=1,
            )

    # 1) Top Crown (Body_Core) — Iconic broad sapphire crown peak rising above top clutching hands!
    add_chunks("Body_Core", [
        # Giant central crowning sapphire peak (Z ~ 130 -> 168 cm, matches 3-view top peak!)
        ((  2.0,  -2.0, 126.0), ( 0.08, -0.06, 0.99), 17.5, 42.0, 0.42, 0.66, (1.05, 0.84), True),
        # Upper-right back peak shoulder (seen behind crown in Side & Back views)
        ((-14.0,  10.0, 124.0), (-0.28,  0.18, 0.94), 14.2, 34.0, 0.38, 0.62, (1.00, 0.82), True),
        # Upper-left peak shoulder tucked beside central peak
        (( 18.0,   6.0, 122.0), ( 0.34,  0.10, 0.93), 13.5, 32.0, 0.38, 0.60, (0.96, 0.85), False),
        # Mid-front upper wedged sapphire slab between top-front clutching arms
        ((  4.0, -24.0, 114.0), ( 0.08, -0.78, 0.62), 13.8, 30.0, 0.34, 0.70, (1.12, 0.80), False),
    ])

    # 2) ClusterChunk_01: Front-Left (+X, -Y -> viewer's RIGHT in front view!)
    add_chunks("ClusterChunk_01", [
        # Giant Upper-Left Broad Sapphire Boulder (frames right shoulder of Front view!)
        (( 26.0, -18.0, 118.0), ( 0.56, -0.62, 0.55), 17.6, 34.0, 0.36, 0.72, (1.15, 0.82), True),
        # HERO DIAGONAL BROW SAPPHIRE SLAB overhanging cleanly above the embedded miner head (+4.5cm Z / +3.5cm X -> ZERO eyebrow clipping!)
        (( 18.5, -24.5,  90.5), ( 0.38, -0.89, 0.25), 17.2, 31.5, 0.34, 0.78, (1.26, 0.78), False),
        # Lower-Left flanking sapphire block framing head & shoulder
        (( 30.0, -19.0,  72.0), ( 0.68, -0.70, -0.20), 12.2, 24.5, 0.30, 0.64, (1.05, 0.82), False),
        # Inner crevice secondary crystal tucked behind hero brow slab (keeps hero brow monolith 100% uninterrupted!)
        (( 14.0, -18.0, 106.0), ( 0.24, -0.86, 0.44),  9.2, 20.0, 0.32, 0.58, (0.95, 0.85), False),
    ])

    # 3) ClusterChunk_02: Front-Right (-X, -Y -> viewer's LEFT in front view!)
    add_chunks("ClusterChunk_02", [
        # Giant Upper-Right Hexagonal Sapphire Slab (the huge broad flat-faceted gem on top-left of front view!)
        ((-22.0, -19.0, 122.0), (-0.48, -0.72, 0.50), 18.4, 35.0, 0.38, 0.78, (1.18, 0.84), True),
        # Mid-Right Heavy Chunky Sapphire Mass
        ((-30.0, -20.0,  96.0), (-0.68, -0.68, 0.26), 16.2, 31.0, 0.34, 0.72, (1.12, 0.82), False),
        # Lower-Right Broad Sapphire Block sitting directly above the dented iron miner helmet!
        ((-25.0, -22.0,  76.0), (-0.54, -0.82, -0.18), 14.8, 27.5, 0.32, 0.70, (1.10, 0.84), False),
        # Central-Right interlocking gem chunk bridging right mass toward center
        ((-12.0, -25.0,  94.0), (-0.28, -0.94, 0.18), 12.4, 24.5, 0.34, 0.68, (1.05, 0.80), False),
    ])

    # 4) ClusterChunk_03: Left Flank (+X -> dense rock-crystal cascade gripped by stacked hands!)
    add_chunks("ClusterChunk_03", [
        (( 34.0,  -4.0, 114.0), ( 0.82, -0.14, 0.55), 16.5, 34.0, 0.34, 0.68, (1.10, 0.84), True),
        (( 36.0,  10.0,  94.0), ( 0.88,  0.34, 0.32), 16.2, 33.0, 0.34, 0.70, (1.12, 0.82), True),
        (( 35.0,  -8.0,  76.0), ( 0.90, -0.32, -0.28), 13.4, 27.0, 0.30, 0.64, (1.05, 0.80), False),
        (( 32.0,  18.0, 114.0), ( 0.72,  0.44, 0.54), 12.2, 26.0, 0.34, 0.62, (1.00, 0.84), False),
    ])

    # 5) ClusterChunk_04: Right Flank (-X -> dense rock-crystal cascade!)
    add_chunks("ClusterChunk_04", [
        ((-34.0,  -4.0, 114.0), (-0.82, -0.12, 0.56), 16.8, 34.0, 0.34, 0.68, (1.10, 0.84), True),
        ((-36.0,  10.0,  95.0), (-0.88,  0.34, 0.32), 16.0, 33.0, 0.34, 0.70, (1.12, 0.82), True),
        ((-35.0,  -8.0,  76.0), (-0.90, -0.32, -0.28), 13.2, 27.0, 0.30, 0.64, (1.05, 0.80), False),
        ((-32.0,  18.0, 116.0), (-0.72,  0.42, 0.55), 12.4, 27.0, 0.34, 0.62, (1.00, 0.84), False),
    ])

    # 6) ClusterChunk_05 & 06: BACK VIEW — 3 tight, sharp-pointed radiating sapphire crystal clusters
    #    erupting cleanly out of the dark-grey granite back fissures (1:1 Concept Art Back View!)
    add_chunks("ClusterChunk_05", [
        # Pocket B (Mid-Right Back fissure in back view, +X +Y — tight radiating fan of 5 sharp spears above gripping hand!)
        (( 20.0,  34.0, 114.0), ( 0.45,  0.56, 0.70),  7.8, 36.0, 0.34, 0.08, (0.94, 0.84), False),
        (( 25.0,  33.0, 108.0), ( 0.64,  0.52, 0.56),  6.6, 31.0, 0.32, 0.08, (0.90, 0.82), False),
        (( 15.0,  37.0, 110.0), ( 0.24,  0.66, 0.72),  5.8, 28.0, 0.32, 0.08, (0.88, 0.84), False),
        (( 28.0,  34.0,  98.0), ( 0.76,  0.58, 0.28),  5.4, 25.0, 0.30, 0.08, (0.90, 0.82), False),
        (( 19.0,  38.0, 102.0), ( 0.42,  0.80, 0.42),  4.8, 22.0, 0.30, 0.08, (0.88, 0.84), False),
        # Pocket C (Lower-Center Back star-fan eruption — 5 sharp radiating crystals!)
        ((  6.0,  39.0,  77.0), ( 0.14,  0.90, 0.42),  6.8, 28.0, 0.28, 0.08, (0.92, 0.84), False),
        (( 12.0,  38.0,  73.0), ( 0.52,  0.84, 0.14),  5.6, 25.0, 0.28, 0.08, (0.88, 0.82), False),
        ((  1.0,  40.0,  70.0), (-0.28,  0.94, 0.18),  5.2, 23.0, 0.26, 0.08, (0.90, 0.82), False),
        ((  9.0,  39.0,  66.0), ( 0.36,  0.84, -0.40), 5.0, 22.0, 0.26, 0.08, (0.88, 0.82), False),
        (( -3.0,  40.0,  65.0), (-0.22,  0.88, -0.42), 4.6, 20.0, 0.26, 0.08, (0.90, 0.82), False),
    ])

    add_chunks("ClusterChunk_06", [
        # Pocket A (Upper-Left Back diagonal spear burst in back view, -X +Y — tight 5-spear cluster!)
        ((-22.0,  32.0, 118.0), (-0.56,  0.52, 0.64),  8.4, 38.0, 0.34, 0.08, (0.94, 0.84), False),
        ((-28.0,  30.0, 108.0), (-0.74,  0.50, 0.44),  7.0, 32.0, 0.32, 0.08, (0.90, 0.82), False),
        ((-16.0,  36.0, 112.0), (-0.32,  0.68, 0.66),  6.0, 28.0, 0.32, 0.08, (0.88, 0.84), False),
        ((-24.0,  36.0, 100.0), (-0.58,  0.76, 0.28),  5.4, 24.0, 0.30, 0.08, (0.90, 0.82), False),
        ((-29.0,  34.0,  86.0), (-0.68,  0.72, -0.14), 5.6, 24.0, 0.28, 0.08, (0.90, 0.82), False),
    ])

    return [(k, bm) for k, bm in bone_bms.items()]


def build_miner_boot_bmesh(rng: random.Random) -> bmesh.types.BMesh:
    """Rugged heavy steel-toe miner work boot with lugged tread sole, heel notch, lace tongue ridge & snug cuff."""
    bm = bmesh.new()
    # (z, y_front_toe, y_back_heel, half_width_x, flare, tread_amp)
    sections = [
        ( 0.0, -19.2,  7.4, 5.25, 0.00, 0.22),
        ( 1.4, -19.7,  7.7, 5.55, 0.26, 0.26),  # Thick lugged rubber outsole rim
        ( 2.6, -19.5,  7.5, 5.45, 0.16, 0.10),  # Welt groove
        ( 3.2, -18.7,  7.0, 5.05, 0.00, 0.00),  # Upper leather base
        ( 6.0, -18.2,  6.7, 5.15, 0.12, 0.00),  # Rounded reinforced steel-toe cap
        ( 8.8, -13.6,  6.4, 4.75, 0.04, 0.00),  # Instep / lace vamp slope
        (11.6,  -8.4,  6.2, 4.45, 0.06, 0.00),  # Ankle crease & lace tongue
        (14.6,  -6.4,  6.0, 4.55, 0.04, 0.00),  # Rugged mid-shaft
        (17.4,  -6.1,  5.9, 4.85, 0.14, 0.00),  # Padded leather top collar
        (17.6,  -5.0,  4.9, 4.05, 0.00, 0.00),  # Inner cuff bevel (snug around trouser hem)
        (14.2,  -4.4,  4.4, 3.55, 0.00, 0.00),  # Inner cavity cap
    ]
    n_ang = 24
    rings = []
    for iz, (z, yf, yb, hw, flare, tread_amp) in enumerate(sections):
        ymid = 0.5 * (yf + yb)
        ry = 0.5 * (yb - yf)
        ring = []
        for ia in range(n_ang):
            ang = math.tau * ia / n_ang
            ca, sa = math.cos(ang), math.sin(ang)
            rx_mod = hw * (1.0 + 0.05 * math.cos(2.0 * ang)) + flare
            if sa < 0.0 and iz <= 4:
                # Slightly broader steel-toe front silhouette
                rx_mod *= (1.0 + 0.09 * (-sa))
            if tread_amp > 0.0:
                # Heavy rubber lug notches around outsole perimeter
                rx_mod += tread_amp * math.sin(ang * 12.0)
            x = ca * rx_mod
            y = ymid + sa * ry
            # Subtle instep lace tongue ridge along front center (-Y, sa < -0.5) on mid-upper rings
            if 5 <= iz <= 8 and sa < -0.45:
                tongue = ((-sa - 0.45) / 0.55) ** 1.5
                y -= 0.75 * tongue
            # Heel arch notch on sole rings between heel and forefoot
            if 1 <= iz <= 2 and -0.15 < sa < 0.45:
                rx_mod *= 0.90
                x = ca * rx_mod
            # Authentic worn leather folds across ankle & shaft
            if 4 <= iz <= 8:
                x += math.sin(ang * 3.0 + iz * 1.35) * 0.24
                y += math.cos(ang * 2.0 + iz * 1.05) * 0.20
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    c_bot = bm.verts.new((0.0, -5.8, 0.0))
    c_top = bm.verts.new((0.0,  0.0, 13.8))
    for ia in range(n_ang):
        ib = (ia + 1) % n_ang
        bm.faces.new((c_bot, rings[0][ib], rings[0][ia]))
        bm.faces.new((c_top, rings[-1][ia], rings[-1][ib]))
    for ir in range(len(rings) - 1):
        r0, r1 = rings[ir], rings[ir + 1]
        for ia in range(n_ang):
            ib = (ia + 1) % n_ang
            bm.faces.new((r0[ia], r0[ib], r1[ib], r1[ia]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.smooth = True
        f.material_index = 5
        for lp in f.loops:
            co = lp.vert.co
            ang = math.atan2(co.y + 4.0, co.x)
            lp[uv].uv = ((ang / math.tau + 0.5) * 1.4, max(0.0, min(1.0, co.z / 18.0)))
    fill_default_vc(bm, (0.85, 0.85, 0.85, 1.0))
    return bm


def build_graft_collar_bmesh(origin: Vector, out_dir: Vector, radius_cm: float, rng: random.Random) -> bmesh.types.BMesh:
    """Tight dark necrotic sinew collar hugging limb insertion with 2 tiny dark sapphire spurs."""
    bm = bmesh.new()
    n_ang = 14
    n_len = 4
    rings = []
    for il in range(n_len):
        t = il / (n_len - 1)
        z = -4.5 + t * 10.5
        r_base = radius_cm * (1.24 - 0.34 * smoothstep(0.0, 1.0, t))
        ring = []
        for ia in range(n_ang):
            ang = math.tau * ia / n_ang
            wob = 1.0 + 0.14 * math.sin(ang * 3.0 + t * 4.2) + 0.08 * math.cos(ang * 5.0)
            r = r_base * wob
            ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        rings.append(ring)

    cb = bm.verts.new((0.0, 0.0, -5.0))
    ct = bm.verts.new((0.0, 0.0, 5.8))
    for ia in range(n_ang):
        ib = (ia + 1) % n_ang
        bm.faces.new((cb, rings[0][ib], rings[0][ia]))
        bm.faces.new((ct, rings[-1][ia], rings[-1][ib]))
    for il in range(n_len - 1):
        r0, r1 = rings[il], rings[il + 1]
        for ia in range(n_ang):
            ib = (ia + 1) % n_ang
            bm.faces.new((r0[ia], r0[ib], r1[ib], r1[ia]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.smooth = True
        f.material_index = 6
        for lp in f.loops:
            co = lp.vert.co
            ang = math.atan2(co.y, co.x)
            lp[uv].uv = ((ang / math.tau + 0.5) * 2.0, (co.z + 5.0) / 11.0)
    fill_default_vc(bm, (0.65, 0.65, 0.65, 1.0))

    for k in range(2):
        ang = k * math.pi + rng.uniform(-0.5, 0.5)
        b_p = Vector((radius_cm * 0.94 * math.cos(ang), radius_cm * 0.94 * math.sin(ang), rng.uniform(-1.0, 1.5)))
        b_d = Vector((0.62 * math.cos(ang), 0.62 * math.sin(ang), 0.78)).normalized()
        add_chunky_sapphire_block_cm(
            bm, b_p, b_d,
            radius_cm=rng.uniform(1.4, 2.1),
            length_cm=rng.uniform(5.2, 8.2),
            seed_val=rng.uniform(0.2, 0.85),
            ao_base=0.30, rng=rng,
            crown_flatness=0.50,
            bevel_width_cm=0.18,
            add_shoulder_bud=False,
            mat_idx=1,
        )

    q_rot = Vector((0.0, 0.0, 1.0)).rotation_difference(out_dir.normalized())
    bmesh.ops.transform(bm, matrix=Matrix.Translation(origin) @ q_rot.to_matrix().to_4x4(), verts=bm.verts)
    return bm


def extract_miner_part_bmesh(src_obj: bpy.types.Object, bone_names: set[str], min_weight: float = 0.34, z_min: float = -999.0):
    vg_idx_set = {src_obj.vertex_groups[b].index for b in bone_names if b in src_obj.vertex_groups}
    mesh = src_obj.data
    keep_v = set()
    for v in mesh.vertices:
        if v.co.z < z_min:
            continue
        wsum = sum(g.weight for g in v.groups if g.group in vg_idx_set)
        if wsum >= min_weight:
            keep_v.add(v.index)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    del_faces = [f for f in bm.faces if sum(1 for v in f.verts if v.index in keep_v) < 2]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    visited = set()
    islands = []
    for v in bm.verts:
        if v in visited:
            continue
        comp, stack = [], [v]
        visited.add(v)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb not in visited:
                    visited.add(nb)
                    stack.append(nb)
        islands.append(comp)
    if len(islands) > 1:
        islands.sort(key=len, reverse=True)
        drop_v = [v for isl in islands[1:] if len(isl) < 60 for v in isl]
        if drop_v:
            bmesh.ops.delete(bm, geom=drop_v, context="VERTS")

    seal_all_boundary_loops(bm)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    for f in bm.faces:
        f.smooth = True
        f.material_index = f.material_index + 2
    fill_default_vc(bm, (1.0, 1.0, 1.0, 1.0))
    return bm


def _orthonormal_frame(axis_y: Vector, hint_z: Vector) -> Matrix:
    """Builds a right-handed 3x3 orthonormal basis (X, Y, Z) with column Y=axis_y and Z aligned to hint_z."""
    y = axis_y.normalized()
    z = hint_z - y * hint_z.dot(y)
    if z.length < 1e-4:
        alt = Vector((0.0, 0.0, 1.0)) if abs(y.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        z = alt - y * alt.dot(y)
    z.normalize()
    x = y.cross(z).normalized()
    z = x.cross(y).normalized()
    return Matrix((
        (x.x, y.x, z.x),
        (x.y, y.y, z.y),
        (x.z, y.z, z.z),
    ))


def smoothstep_bi(e0: float, e1: float, x: float) -> float:
    """Bidirectional smoothstep supporting BOTH ascending (e0 < e1) and descending (e0 > e1) ranges."""
    if abs(e1 - e0) < 1e-6:
        return 0.0 if x < e0 else 1.0
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def articulate_fk_limb(
    bm: bmesh.types.BMesh,
    src_p0: Vector, src_p1: Vector, src_p2: Vector, src_end_dir: Vector,
    dst_p0: Vector, dst_p1: Vector, dst_p2: Vector, dst_end_dir: Vector,
    thick_scale: float = 1.0,
    is_arm: bool = True,
    palm_in_hint: Vector | None = None,
    finger_curl: float = 0.0,
    ground_arch: float = 0.0,
    tuck_root_cm: float = 9.5,
    foot_z_boost: float = 1.0,
):
    """V10.0 Volume-Preserving SLERP-Jointed Anatomical Limb Retargeter:
       - Uses orthonormal bend-plane frames + exact quaternion SLERP around elbow/knee & wrist/ankle so
         cross-sections NEVER pinch, flatten, or S-kink across sharp 60-90 deg bends!
       - Preserves full 3D sculpted bare foot arch & toe volume (zero pancake crushing!).
       - Uses bidirectional smoothstep for proximal root cloth tucking!
    """
    su = src_p1 - src_p0
    sl = src_p2 - src_p1
    len_su, len_sl = max(1e-4, su.length), max(1e-4, sl.length)
    dir_su, dir_sl = su / len_su, sl / len_sl

    du = dst_p1 - dst_p0
    dl = dst_p2 - dst_p1
    len_du, len_dl = max(1e-4, du.length), max(1e-4, dl.length)
    dir_du, dir_dl = du / len_du, dl / len_dl

    scale_u = len_du / len_su
    scale_l = len_dl / len_sl

    dst_end_n = dst_end_dir.normalized()
    src_end_n = src_end_dir.normalized()

    dst_bend = dst_p1 - 0.5 * (dst_p0 + dst_p2)
    if dst_bend.length < 1e-3:
        dst_bend = Vector((0.0, 0.0, 1.0)) if is_arm else dst_end_n
    dst_bend.normalize()

    if is_arm:
        src_bend = src_p1 - 0.5 * (src_p0 + src_p2)
        if src_bend.length < 1e-3:
            src_bend = Vector((0.0, 1.0, 0.0))
        src_bend.normalize()
        is_left_src = (src_p0.x >= 0.0)
        src_palm_in = Vector((-0.52 if is_left_src else 0.52, -0.35, -0.78)).normalized()

        m_su = _orthonormal_frame(dir_su, src_bend)
        m_du = _orthonormal_frame(dir_du, dst_bend)
        m_u = m_du @ m_su.transposed()

        if ground_arch > 1e-3:
            dst_forearm_back = -dst_end_n
        elif palm_in_hint is not None:
            dst_forearm_back = -palm_in_hint.normalized()
        else:
            dst_forearm_back = dst_bend
        m_sl = _orthonormal_frame(dir_sl, src_bend)
        m_dl = _orthonormal_frame(dir_dl, dst_forearm_back)
        m_l = m_dl @ m_sl.transposed()

        dst_palm_in = palm_in_hint.normalized() if palm_in_hint is not None else (-dst_bend)
        m_sh = _orthonormal_frame(src_end_n, src_palm_in)
        m_dh = _orthonormal_frame(dst_end_n, dst_palm_in)
        m_h = m_dh @ m_sh.transposed()
    else:
        src_knee_front = Vector((0.0, -1.0, 0.0))
        dst_leg_front = (dst_bend * 0.72 + Vector((dst_end_n.x, dst_end_n.y, 0.0)).normalized() * 0.28).normalized()

        m_su = _orthonormal_frame(dir_su, src_knee_front)
        m_du = _orthonormal_frame(dir_du, dst_leg_front)
        m_u = m_du @ m_su.transposed()

        m_sl = _orthonormal_frame(dir_sl, src_knee_front)
        m_dl = _orthonormal_frame(dir_dl, dst_leg_front)
        m_l = m_dl @ m_sl.transposed()

        src_foot_h = Vector((src_end_n.x, src_end_n.y, 0.0))
        src_foot_h = src_foot_h.normalized() if src_foot_h.length > 1e-4 else Vector((0.0, -1.0, 0.0))
        dst_foot_h = Vector((dst_end_n.x, dst_end_n.y, 0.0))
        dst_foot_h = dst_foot_h.normalized() if dst_foot_h.length > 1e-4 else dst_end_n
        m_sh = _orthonormal_frame(src_foot_h, Vector((0.0, 0.0, 1.0)))
        m_dh = _orthonormal_frame(dst_foot_h, Vector((0.0, 0.0, 1.0)))
        m_h = m_dh @ m_sh.transposed()
        dst_palm_in = Vector((0.0, 0.0, -1.0))

    q_u = m_u.to_quaternion()
    q_l = m_l.to_quaternion()
    q_h = m_h.to_quaternion()
    if q_u.dot(q_l) < 0.0:
        q_l = -q_l
    if q_l.dot(q_h) < 0.0:
        q_h = -q_h

    curl_dir = dst_palm_in - dst_end_n * dst_palm_in.dot(dst_end_n)
    if curl_dir.length < 1e-4:
        curl_dir = Vector((0.0, 0.0, -1.0))
    curl_dir.normalize()

    WRIST_LO = 0.84 if is_arm else 0.82
    WRIST_HI = 1.03 if is_arm else 1.02
    KNEE_LO = 0.80
    KNEE_HI = 1.12

    for v in bm.verts:
        p = v.co.copy()
        rel_u = p - src_p0
        tu = rel_u.dot(dir_su) / len_su
        rel_l = p - src_p1
        tl = rel_l.dot(dir_sl) / len_sl
        rel_h = p - src_p2

        if tu < KNEE_LO and tl < 0.15:
            u_ax = dir_su * (tu * len_su)
            u_rad = rel_u - u_ax
            if tu < 0.16:
                tuck = smoothstep_bi(0.16, -0.06, tu)
                r_len = u_rad.length
                max_r = tuck_root_cm * (1.0 - 0.30 * tuck)
                if r_len > max_r and r_len > 1e-4:
                    u_rad = u_rad * ((max_r / r_len) * tuck + (1.0 - tuck))
            v.co = dst_p0 + (m_u @ (u_ax * scale_u + u_rad * thick_scale))
            continue

        if tl < 0.22:
            w_kl = smoothstep_bi(KNEE_LO, KNEE_HI, tu)
            ax_dir = (dir_su * (1.0 - w_kl) + dir_sl * w_kl).normalized()
            k_ax = ax_dir * rel_l.dot(ax_dir)
            k_rad = rel_l - k_ax
            sc_ax = scale_u * (1.0 - w_kl) + scale_l * w_kl
            q_kl = q_u.slerp(q_l, w_kl)
            v.co = dst_p1 + (q_kl @ (k_ax * sc_ax + k_rad * thick_scale))
            continue

        if tl < WRIST_LO:
            l_ax = dir_sl * (tl * len_sl)
            l_rad = rel_l - l_ax
            v.co = dst_p1 + (m_l @ (l_ax * scale_l + l_rad * thick_scale))
            continue

        w_wh = smoothstep_bi(WRIST_LO, WRIST_HI, tl)
        h_ax = dir_sl * rel_h.dot(dir_sl)
        h_rad = rel_h - h_ax
        sc_ax = scale_l * (1.0 - w_wh) + thick_scale * w_wh
        rel_scaled = h_ax * sc_ax + h_rad * thick_scale
        q_wh = q_l.slerp(q_h, w_wh)
        p_out = dst_p2 + (q_wh @ rel_scaled)

        if (not is_arm) and foot_z_boost > 1.001 and w_wh > 0.2:
            sole_ref = dst_p2.z - 13.8 * thick_scale
            h_above = p_out.z - sole_ref
            if 0.6 < h_above < 9.0:
                boost_w = smoothstep_bi(0.6, 2.2, h_above) * smoothstep_bi(9.0, 5.0, h_above) * w_wh
                p_out.z += (foot_z_boost - 1.0) * h_above * boost_w

        if is_arm and (finger_curl > 1e-3 or ground_arch > 1e-3) and w_wh > 0.5:
            dh = p_out - dst_p2
            s_along = dh.dot(dst_end_n)
            if s_along > 4.5:
                if ground_arch > 1e-3:
                    arch_bump = math.sin(clamp((s_along - 4.5) / 11.0, 0.0, 1.0) * math.pi)
                    p_out -= curl_dir * (ground_arch * 1.4 * arch_bump * w_wh)
                if finger_curl > 1e-3 and s_along > 7.2:
                    f_t = clamp((s_along - 7.2) / 10.0, 0.0, 1.25)
                    ang_c = finger_curl * 1.10 * (f_t ** 1.35) * w_wh
                    pivot = dst_p2 + dst_end_n * 7.2
                    d_kn = p_out - pivot
                    s_k = d_kn.dot(dst_end_n)
                    c_k = d_kn.dot(curl_dir)
                    side_k = d_kn - dst_end_n * s_k - curl_dir * c_k
                    ca, sa = math.cos(ang_c), math.sin(ang_c)
                    p_out = pivot + side_k + dst_end_n * (s_k * ca - c_k * sa) + curl_dir * (s_k * sa + c_k * ca)

        v.co = p_out

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _point_to_seg_dist_and_t(co: Vector, a: Vector, b: Vector) -> tuple[float, float]:
    ab = b - a
    len2 = ab.length_squared
    if len2 < 1e-6:
        return (co - a).length, 0.0
    t_raw = (co - a).dot(ab) / len2
    t_cl = clamp(t_raw, 0.0, 1.0)
    closest = a + ab * t_cl
    return (co - closest).length, t_raw


def compute_limb_weights(co: Vector, p0: Vector, p1: Vector, p2: Vector, b0: str, b1: str, b2: str,
                         rigid_end_radius: float = 0.0, end_dir: Vector | None = None):
    """Segment-distance skinning weights (100% artifact-free on bent elbows/knees AND silky-smooth zero-pinch wrists!)."""
    d_u, tu = _point_to_seg_dist_and_t(co, p0, p1)
    d_l, tl = _point_to_seg_dist_and_t(co, p1, p2)

    # Smooth anatomical wrist/ankle blend when end_dir is provided (eliminates hard spherical cutoff cliff up the forearm!)
    # Require tl >= 0.80 so outer knee/calf torn-trouser vertices NEVER get mis-assigned to the Foot/Hand bone!
    if end_dir is not None:
        s_end = (co - p2).dot(end_dir.normalized())
        # Everything past the palm heel / ankle front (tl >= 0.80 and s_end >= 2.2 cm) is strictly 100% rigid hand/foot (b2)
        if tl >= 0.80 and s_end >= 2.2 and d_l < d_u + 4.0:
            return [(b2, 1.0)]
    elif rigid_end_radius > 0.0 and (co - p2).length <= rigid_end_radius:
        return [(b2, 1.0)]

    # First resolve upper-limb (b0) vs lower-limb (b1) by true 3D distance to each bone segment!
    diff_ul = d_u - d_l  # negative => closer to upper (b0); positive => closer to lower (b1)
    if diff_ul <= -3.5:
        return [(b0, 1.0)]
    if diff_ul < 3.5:
        w1 = smoothstep(-3.5, 3.5, diff_ul)
        return [(b0, 1.0 - w1), (b1, w1)]

    # Clearly on the lower segment (b1 -> b2 smooth anatomical wrist/ankle transition!)
    if end_dir is not None:
        s_end = (co - p2).dot(end_dir.normalized())
        # Smooth ~5.5cm wrist hinge centered right at wrist joint p2 (tl in [0.82, 1.00] blended with s_end in [-2.2, 2.2])
        w_tl = smoothstep(0.82, 1.02, tl)
        w_se = smoothstep(-2.4, 2.2, s_end)
        t = clamp(max(w_tl * 0.85, w_se) if tl > 0.78 else 0.0, 0.0, 1.0)
        if t <= 1e-4:
            return [(b1, 1.0)]
        if t >= 0.9999:
            return [(b2, 1.0)]
        return [(b1, 1.0 - t), (b2, t)]

    if tl < 0.76:
        return [(b1, 1.0)]
    elif tl < 1.02:
        t = smoothstep(0.76, 1.02, tl)
        return [(b1, 1.0 - t), (b2, t)]
    else:
        return [(b2, 1.0)]


# ---------------------------------------------------------------------------
# 4. Main Assembly + 50-Bone Rig + Export + QA Renders
# ---------------------------------------------------------------------------
def build_spider_master():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01

    rng = random.Random(202612073)
    generate_all_textures()
    mats = setup_materials()

    miner_src  = append_objects_from_blend(MINER_BLEND, ["SK_MinerZombie_Base"])["SK_MinerZombie_Base"]
    helmet_src = append_objects_from_blend(PROPS_BLEND, ["SM_MinerHelmet"])["SM_MinerHelmet"]

    SRC_L_ARM = (Vector(( 18.8,  9.5, 137.5)), Vector(( 31.4,  6.4, 119.0)), Vector(( 47.02, -8.56, 100.59)))
    SRC_R_ARM = (Vector((-18.8,  9.5, 137.5)), Vector((-31.4,  6.4, 119.0)), Vector((-48.01, -9.43,  99.26)))
    SRC_L_HAND_DIR = (Vector((54.12, -15.98, 93.95)) - SRC_L_ARM[2]).normalized()
    SRC_R_HAND_DIR = (Vector((-54.86, -16.79, 92.29)) - SRC_R_ARM[2]).normalized()

    SRC_L_LEG = (Vector(( 10.6,  7.8,  87.5)), Vector(( 12.7,  8.3,  51.1)), Vector(( 13.4,  12.4,  13.5)))
    SRC_R_LEG = (Vector((-10.6,  7.8,  87.5)), Vector((-12.7,  8.3,  51.1)), Vector((-13.4,  12.4,  13.5)))
    SRC_L_FOOT_DIR = (Vector((18.0, -5.5, 3.1)) - SRC_L_LEG[2]).normalized()
    SRC_R_FOOT_DIR = (Vector((-18.0, -5.5, 3.1)) - SRC_R_LEG[2]).normalized()
    SRC_HEAD  = Vector((0.01, 3.52, 163.5))

    L_ARM_BONES = {"LeftArm", "LeftForeArm", "LeftHand",
                   "LeftHandIndex1", "LeftHandIndex2", "LeftHandIndex3",
                   "LeftHandMiddle1", "LeftHandMiddle2", "LeftHandMiddle3",
                   "LeftHandRing1", "LeftHandRing2", "LeftHandRing3",
                   "LeftHandPinky1", "LeftHandPinky2", "LeftHandPinky3",
                   "LeftHandThumb1", "LeftHandThumb2", "LeftHandThumb3"}
    R_ARM_BONES = {b.replace("Left", "Right") for b in L_ARM_BONES}
    L_LEG_BONES = {"LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase"}
    R_LEG_BONES = {"RightUpLeg", "RightLeg", "RightFoot", "RightToeBase"}
    HEAD_BONES  = {"Head", "head_end", "headfront", "neck"}

    tmpl_l_arm      = extract_miner_part_bmesh(miner_src, L_ARM_BONES, 0.36)
    tmpl_r_arm      = extract_miner_part_bmesh(miner_src, R_ARM_BONES, 0.36)
    tmpl_l_leg_bare = extract_miner_part_bmesh(miner_src, L_LEG_BONES, 0.36)
    tmpl_r_leg_bare = extract_miner_part_bmesh(miner_src, R_LEG_BONES, 0.36)
    # Cut trouser legs lower (z_min=10.6) so ragged pant hems tuck cleanly INSIDE the rugged boot collar (ZERO black ring gap!)
    tmpl_l_leg_cut  = extract_miner_part_bmesh(miner_src, L_LEG_BONES, 0.36, z_min=10.6)
    tmpl_r_leg_cut  = extract_miner_part_bmesh(miner_src, R_LEG_BONES, 0.36, z_min=10.6)
    tmpl_head       = extract_miner_part_bmesh(miner_src, HEAD_BONES,  0.34, z_min=153.6)
    bpy.data.objects.remove(miner_src, do_unlink=True)

    # V7 Chiseled 4K basalt rock core + High-Poly Sculpted Fractured Raw Sapphire Crystal Shell (w/ 50-blade Back Geodes!)
    rock_parts, chunk_centers = build_rock_core_v3(rng)
    crystal_parts, bm_cry_hp = build_crystal_shell_v7(rng)

    # Build temporary BVH trees of the sculpted basalt rock & full carapace shell so V8 helmet & clutching arms
    # conform tightly to real rock/crystal surfaces with ZERO floating and ZERO blind clipping!
    from mathutils.bvhtree import BVHTree
    bm_rock_bvh = bmesh.new()
    for _, bm_r in rock_parts:
        vm = {v: bm_rock_bvh.verts.new(v.co) for v in bm_r.verts}
        for f in bm_r.faces:
            try:
                bm_rock_bvh.faces.new([vm[v] for v in f.verts])
            except ValueError:
                pass
    bvh_rock = BVHTree.FromBMesh(bm_rock_bvh)

    bm_shell_bvh = bm_rock_bvh.copy()
    for _, bm_c in crystal_parts:
        vm = {v: bm_shell_bvh.verts.new(v.co) for v in bm_c.verts}
        for f in bm_c.faces:
            try:
                bm_shell_bvh.faces.new([vm[v] for v in f.verts])
            except ValueError:
                pass
    bvh_shell = BVHTree.FromBMesh(bm_shell_bvh)

    def snap_to_shell(pt: Vector, offset_cm: float = 2.4) -> tuple[Vector, Vector]:
        """Projects a point cleanly onto the outer carapace surface + outward normal offset."""
        loc, nrm, _, _ = bvh_shell.find_nearest(pt)
        if loc is None:
            return pt.copy(), (pt - Vector((0.0, 0.0, 96.0))).normalized()
        out_n = nrm.normalized()
        # Ensure normal faces outward away from torso core
        if out_n.dot(loc - Vector((0.0, 0.0, 96.0))) < 0.0:
            out_n = -out_n
        return loc + out_n * offset_cm, out_n

    weighted_parts = []
    for bname, bm in rock_parts:
        weighted_parts.append((bm, lambda co, bn=bname: [(bn, 1.0)]))
    for bname, bm in crystal_parts:
        weighted_parts.append((bm, lambda co, bn=bname: [(bn, 1.0)]))

    # V8 Relocated Dented Iron Miner Helmet: REMOVED from front face/chest -> half-crushed deeply into the
    # rear-right basalt rock plate (ClusterChunk_06)! 100% clean front silhouette, rich Side & Back storytelling!
    sol = helmet_src.modifiers.new("Solid", "SOLIDIFY")
    sol.thickness = 0.006
    bpy.context.view_layer.objects.active = helmet_src
    bpy.ops.object.modifier_apply(modifier="Solid")
    bm_helm = bmesh.new()
    bm_helm.from_mesh(helmet_src.data)
    bpy.data.objects.remove(helmet_src, do_unlink=True)
    # Query exact rear-right basalt plate surface (-X, +Y, Z=82) so helmet sinks naturally ~4.5cm into rock!
    helm_probe = Vector((-24.0, 56.0, 82.0))
    h_loc, h_nrm, _, _ = bvh_rock.find_nearest(helm_probe)
    if h_loc is None:
        h_loc, h_nrm = Vector((-22.0, 44.0, 82.0)), Vector((-0.45, 0.86, 0.22)).normalized()
    else:
        h_nrm = h_nrm.normalized()
        if h_nrm.dot(h_loc - Vector((0.0, 0.0, 96.0))) < 0.0:
            h_nrm = -h_nrm
    # Orient helmet RIGHT-SIDE UP with dome crown angled upward-backward and headlamp/brim protruding cleanly from basalt cleft!
    helm_up = (h_nrm * 0.56 + Vector((0.0, 0.0, 0.83))).normalized()
    q_h_align = Vector((0.0, 0.0, 1.0)).rotation_difference(helm_up)
    helm_center = h_loc - h_nrm * 3.6 + Vector((0.0, 0.0, 1.5))
    helm_tf = (
        Matrix.Translation(helm_center)
        @ q_h_align.to_matrix().to_4x4()
        @ Euler((math.radians(-12.0), math.radians(16.0), math.radians(148.0)), "XYZ").to_matrix().to_4x4()
        @ Matrix.Scale(98.0, 4)
    )
    bmesh.ops.transform(bm_helm, matrix=helm_tf, verts=bm_helm.verts)
    dent_pt = helm_center + helm_up * 7.8 + Vector((-3.0, 3.0, 2.0))
    for v in bm_helm.verts:
        d = (v.co - dent_pt).length
        if d < 9.0:
            v.co -= helm_up * smoothstep(9.0, 0.0, d) * 3.4
    seal_all_boundary_loops(bm_helm)
    for f in bm_helm.faces:
        f.smooth = True
        f.material_index = 8
    fill_default_vc(bm_helm, (0.68, 0.68, 0.68, 1.0))
    # Bound to ClusterChunk_06 so on DeathShatter the embedded helmet bursts out together with its host boulder!
    weighted_parts.append((bm_helm, lambda co: [("ClusterChunk_06", 1.0)]))

    # Embedded Half-Crystallized Miner Head nestled deeply INTO the basalt brow & lower chin rock cradle (clean forehead/eyebrow clearance!)
    head_pos = Vector((3.5, -37.2, 65.8))
    bm_head = tmpl_head.copy()
    # Sculpt lower neck & torn collar cleanly backward (+Y) and narrower so throat merges organically INTO the basalt rock (ZERO floating neck triangles!)
    for v in bm_head.verts:
        rel = v.co - SRC_HEAD
        if rel.z < -4.8:
            t_neck = smoothstep(-4.8, -9.8, rel.z)
            # Tuck throat back into rock core (+Y) and gently narrow any flared shirt-collar skirt
            v.co.y += t_neck * 8.2
            v.co.x = SRC_HEAD.x + (v.co.x - SRC_HEAD.x) * (1.0 - 0.32 * t_neck)
            v.co.z += t_neck * 1.8
    bmesh.ops.recalc_face_normals(bm_head, faces=bm_head.faces)

    head_rot = Euler((math.radians(5.0), math.radians(-5.0), math.radians(-4.0)), "XYZ").to_matrix().to_4x4()
    head_scale = 1.08
    head_tf = Matrix.Translation(head_pos) @ head_rot @ Matrix.Scale(head_scale, 4) @ Matrix.Translation(-SRC_HEAD)
    bmesh.ops.transform(bm_head, matrix=head_tf, verts=bm_head.verts)

    # Small blue crystal clusters bursting cleanly out of temple & side jawline + bruised flesh-rupture exit blisters!
    bm_head_seams = bmesh.new()
    for off, dvec, rad, ln in [
        (( 6.6, -2.0,  5.6), ( 0.72, -0.32,  0.62), 2.1, 10.5),
        (( 7.4, -2.6,  0.6), ( 0.84, -0.40,  0.36), 1.7,  8.5),
        (( 5.8, -2.4, -3.4), ( 0.78, -0.45, -0.42), 1.4,  6.8),
        ((-5.4, -2.8,  5.2), (-0.64, -0.46,  0.62), 1.6,  8.2),
    ]:
        shard_base = head_pos + Vector(off)
        shard_dir  = Vector(dvec).normalized()
        add_chunky_sapphire_block_cm(
            bm_head, shard_base, shard_dir, rad, ln,
            seed_val=rng.uniform(0.3, 0.9), ao_base=0.38, rng=rng,
            crown_flatness=0.45, bevel_width_cm=0.16, add_shoulder_bud=False, mat_idx=1,
        )
        # Organic bruised necrotic exit blister hugging the crystal base on the zombie's skin
        ret_b = bmesh.ops.create_icosphere(bm_head_seams, subdivisions=2, radius=rad * 1.15)
        q_b = Vector((0.0, 0.0, 1.0)).rotation_difference(shard_dir)
        for vb in ret_b["verts"]:
            p = vb.co.copy()
            wob = 1.0 + 0.15 * math.sin(p.x * 3.2 + p.y * 2.7) + 0.10 * math.cos(p.z * 4.1)
            p.x *= wob; p.y *= wob; p.z *= 0.65
            vb.co = shard_base + shard_dir * 0.35 + (q_b @ p)
    for f in bm_head_seams.faces:
        f.smooth = True
        f.material_index = 6
    ensure_box_uv(bm_head_seams, 0.05)
    fill_default_vc(bm_head_seams, (0.62, 0.62, 0.62, 1.0))

    # Exact socket-measured recessed cold-blue eyes
    bm_eyes = bmesh.new()
    for ex in (-3.05, 3.05):
        ret = bmesh.ops.create_icosphere(bm_eyes, subdivisions=2, radius=1.02)
        eye_local = Vector((ex, -6.55, 3.05))
        eye_world = head_pos + (head_rot.to_3x3() @ (eye_local * head_scale))
        bmesh.ops.transform(bm_eyes, matrix=Matrix.Translation(eye_world), verts=ret["verts"])
    for f in bm_eyes.faces:
        f.smooth = True
        f.material_index = 7
    ensure_box_uv(bm_eyes, 0.05)
    fill_default_vc(bm_eyes, (1.0, 1.0, 1.0, 1.0))

    # Tight Organic Head-to-Rock Fusion Transition (ZERO flared cylinder rims or flat cut caps!):
    # Smoothly sculpted rounded necrotic rock-flesh roots hugging ONLY the rear skull & tight throat-to-basalt seam!
    bm_head_fusion = bmesh.new()
    for f_off, f_rad, f_scale in [
        (( 0.0, 5.2,  1.2), 1.0, (9.6, 7.2, 9.8)),   # Rear skull & ear-back anchor into rock cavity
        (( 0.0, 1.4, -8.2), 1.0, (6.4, 5.8, 4.6)),   # Snug organic throat base plunging directly into chin basalt stone
        ((-5.2, 2.8, -5.8), 1.0, (5.2, 5.4, 5.0)),   # Right-jaw-to-rock necrotic sinew bridge
        (( 5.2, 2.8, -5.8), 1.0, (5.2, 5.4, 5.0)),   # Left-jaw-to-rock necrotic sinew bridge
    ]:
        ret_f = bmesh.ops.create_icosphere(bm_head_fusion, subdivisions=3, radius=f_rad)
        c_loc = head_pos + Vector(f_off)
        for vf in ret_f["verts"]:
            p = vf.co.copy()
            wob = 1.0 + 0.14 * math.sin(p.x * 4.5 + p.z * 3.8) + 0.10 * math.cos(p.y * 5.2 - p.x * 3.1)
            vf.co = Vector((p.x * f_scale[0] * wob, p.y * f_scale[1] * wob, p.z * f_scale[2] * wob)) + c_loc
    bmesh.ops.recalc_face_normals(bm_head_fusion, faces=bm_head_fusion.faces)
    for f in bm_head_fusion.faces:
        f.smooth = True
        f.material_index = 6
    ensure_box_uv(bm_head_fusion, 0.045)
    fill_default_vc(bm_head_fusion, (0.52, 0.52, 0.52, 1.0))

    weighted_parts.append((bm_head, lambda co: [("Head", 1.0)]))
    weighted_parts.append((bm_head_seams, lambda co: [("Head", 1.0)]))
    weighted_parts.append((bm_eyes, lambda co: [("Head", 1.0)]))
    weighted_parts.append((bm_head_fusion, lambda co: [("Body_Core", 0.72), ("Head", 0.28)]))

    # -----------------------------------------------------------------------
    # V8 Organic Asymmetrical Heavy Limb, Predatory Throwing Arm & BVH-Snapped Clutching Arm Layout
    # -----------------------------------------------------------------------
    support_specs = [
        # (prefix, side, kind, hip_pos, knee_pos, foot_pos, end_fwd_dir, thick)
        # V12.0 Mid-Range Arched Spider Bind Pose (93-102 deg rest bend -> <= +-38 deg LBS delta, ZERO elbow/knee twist!)
        ("Leg_L1", "L", "arm",  ( 21.0, -23.0, 61.0), ( 49.0, -45.0, 58.0), ( 46.0, -58.0,  5.4), ( 0.18, -0.98,  0.00), 1.12),
        ("Leg_L2", "L", "boot", ( 29.0, -10.0, 59.5), ( 64.0, -26.0, 62.0), ( 70.0, -31.0, 12.6), ( 0.56, -0.83,  0.00), 1.06),
        ("Leg_L3", "L", "bare", ( 28.0,  11.0, 58.5), ( 67.0,  15.0, 62.5), ( 73.0,  14.0, 13.8), ( 0.94, -0.34,  0.00), 1.08),
        ("Leg_L4", "L", "boot", ( 21.0,  26.0, 58.0), ( 51.0,  52.0, 61.5), ( 55.0,  60.0, 12.6), ( 0.64,  0.77,  0.00), 1.06),

        ("Leg_R1", "R", "arm",  (-22.5, -21.0, 60.0), (-50.5, -42.5, 57.0), (-47.5, -55.0,  5.4), (-0.22, -0.97,  0.00), 1.12),
        ("Leg_R2", "R", "boot", (-29.0,  -6.0, 59.0), (-64.5, -21.5, 61.5), (-70.5, -26.0, 12.6), (-0.60, -0.80,  0.00), 1.06),
        ("Leg_R3", "R", "bare", (-28.0,  15.0, 59.0), (-66.0,  21.0, 62.5), (-72.0,  22.0, 13.8), (-0.93,  0.36,  0.00), 1.08),
        ("Leg_R4", "R", "boot", (-20.0,  28.0, 57.5), (-49.5,  54.0, 61.0), (-53.5,  62.0, 12.6), (-0.58,  0.81,  0.00), 1.06),
    ]

    throw_arm_specs = [
        ("ThrowArm_L", "L", ( 39.0,  -4.0,  90.0), ( 69.0,   5.0,  86.0), ( 67.0, -25.0,  76.0), (-0.24, -0.87, -0.43), (-0.82, -0.22, -0.52), 1.08, 0.72),
        ("ThrowArm_R", "R", (-39.0,  -5.0, 102.0), (-69.0,   5.0, 106.0), (-64.0, -26.0,  94.0), ( 0.28, -0.88, -0.38), ( 0.84, -0.22, -0.50), 1.10, 0.78),
    ]

    # V8 Asymmetrical BVH Surface-Conforming Clutching Arms (zero symmetry clones, zero floating hands, zero back pipe!)
    raw_clutch_specs = [
        # (prefix, side, sh, el_hint, hand_hint, hdir, thick)
        # 01: Upper-left crown arm gripping boldly over top-front-left basalt crest
        ("ClutchArm_01", "L", ( 16.0,  10.0, 132.0), ( 26.0, -10.0, 146.0), ( 15.0, -30.0, 134.0), (-0.42, -0.54, -0.73), 0.96),
        # 02: Asymmetrically lower/wider right shoulder-crest arm gripping upper-right crystal/rock bridge
        ("ClutchArm_02", "R", (-18.0,  12.0, 124.0), (-34.0,  -4.0, 134.0), (-24.0, -26.0, 122.0), ( 0.34, -0.52, -0.78), 0.96),
        # 03: Left-flank rock-hugging arm gripping mid-left rock ridge (tight to hull!)
        ("ClutchArm_03", "L", ( 34.0,  18.0, 106.0), ( 48.0,   4.0, 114.0), ( 40.0, -16.0, 106.0), (-0.32, -0.78, -0.54), 0.98),
        # 04: Back-center diagonal gripping arm draped flush onto the dark basalt back plate (no rear protrusion!)
        ("ClutchArm_04", "R", (-18.0,  28.0, 124.0), ( -4.0,  46.0, 132.0), ( 12.0,  44.0, 116.0), ( 0.68, -0.28, -0.68), 0.98),
    ]
    clutch_arm_specs = []
    for prefix, side, sp, ep_hint, hp_hint, hdir, thick in raw_clutch_specs:
        ep_snap, _      = snap_to_shell(Vector(ep_hint), offset_cm=4.2)
        hp_snap, h_outn = snap_to_shell(Vector(hp_hint), offset_cm=2.2)
        # Project hand forward direction tangentially along the shell surface so fingers hug the ridge!
        hd = Vector(hdir).normalized()
        hd_tan = hd - h_outn * hd.dot(h_outn)
        if hd_tan.length > 0.15:
            hd = (hd_tan.normalized() * 0.85 - h_outn * 0.52).normalized()
        clutch_arm_specs.append((prefix, side, sp, tuple(ep_snap), tuple(hp_snap), tuple(hd), tuple(-h_outn), thick))

    bm_rock_bvh.free()
    bm_shell_bvh.free()

    # Build 8 Supporting Limbs (exact Z=0.00 grounding, anatomical knee/ankle alignment, zero hollow boot gap!)
    for prefix, side, kind, hp, kp, fp, fwd, thick in support_specs:
        p0, p1, p2 = Vector(hp), Vector(kp), Vector(fp)
        fwd_v = Vector(fwd).normalized()
        b0, b1, b2 = f"{prefix}_Hip", f"{prefix}_Knee", f"{prefix}_Foot"

        if kind == "arm":
            bm_limb = (tmpl_l_arm if side == "L" else tmpl_r_arm).copy()
            s0, s1, s2 = SRC_L_ARM if side == "L" else SRC_R_ARM
            s_dir = SRC_L_HAND_DIR if side == "L" else SRC_R_HAND_DIR
            articulate_fk_limb(
                bm_limb, s0, s1, s2, s_dir, p0, p1, p2, fwd_v,
                thick_scale=thick, is_arm=True,
                palm_in_hint=Vector((0.0, 0.0, -1.0)),
                finger_curl=0.20, ground_arch=0.14, tuck_root_cm=8.5,
            )
            min_z = min(v.co.z for v in bm_limb.verts)
            dz = -min_z
            for v in bm_limb.verts:
                w_g = smoothstep_bi(28.0, 8.5, v.co.z)
                v.co.z += dz * w_g
            weighted_parts.append((
                bm_limb,
                lambda co, _p0=p0, _p1=p1, _p2=Vector((p2.x, p2.y, p2.z + dz)), _b0=b0, _b1=b1, _b2=b2, _ed=fwd_v: compute_limb_weights(co, _p0, _p1, _p2, _b0, _b1, _b2, rigid_end_radius=0.0, end_dir=_ed)
            ))
        elif kind == "bare":
            bm_limb = (tmpl_l_leg_bare if side == "L" else tmpl_r_leg_bare).copy()
            s0, s1, s2 = SRC_L_LEG if side == "L" else SRC_R_LEG
            s_dir = SRC_L_FOOT_DIR if side == "L" else SRC_R_FOOT_DIR
            articulate_fk_limb(
                bm_limb, s0, s1, s2, s_dir, p0, p1, p2, fwd_v,
                thick_scale=thick, is_arm=False, tuck_root_cm=11.0,
                foot_z_boost=1.16,
            )
            min_z = min(v.co.z for v in bm_limb.verts)
            dz = -min_z
            for v in bm_limb.verts:
                w_g = smoothstep_bi(34.0, 15.0, v.co.z)
                v.co.z += dz * w_g
            weighted_parts.append((
                bm_limb,
                lambda co, _p0=p0, _p1=p1, _p2=Vector((p2.x, p2.y, p2.z + dz)), _b0=b0, _b1=b1, _b2=b2, _ed=fwd_v: compute_limb_weights(co, _p0, _p1, _p2, _b0, _b1, _b2, rigid_end_radius=0.0, end_dir=_ed)
            ))
        else:
            bm_limb = (tmpl_l_leg_cut if side == "L" else tmpl_r_leg_cut).copy()
            s0, s1, s2 = SRC_L_LEG if side == "L" else SRC_R_LEG
            s_dir = SRC_L_FOOT_DIR if side == "L" else SRC_R_FOOT_DIR
            articulate_fk_limb(
                bm_limb, s0, s1, s2, s_dir, p0, p1, p2, fwd_v,
                thick_scale=thick, is_arm=False, tuck_root_cm=11.0,
            )
            for v in bm_limb.verts:
                if v.co.z < 17.5:
                    t_cuff = smoothstep_bi(17.5, 11.5, v.co.z)
                    v.co.x = p2.x + (v.co.x - p2.x) * (1.0 - 0.28 * t_cuff)
                    v.co.y = p2.y + (v.co.y - p2.y) * (1.0 - 0.28 * t_cuff)
                v.co.z = max(7.0, v.co.z)
            weighted_parts.append((
                bm_limb,
                lambda co, _p0=p0, _p1=p1, _p2=p2, _b0=b0, _b1=b1, _b2=b2: compute_limb_weights(co, _p0, _p1, _p2, _b0, _b1, _b2, rigid_end_radius=7.5)
            ))
            bm_boot = build_miner_boot_bmesh(rng)
            yaw = math.atan2(fwd_v.y, fwd_v.x) + math.pi * 0.5
            boot_tf = Matrix.Translation(Vector((p2.x, p2.y, 0.0))) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(1.04, 4)
            bmesh.ops.transform(bm_boot, matrix=boot_tf, verts=bm_boot.verts)
            weighted_parts.append((bm_boot, lambda co, _b2=b2: [(_b2, 1.0)]))

        collar_dir = (p1 - p0).normalized()
        bm_col = build_graft_collar_bmesh(p0 - collar_dir * 2.0, collar_dir, 7.6 if kind != "arm" else 7.4, rng)
        weighted_parts.append((bm_col, lambda co, _b0=b0: [("Body_Core", 0.65), (_b0, 0.35)]))

    # Build 2 Flanking Throwing Arms (coiled predatory posture + hooked fingers)
    for prefix, side, sp, ep, hp, fwd, palm_in, thick, curl in throw_arm_specs:
        p0, p1, p2 = Vector(sp), Vector(ep), Vector(hp)
        fwd_v = Vector(fwd).normalized()
        b0, b1, b2 = f"{prefix}_Shoulder", f"{prefix}_Elbow", f"{prefix}_Hand"
        bm_arm = (tmpl_l_arm if side == "L" else tmpl_r_arm).copy()
        s0, s1, s2 = SRC_L_ARM if side == "L" else SRC_R_ARM
        s_dir = SRC_L_HAND_DIR if side == "L" else SRC_R_HAND_DIR
        articulate_fk_limb(
            bm_arm, s0, s1, s2, s_dir, p0, p1, p2, fwd_v,
            thick_scale=thick, is_arm=True,
            palm_in_hint=Vector(palm_in),
            finger_curl=curl, ground_arch=0.0, tuck_root_cm=7.8,
        )
        weighted_parts.append((
            bm_arm,
            lambda co, _p0=p0, _p1=p1, _p2=p2, _b0=b0, _b1=b1, _b2=b2, _ed=fwd_v: compute_limb_weights(co, _p0, _p1, _p2, _b0, _b1, _b2, rigid_end_radius=0.0, end_dir=_ed)
        ))
        collar_dir = (p1 - p0).normalized()
        bm_col = build_graft_collar_bmesh(p0 - collar_dir * 2.2, collar_dir, 6.8, rng)
        weighted_parts.append((bm_col, lambda co, _b0=b0: [("Body_Core", 0.65), (_b0, 0.35)]))

    # Build 4 Surface Clutching Arms (BVH surface-snapped, palms pressed against rock/crystal, hooked fingers!)
    for prefix, side, sp, ep, hp, hdir, palm_in, thick in clutch_arm_specs:
        p0, p1, p2 = Vector(sp), Vector(ep), Vector(hp)
        b0, b1 = f"{prefix}_Upper", f"{prefix}_Lower"
        bm_arm = (tmpl_l_arm if side == "L" else tmpl_r_arm).copy()
        s0, s1, s2 = SRC_L_ARM if side == "L" else SRC_R_ARM
        s_dir = SRC_L_HAND_DIR if side == "L" else SRC_R_HAND_DIR
        articulate_fk_limb(
            bm_arm, s0, s1, s2, s_dir, p0, p1, p2, Vector(hdir).normalized(),
            thick_scale=thick, is_arm=True,
            palm_in_hint=Vector(palm_in),
            finger_curl=0.88, ground_arch=0.0, tuck_root_cm=7.2,
        )
        weighted_parts.append((
            bm_arm,
            lambda co, _p0=p0, _p1=p1, _p2=p2, _b0=b0, _b1=b1: compute_limb_weights(co, _p0, _p1, _p2, _b0, _b1, _b1, rigid_end_radius=11.0)
        ))
        collar_dir = (p1 - p0).normalized()
        bm_col = build_graft_collar_bmesh(p0 - collar_dir * 2.0, collar_dir, 5.4, rng)
        weighted_parts.append((bm_col, lambda co, _b0=b0: [("Body_Core", 0.70), (_b0, 0.30)]))

    for t in (tmpl_l_arm, tmpl_r_arm, tmpl_l_leg_bare, tmpl_r_leg_bare, tmpl_l_leg_cut, tmpl_r_leg_cut, tmpl_head):
        t.free()

    # Merge into single mesh preserving Dual UVs: UV0 ("UVMap") + UV1 ("UVDetail")!
    bm_all = bmesh.new()
    dst_uv0 = bm_all.loops.layers.uv.new("UVMap")
    dst_uv1 = bm_all.loops.layers.uv.new("UVDetail")
    dst_col = bm_all.loops.layers.color.new("Col")
    vert_weights = []

    for bm_part, w_fn in weighted_parts:
        src_uv0 = bm_part.loops.layers.uv.get("UVMap") or bm_part.loops.layers.uv.active
        src_uv1 = bm_part.loops.layers.uv.get("UVDetail") or src_uv0
        src_col = bm_part.loops.layers.color.get("Col")
        v_map = {}
        for v in bm_part.verts:
            nv = bm_all.verts.new(v.co)
            v_map[v] = nv
            vert_weights.append(w_fn(v.co))
        for f in bm_part.faces:
            try:
                nf = bm_all.faces.new([v_map[v] for v in f.verts])
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = f.material_index
            for ls, ld in zip(f.loops, nf.loops):
                if src_uv0:
                    ld[dst_uv0].uv = ls[src_uv0].uv
                if src_uv1:
                    ld[dst_uv1].uv = ls[src_uv1].uv
                ld[dst_col] = ls[src_col] if src_col else (1.0, 1.0, 1.0, 1.0)
        bm_part.free()

    ngons = [f for f in bm_all.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm_all, faces=ngons)
    bmesh.ops.recalc_face_normals(bm_all, faces=bm_all.faces)

    # V6.1 Exact 3D BVH Two-Way Rock <-> Crystal Proximity Bake!
    # - Crystal (mat_idx==1) VC.A = rock_clear (0.0 at/inside HostRock -> 1.0 at >=14cm away)
    #   Works identically on giant front spires AND small half-buried back fissure shards!
    # - HostRock (mat_idx==0) VC.A = crystal_prox (1.0 right at emerging crystal root -> 0.0 at >=13cm away)
    def bake_two_way_rock_crystal_proximity(bm_target: bmesh.types.BMesh, crystal_range_cm: float = 14.0, rock_range_cm: float = 13.0):
        from mathutils.bvhtree import BVHTree
        cl = bm_target.loops.layers.color.get("Col")
        if cl is None:
            return
        bm_r, bm_c = bmesh.new(), bmesh.new()
        rm, cm = {}, {}
        for f in bm_target.faces:
            if f.material_index == 0:
                vs = [rm.setdefault(v, bm_r.verts.new(v.co)) for v in f.verts]
                try:
                    bm_r.faces.new(vs)
                except ValueError:
                    pass
            elif f.material_index == 1:
                vs = [cm.setdefault(v, bm_c.verts.new(v.co)) for v in f.verts]
                try:
                    bm_c.faces.new(vs)
                except ValueError:
                    pass
        if not bm_r.faces or not bm_c.faces:
            bm_r.free()
            bm_c.free()
            return
        bvh_r = BVHTree.FromBMesh(bm_r)
        bvh_c = BVHTree.FromBMesh(bm_c)

        cry_clear_cache = {}
        rock_prox_cache = {}
        for f in bm_target.faces:
            if f.material_index == 1:
                for lp in f.loops:
                    v = lp.vert
                    rc = cry_clear_cache.get(v)
                    if rc is None:
                        loc, nrm, _, dist = bvh_r.find_nearest(v.co)
                        if loc is None:
                            rc = 1.0
                        else:
                            # Signed distance: negative when vertex lies inside the outward-facing host rock hull!
                            sdist = dist if (v.co - loc).dot(nrm) >= 0.0 else -dist
                            rc = smoothstep(-0.5, crystal_range_cm, sdist)
                        cry_clear_cache[v] = rc
                    old = lp[cl]
                    # Combine geometric rock clearance with existing cluster crevice AO
                    new_a = max(0.0, min(1.0, rc * (0.45 + 0.55 * old[3])))
                    lp[cl] = (old[0], old[1], old[2], new_a)
            elif f.material_index == 0:
                for lp in f.loops:
                    v = lp.vert
                    cp = rock_prox_cache.get(v)
                    if cp is None:
                        loc, _, _, dist = bvh_c.find_nearest(v.co)
                        cp = smoothstep(rock_range_cm, 0.5, dist) if loc is not None else 0.0
                        rock_prox_cache[v] = cp
                    old = lp[cl]
                    lp[cl] = (old[0], old[1], old[2], cp)

        bm_r.free()
        bm_c.free()

    bake_two_way_rock_crystal_proximity(bm_all, crystal_range_cm=14.0, rock_range_cm=13.0)

    # V7 RTX OptiX 4K Baking: Unwrap unique non-overlapping UV0 on all crystals & bake 4K SculptN / BakeMask / 2K WorldAO!
    unwrap_and_bake_crystals_4k(
        bm_all, bm_cry_hp, TEX_DIR,
        prefix="T_OreSpider_Crystal", res_hi=4096, res_ao=2048,
        rock_range_cm=15.0, thickness_dist_cm=28.0, world_ao_dist_cm=40.0,
    )
    bm_cry_hp.free()

    open_edges = sum(1 for e in bm_all.edges if e.is_boundary)
    tri_count = sum(len(f.verts) - 2 for f in bm_all.faces)
    vert_count = len(bm_all.verts)
    xs = [v.co.x for v in bm_all.verts]
    ys = [v.co.y for v in bm_all.verts]
    zs = [v.co.z for v in bm_all.verts]
    print(f"[MESH V3] SK_BlueCrystalOreSpider LOD0: verts={vert_count}, tris={tri_count}, open_edges={open_edges}, "
          f"X=[{min(xs):.1f},{max(xs):.1f}], Y=[{min(ys):.1f},{max(ys):.1f}], Z=[{min(zs):.2f},{max(zs):.1f}] cm")

    me = bpy.data.meshes.new("SK_BlueCrystalOreSpider")
    bm_all.to_mesh(me)
    bm_all.free()
    for mname in MAT_NAMES:
        me.materials.append(mats[mname])
    spider_obj = bpy.data.objects.new("SK_BlueCrystalOreSpider", me)
    bpy.context.scene.collection.objects.link(spider_obj)

    # -----------------------------------------------------------------------
    # 50-Bone Semantic Armature (EXACT same 50 bone names -> 100% C++ & anim compatible!)
    # -----------------------------------------------------------------------
    arm_data = bpy.data.armatures.new("SK_BlueCrystalOreSpider_Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent_name=None, connect=False):
        b = eb.new(name)
        b.head = Vector(head)
        tv = Vector(tail)
        if (tv - b.head).length < 1.0:
            tv = b.head + Vector((0.0, 0.0, 10.0))
        b.tail = tv
        if parent_name:
            b.parent = eb[parent_name]
            b.use_connect = connect
        return b

    add_bone("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 22.0))
    add_bone("Body_Core", (0.0, 0.0, 96.0), (0.0, 0.0, 138.0), "Root")
    for i in range(1, 7):
        bn = f"ClusterChunk_0{i}"
        ctr = chunk_centers[bn]
        out_v = (ctr - Vector((0.0, 0.0, 96.0))).normalized()
        add_bone(bn, ctr, ctr + out_v * 20.0, "Body_Core")

    add_bone("EmbeddedNeck", head_pos + Vector((0.0, 10.0, 0.0)), head_pos, "Body_Core")
    add_bone("Head", head_pos, head_pos + Vector((0.0, 0.0, 18.0)), "EmbeddedNeck")
    add_bone("headfront", head_pos + Vector((0.0, -24.0, 0.0)), head_pos + Vector((0.0, -32.0, 0.0)), "Head")

    for prefix, side, kind, hp, kp, fp, fwd, thick in support_specs:
        p0, p1, p2 = Vector(hp), Vector(kp), Vector(fp)
        fwd_v = Vector((fwd[0], fwd[1], 0.0)).normalized()
        add_bone(f"{prefix}_Hip",  p0, p1, "Body_Core", False)
        add_bone(f"{prefix}_Knee", p1, p2, f"{prefix}_Hip", True)
        add_bone(f"{prefix}_Foot", p2, Vector((p2.x, p2.y, 0.0)) + fwd_v * 14.0, f"{prefix}_Knee", False)

    for prefix, side, sp, ep, hp, fwd, _palm_in, thick, _curl in throw_arm_specs:
        p0, p1, p2 = Vector(sp), Vector(ep), Vector(hp)
        fwd_v = Vector(fwd).normalized()
        add_bone(f"{prefix}_Shoulder", p0, p1, "Body_Core", False)
        add_bone(f"{prefix}_Elbow",    p1, p2, f"{prefix}_Shoulder", True)
        add_bone(f"{prefix}_Hand",     p2, p2 + fwd_v * 14.0, f"{prefix}_Elbow", True)
        if prefix == "ThrowArm_R":
            add_bone("CrystalSocket_R", p2 + fwd_v * 7.0, p2 + fwd_v * 17.0, f"{prefix}_Hand", False)

    for prefix, side, sp, ep, hp, hdir, _palm_in, thick in clutch_arm_specs:
        p0, p1, p2 = Vector(sp), Vector(ep), Vector(hp)
        add_bone(f"{prefix}_Upper", p0, p1, "Body_Core", False)
        add_bone(f"{prefix}_Lower", p1, p2, f"{prefix}_Upper", True)

    bone_names_all = [b.name for b in eb]
    bpy.ops.object.mode_set(mode="OBJECT")

    vg_map = {bn: spider_obj.vertex_groups.new(name=bn) for bn in bone_names_all}
    for vi, wlist in enumerate(vert_weights):
        total = sum(w for _, w in wlist)
        if total <= 1e-6:
            vg_map["Body_Core"].add([vi], 1.0, "REPLACE")
        else:
            for bn, w in wlist:
                if bn in vg_map and w > 1e-4:
                    vg_map[bn].add([vi], w / total, "ADD")

    spider_obj.parent = arm_obj
    mod = spider_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj

    # -----------------------------------------------------------------------
    # Standalone V7 High-Poly Sculpted Sapphire Projectile & Debris StaticMeshes!
    # -----------------------------------------------------------------------
    def export_crystal_prop(name: str, out_fbx: Path, chunks_spec, rock_radius_cm: float, bake_prefix: str):
        bm_p = bmesh.new()
        ret = bmesh.ops.create_icosphere(bm_p, subdivisions=2, radius=rock_radius_cm)
        for v in ret["verts"]:
            for a1, a2, d in [(0.4, 0.3, 0.82), (2.2, -0.4, 0.80), (4.1, 0.2, 0.82), (5.5, -0.6, 0.78)]:
                n = Vector((math.cos(a1)*math.cos(a2), math.sin(a1)*math.cos(a2), math.sin(a2)))
                proj = v.co.dot(n)
                if proj > rock_radius_cm * d:
                    v.co -= n * (proj - rock_radius_cm * d) * 0.90
            v.co.z = v.co.z * 0.74 - rock_radius_cm * 0.28
        bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
        for f in bm_p.faces:
            f.smooth = False
            f.material_index = 0
        uv0_p = bm_p.loops.layers.uv.new("UVMap")
        uv1_p = bm_p.loops.layers.uv.new("UVDetail")
        assign_planar_facet_uv(bm_p, uv_scale=0.025)
        for f in bm_p.faces:
            for lp in f.loops:
                lp[uv1_p].uv = lp[uv0_p].uv
        fill_default_vc(bm_p, (0.55, 0.75, 0.50, 0.30))

        bm_p_hp = bmesh.new()
        hp_p_col = bm_p_hp.loops.layers.float_color.new("HP_Masks")
        col_p = bm_p.loops.layers.color.get("Col")
        for pos, dvec, rad, ln, flat in chunks_spec:
            c_hp, c_lp = sculpt_single_crystal_hp_lp(
                Vector(pos), Vector(dvec), rad, ln,
                seed_val=rng.uniform(0.25, 0.90), rng=rng,
                crown_flatness=flat, add_shoulder_bud=False, is_needle=False, detail_tier="prop",
            )
            # Append c_hp into bm_p_hp
            s_hp_c = c_hp.loops.layers.float_color.get("HP_Masks")
            vm_h = {v: bm_p_hp.verts.new(v.co) for v in c_hp.verts}
            for f in c_hp.faces:
                try:
                    nf = bm_p_hp.faces.new([vm_h[v] for v in f.verts])
                    nf.smooth = f.smooth
                    if s_hp_c:
                        for ls, ld in zip(f.loops, nf.loops):
                            ld[hp_p_col] = ls[s_hp_c]
                except ValueError:
                    pass
            # Append c_lp into bm_p
            s_u0 = c_lp.loops.layers.uv.get("UVMap")
            s_u1 = c_lp.loops.layers.uv.get("UVDetail")
            s_cl = c_lp.loops.layers.color.get("Col")
            vm_l = {v: bm_p.verts.new(v.co) for v in c_lp.verts}
            for f in c_lp.faces:
                try:
                    nf = bm_p.faces.new([vm_l[v] for v in f.verts])
                    nf.smooth = f.smooth
                    nf.material_index = 1
                    for ls, ld in zip(f.loops, nf.loops):
                        if s_u0: ld[uv0_p].uv = ls[s_u0].uv
                        if s_u1: ld[uv1_p].uv = ls[s_u1].uv
                        if s_cl: ld[col_p] = ls[s_cl]
                except ValueError:
                    pass
            c_hp.free()
            c_lp.free()

        ng = [f for f in bm_p.faces if len(f.verts) > 4]
        if ng:
            bmesh.ops.triangulate(bm_p, faces=ng)
        bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
        bake_two_way_rock_crystal_proximity(bm_p, crystal_range_cm=9.5, rock_range_cm=8.5)
        unwrap_and_bake_crystals_4k(
            bm_p, bm_p_hp, TEX_DIR,
            prefix=bake_prefix, res_hi=1024, res_ao=512,
            rock_range_cm=10.0, thickness_dist_cm=18.0, world_ao_dist_cm=22.0,
        )
        bm_p_hp.free()

        me_p = bpy.data.meshes.new(name)
        bm_p.to_mesh(me_p)
        bm_p.free()
        me_p.materials.append(mats["Mat_HostRock"])
        me_p.materials.append(mats["Mat_BlueCrystal"])
        o_p = bpy.data.objects.new(name, me_p)
        bpy.context.scene.collection.objects.link(o_p)
        bpy.ops.object.select_all(action="DESELECT")
        o_p.select_set(True)
        bpy.context.view_layer.objects.active = o_p
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx), use_selection=True,
            global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
            use_tspace=True, colors_type="SRGB",
        )
        bpy.data.objects.remove(o_p, do_unlink=True)

    export_crystal_prop(
        "SM_BlueCrystalSpider_Shard",
        EXP_PROP_DIR / "SM_BlueCrystalSpider_Shard.fbx",
        [
            (( 0.0,  0.0, -3.5), ( 0.05,  0.02, 1.00), 10.5, 34.0, 0.62),
            (( 5.8,  2.4, -3.0), ( 0.42,  0.22, 0.88),  6.6, 23.0, 0.55),
            ((-5.4, -2.0, -2.8), (-0.38, -0.26, 0.89),  6.2, 21.0, 0.54),
        ],
        rock_radius_cm=9.5,
        bake_prefix="T_OreSpider_PropShard",
    )
    export_crystal_prop(
        "SM_BlueCrystalSpider_Debris",
        EXP_PROP_DIR / "SM_BlueCrystalSpider_Debris.fbx",
        [
            (( 0.0,  0.0, -2.0), ( 0.08,  0.04, 1.00),  7.2, 22.0, 0.60),
            (( 3.4, -1.6, -1.8), ( 0.46, -0.25, 0.85),  4.4, 14.0, 0.52),
        ],
        rock_radius_cm=6.2,
        bake_prefix="T_OreSpider_PropDebris",
    )

    # Save Master .blend
    master_blend = MASTER_DIR / "SK_BlueCrystalOreSpider_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    # Export LOD0 + Safe Explicit LOD1 (55%) & LOD2 (28%)
    def export_skel_fbx(mesh_obj, out_fbx: Path):
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        mesh_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
            global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True,
            add_leaf_bones=False, bake_anim=False, armature_nodetype="NULL", colors_type="SRGB",
        )

    lod0_path = EXP_CHAR_DIR / "SK_BlueCrystalOreSpider_LOD0.fbx"
    export_skel_fbx(spider_obj, lod0_path)
    lod_stats = {"LOD0": {"tris": tri_count, "verts": vert_count, "fbx": str(lod0_path)}}

    for lod_name, ratio in [("LOD1", 0.55), ("LOD2", 0.28)]:
        dup = spider_obj.copy()
        dup.data = spider_obj.data.copy()
        dup.name = f"SK_BlueCrystalOreSpider_{lod_name}"
        dup.modifiers.clear()
        bpy.context.scene.collection.objects.link(dup)
        dec = dup.modifiers.new("SafeDecimate", "DECIMATE")
        dec.ratio = ratio
        dec.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier="SafeDecimate")
        am = dup.modifiers.new("Armature", "ARMATURE")
        am.object = arm_obj
        lt = sum(len(p.vertices) - 2 for p in dup.data.polygons)
        lv = len(dup.data.vertices)
        out_p = EXP_CHAR_DIR / f"SK_BlueCrystalOreSpider_{lod_name}.fbx"
        export_skel_fbx(dup, out_p)
        lod_stats[lod_name] = {"tris": lt, "verts": lv, "fbx": str(out_p)}
        print(f"[LOD V3] {lod_name}: verts={lv}, tris={lt}")
        bpy.data.objects.remove(dup, do_unlink=True)

    meta = {
        "asset_name": "SK_BlueCrystalOreSpider",
        "version": "V3_20261207_ConceptFaithful_ChiseledBasalt_ChunkySapphire",
        "bones": len(bone_names_all),
        "bone_names": bone_names_all,
        "materials": MAT_NAMES,
        "open_edges": open_edges,
        "bounds_cm": {
            "x": [round(min(xs), 2), round(max(xs), 2)],
            "y": [round(min(ys), 2), round(max(ys), 2)],
            "z": [round(min(zs), 2), round(max(zs), 2)],
        },
        "dims_cm": [round(max(xs)-min(xs), 2), round(max(ys)-min(ys), 2), round(max(zs)-min(zs), 2)],
        "lods": lod_stats,
        "reused_sources": {
            "host_rock": str(ROCK_BLEND),
            "miner_limbs_and_head": str(MINER_BLEND),
            "dented_helmet": str(PROPS_BLEND),
        },
    }
    (EXP_CHAR_DIR / "ore_spider_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    render_4view_qa(QA_DIR / "_tmp_views")


def render_4view_qa(tmp_dir: Path):
    tmp_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 900
    scene.render.resolution_y = 750
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.36, 0.38, 0.41, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def add_light(name, loc, energy, color, size=150.0):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy, ld.color, ld.size = energy, color, size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0.0, 0.0, 86.0)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    add_light("Key",  ( 185.0, -250.0, 235.0), 480000.0, (1.0, 0.97, 0.93), 140.0)
    add_light("Fill", (-220.0, -180.0, 150.0), 260000.0, (0.76, 0.86, 1.0), 190.0)
    add_light("Rim",  (  40.0,  270.0, 210.0), 380000.0, (0.72, 0.86, 1.0), 160.0)
    add_light("UnderFront", (0.0, -170.0, 44.0), 85000.0, (0.88, 0.94, 1.0), 95.0)

    bpy.ops.mesh.primitive_plane_add(size=600.0, location=(0.0, 0.0, -0.2))
    floor = bpy.context.active_object
    fm = bpy.data.materials.new("QAFloor")
    fm.use_nodes = True
    bsdf_f = next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf_f.inputs["Base Color"].default_value = (0.28, 0.30, 0.33, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.88
    floor.data.materials.append(fm)

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 50.0
    cam_d.clip_end = 5000.0
    cam_o = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    views = [
        ((  0.0, -320.0, 102.0), (0.0, 0.0, 82.0)),  # Front
        ((200.0, -235.0, 118.0), (0.0, 0.0, 82.0)),  # 3/4 Hero
        ((320.0,    0.0, 102.0), (0.0, 0.0, 82.0)),  # Side
        ((  0.0,  320.0, 102.0), (0.0, 0.0, 82.0)),  # Back
    ]
    for idx, (pos, target) in enumerate(views):
        cam_o.location = Vector(pos)
        cam_o.rotation_euler = (Vector(target) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(tmp_dir / f"v{idx}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    import os
    if os.environ.get("ORESPIDER_TEXTURES_ONLY", "0") == "1":
        generate_all_textures()
        print("[FAST DONE] V6.2 crystal wear & normal textures regenerated.")
    else:
        build_spider_master()
