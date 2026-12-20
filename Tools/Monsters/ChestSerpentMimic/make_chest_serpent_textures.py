"""Generate AAA Dark-Fantasy PBR Textures (V3 Seam-Calibrated) for 「宝箱巨蟒怪 (SK_ChestSerpentMimic)」:
  1. `T_ChestSerpent_Scale_{BC,N,H,ORM}.png` (2048x2048):
     - Scale size (~32 cols x 52 rows), warm olive-umber midtone, lifted dark blotches, and semi-matte reptilian
       keratin roughness (0.52..0.88) calibrated 1:1 to Meshy's original 4K neck collar scales for zero contrast seam!
  2. `T_ChestSerpent_OralFlesh_{BC,N,ORM}.png` (2048x2048):
     - Front-to-back organic mucosa gradient: front rim (V=0.0..0.22) matches Meshy's warm pinkish-flesh gums
       ([0.48, 0.24, 0.23]), transitioning seamlessly into wet crimson-burgundy palatal rugae ([0.26, 0.08, 0.085])
       and cavernous near-black throat depth ([0.04, 0.010, 0.014]) at V=0.65..1.00!
  3. `T_ChestSerpent_ParasiticRoot_{BC,N,ORM}.png` (1024x1024):
     - Fibrous dark crimson-burgundy gnarled parasitic root & tendon texture calibrated 1:1 to Meshy's rear root collar
       for seamless chest-to-neck gripping tendrils & underside sinew cradle!

Run via:
  python D:/FPS3D/FPSGAME/Tools/Monsters/ChestSerpentMimic/make_chest_serpent_textures.py
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChestSerpentMimic\Textures")
TEX_DIR.mkdir(parents=True, exist_ok=True)
SIZE = 2048


def tileable_fbm(res: int, freqs: tuple[int, ...], weights: tuple[float, ...], seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    tot = 0.0
    yy = np.arange(res, dtype=np.float32)[:, None] / res
    xx = np.arange(res, dtype=np.float32)[None, :] / res
    for fq, w in zip(freqs, weights):
        grid = rng.random((fq, fq), dtype=np.float32)
        gx = xx * fq
        gy = yy * fq
        x0 = np.floor(gx).astype(np.int32) % fq
        y0 = np.floor(gy).astype(np.int32) % fq
        x1 = (x0 + 1) % fq
        y1 = (y0 + 1) % fq
        fx = gx - np.floor(gx)
        fy = gy - np.floor(gy)
        sx = fx * fx * (3.0 - 2.0 * fx)
        sy = fy * fy * (3.0 - 2.0 * fy)
        vx0 = grid[y0, x0] * (1.0 - sx) + grid[y0, x1] * sx
        vx1 = grid[y1, x0] * (1.0 - sx) + grid[y1, x1] * sx
        acc += (vx0 * (1.0 - sy) + vx1 * sy) * w
        tot += w
    return np.clip(acc / max(tot, 1e-6), 0.0, 1.0)


def height_to_normal(h: np.ndarray, strength: float = 8.0, flip_y: bool = False) -> np.ndarray:
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy if not flip_y else -dy
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def smoothstep(e0, e1, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / np.maximum(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def build_serpent_scale_textures() -> None:
    print("[TEX-V3] Generating 2K Seam-Calibrated Python Scale PBR set...", flush=True)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    u = xx / SIZE  # 0.0 & 1.0 = dorsal spine; 0.5 = ventral belly
    v = yy / SIZE  # along snake length (tileable)

    n_warp1  = tileable_fbm(SIZE, (3, 6, 12), (0.55, 0.30, 0.15), seed=311)
    n_warp2  = tileable_fbm(SIZE, (4, 8, 16), (0.50, 0.32, 0.18), seed=312)
    n_blotch = tileable_fbm(SIZE, (5, 10, 20, 40), (0.42, 0.30, 0.18, 0.10), seed=313)
    n_spot   = tileable_fbm(SIZE, (8, 16, 32), (0.48, 0.34, 0.18), seed=314)
    n_fine   = tileable_fbm(SIZE, (64, 128, 256), (0.45, 0.35, 0.20), seed=315)

    d_belly = np.abs(u - 0.5)
    belly_mask = 1.0 - smoothstep(0.115, 0.175, d_belly)

    # 32 cols x 52 rows: closely matches raw Meshy neck scale gauge for invisible transition!
    nu, nv = 32, 52
    gu_base = u * nu + (n_warp1 - 0.5) * 0.42
    gv_base = v * nv + (n_warp2 - 0.5) * 0.42

    rng_cell = np.random.default_rng(777)
    cell_jit_a = rng_cell.uniform(0.80, 1.20, size=(nv, nu)).astype(np.float32)
    cell_jit_b = rng_cell.uniform(0.80, 1.20, size=(nv, nu)).astype(np.float32)

    def scale_layer(gu: np.ndarray, gv: np.ndarray, cell_lut: np.ndarray):
        iu = np.floor(gu).astype(np.int32) % nu
        iv = np.floor(gv).astype(np.int32) % nv
        fu = (gu - np.floor(gu)) - 0.5
        fv = (gv - np.floor(gv)) - 0.5
        taper = 1.0 - 0.32 * np.clip(fv + 0.35, 0.0, 1.0)
        dist = np.sqrt((fu / (0.46 * taper)) ** 2 + (fv / 0.55) ** 2)
        dome = np.clip(1.0 - dist * dist, 0.0, 1.0) ** 0.65
        keel = np.exp(-((fu / 0.16) ** 2)) * dome * 0.26
        ramp = 0.60 + 0.40 * np.clip(fv + 0.5, 0.0, 1.0)
        h = (dome * ramp + keel) * (1.0 - smoothstep(0.72, 1.00, dist))
        groove = smoothstep(0.68, 1.02, dist)
        jit = cell_lut[iv, iu]
        return h, groove, jit

    h_a, g_a, j_a = scale_layer(gu_base, gv_base, cell_jit_a)
    h_b, g_b, j_b = scale_layer(gu_base + 0.5, gv_base + 0.5, cell_jit_b)
    use_a = h_a >= h_b
    h_dorsal = np.where(use_a, h_a, h_b)
    groove_dorsal = np.minimum(g_a, g_b)
    scale_jit = np.where(use_a, j_a, j_b)

    # Broad weathered ventral scutes
    vb = v * 36.0 + (n_warp1 - 0.5) * 0.16
    arch_v = (vb + 0.22 * np.cos((u - 0.5) * math.pi / 0.175)) % 1.0
    h_belly = 0.26 + 0.74 * (smoothstep(0.0, 0.18, arch_v) * (1.0 - 0.24 * smoothstep(0.82, 1.0, arch_v)))
    h_belly *= (0.87 + 0.13 * n_fine)
    groove_belly = 1.0 - smoothstep(0.04, 0.18, arch_v)

    height = h_dorsal * (1.0 - belly_mask) + h_belly * belly_mask + (n_fine - 0.5) * 0.09
    groove = groove_dorsal * (1.0 - belly_mask) + groove_belly * belly_mask

    # Organic Burmese/Reticulated python blotches (lifted midtone & warm olive-taupe calibrated to Meshy!)
    blotch_dark = smoothstep(0.45, 0.67, n_blotch)
    blotch_rim  = smoothstep(0.39, 0.47, n_blotch) * (1.0 - smoothstep(0.47, 0.56, n_blotch))
    ochre_patch = smoothstep(0.48, 0.70, n_spot) * (1.0 - blotch_dark * 0.65)
    spine_dist  = np.minimum(u, 1.0 - u) * 2.0
    dorsal_shade = 0.85 + 0.22 * smoothstep(0.0, 0.55, spine_dist)

    col_base  = np.array([0.248, 0.208, 0.152], dtype=np.float32)  # exact warm olive-taupe matching Meshy neck
    col_dark  = np.array([0.092, 0.078, 0.058], dtype=np.float32)  # rich dark umber (no dead coal-black!)
    col_ochre = np.array([0.345, 0.282, 0.195], dtype=np.float32)  # weathered sandstone-ochre mottling
    col_belly = np.array([0.388, 0.332, 0.238], dtype=np.float32)  # belly scutes sand-tan
    col_belly_edge = np.array([0.240, 0.202, 0.145], dtype=np.float32)

    bc = np.broadcast_to(col_base, (SIZE, SIZE, 3)).copy()
    bc = bc * (1.0 - ochre_patch[..., None] * 0.72) + col_ochre * (ochre_patch[..., None] * 0.72)
    dark_w = np.clip(blotch_dark * 0.78 + blotch_rim * 0.86, 0.0, 0.90)
    bc = bc * (1.0 - dark_w[..., None]) + col_dark * dark_w[..., None]
    bc *= scale_jit[..., None] * dorsal_shade[..., None]

    be = smoothstep(0.04, 0.165, d_belly)
    belly_c = col_belly * (1.0 - be[..., None] * 0.46) + col_belly_edge * (be[..., None] * 0.46)
    belly_c *= (0.85 + 0.28 * n_spot[..., None])
    bc = bc * (1.0 - belly_mask[..., None]) + belly_c * belly_mask[..., None]

    bc *= (1.0 - 0.44 * groove)[..., None] * (0.91 + 0.18 * n_fine[..., None])

    nrm_u8 = height_to_normal(height, strength=4.6, flip_y=False)
    h_u8 = np.clip(height * 255.0, 0, 255).astype(np.uint8)
    ao = np.clip(1.0 - 0.62 * groove - 0.08 * (1.0 - n_spot), 0.24, 1.0)
    # Matte-satin weathered dungeon keratin (R=0.52..0.88) matching Meshy's BakedMaterial roughness!
    rough = np.clip(0.52 - 0.12 * height + 0.30 * groove + 0.08 * belly_mask + (n_fine - 0.5) * 0.11, 0.44, 0.90)
    metal = np.zeros_like(rough)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / "T_ChestSerpent_Scale_BC.png")
    Image.fromarray(nrm_u8).save(TEX_DIR / "T_ChestSerpent_Scale_N.png")
    Image.fromarray(h_u8).save(TEX_DIR / "T_ChestSerpent_Scale_H.png")
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / "T_ChestSerpent_Scale_ORM.png")
    print("[TEX-V3] Saved T_ChestSerpent_Scale_{BC,N,H,ORM}.png", flush=True)


def build_oral_flesh_textures() -> None:
    print("[TEX-V3.1] Generating 2K Gum-Matched T_ChestSerpent_OralFlesh PBR (Blender V-up aligned!)...", flush=True)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    u = xx / SIZE
    # IMPORTANT: PIL/NumPy row 0 is TOP of image (Blender UV V = 1.0), row SIZE-1 is BOTTOM (Blender UV V = 0.0)!
    # So v_uv = 1.0 - yy/SIZE maps Blender V=0.0 -> front pink gums and Blender V=1.0 -> deep pitch-black gullet!
    v = 1.0 - (yy / SIZE)

    n_macro = tileable_fbm(SIZE, (4, 8, 16), (0.55, 0.30, 0.15), seed=201)
    n_med   = tileable_fbm(SIZE, (16, 32, 64), (0.50, 0.35, 0.15), seed=202)
    n_fine  = tileable_fbm(SIZE, (64, 128, 256), (0.45, 0.35, 0.20), seed=203)

    long_folds = (0.5 + 0.5 * np.sin((u * 18.0 + (n_macro - 0.5) * 1.3) * 2.0 * math.pi)) ** 1.30
    rugae = ((0.5 + 0.5 * np.sin((v * 24.0 + (n_med - 0.5) * 0.85) * 2.0 * math.pi)) ** 1.55) * (1.0 - 0.55 * v)
    veins = 1.0 - smoothstep(0.0, 0.075, np.abs(n_med - 0.50))

    h = 0.44 * long_folds + 0.36 * rugae + 0.14 * n_fine - 0.08 * veins
    nrm_u8 = height_to_normal(h, strength=6.0, flip_y=False)

    # Front rim palette (V=0.0..0.22): exact warm desaturated gum-pink matching Meshy's outer gums & tongue base!
    col_gum_hi  = np.array([0.480, 0.225, 0.215], dtype=np.float32)
    col_gum_lo  = np.array([0.290, 0.110, 0.108], dtype=np.float32)
    # Mid-cavity palate/cheek wet arterial crimson-burgundy (V=0.22..0.60)
    col_mid_hi  = np.array([0.275, 0.088, 0.088], dtype=np.float32)
    col_mid_lo  = np.array([0.095, 0.024, 0.028], dtype=np.float32)
    col_vein    = np.array([0.130, 0.020, 0.032], dtype=np.float32)

    t_h = np.clip(h, 0.0, 1.0)
    bc_front = col_gum_lo * (1.0 - t_h[..., None]) + col_gum_hi * t_h[..., None]
    bc_mid   = col_mid_lo * (1.0 - t_h[..., None]) + col_mid_hi * t_h[..., None]

    depth_mix = smoothstep(0.05, 0.30, v)[..., None]
    bc = bc_front * (1.0 - depth_mix) + bc_mid * depth_mix
    bc = bc * (1.0 - veins[..., None] * 0.38) + col_vein * (veins[..., None] * 0.38)

    # Deep cavernous throat darkness strictly toward the BACK of the mouth (Blender V -> 1.0)!
    throat_dark = 1.0 - 0.84 * smoothstep(0.36, 0.94, v)
    bc *= throat_dark[..., None] * (0.89 + 0.22 * n_fine[..., None])

    ao = np.clip(0.52 + 0.48 * t_h - 0.28 * smoothstep(0.45, 1.0, v), 0.18, 1.0)
    # Satin-moist organic mucosa (R=0.38 front gums -> 0.28 deep wet palate, NO silvery mirror glare!)
    rough = np.clip(0.40 - 0.08 * smoothstep(0.15, 0.50, v) + 0.18 * (1.0 - t_h) + (n_fine - 0.5) * 0.08, 0.28, 0.62)
    metal = np.zeros_like(rough)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / "T_ChestSerpent_OralFlesh_BC.png")
    Image.fromarray(nrm_u8).save(TEX_DIR / "T_ChestSerpent_OralFlesh_N.png")
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / "T_ChestSerpent_OralFlesh_ORM.png")
    print("[TEX-V3.1] Saved T_ChestSerpent_OralFlesh_{BC,N,ORM}.png", flush=True)


def build_parasitic_root_textures() -> None:
    print("[TEX-V3.1] Generating 1K Meshy-Calibrated Crimson Parasitic Root PBR set...", flush=True)
    res = 1024
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u = xx / res
    v = 1.0 - (yy / res)  # Blender V=0 at root base, V=1 at root tips!

    n_fib = tileable_fbm(res, (16, 32, 64), (0.50, 0.32, 0.18), seed=401)
    n_knt = tileable_fbm(res, (4, 8, 16), (0.55, 0.30, 0.15), seed=402)
    n_fin = tileable_fbm(res, (48, 96, 192), (0.45, 0.35, 0.20), seed=403)

    striation = 0.5 + 0.5 * np.sin((u * 20.0 + (n_knt - 0.5) * 2.2) * 2.0 * math.pi)
    h = np.clip(0.45 * striation + 0.35 * n_fib + 0.20 * n_fin, 0.0, 1.0)
    nrm_u8 = height_to_normal(h, strength=8.0, flip_y=False)

    # Calibrated 1:1 to Meshy's dusty rosewood-crimson roots seen in 08_SeamMacroQA Top-Left!
    col_hi  = np.array([0.465, 0.205, 0.205], dtype=np.float32)
    col_mid = np.array([0.330, 0.138, 0.142], dtype=np.float32)
    col_lo  = np.array([0.155, 0.068, 0.072], dtype=np.float32)

    bc = col_lo * (1.0 - h[..., None]) + col_mid * h[..., None]
    ridge = smoothstep(0.50, 0.88, h)[..., None]
    bc = bc * (1.0 - ridge * 0.72) + col_hi * (ridge * 0.72)
    # Subtle weathered olive-umber fade at root tips (V > 0.76) so tips melt seamlessly into snake scales!
    tip_blend = smoothstep(0.74, 0.99, v)[..., None]
    col_tip = np.array([0.235, 0.185, 0.140], dtype=np.float32)
    bc = bc * (1.0 - tip_blend * 0.52) + col_tip * (tip_blend * 0.52)
    bc *= (0.87 + 0.24 * n_fin[..., None])

    ao = np.clip(0.48 + 0.52 * h, 0.28, 1.0)
    rough = np.clip(0.60 + 0.26 * (1.0 - h) + (n_fin - 0.5) * 0.10, 0.52, 0.90)
    metal = np.zeros_like(rough)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / "T_ChestSerpent_ParasiticRoot_BC.png")
    Image.fromarray(nrm_u8).save(TEX_DIR / "T_ChestSerpent_ParasiticRoot_N.png")
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / "T_ChestSerpent_ParasiticRoot_ORM.png")
    print("[TEX-V3.1] Saved T_ChestSerpent_ParasiticRoot_{BC,N,ORM}.png", flush=True)


if __name__ == "__main__":
    build_serpent_scale_textures()
    build_oral_flesh_textures()
    build_parasitic_root_textures()
