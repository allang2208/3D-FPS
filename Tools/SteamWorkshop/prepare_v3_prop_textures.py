"""Prepare V3 High-Detail Workshop Prop PBR Textures (2K sRGB BC, Linear ORM, DirectX -Y Normal).

Archives & converts the Nano Banana generated textures into UE5-standard 2K PBR packs in
`F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures/`:
  - T_SW_Blueprint_SteamHammer_BC.png   (1:1 vintage sepia drop-hammer & sword-blank die schematic)
  - T_SW_Blueprint_Gunsmith_BC.png      (1:1 Prussian-blue precision firearm action & gear blueprint)
  - T_SW_FineHardwood_{BC,ORM,N}.png    (oiled walnut butcher-block workbench & machinist cabinet wood)
  - T_SW_ForgeIron_{BC,ORM,N}.png       (heavily weathered soot-blackened hammered & heat-blued furnace sheet-iron)
  - T_SW_LogBark_{BC,ORM,N}.png         (rough oak firewood bark)
  - T_SW_LogEndGrain_{BC,ORM,N}.png     (concentric oak annual growth-ring cut-log ends)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")
TEX_DIR.mkdir(parents=True, exist_ok=True)
RES = 2048


def enforce_seamless(arr: np.ndarray, b: int = 24) -> np.ndarray:
    out = arr.copy()
    H, W = out.shape[:2]
    t = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, b, dtype=np.float32)))
    tx = t[None, :] if out.ndim == 2 else t[None, :, None]
    ty = t[:, None] if out.ndim == 2 else t[:, None, None]
    dx = out[:, 0:1] - out[:, W - 1 : W]
    out[:, :b]  -= 0.5 * dx * tx
    out[:, -b:] += 0.5 * dx * tx[:, ::-1]
    dy = out[0:1, :] - out[H - 1 : H, :]
    out[:b, :]  -= 0.5 * dy * ty
    out[-b:, :] += 0.5 * dy * ty[::-1, :]
    return np.clip(out, 0.0, 1.0)


def height_to_normal_dx(h: np.ndarray, strength: float) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -gx; ny = gy; nz = np.ones_like(h, dtype=np.float32)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([0.5 * (nx / ln) + 0.5, 0.5 * (ny / ln) + 0.5, 0.5 * (nz / ln) + 0.5], axis=-1)


def save_u8(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8), mode="RGB").save(path, optimize=False)


def gauss_blur(img: np.ndarray, sigma: float, seamless: bool) -> np.ndarray:
    if not seamless:
        return cv2.GaussianBlur(img, (0, 0), sigmaX=sigma, borderType=cv2.BORDER_REPLICATE)
    pad = min(int(round(sigma * 3.0)), img.shape[0] // 2)
    padded = cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_WRAP)
    blurred = cv2.GaussianBlur(padded, (0, 0), sigmaX=sigma, borderType=cv2.BORDER_REPLICATE)
    return blurred[pad:-pad, pad:-pad]


def build_pbr_from_albedo(src_path: Path, prefix: str, seamless: bool, n_str: float,
                          rgh_lo: float, rgh_hi: float, met_base: float = 0.0, rust_met_drop: bool = False) -> None:
    rgb = np.array(Image.open(src_path).convert("RGB"), dtype=np.float32) / 255.0
    if rgb.shape[:2] != (RES, RES):
        rgb = cv2.resize(rgb, (RES, RES), interpolation=cv2.INTER_CUBIC)
    if seamless:
        rgb = enforce_seamless(rgb, b=28)

    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    # Multi-scale high-pass + mid-frequency heightfield from real photographic surface texture
    low = gauss_blur(luma, 42.0, seamless)
    med = gauss_blur(luma, 6.0, seamless)
    h = np.clip(0.50 + (luma - low) * 1.45 + (luma - med) * 1.25, 0.0, 1.0)
    if seamless:
        h = enforce_seamless(h, b=20)

    ao = np.clip(0.42 + 0.68 * np.clip(luma / max(float(np.percentile(luma, 85)), 0.15), 0.0, 1.0), 0.28, 1.0)
    rgh = np.clip(rgh_hi - (rgh_hi - rgh_lo) * h, 0.18, 0.96)
    if rust_met_drop:
        # Warm orange-brown rust pixels lose metallic reflectance and get rougher!
        warm = np.clip((rgb[:, :, 0] - rgb[:, :, 2] * 1.15) * 4.2, 0.0, 1.0)
        met = np.clip(met_base * (1.0 - warm * 0.88), 0.06, met_base)
        rgh = np.clip(rgh + warm * 0.30, 0.28, 0.94)
    else:
        met = np.full((RES, RES), met_base, dtype=np.float32)

    save_u8(rgb, TEX_DIR / f"{prefix}_BC.png")
    save_u8(np.stack([ao, rgh, met], axis=-1), TEX_DIR / f"{prefix}_ORM.png")
    save_u8(height_to_normal_dx(h, n_str), TEX_DIR / f"{prefix}_N.png")
    print(f"[V3-TEX] Built {prefix} (2048x2048 BC/ORM/N)", flush=True)


def synthesize_fallback_forge_iron() -> Path:
    """Rich multi-scale weathered, hammered, heat-blued & soot-streaked furnace sheet iron fallback."""
    rng = np.random.default_rng(7701)
    def fbm(base, octs, seed):
        r = np.random.default_rng(seed); o = np.zeros((RES, RES), dtype=np.float32); a = 1.0; nrm = 0.0
        for k in range(octs):
            f = base * (2 ** k)
            g = cv2.resize(r.random((f, f), dtype=np.float32), (RES, RES), interpolation=cv2.INTER_CUBIC)
            o += g * a; nrm += a; a *= 0.56
        return enforce_seamless(o / nrm, 24)
    n_mac = fbm(6, 4, 1); n_ham = fbm(24, 4, 2); n_pit = fbm(96, 3, 3)
    rust = np.clip((n_mac * 0.65 + n_ham * 0.45 - 0.52) * 2.8, 0.0, 0.85)
    soot = np.clip((fbm(8, 3, 4) - 0.48) * 2.2, 0.0, 0.65)
    iron = np.stack([0.13 + 0.09 * n_ham, 0.132 + 0.085 * n_ham, 0.140 + 0.095 * n_ham], axis=-1)
    rust_c = np.stack([0.30 + 0.12 * n_pit, 0.135 + 0.055 * n_pit, 0.068 + 0.03 * n_pit], axis=-1)
    bc = (iron * (1.0 - rust[:, :, None]) + rust_c * rust[:, :, None]) * (1.0 - soot[:, :, None] * 0.48)
    p = TEX_DIR / "_tmp_synth_forge_iron.png"
    save_u8(bc, p)
    return p


def synthesize_fallback_log_endgrain() -> Path:
    """Photoreal concentric oak annual growth-ring cut-log end-grain cross-section with radial cracks."""
    y, x = np.mgrid[0:RES, 0:RES].astype(np.float32)
    nx = (x - RES * 0.5) / (RES * 0.47)
    ny = (y - RES * 0.5) / (RES * 0.47)
    r = np.hypot(nx, ny); ang = np.arctan2(ny, nx)
    rng = np.random.default_rng(7702)
    wob = cv2.resize(rng.random((32, 32), dtype=np.float32), (RES, RES), interpolation=cv2.INTER_CUBIC)
    fine = cv2.resize(rng.random((128, 128), dtype=np.float32), (RES, RES), interpolation=cv2.INTER_CUBIC)
    rw = r + (wob - 0.5) * 0.08 + 0.015 * np.sin(ang * 5.0)
    rings = np.sin(rw * 78.0) * 0.5 + 0.5
    rings = np.power(rings, 0.55)
    # Heartwood darker center -> lighter pale sapwood outer ring -> dark bark rim
    heart = np.clip(1.0 - r * 1.15, 0.0, 1.0)
    wood_r = (0.52 - 0.16 * heart) * (0.72 + 0.34 * rings) * (0.86 + 0.24 * fine)
    wood_g = (0.37 - 0.14 * heart) * (0.70 + 0.35 * rings) * (0.86 + 0.24 * fine)
    wood_b = (0.22 - 0.09 * heart) * (0.68 + 0.36 * rings) * (0.86 + 0.24 * fine)
    # Natural radial drying cracks from center
    cr = np.zeros_like(r)
    for ca in (0.4, 2.1, -1.3, -2.5):
        da = np.abs(np.arctan2(np.sin(ang - ca), np.cos(ang - ca)))
        cr = np.maximum(cr, np.exp(-((da * np.maximum(r, 0.05)) / 0.010) ** 2) * np.clip(1.0 - r * 1.1, 0.0, 1.0))
    bc = np.stack([wood_r, wood_g, wood_b], axis=-1) * (1.0 - cr[:, :, None] * 0.82)
    bark = np.clip((r - 0.90) / 0.05, 0.0, 1.0)[:, :, None]
    bc = bc * (1.0 - bark) + np.array([0.14, 0.11, 0.085], dtype=np.float32)[None, None, :] * bark
    p = TEX_DIR / "_tmp_synth_log_endgrain.png"
    save_u8(bc, p)
    return p


def main() -> None:
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    # 1. Blueprints (save crisp 2K sRGB artwork directly!)
    for key, dst_name in [("blueprint_steam", "T_SW_Blueprint_SteamHammer_BC.png"), ("blueprint_gun", "T_SW_Blueprint_Gunsmith_BC.png")]:
        im = Image.open(cfg[key]).convert("RGB").resize((RES, RES), Image.Resampling.LANCZOS)
        im.save(TEX_DIR / dst_name, optimize=False)
        print(f"[V3-TEX] Saved {dst_name}", flush=True)

    # 2. Fine oiled walnut hardwood
    build_pbr_from_albedo(Path(cfg["fine_wood"]), "T_SW_FineHardwood", seamless=True, n_str=5.5, rgh_lo=0.36, rgh_hi=0.72, met_base=0.0)
    # 3. Oak firewood bark
    build_pbr_from_albedo(Path(cfg["log_bark"]), "T_SW_LogBark", seamless=True, n_str=11.0, rgh_lo=0.78, rgh_hi=0.96, met_base=0.0)
    # 4. Weathered Forge Iron (AI texture if available, else procedural fallback)
    fi_p = Path(cfg["forge_iron"]) if cfg.get("forge_iron") and Path(cfg["forge_iron"]).exists() else synthesize_fallback_forge_iron()
    build_pbr_from_albedo(fi_p, "T_SW_ForgeIron", seamless=True, n_str=7.5, rgh_lo=0.38, rgh_hi=0.84, met_base=0.84, rust_met_drop=True)
    # 5. Cut-log annual growth-ring end-grain
    eg_p = Path(cfg["log_endgrain"]) if cfg.get("log_endgrain") and Path(cfg["log_endgrain"]).exists() else synthesize_fallback_log_endgrain()
    build_pbr_from_albedo(eg_p, "T_SW_LogEndGrain", seamless=False, n_str=6.5, rgh_lo=0.72, rgh_hi=0.92, met_base=0.0)

    for tmp in (TEX_DIR / "_tmp_synth_forge_iron.png", TEX_DIR / "_tmp_synth_log_endgrain.png"):
        if tmp.exists():
            tmp.unlink()
    print("V3_PROP_TEXTURES_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
