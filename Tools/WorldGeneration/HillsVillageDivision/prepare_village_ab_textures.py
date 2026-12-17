"""Generate 1K Narrative Decal Textures + Pack AI Notice Parchment PBR for Village A+B Upgrade:
Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageAB_R1/Textures/:
  1. T_VDV2_NoticePaperAAA_{BC,N,ORM}.png     (1024x1024 from Nano Banana AI parchment sheet + paper fiber normal/ORM!)
  2. T_VDV2_Decal_WagonRuts_{BC,N,Mask}.png   (1024x1024 twin muddy carriage ruts + hoof prints + feathered elliptical mask!)
  3. T_VDV2_Decal_HayLitter_{BC,N,Mask}.png   (1024x1024 golden scattered straw/hay blades + feathered organic alpha mask!)
  4. T_VDV2_Decal_WallStain_{BC,Mask}.png     (1024x1024 vertical eaves rain runoff, damp moss & lime efflorescence wall streaks!)
Total GPU streaming footprint: ~2.6 MiB!
"""
from __future__ import annotations

import math
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageAB_R1/Textures")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def value_noise_2d(h: int, w: int, grid: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.random((grid + 1, grid + 1), dtype=np.float32)
    y = np.linspace(0, grid, h, endpoint=False, dtype=np.float32)
    x = np.linspace(0, grid, w, endpoint=False, dtype=np.float32)
    yi = np.floor(y).astype(np.int32)
    xi = np.floor(x).astype(np.int32)
    fy = (y - yi)[:, None]
    fx = (x - xi)[None, :]
    sy = fy * fy * (3.0 - 2.0 * fy)
    sx = fx * fx * (3.0 - 2.0 * fx)
    v00 = g[yi[:, None], xi[None, :]]
    v10 = g[yi[:, None], xi[None, :] + 1]
    v01 = g[yi[:, None] + 1, xi[None, :]]
    v11 = g[yi[:, None] + 1, xi[None, :] + 1]
    return (v00 * (1 - sx) + v10 * sx) * (1 - sy) + (v01 * (1 - sx) + v11 * sx) * sy


def fbm(n: int, octaves: list[tuple[int, float]], seed: int) -> np.ndarray:
    acc = np.zeros((n, n), dtype=np.float32)
    tot = 0.0
    for idx, (g, w) in enumerate(octaves):
        acc += value_noise_2d(n, n, g, seed + idx * 31) * w
        tot += w
    return acc / max(1e-6, tot)


def height_to_dx_normal(h: np.ndarray, strength: float = 3.0) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    # DirectX normal (+X right, -Y up -> flip gy for UE DirectX convention)
    nx = -gx
    ny = gy
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.stack([(nx * inv * 0.5 + 0.5), (ny * inv * 0.5 + 0.5), (nz * inv * 0.5 + 0.5)], axis=-1)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def build_notice_paper_pbr(ai_src: Path):
    raw = Image.open(ai_src).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
    # Tightly crop each of the 4 flyers INSIDE its parchment borders (eliminates dark outer gap around quadrants!)
    # Source rects (x0, y0, x1, y1) measured cleanly from the 1024x1024 atlas:
    crops = [
        (30,  32,  480, 484),   # Top-Left:  Frontier walled village map + compass + wax seal
        (560, 32,  968, 484),   # Top-Right: Hooded bandit woodcut wanted poster + wax seal
        (58,  536, 456, 992),   # Bot-Left:  Anvil + wheat trade ledger
        (562, 536, 968, 992),   # Bot-Right: Heraldic Normandy decree
    ]
    out_img = Image.new("RGB", (1024, 1024))
    dests = [(0, 0), (512, 0), (0, 512), (512, 512)]
    for idx, (box, (dx, dy)) in enumerate(zip(crops, dests)):
        sub = raw.crop(box).resize((512, 512), Image.Resampling.LANCZOS)
        # Softly weather/smudge ONLY the pseudo-Latin text blocks in Q1 (bandit) & Q3 (decree) into faded antique calligraphy
        if idx == 1:
            for tb in ((255, 20, 495, 255), (20, 260, 495, 425)):
                reg = sub.crop(tb).filter(ImageFilter.GaussianBlur(1.5))
                sub.paste(reg, tb)
        elif idx == 3:
            tb = (35, 130, 485, 485)
            reg = sub.crop(tb).filter(ImageFilter.GaussianBlur(1.6))
            sub.paste(reg, tb)
        out_img.paste(sub, (dx, dy))

    arr = np.asarray(out_img, dtype=np.float32) / 255.0
    # Normandy muted tonal grounding (prevents blown-out white paper under bright sunlight)
    arr = np.clip(arr * np.array([0.82, 0.78, 0.70], dtype=np.float32), 0.04, 0.86)
    Image.fromarray((arr * 255.0).astype(np.uint8)).save(OUT_DIR / "T_VDV2_NoticePaperAAA_BC.png")

    luma = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    grain = fbm(1024, [(24, 0.45), (64, 0.35), (160, 0.20)], seed=801)
    h = np.clip(grain * 0.72 + luma * 0.28, 0.0, 1.0)
    nrm = height_to_dx_normal(h, strength=2.4)
    Image.fromarray(nrm).save(OUT_DIR / "T_VDV2_NoticePaperAAA_N.png")

    ao = np.clip(0.84 + 0.16 * luma, 0.65, 1.0)
    rough = np.clip(0.82 + 0.14 * grain - 0.08 * (1.0 - luma), 0.72, 0.96)
    metal = np.zeros_like(rough)
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8)).save(OUT_DIR / "T_VDV2_NoticePaperAAA_ORM.png")
    print("[TEX] Built T_VDV2_NoticePaperAAA_{BC,N,ORM} (1024, edge-to-edge weathered flyers)", flush=True)


def build_wagon_ruts_decal():
    """Twin muddy Normandy carriage wheel tracks running along texture Y (aligned with Decal Pitch=-90 Yaw road direction!)."""
    N = 1024
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / float(N - 1)  # x=across road (UV.u), y=along road (UV.v)
    n_macro = fbm(N, [(8, 0.50), (24, 0.32), (64, 0.18)], seed=901)
    n_micro = fbm(N, [(48, 0.55), (128, 0.45)], seed=902)
    wobble = (n_macro - 0.5) * 0.045

    d1 = np.abs(x - (0.27 + wobble))
    d2 = np.abs(x - (0.73 - wobble * 0.8))
    rut1 = np.exp(-((d1 / 0.068) ** 2))
    rut2 = np.exp(-((d2 / 0.068) ** 2))
    berm1 = np.exp(-(((d1 - 0.095) / 0.042) ** 2)) * 0.55
    berm2 = np.exp(-(((d2 - 0.095) / 0.042) ** 2)) * 0.55

    # Subtle horse hoof depressions along the center lane (x ~ 0.50) running along y
    hoof = np.zeros((N, N), dtype=np.float32)
    rng = np.random.default_rng(905)
    for k in range(18):
        hy = 0.08 + k * 0.048 + rng.uniform(-0.012, 0.012)
        hx = 0.50 + (0.045 if k % 2 == 0 else -0.045) + rng.uniform(-0.015, 0.015)
        hd = np.sqrt(((y - hy) / 0.020) ** 2 + ((x - hx) / 0.028) ** 2)
        hoof = np.maximum(hoof, np.clip(1.0 - hd, 0.0, 1.0) ** 1.6 * 0.72)

    # Feathered longitudinal fade along Y (road ends) & soft cross-fade along X (road shoulders)
    fade_y = np.clip(np.minimum(y / 0.16, (1.0 - y) / 0.16), 0.0, 1.0)
    fade_y = fade_y * fade_y * (3.0 - 2.0 * fade_y)
    fade_x = np.clip(np.minimum(x / 0.12, (1.0 - x) / 0.12), 0.0, 1.0)
    fade_x = fade_x * fade_x * (3.0 - 2.0 * fade_x)

    track_core = np.clip(np.maximum(rut1, rut2) * (0.72 + 0.35 * n_macro) + hoof * 0.65, 0.0, 1.0)
    berm_core = np.clip(np.maximum(berm1, berm2) * (0.65 + 0.35 * n_micro), 0.0, 1.0)
    mask = np.clip((track_core * 0.88 + berm_core * 0.45) * fade_x * fade_y, 0.0, 1.0)

    # Height: depressed dark muddy rut trough (-), raised dry earthy berm (+), pebbled grit
    h = np.clip(0.55 - track_core * 0.38 + berm_core * 0.24 + (n_micro - 0.5) * 0.16, 0.0, 1.0)
    nrm = height_to_dx_normal(h, strength=5.5)

    # Earthy Normandy dark damp-mud rut color + dusty clay shoulder berm
    mud_col = np.array([0.115, 0.095, 0.072], dtype=np.float32)
    berm_col = np.array([0.245, 0.205, 0.148], dtype=np.float32)
    t_mix = np.clip(track_core / (track_core + berm_core + 1e-4), 0.0, 1.0)[..., None]
    bc = berm_col * (1.0 - t_mix) + mud_col * t_mix
    bc *= (0.84 + 0.30 * n_micro[..., None])

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8)).save(OUT_DIR / "T_VDV2_Decal_WagonRuts_BC.png")
    Image.fromarray(nrm).save(OUT_DIR / "T_VDV2_Decal_WagonRuts_N.png")
    # Pack Mask: R=Opacity, G=Roughness (smooth damp mud inside ruts ~0.46, rough berm ~0.88), B=Height
    rough = np.clip(0.88 - track_core * 0.40 + (n_micro - 0.5) * 0.08, 0.38, 0.94)
    pmask = np.stack([mask, rough, h], axis=-1)
    Image.fromarray(np.clip(pmask * 255.0, 0, 255).astype(np.uint8)).save(OUT_DIR / "T_VDV2_Decal_WagonRuts_Mask.png")
    print("[TEX] Built T_VDV2_Decal_WagonRuts_{BC,N,Mask} (1024)", flush=True)


def build_hay_litter_decal():
    """Scattered golden Normandy straw/hay wisps for feed troughs, stable & mill yards."""
    N = 1024
    col_img = Image.new("RGB", (N, N), (88, 72, 42))
    msk_img = Image.new("L", (N, N), 0)
    h_img   = Image.new("L", (N, N), 40)
    dc, dm, dh = ImageDraw.Draw(col_img), ImageDraw.Draw(msk_img), ImageDraw.Draw(h_img)

    rng = np.random.default_rng(930)
    # 1,600 overlapping crisp golden/oat/weathered straw blades concentrated toward center with soft radial scatter!
    for i in range(1650):
        ang_r = rng.uniform(0, 2.0 * math.pi)
        rad = (rng.random() ** 0.72) * 0.42
        cx = (0.5 + math.cos(ang_r) * rad) * N
        cy = (0.5 + math.sin(ang_r) * rad) * N
        length = rng.uniform(34.0, 108.0)
        theta = rng.uniform(0, 2.0 * math.pi)
        bend = rng.uniform(-14.0, 14.0)
        x0 = cx - math.cos(theta) * length * 0.5
        y0 = cy - math.sin(theta) * length * 0.5
        x1 = cx + math.cos(theta) * length * 0.5
        y1 = cy + math.sin(theta) * length * 0.5
        xm = cx - math.sin(theta) * bend
        ym = cy + math.cos(theta) * bend
        w = int(rng.integers(2, 6))
        shade = rng.uniform(0.62, 1.08)
        cr = int(np.clip(172 * shade + rng.uniform(-14, 14), 60, 218))
        cg = int(np.clip(140 * shade + rng.uniform(-12, 12), 48, 184))
        cb = int(np.clip(74  * shade + rng.uniform(-10, 10), 26, 118))
        dc.line([(x0, y0), (xm, ym), (x1, y1)], fill=(cr, cg, cb), width=w)
        dm.line([(x0, y0), (xm, ym), (x1, y1)], fill=int(rng.integers(185, 255)), width=w)
        dh.line([(x0, y0), (xm, ym), (x1, y1)], fill=int(rng.integers(140, 245)), width=w)

    # Soft radial boundary falloff so zero rectangular decal edges ever appear
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / float(N - 1)
    r = np.hypot(x - 0.5, y - 0.5) / 0.48
    rad_fade = np.clip(1.0 - np.clip((r - 0.58) / 0.42, 0.0, 1.0), 0.0, 1.0)
    rad_fade = rad_fade * rad_fade * (3.0 - 2.0 * rad_fade)

    m_arr = (np.asarray(msk_img.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0) * rad_fade
    h_arr = (np.asarray(h_img.filter(ImageFilter.GaussianBlur(0.9)), dtype=np.float32) / 255.0) * rad_fade
    nrm = height_to_dx_normal(h_arr, strength=5.0)

    col_img.save(OUT_DIR / "T_VDV2_Decal_HayLitter_BC.png")
    Image.fromarray(nrm).save(OUT_DIR / "T_VDV2_Decal_HayLitter_N.png")
    rough = np.full_like(m_arr, 0.86)
    pmask = np.stack([m_arr, rough, h_arr], axis=-1)
    Image.fromarray(np.clip(pmask * 255.0, 0, 255).astype(np.uint8)).save(OUT_DIR / "T_VDV2_Decal_HayLitter_Mask.png")
    print("[TEX] Built T_VDV2_Decal_HayLitter_{BC,N,Mask} (1024)", flush=True)


def build_wall_stain_decal():
    """Vertical rain-drip streaking, damp dark moss & lime runoff for stone walls (Division weathering)."""
    N = 1024
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / float(N - 1)
    # Anisotropic vertical streaks (high freq X, low freq Y!)
    n_x = value_noise_2d(N, N, 42, 951) * 0.55 + value_noise_2d(N, N, 96, 952) * 0.45
    # Stretch vertically by blurring or sampling low-Y noise
    n_vert = value_noise_2d(N, N, 8, 953)
    # Create sharp vertical streak columns from 1D noise across X modulated by Y decay!
    rng = np.random.default_rng(955)
    col_1d = np.zeros(N, dtype=np.float32)
    for k in range(36):
        cx = rng.uniform(0.10, 0.90)
        cw = rng.uniform(0.008, 0.036)
        amp = rng.uniform(0.45, 1.0)
        col_1d = np.maximum(col_1d, amp * np.exp(-(((np.linspace(0, 1, N) - cx) / cw) ** 2)))
    # Top-down runoff gravity decay (strong near eaves y=0.05..0.25, feathery tails dripping to y=0.92!)
    drip_len = 0.35 + 0.55 * col_1d[None, :] * (0.65 + 0.35 * n_vert)
    v_decay = np.clip(1.0 - np.clip((y - 0.10) / np.maximum(0.15, drip_len), 0.0, 1.0), 0.0, 1.0) ** 1.35
    top_fade = np.clip(y / 0.12, 0.0, 1.0)
    side_fade = np.clip(np.minimum(x / 0.14, (1.0 - x) / 0.14), 0.0, 1.0)
    side_fade = side_fade * side_fade * (3.0 - 2.0 * side_fade)

    fine = fbm(N, [(16, 0.5), (48, 0.3), (128, 0.2)], seed=960)
    mask = np.clip(col_1d[None, :] * v_decay * top_fade * side_fade * (0.55 + 0.65 * fine), 0.0, 0.92)

    # Blend dark damp soot-olive rain runoff + subtle mossy green-brown core
    dark_damp = np.array([0.055, 0.058, 0.044], dtype=np.float32)
    moss_tint = np.array([0.095, 0.118, 0.058], dtype=np.float32)
    m_mix = np.clip(fine * 1.35 - 0.25, 0.0, 1.0)[..., None]
    bc = dark_damp * (1.0 - m_mix) + moss_tint * m_mix

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8)).save(OUT_DIR / "T_VDV2_Decal_WallStain_BC.png")
    rough = np.clip(0.58 - mask * 0.22 + (fine - 0.5) * 0.10, 0.34, 0.85)
    pmask = np.stack([mask, rough, fine], axis=-1)
    Image.fromarray(np.clip(pmask * 255.0, 0, 255).astype(np.uint8)).save(OUT_DIR / "T_VDV2_Decal_WallStain_Mask.png")
    print("[TEX] Built T_VDV2_Decal_WallStain_{BC,Mask} (1024)", flush=True)


def main():
    if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
        build_notice_paper_pbr(Path(sys.argv[1]))
    else:
        print("[WARN] No AI notice parchment source passed; skipping NoticePaper PBR", flush=True)
    build_wagon_ruts_decal()
    build_hay_litter_decal()
    build_wall_stain_decal()
    print("VILLAGE_AB_TEXTURES_OK", flush=True)


if __name__ == "__main__":
    main()
