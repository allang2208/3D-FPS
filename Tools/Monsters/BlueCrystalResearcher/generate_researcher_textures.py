"""Generate photoreal 2K/1K PBR texture sets for BlueCrystalResearcher (V3 — Real Scanned PBR Donors).

Follows glove-clothing-surface-production.md & VillageChef/Workwear/HeavyTactical standards:
  - ZERO synthetic sine-wave burlap/waffle patterns!
  - All fabrics, leather, boot suede, rubber lug outsole & oxidized brass are derived from real scanned
    high-res project PBR donors (WorkwearSet20261024, VillageCarpenterNPC, HeavyTacticalSet20261207),
    with physically calibrated DirectX (-Y) normals, matte cloth roughness (0.84..0.95), and subtle
    organic cave-mud / dried-blood / mineral-dust weathering.

Output directory (F drive per WORKFLOW.md §4.1):
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalResearcher/Textures/

Sets produced (all BC sRGB, Normal DirectX -Y, ORM Masks R=AO/G=Roughness/B=Metallic):
  1. T_CrystalResearcher_Skin_{BC,N,ORM}      (2K, derived from T_MinerZombie_Hand_{BC,N,ORM})
  2. T_CrystalResearcher_Coat_{BC,N,ORM}      (2K, derived from scanned T_Workwear_Canvas -> dark olive-charcoal expedition canvas)
  3. T_CrystalResearcher_Shirt_{BC,N,ORM}     (2K, derived from scanned T_Carpenter_Linen -> stained weathered parchment linen + dried blood)
  4. T_CrystalResearcher_Trousers_{BC,N,ORM}  (2K, derived from scanned T_Carpenter_Twill -> weathered charcoal-slate field trousers + cave dust)
  5. T_CrystalResearcher_Leather_{BC,N,ORM}   (2K, derived from scanned T_Workwear_Leather -> worn dark expedition saddle leather + survey paper/cork)
  6. T_CrystalResearcher_BootUpper_{BC,N,ORM} (2K, derived from scanned H1_RB_Suede & T_Carpenter_Boot -> muddy dark brown expedition suede/nubuck)
  7. T_CrystalResearcher_BootSole_{BC,N,ORM}  (1K, derived from scanned H1_RB_Outsole & T_Carpenter_Sole -> mud-caked dark rubber lug outsole)
  8. T_CrystalResearcher_Brass_{BC,N,ORM}     (1K, derived from scanned T_Workwear_Brass -> dark tarnished antique brass/iron hardware)
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image

MINER_TEX_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\BlenderMaster\Textures")
WORKWEAR_TEX_DIR  = Path(r"D:\FPS3D\FPSGAME\SourceAssets\WorkwearSet20261024\Textures")
CARPENTER_TEX_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\VillageCarpenterNPC\Outfit\Textures")
HT_BOOT_TEX_DIR   = Path(r"D:\FPS3D\FPSGAME\SourceAssets\HeavyTacticalSet20261207\Boots\Textures")

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher\Textures")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def tile_noise(h: int, w: int, freq_y: int, freq_x: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    gh, gw = max(2, freq_y), max(2, freq_x)
    grid = rng.random((gh, gw), dtype=np.float32)
    ys = np.linspace(0.0, gh, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0.0, gw, w, endpoint=False, dtype=np.float32)
    yi = np.floor(ys).astype(np.int32) % gh
    xi = np.floor(xs).astype(np.int32) % gw
    yi1 = (yi + 1) % gh
    xi1 = (xi + 1) % gw
    fy = ys - np.floor(ys)
    fx = xs - np.floor(xs)
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    v0 = grid[yi[:, None], xi[None, :]] * (1.0 - fx[None, :]) + grid[yi[:, None], xi1[None, :]] * fx[None, :]
    v1 = grid[yi1[:, None], xi[None, :]] * (1.0 - fx[None, :]) + grid[yi1[:, None], xi1[None, :]] * fx[None, :]
    return v0 * (1.0 - fy[:, None]) + v1 * fy[:, None]


def fbm(n: int, freqs, weights, seed_base: int) -> np.ndarray:
    acc = np.zeros((n, n), dtype=np.float32)
    wsum = 0.0
    for i, (f, wt) in enumerate(zip(freqs, weights)):
        acc += tile_noise(n, n, f, f, seed_base + i * 41) * wt
        wsum += wt
    return acc / max(1e-6, wsum)


def load_rgb(path: Path, size: int) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_tiled_rgb(path: Path, size: int, repeat: int = 1) -> np.ndarray:
    sub = max(64, size // repeat)
    tile = load_rgb(path, sub)
    if repeat <= 1:
        return tile
    tiled = np.tile(tile, (repeat, repeat, 1))
    if tiled.shape[0] != size or tiled.shape[1] != size:
        im = Image.fromarray(np.clip(np.round(tiled * 255.0), 0, 255).astype(np.uint8), "RGB")
        im = im.resize((size, size), Image.Resampling.LANCZOS)
        return np.asarray(im, dtype=np.float32) / 255.0
    return tiled


def height_to_normal_dx(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = gy  # DirectX -Y
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)


def blend_normals_rnm(n_base: np.ndarray, n_det: np.ndarray, det_w: float = 0.5) -> np.ndarray:
    a = n_base * 2.0 - 1.0
    b = (n_det * 2.0 - 1.0)
    b[:, :, :2] *= det_w
    b[:, :, 2] = np.sqrt(np.clip(1.0 - b[:, :, 0] ** 2 - b[:, :, 1] ** 2, 0.05, 1.0))
    # Whiteout / RNM blend keeping crisp micro-detail
    rx = a[:, :, 0] + b[:, :, 0]
    ry = a[:, :, 1] + b[:, :, 1]
    rz = np.maximum(0.15, a[:, :, 2] * b[:, :, 2])
    inv = 1.0 / np.sqrt(rx * rx + ry * ry + rz * rz + 1e-8)
    return np.stack([rx * inv * 0.5 + 0.5, ry * inv * 0.5 + 0.5, rz * inv * 0.5 + 0.5], axis=-1)


def recolor_scanned(src_bc: np.ndarray, target_rgb: tuple[float, float, float], contrast: float = 0.85) -> np.ndarray:
    """Dye a scanned fabric/leather BaseColor while preserving authentic micro-yarn luminance variation."""
    mean_c = np.maximum(src_bc.reshape(-1, 3).mean(axis=0), 0.02)
    rel = src_bc / mean_c[None, None, :]
    tgt = np.asarray(target_rgb, dtype=np.float32)[None, None, :]
    return np.clip(tgt * (1.0 + contrast * (rel - 1.0)), 0.015, 0.92)


def save_rgb(arr: np.ndarray, path: Path):
    u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(path, compress_level=4)


# ---------------------------------------------------------------------------
# 1. MinerZombie Decayed Skin (2K, directly derived from T_MinerZombie_Hand)
# ---------------------------------------------------------------------------
def build_skin_maps(n: int = 2048):
    bc  = load_rgb(MINER_TEX_DIR / "T_MinerZombie_Hand_BC.png", n)
    nrm = load_rgb(MINER_TEX_DIR / "T_MinerZombie_Hand_N.png", n)
    orm = load_rgb(MINER_TEX_DIR / "T_MinerZombie_Hand_ORM.png", n)

    n_macro = fbm(n, (6, 14, 32), (0.50, 0.32, 0.18), 101)
    n_micro = fbm(n, (48, 110, 220), (0.45, 0.35, 0.20), 137)
    vein_raw = np.abs(fbm(n, (10, 22, 46), (0.55, 0.30, 0.15), 173) - 0.5)
    vein = np.clip(1.0 - vein_raw * 22.0, 0.0, 1.0) ** 2.2
    blood_mask = np.clip((fbm(n, (5, 13, 29), (0.52, 0.33, 0.15), 211) - 0.65) * 3.8, 0.0, 1.0)

    bc = bc * 1.44 * (0.86 + 0.24 * n_macro[:, :, None]) * (0.95 + 0.10 * n_micro[:, :, None])
    vein_col  = np.array([0.11, 0.16, 0.26], dtype=np.float32)
    blood_col = np.array([0.21, 0.042, 0.032], dtype=np.float32)
    bc = bc * (1.0 - vein[:, :, None] * 0.38) + vein_col * (vein[:, :, None] * 0.38)
    bc = bc * (1.0 - blood_mask[:, :, None] * 0.60) + blood_col * (blood_mask[:, :, None] * 0.60)
    bc = np.clip(bc, 0.04, 0.78)

    h_skin = n_micro * 0.65 + n_macro * 0.35 - vein * 0.22 + blood_mask * 0.14
    n_out = blend_normals_rnm(nrm, height_to_normal_dx(h_skin, strength=2.6), det_w=0.65)

    ao = np.clip(orm[:, :, 0] * (0.86 + 0.16 * n_macro) - vein * 0.08, 0.38, 1.0)
    rough = np.clip(0.76 - blood_mask * 0.20 + (n_micro - 0.5) * 0.12, 0.46, 0.92)
    orm_out = np.stack([ao, rough, np.zeros_like(rough)], axis=-1)

    save_rgb(bc, OUT_DIR / "T_CrystalResearcher_Skin_BC.png")
    save_rgb(n_out, OUT_DIR / "T_CrystalResearcher_Skin_N.png")
    save_rgb(orm_out, OUT_DIR / "T_CrystalResearcher_Skin_ORM.png")
    print("[TEX V3] Skin (2K, T_MinerZombie_Hand donor)")


# ---------------------------------------------------------------------------
# 2. Weathered Dark Olive-Charcoal Expedition Canvas Coat (2K, T_Workwear_Canvas — V5 Micro-Weave Upgrade)
# ---------------------------------------------------------------------------
def build_coat_maps(n: int = 2048):
    # Real scanned heavy expedition canvas weave! Repeat=3 gives realistic high-thread-count canvas scale!
    src_bc  = load_tiled_rgb(WORKWEAR_TEX_DIR / "T_Workwear_Canvas_BaseColor.png", n, repeat=3)
    src_n   = load_tiled_rgb(WORKWEAR_TEX_DIR / "T_Workwear_Canvas_Normal.png", n, repeat=3)
    src_orm = load_tiled_rgb(WORKWEAR_TEX_DIR / "T_Workwear_Canvas_ORM.png", n, repeat=3)

    n_wear  = fbm(n, (4, 11, 26), (0.50, 0.32, 0.18), 307)
    n_fold  = fbm(n, (7, 18, 44), (0.46, 0.34, 0.20), 319)
    n_mud   = fbm(n, (6, 16, 40), (0.45, 0.35, 0.20), 349)
    n_salt  = np.clip((fbm(n, (14, 34, 78), (0.40, 0.36, 0.24), 389) - 0.66) * 3.6, 0.0, 0.45)
    n_bld   = np.clip((fbm(n, (5, 13, 29), (0.55, 0.30, 0.15), 421) - 0.72) * 4.5, 0.0, 1.0)

    # Richer weathered field-expedition dark olive-slate canvas w/ crisp yarn contrast (NOT muddy flat clay!)
    bc = recolor_scanned(src_bc, (0.205, 0.228, 0.182), contrast=1.22)
    # Tonal variation: damp darkened folds vs dry sun-bleached / mineral-dusted ridges
    bc = bc * (0.72 + 0.48 * n_wear[:, :, None]) * (0.88 + 0.24 * n_fold[:, :, None])
    mud_m  = np.clip((n_mud - 0.56) * 2.4, 0.0, 0.52)
    dust_m = np.clip((n_wear - 0.60) * 2.1, 0.0, 0.36)
    mud_col  = np.array([0.115, 0.102, 0.084], dtype=np.float32)
    dust_col = np.array([0.305, 0.296, 0.268], dtype=np.float32)
    salt_col = np.array([0.320, 0.375, 0.435], dtype=np.float32)  # Faint quarry sapphire-mineral frost dust!
    bld_col  = np.array([0.165, 0.036, 0.028], dtype=np.float32)
    bc = bc * (1.0 - mud_m[:, :, None]) + mud_col * mud_m[:, :, None]
    bc = bc * (1.0 - dust_m[:, :, None]) + dust_col * dust_m[:, :, None]
    bc = bc * (1.0 - n_salt[:, :, None] * 0.42) + salt_col * (n_salt[:, :, None] * 0.42)
    bc = bc * (1.0 - n_bld[:, :, None] * 0.48) + bld_col * (n_bld[:, :, None] * 0.48)
    bc = np.clip(bc, 0.030, 0.52)

    # Crisp scanned canvas normal + tactile cloth crease relief (DirectX -Y)
    n_crease = height_to_normal_dx(n_fold * 0.65 + n_wear * 0.35, strength=1.55)
    n_out = blend_normals_rnm(src_n, n_crease, det_w=0.58)

    # Tactile matte canvas with distinct damp-vs-dusty roughness breakups (0.72..0.96)
    ao = np.clip(src_orm[:, :, 0] * (0.78 + 0.24 * n_wear) * (0.88 + 0.16 * n_fold), 0.34, 1.0)
    rough = np.clip(0.84 + (src_orm[:, :, 1] - 0.80) * 0.55 + dust_m * 0.09 - mud_m * 0.12 - n_salt * 0.06, 0.72, 0.96)
    orm_out = np.stack([ao, rough, np.zeros_like(rough)], axis=-1)

    save_rgb(bc, OUT_DIR / "T_CrystalResearcher_Coat_BC.png")
    save_rgb(n_out, OUT_DIR / "T_CrystalResearcher_Coat_N.png")
    save_rgb(orm_out, OUT_DIR / "T_CrystalResearcher_Coat_ORM.png")
    print("[TEX V5] Coat (2K, 3x micro-weave T_Workwear_Canvas + mineral patina)")


# ---------------------------------------------------------------------------
# 3. Stained Tattered Parchment Researcher Inner Shirt (2K, T_Carpenter_Linen — V5 Upgrade)
# ---------------------------------------------------------------------------
def build_shirt_maps(n: int = 2048):
    # Real scanned linen weave at finer 3x thread scale
    src_bc  = load_tiled_rgb(CARPENTER_TEX_DIR / "T_Carpenter_Linen_BC.png", n, repeat=3)
    src_n   = load_tiled_rgb(CARPENTER_TEX_DIR / "T_Carpenter_Linen_N.png", n, repeat=3)
    src_orm = load_tiled_rgb(CARPENTER_TEX_DIR / "T_Carpenter_Linen_ORM.png", n, repeat=3)

    n_stain = fbm(n, (4, 10, 24), (0.50, 0.34, 0.16), 503)
    n_fold  = fbm(n, (8, 20, 48), (0.45, 0.35, 0.20), 523)
    n_bld   = np.clip((fbm(n, (5, 12, 28), (0.50, 0.34, 0.16), 557) - 0.56) * 3.4, 0.0, 1.0)
    n_soot  = np.clip((fbm(n, (6, 15, 36), (0.48, 0.32, 0.20), 599) - 0.52) * 2.4, 0.0, 0.68)

    # Weathered warm parchment-ivory linen w/ stronger thread contrast + dried blood & cave grime
    bc = recolor_scanned(src_bc, (0.54, 0.49, 0.41), contrast=1.18)
    bc = bc * (0.72 + 0.38 * n_stain[:, :, None]) * (0.90 + 0.20 * n_fold[:, :, None])
    soot_col = np.array([0.20, 0.185, 0.165], dtype=np.float32)
    bld_col  = np.array([0.195, 0.040, 0.030], dtype=np.float32)
    bc = bc * (1.0 - n_soot[:, :, None] * 0.58) + soot_col * (n_soot[:, :, None] * 0.58)
    bc = bc * (1.0 - n_bld[:, :, None] * 0.74) + bld_col * (n_bld[:, :, None] * 0.74)
    bc = np.clip(bc, 0.045, 0.72)

    n_out = blend_normals_rnm(src_n, height_to_normal_dx(n_fold * 0.65 + n_stain * 0.35, strength=1.55), det_w=0.52)

    ao = np.clip(src_orm[:, :, 0] * (0.82 + 0.20 * n_stain), 0.38, 1.0)
    rough = np.clip(0.86 + (src_orm[:, :, 1] - 0.84) * 0.45 - n_bld * 0.14 + n_soot * 0.05, 0.70, 0.96)
    orm_out = np.stack([ao, rough, np.zeros_like(rough)], axis=-1)

    save_rgb(bc, OUT_DIR / "T_CrystalResearcher_Shirt_BC.png")
    save_rgb(n_out, OUT_DIR / "T_CrystalResearcher_Shirt_N.png")
    save_rgb(orm_out, OUT_DIR / "T_CrystalResearcher_Shirt_ORM.png")
    print("[TEX V5] Shirt (2K, 3x micro-weave T_Carpenter_Linen)")


# ---------------------------------------------------------------------------
# 4. Weathered Dark Slate-Charcoal Field Trousers (2K, T_Carpenter_Twill — V5 Upgrade)
# ---------------------------------------------------------------------------
def build_trousers_maps(n: int = 2048):
    src_bc  = load_tiled_rgb(CARPENTER_TEX_DIR / "T_Carpenter_Twill_BC.png", n, repeat=3)
    src_n   = load_tiled_rgb(CARPENTER_TEX_DIR / "T_Carpenter_Twill_N.png", n, repeat=3)
    src_orm = load_tiled_rgb(CARPENTER_TEX_DIR / "T_Carpenter_Twill_ORM.png", n, repeat=3)

    n_wear = fbm(n, (5, 13, 30), (0.48, 0.34, 0.18), 641)
    n_fold = fbm(n, (8, 22, 52), (0.44, 0.36, 0.20), 661)
    n_dust = np.clip((fbm(n, (6, 16, 38), (0.45, 0.35, 0.20), 683) - 0.54) * 2.4, 0.0, 0.52)
    n_mud  = np.clip((fbm(n, (4, 12, 28), (0.50, 0.32, 0.18), 709) - 0.62) * 2.8, 0.0, 0.48)

    # Distinct dark slate-indigo-charcoal twill (crisp contrast against olive-charcoal coat & brown boots!)
    bc = recolor_scanned(src_bc, (0.155, 0.168, 0.192), contrast=1.24)
    bc = bc * (0.74 + 0.44 * n_wear[:, :, None]) * (0.88 + 0.22 * n_fold[:, :, None])
    dust_col = np.array([0.255, 0.242, 0.215], dtype=np.float32)
    mud_col  = np.array([0.112, 0.095, 0.078], dtype=np.float32)
    bc = bc * (1.0 - n_dust[:, :, None] * 0.52) + dust_col * (n_dust[:, :, None] * 0.52)
    bc = bc * (1.0 - n_mud[:, :, None] * 0.45) + mud_col * (n_mud[:, :, None] * 0.45)
    bc = np.clip(bc, 0.032, 0.40)

    n_out = blend_normals_rnm(src_n, height_to_normal_dx(n_fold * 0.6 + n_wear * 0.4, strength=1.45), det_w=0.52)

    ao = np.clip(src_orm[:, :, 0] * (0.80 + 0.22 * n_wear), 0.36, 1.0)
    rough = np.clip(0.84 + (src_orm[:, :, 1] - 0.80) * 0.50 + n_dust * 0.08 - n_mud * 0.12, 0.72, 0.96)
    orm_out = np.stack([ao, rough, np.zeros_like(rough)], axis=-1)

    save_rgb(bc, OUT_DIR / "T_CrystalResearcher_Trousers_BC.png")
    save_rgb(n_out, OUT_DIR / "T_CrystalResearcher_Trousers_N.png")
    save_rgb(orm_out, OUT_DIR / "T_CrystalResearcher_Trousers_ORM.png")
    print("[TEX V5] Trousers (2K, 3x micro-weave T_Carpenter_Twill)")


# ---------------------------------------------------------------------------
# 5. Aged Dark Brown Expedition Saddle Leather (2K, T_Workwear_Leather + Parchment/Cork — V5 Upgrade)
# ---------------------------------------------------------------------------
def build_leather_maps(n: int = 2048):
    # U [0.00..0.75]: Full-grain dark oiled saddle leather (belt, harness, satchel, holsters)
    # U [0.75..0.88]: Porous natural cork stoppers for specimen vials
    # U [0.88..1.00]: Aged crumpled geological survey parchment rolls in satchel
    src_bc  = load_tiled_rgb(WORKWEAR_TEX_DIR / "T_Workwear_Leather_BaseColor.png", n, repeat=3)
    src_n   = load_tiled_rgb(WORKWEAR_TEX_DIR / "T_Workwear_Leather_Normal.png", n, repeat=3)
    src_orm = load_tiled_rgb(WORKWEAR_TEX_DIR / "T_Workwear_Leather_ORM.png", n, repeat=3)

    n_wear = fbm(n, (5, 14, 34), (0.48, 0.34, 0.18), 751)
    n_scuf = np.clip((fbm(n, (10, 26, 60), (0.42, 0.36, 0.22), 769) - 0.62) * 3.0, 0.0, 0.55)
    n_cork = fbm(n, (16, 42, 96), (0.42, 0.36, 0.22), 797)
    n_pap  = fbm(n, (6, 16, 36), (0.50, 0.34, 0.16), 823)

    # Rich burnished chestnut-espresso oiled saddle leather w/ worn lighter scuff highlights!
    bc = recolor_scanned(src_bc, (0.275, 0.178, 0.118), contrast=1.18)
    bc = bc * (0.72 + 0.48 * n_wear[:, :, None])
    scuf_col = np.array([0.365, 0.255, 0.175], dtype=np.float32)
    bc = bc * (1.0 - n_scuf[:, :, None] * 0.45) + scuf_col * (n_scuf[:, :, None] * 0.45)
    n_out = blend_normals_rnm(src_n, height_to_normal_dx(n_wear * 0.7 + n_scuf * 0.3, strength=1.50), det_w=0.48)
    ao = np.clip(src_orm[:, :, 0] * (0.80 + 0.22 * n_wear), 0.35, 1.0)
    rough = np.clip(0.60 + (src_orm[:, :, 1] - 0.62) * 0.52 + n_scuf * 0.20 - (n_wear - 0.5) * 0.16, 0.46, 0.88)
    metal = np.zeros_like(rough)

    # Cork region: U in [0.75..0.88]
    u0_c, u1_c = int(n * 0.75), int(n * 0.88)
    cork_col = np.array([0.42, 0.30, 0.20], dtype=np.float32) * (0.68 + 0.55 * n_cork[:, u0_c:u1_c, None])
    bc[:, u0_c:u1_c] = np.clip(cork_col, 0.08, 0.68)
    n_out[:, u0_c:u1_c] = height_to_normal_dx(n_cork, strength=2.6)[:, u0_c:u1_c]
    rough[:, u0_c:u1_c] = 0.90

    # Survey parchment region: U in [0.88..1.00]
    u0_p = u1_c
    pap_col = np.array([0.62, 0.56, 0.44], dtype=np.float32) * (0.82 + 0.28 * n_pap[:, u0_p:, None])
    # Subtle geological contour survey ink lines on parchment
    yy_p, xx_p = np.mgrid[0:n, 0:(n - u0_p)].astype(np.float32)
    contour = (np.abs(np.sin(yy_p * 0.045 + n_pap[:, u0_p:] * 9.0)) < 0.055).astype(np.float32)
    ink_col = np.array([0.16, 0.14, 0.12], dtype=np.float32)
    bc[:, u0_p:] = np.clip(pap_col * (1.0 - contour[:, :, None] * 0.65) + ink_col * (contour[:, :, None] * 0.65), 0.06, 0.78)
    n_out[:, u0_p:] = height_to_normal_dx(n_pap, strength=1.4)[:, u0_p:]
    rough[:, u0_p:] = 0.92

    orm_out = np.stack([ao, rough, metal], axis=-1)
    save_rgb(bc, OUT_DIR / "T_CrystalResearcher_Leather_BC.png")
    save_rgb(n_out, OUT_DIR / "T_CrystalResearcher_Leather_N.png")
    save_rgb(orm_out, OUT_DIR / "T_CrystalResearcher_Leather_ORM.png")
    print("[TEX V3] Leather/Cork/Parchment (2K, T_Workwear_Leather donor)")


# ---------------------------------------------------------------------------
# 6. Rugged Mud-Weathered Expedition Boot Upper (2K, H1_RB_Suede + T_Carpenter_Boot)
# ---------------------------------------------------------------------------
def build_boot_upper_maps(n: int = 2048):
    # Real scanned nubuck/suede & full-grain boot leather! (H1_RB_Suede_NormalGL is OpenGL +Y -> flip G for UE DX -Y!)
    suede_bc  = load_rgb(HT_BOOT_TEX_DIR / "H1_RB_Suede_BaseColor.png", n)
    suede_n   = load_rgb(HT_BOOT_TEX_DIR / "H1_RB_Suede_NormalGL.png", n)
    suede_n[:, :, 1] = 1.0 - suede_n[:, :, 1]  # Convert OpenGL -> DirectX (-Y)
    suede_orm = load_rgb(HT_BOOT_TEX_DIR / "H1_RB_Suede_ORM.png", n)

    boot_bc   = load_tiled_rgb(CARPENTER_TEX_DIR / "T_Carpenter_Boot_BC.png", n, repeat=2)
    boot_n    = load_tiled_rgb(CARPENTER_TEX_DIR / "T_Carpenter_Boot_N.png", n, repeat=2)

    n_scuff = fbm(n, (6, 16, 38), (0.48, 0.34, 0.18), 863)
    n_mud   = np.clip((fbm(n, (7, 18, 44), (0.46, 0.34, 0.20), 907) - 0.54) * 2.4, 0.0, 0.55)

    # Blend suede + full-grain leather luminance, dye to V2 Concept Art muddy dark earth-brown expedition boot!
    bc_suede = recolor_scanned(suede_bc, (0.285, 0.215, 0.158), contrast=0.88)
    bc_grain = recolor_scanned(boot_bc,  (0.265, 0.195, 0.142), contrast=0.90)
    bc = bc_suede * 0.55 + bc_grain * 0.45
    bc = bc * (0.80 + 0.34 * n_scuff[:, :, None])
    mud_col = np.array([0.165, 0.142, 0.118], dtype=np.float32)
    bc = bc * (1.0 - n_mud[:, :, None] * 0.58) + mud_col * (n_mud[:, :, None] * 0.58)
    bc = np.clip(bc, 0.04, 0.44)

    n_out = blend_normals_rnm(suede_n, boot_n, det_w=0.65)
    ao = np.clip(suede_orm[:, :, 0] * (0.86 + 0.15 * n_scuff), 0.40, 1.0)
    # Matte oiled nubuck/suede boot leather: Roughness 0.76..0.92 (ZERO shiny plastic!)
    rough = np.clip(0.80 + (suede_orm[:, :, 1] - 0.80) * 0.40 + n_mud * 0.10, 0.72, 0.94)
    orm_out = np.stack([ao, rough, np.zeros_like(rough)], axis=-1)

    save_rgb(bc, OUT_DIR / "T_CrystalResearcher_BootUpper_BC.png")
    save_rgb(n_out, OUT_DIR / "T_CrystalResearcher_BootUpper_N.png")
    save_rgb(orm_out, OUT_DIR / "T_CrystalResearcher_BootUpper_ORM.png")
    print("[TEX V3] BootUpper (2K, H1_RB_Suede + T_Carpenter_Boot donor)")


# ---------------------------------------------------------------------------
# 7. Mud-Caked Lugged Rubber Outsole & Toe/Heel Rand (1K, H1_RB_Outsole + T_Carpenter_Sole)
# ---------------------------------------------------------------------------
def build_boot_sole_maps(n: int = 1024):
    src_bc  = load_rgb(HT_BOOT_TEX_DIR / "H1_RB_Outsole_BaseColor.png", n)
    src_n   = load_rgb(HT_BOOT_TEX_DIR / "H1_RB_Outsole_NormalGL.png", n)
    src_n[:, :, 1] = 1.0 - src_n[:, :, 1]  # Convert OpenGL -> DirectX (-Y)
    src_orm = load_rgb(HT_BOOT_TEX_DIR / "H1_RB_Outsole_ORM.png", n)

    sole_n  = load_tiled_rgb(CARPENTER_TEX_DIR / "T_Carpenter_Sole_N.png", n, repeat=2)
    n_mud   = np.clip((fbm(n, (6, 16, 38), (0.48, 0.34, 0.18), 941) - 0.48) * 2.2, 0.0, 0.60)

    bc = recolor_scanned(src_bc, (0.115, 0.105, 0.098), contrast=0.80)
    mud_col = np.array([0.195, 0.172, 0.145], dtype=np.float32)
    bc = bc * (1.0 - n_mud[:, :, None] * 0.55) + mud_col * (n_mud[:, :, None] * 0.55)
    bc = np.clip(bc, 0.03, 0.28)

    n_out = blend_normals_rnm(src_n, sole_n, det_w=0.60)
    ao = np.clip(src_orm[:, :, 0] * 0.92, 0.40, 1.0)
    rough = np.clip(0.84 + n_mud * 0.08, 0.78, 0.96)
    orm_out = np.stack([ao, rough, np.zeros_like(rough)], axis=-1)

    save_rgb(bc, OUT_DIR / "T_CrystalResearcher_BootSole_BC.png")
    save_rgb(n_out, OUT_DIR / "T_CrystalResearcher_BootSole_N.png")
    save_rgb(orm_out, OUT_DIR / "T_CrystalResearcher_BootSole_ORM.png")
    print("[TEX V3] BootSole (1K, H1_RB_Outsole + T_Carpenter_Sole donor)")


# ---------------------------------------------------------------------------
# 8. Tarnished Oxidized Antique Brass & Aged Iron Hardware (1K, T_Workwear_Brass)
# ---------------------------------------------------------------------------
def build_brass_maps(n: int = 1024):
    src_bc  = load_rgb(WORKWEAR_TEX_DIR / "T_Workwear_Brass_BaseColor.png", n)
    src_n   = load_rgb(WORKWEAR_TEX_DIR / "T_Workwear_Brass_Normal.png", n)
    src_orm = load_rgb(WORKWEAR_TEX_DIR / "T_Workwear_Brass_ORM.png", n)

    n_pat = fbm(n, (8, 22, 48), (0.48, 0.34, 0.18), 991)
    # Dark oxidized tarnished bronze-brass (ZERO cartoonish neon-yellow glare!)
    bc = recolor_scanned(src_bc, (0.42, 0.33, 0.21), contrast=0.85)
    bc = bc * (0.72 + 0.44 * n_pat[:, :, None])
    bc = np.clip(bc, 0.08, 0.58)

    ao = np.clip(src_orm[:, :, 0] * (0.82 + 0.18 * n_pat), 0.40, 1.0)
    rough = np.clip(0.46 + (1.0 - n_pat) * 0.20, 0.38, 0.72)
    metal = np.clip(0.88 - (1.0 - n_pat) * 0.16, 0.65, 0.94)
    orm_out = np.stack([ao, rough, metal], axis=-1)

    save_rgb(bc, OUT_DIR / "T_CrystalResearcher_Brass_BC.png")
    save_rgb(src_n, OUT_DIR / "T_CrystalResearcher_Brass_N.png")
    save_rgb(orm_out, OUT_DIR / "T_CrystalResearcher_Brass_ORM.png")
    print("[TEX V3] Brass (1K, T_Workwear_Brass donor)")


def main():
    build_skin_maps(2048)
    build_coat_maps(2048)
    build_shirt_maps(2048)
    build_trousers_maps(2048)
    build_leather_maps(2048)
    build_boot_upper_maps(2048)
    build_boot_sole_maps(1024)
    build_brass_maps(1024)
    print(f"[ALL DONE] 8 V3 scanned-donor PBR texture sets written -> {OUT_DIR}")


if __name__ == "__main__":
    main()
