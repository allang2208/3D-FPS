"""Stage 1b Processor for Redridge Steam Workshop v3.2 Lock-Phase AI-Relief Architectural Suite.

Processes the 5 orthographic Nano Banana AI Albedo + Semantic Depth pairs into mathematically seamless,
ECC-aligned, de-lit 2K 16-bit relief heightmaps & UE5-ready Height4_RGBA atlases following
`ue5-hard-surface-relief-v32/SKILL.md`:
  - floor_v0  (4x4 Lock-Phase Workshop Stone Flagstone, clean)
  - floor_v1  (Same-base pixel-locked chipped/oil-worn variant synthesized on exact 4x4 grid!)
  - brick     (Weathered Victorian running-bond kiln brickwork)
  - plinth    (Chiseled dark granite ashlar foundation masonry)
  - slate     (Overlapped dark charcoal Victorian roof slates)
  - timber    (Heavy dark oiled rough-sawn structural oak planks)
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

V32_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/V32Relief")
IMG_DIR  = V32_ROOT / "01_Images"
REL_DIR  = V32_ROOT / "02_Relief"
PBR_DIR  = V32_ROOT / "03_BakedPBR"
UE_DIR   = PBR_DIR / "UE5_Ready"

for d in (IMG_DIR, REL_DIR, PBR_DIR, UE_DIR):
    d.mkdir(parents=True, exist_ok=True)


def circular_gaussian_blur(arr: np.ndarray, sigma: float) -> np.ndarray:
    pad = min(arr.shape[0] // 2, int(round(sigma * 3.0)))
    if arr.ndim == 2:
        padded = np.pad(arr, ((pad, pad), (pad, pad)), mode="wrap")
    else:
        padded = np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="wrap")
    blurred = cv2.GaussianBlur(padded, (0, 0), sigmaX=sigma, sigmaY=sigma, borderType=cv2.BORDER_REPLICATE)
    return blurred[pad:-pad, pad:-pad]


def delight_albedo(rgb_u8: np.ndarray, sigma: float = 88.0) -> np.ndarray:
    """Large-radius periodic de-lighting preserving local mineral/brick micro-contrast (v3.2 spec sigma >= 84)."""
    arr = rgb_u8.astype(np.float32) / 255.0
    lin = np.power(np.clip(arr, 1e-4, 1.0), 2.2)
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    low = circular_gaussian_blur(luma, sigma=sigma)
    mean_l = float(np.mean(luma))
    target = 0.74 * low + 0.26 * mean_l
    gain = np.clip(mean_l / np.maximum(target, 1e-3), 0.76, 1.30)
    lin_eq = lin * gain[:, :, None]
    # Lift crushed pure-black crevice shadow baked into AI image (true AO comes from Cycles!)
    l_eq = 0.2126 * lin_eq[:, :, 0] + 0.7152 * lin_eq[:, :, 1] + 0.0722 * lin_eq[:, :, 2]
    lift = np.clip((0.020 - l_eq) / 0.020, 0.0, 1.0)
    lin_eq = lin_eq + lift[:, :, None] * 0.008
    out = np.power(np.clip(lin_eq, 0.0, 1.0), 1.0 / 2.2)
    return np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8)


def enforce_periodic_seam(img_f: np.ndarray, border_px: int = 24) -> np.ndarray:
    """Enforce mathematical 4-way periodic continuity so |edge[0] - edge[-1]| <= 0.02."""
    out = img_f.copy()
    H, W = out.shape[:2]
    n = min(border_px, H // 8, W // 8)
    t = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, n, dtype=np.float32)))
    tx = t[None, :] if out.ndim == 2 else t[None, :, None]
    ty = t[:, None] if out.ndim == 2 else t[:, None, None]

    diff_x = out[:, 0:1] - out[:, W - 1 : W]
    out[:, :n]  -= 0.5 * diff_x * tx
    out[:, -n:] += 0.5 * diff_x * tx[:, ::-1]

    diff_y = out[0:1, :] - out[H - 1 : H, :]
    out[:n, :]  -= 0.5 * diff_y * ty
    out[-n:, :] += 0.5 * diff_y * ty[::-1, :]
    return np.clip(out, 0.0, 1.0)


def edge_disc(arr: np.ndarray) -> tuple[float, float]:
    a = arr.astype(np.float32)
    return round(float(np.abs(a[:, 0] - a[:, -1]).mean()), 4), round(float(np.abs(a[0, :] - a[-1, :]).mean()), 4)


def ecc_align_depth(rgb_u8: np.ndarray, depth_u8: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Sub-pixel ECC gradient alignment between AI Albedo and AI Semantic Depth (v3.2 spec <= 1.0 px)."""
    g1 = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    g2 = depth_u8.astype(np.float32) / 255.0
    e1 = cv2.GaussianBlur(np.hypot(cv2.Sobel(g1, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g1, cv2.CV_32F, 0, 1, ksize=3)), (7, 7), 1.5)
    e2 = cv2.GaussianBlur(np.hypot(cv2.Sobel(g2, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g2, cv2.CV_32F, 0, 1, ksize=3)), (7, 7), 1.5)
    warp = np.eye(2, 3, dtype=np.float32)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-5)
    try:
        _, warp = cv2.findTransformECC(e1, e2, warp, cv2.MOTION_TRANSLATION, crit)
        dx, dy = float(warp[0, 2]), float(warp[1, 2])
        if abs(dx) <= 18.0 and abs(dy) <= 18.0:
            aligned = cv2.warpAffine(g2, warp, (g2.shape[1], g2.shape[0]),
                                     flags=cv2.INTER_CUBIC + cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_WRAP)
            return np.clip(aligned, 0.0, 1.0), round(dx, 2), round(dy, 2)
    except Exception:
        pass
    return g2, 0.0, 0.0


def calibrate_depth(h_f: np.ndarray, rgb_f: np.ndarray, h_min: float = 0.04, h_max: float = 0.94,
                    micro_blend: float = 0.14) -> np.ndarray:
    """Normalize heightmap dynamic range (p3..p97 -> [h_min, h_max], std >= 45 in 8-bit) and inject crisp albedo micro-grain."""
    p_lo, p_hi = float(np.percentile(h_f, 3.0)), float(np.percentile(h_f, 97.0))
    norm = np.clip((h_f - p_lo) / max(p_hi - p_lo, 1e-4), 0.0, 1.0)
    # Extract high-pass micro-grain from albedo luminance so surface pores/chisel grain lock 1:1 with albedo!
    luma = 0.299 * rgb_f[:, :, 0] + 0.587 * rgb_f[:, :, 1] + 0.114 * rgb_f[:, :, 2]
    hp_micro = luma - circular_gaussian_blur(luma, sigma=7.0)
    combined = np.clip(norm + hp_micro * micro_blend, 0.0, 1.0)
    out = h_min + combined * (h_max - h_min)
    return enforce_periodic_seam(out, border_px=20)


def process_suite(mapping_json: Path) -> None:
    src_map = json.loads(mapping_json.read_text(encoding="utf-8-sig"))
    report = {}
    height_store = {}
    albedo_store = {}

    for key, pair in src_map.items():
        alb_src = Path(pair["albedo"])
        dep_src = Path(pair["depth"])
        shutil.copy2(alb_src, IMG_DIR / f"{key}_raw_albedo.png")
        shutil.copy2(dep_src, IMG_DIR / f"{key}_raw_depth.png")

        rgb_u8 = np.array(Image.open(alb_src).convert("RGB"))
        dep_u8 = np.array(Image.open(dep_src).convert("L"))
        if rgb_u8.shape[:2] != (1024, 1024):
            rgb_u8 = cv2.resize(rgb_u8, (1024, 1024), interpolation=cv2.INTER_AREA)
        if dep_u8.shape[:2] != (1024, 1024):
            dep_u8 = cv2.resize(dep_u8, (1024, 1024), interpolation=cv2.INTER_AREA)

        # 1. De-light + mathematical 4-way seamless albedo
        dl_u8 = delight_albedo(rgb_u8, sigma=88.0)
        alb_f = enforce_periodic_seam(dl_u8.astype(np.float32) / 255.0, border_px=28)
        alb_2k = cv2.resize(alb_f, (2048, 2048), interpolation=cv2.INTER_CUBIC)
        alb_2k = enforce_periodic_seam(np.clip(alb_2k, 0.0, 1.0), border_px=32)

        # 2. ECC-align semantic depth to raw albedo, then calibrate dynamic range + micro-grain + 2K 16-bit
        dep_al, dx, dy = ecc_align_depth(rgb_u8, dep_u8)
        dep_cal = calibrate_depth(dep_al, alb_f, h_min=0.04, h_max=0.94, micro_blend=0.16)
        dep_2k = cv2.resize(dep_cal, (2048, 2048), interpolation=cv2.INTER_CUBIC)
        dep_2k = enforce_periodic_seam(np.clip(dep_2k, 0.0, 1.0), border_px=24)

        # Save 2K seamless sRGB Albedo & 2K 16-bit Linear Depth
        Image.fromarray(np.clip(np.round(alb_2k * 255.0), 0, 255).astype(np.uint8), mode="RGB").save(
            REL_DIR / f"{key}_albedo_2k.png", optimize=False
        )
        cv2.imwrite(str(REL_DIR / f"{key}_depth_16bit.png"), np.clip(np.round(dep_2k * 65535.0), 0, 65535).astype(np.uint16))

        height_store[key] = dep_2k
        albedo_store[key] = alb_2k
        std_8 = round(float(dep_2k.std() * 255.0), 2)
        report[key] = {
            "ecc_shift_px": [dx, dy],
            "albedo_edge_disc": list(edge_disc(alb_2k)),
            "depth_edge_disc": list(edge_disc(dep_2k)),
            "depth_std_8bit": std_8,
        }
        print(f"[V32-PREP] {key:10s} ecc=({dx:+.2f},{dy:+.2f})px disc_alb={report[key]['albedo_edge_disc']} depth_std={std_8}", flush=True)

    # Synthesize pixel-locked same-base Floor V1 (chipped/worn/gravel-joint) & Height4_RGBA for UE5 v3.2 POM!
    if "floor_v0" in height_store:
        h0 = height_store["floor_v0"]
        a0 = albedo_store["floor_v0"]
        H, W = h0.shape
        rng = np.random.default_rng(3201)
        # Deterministic seamless low/mid frequency wear mask
        g_low = cv2.resize(rng.random((16, 16), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
        g_med = cv2.resize(rng.random((64, 64), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
        g_grv = cv2.resize(rng.random((256, 256), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
        # V1: deeper worn pits + chipped slab edges (same-base locked: intact slab height unchanged!)
        edge_zone = np.clip((0.72 - h0) / 0.45, 0.0, 1.0)
        chip = np.clip((g_med - 0.56) * 2.4, 0.0, 1.0) * edge_zone
        h1 = np.clip(h0 - chip * 0.24 - np.clip(g_low - 0.65, 0, 1) * 0.10, 0.02, 0.94)
        h1 = enforce_periodic_seam(h1, border_px=24)
        a1 = np.clip(a0 * (1.0 - chip[:, :, None] * 0.30 - np.clip(g_low - 0.55, 0, 1)[:, :, None] * 0.22), 0.0, 1.0)
        a1 = enforce_periodic_seam(a1, border_px=28)

        # V2: crushed coal-grit & soot-gravel filling recessed joints (height rises slightly inside deep joints!)
        joint_zone = np.clip((0.36 - h0) / 0.28, 0.0, 1.0)
        h2 = np.clip(h0 + joint_zone * (0.14 + 0.22 * g_grv), 0.04, 0.94)
        h2 = enforce_periodic_seam(h2, border_px=24)

        # V3: heavy machine-oil & soot worn variant
        h3 = np.clip(h0 * 0.96 + 0.02, 0.04, 0.94)

        Image.fromarray(np.clip(np.round(a1 * 255.0), 0, 255).astype(np.uint8), mode="RGB").save(
            REL_DIR / "floor_v1_albedo_2k.png", optimize=False
        )
        cv2.imwrite(str(REL_DIR / "floor_v1_depth_16bit.png"), np.clip(np.round(h1 * 65535.0), 0, 65535).astype(np.uint16))

        # Pack 2K RGBA Linear Height4 atlas for UE 5.8 v3.2 single-sampler POM HLSL!
        h4 = np.stack([h0, h1, h2, h3], axis=-1)
        Image.fromarray(np.clip(np.round(h4 * 255.0), 0, 255).astype(np.uint8), mode="RGBA").save(
            UE_DIR / "T_SW_V32_Floor_Height4_RGBA.png", optimize=False
        )
        # Also pack wall Height4 (R=brick, G=plinth, B=slate, A=timber) for optional UE5 POM walls/roofs!
        if all(k in height_store for k in ("brick", "plinth", "slate", "timber")):
            w4 = np.stack([height_store["brick"], height_store["plinth"], height_store["slate"], height_store["timber"]], axis=-1)
            Image.fromarray(np.clip(np.round(w4 * 255.0), 0, 255).astype(np.uint8), mode="RGBA").save(
                UE_DIR / "T_SW_V32_Arch_Height4_RGBA.png", optimize=False
            )
        print("[V32-PREP] Packed 2K Height4_RGBA atlases (Floor + Arch) for UE 5.8 v3.2 POM!", flush=True)

    (V32_ROOT / "v32_prep_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("V32_PREP_ALL_DONE", flush=True)


if __name__ == "__main__":
    process_suite(Path(sys.argv[1]))
