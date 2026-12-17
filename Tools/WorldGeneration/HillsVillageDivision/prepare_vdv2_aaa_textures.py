"""AAA 2K PBR Texture Processor for VillageLayoutV2-R2 (6 Material Families, DirectX Normal + Calibrated ORM).

Takes the 6 photoreal Nano Banana AI albedo masters, applies:
  - Smooth toroidal wrap-seam elimination on the 5 tiling textures (zero mirror artifacts),
  - Rec.709 linear luminance calibration to FPSGAME Temperate Hills / VillageWallV32 contrast targets,
  - Multi-octave Scharr normal synthesis (DirectX -Y green channel) for razor-sharp micro weave/grain/chisel detail,
  - Physically derived Cavity AO (ORM.R), high-contrast Roughness (ORM.G, dR >= 0.30), and Metallic (ORM.B).

Outputs 18 PNGs (2048x2048 for 5 tiling families, 2048x1024 for 2:1 Tailor Banner) into:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/TexturesAAA/
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

BRAIN = Path("C:/Users/allan/.gemini/antigravity/brain/00a491a6-4026-47fc-b028-196a3ef48b9e")
OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/TexturesAAA")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SPECS = [
    {
        "name": "T_VDV2_CanvasAAA",
        "src": BRAIN / "military_canvas_albedo_1797432701681.jpg",
        "size": (2048, 2048),
        "tile": True,
        "target_lin_p50": 0.090,
        "desat": 0.10,
        "n_strength": 2.4,
        "rough_range": (0.54, 0.88),
        "metallic": "none",
    },
    {
        "name": "T_VDV2_BannerLinenAAA",
        "src": BRAIN / "normandy_tailor_banner_albedo_1797432705015.jpg",
        "size": (2048, 1024),
        "tile": False,
        "target_lin_p50": 0.072,
        "desat": 0.08,
        "n_strength": 2.1,
        "rough_range": (0.64, 0.94),
        "metallic": "none",
    },
    {
        "name": "T_VDV2_HewnOakAAA",
        "src": BRAIN / "normandy_aged_oak_timber_albedo_1797432703228.jpg",
        "size": (2048, 2048),
        "tile": True,
        "target_lin_p50": 0.112,
        "desat": 0.12,
        "n_strength": 3.2,
        "rough_range": (0.56, 0.90),
        "metallic": "none",
    },
    {
        "name": "T_VDV2_ForgedIronAAA",
        "src": BRAIN / "blackened_wrought_iron_albedo_1797432700845.jpg",
        "size": (2048, 2048),
        "tile": True,
        "target_lin_p50": 0.058,
        "desat": 0.05,
        "n_strength": 2.8,
        "rough_range": (0.30, 0.72),
        "metallic": "iron",
    },
    {
        "name": "T_VDV2_LimestoneAAA",
        "src": BRAIN / "normandy_limestone_albedo_1797432699950.jpg",
        "size": (2048, 2048),
        "tile": True,
        "target_lin_p50": 0.132,
        "desat": 0.14,
        "n_strength": 3.4,
        "rough_range": (0.60, 0.92),
        "metallic": "none",
    },
    {
        "name": "T_VDV2_RoofSlateAAA",
        "src": BRAIN / "normandy_roof_slate_albedo_1797432702188.jpg",
        "size": (2048, 2048),
        "tile": True,
        "target_lin_p50": 0.086,
        "desat": 0.10,
        "n_strength": 3.5,
        "rough_range": (0.44, 0.84),
        "metallic": "none",
    },
]


def srgb_to_lin(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def make_seamless_toroidal(rgb: np.ndarray, border_frac: float = 0.12) -> np.ndarray:
    """Eliminate wrap-edge discontinuity via half-shift diamond weight blend (zero mirror artifacts)."""
    h, w, _ = rgb.shape
    shifted = np.roll(np.roll(rgb, h // 2, axis=0), w // 2, axis=1)
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    # Distance from tile edges: 0 at edges, 1 in center
    edge_d = np.minimum(1.0 - np.abs(xx), 1.0 - np.abs(yy))
    mask = np.clip(edge_d / max(0.02, border_frac), 0.0, 1.0)
    # Smoothstep mask: 1 inside original, smoothly blends to half-shifted at borders
    mask = mask * mask * (3.0 - 2.0 * mask)
    return rgb * mask[..., None] + shifted * (1.0 - mask[..., None])


def box_blur_periodic(arr: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return arr.copy()
    # Pad periodically and use PIL GaussianBlur for fast exact filtering
    pad = radius * 3
    padded = np.pad(arr, ((pad, pad), (pad, pad)), mode="wrap")
    img = Image.fromarray(np.clip(padded * 255.0, 0, 255).astype(np.uint8), mode="L")
    img = img.filter(ImageFilter.GaussianBlur(radius=radius))
    out = np.asarray(img, dtype=np.float32) / 255.0
    return out[pad:-pad, pad:-pad]


def derive_pbr(spec: dict) -> dict:
    src = spec["src"]
    if not src.exists():
        raise FileNotFoundError(f"Missing AI texture source: {src}")
    im = Image.open(src).convert("RGB")
    w_tgt, h_tgt = spec["size"]

    if not spec["tile"]:
        # Center-crop 16:9 to clean 2:1 banner aspect preserving top/bottom chevron borders
        sw, sh = im.size
        target_ratio = w_tgt / h_tgt
        cur_ratio = sw / sh
        if cur_ratio < target_ratio:
            new_h = int(round(sw / target_ratio))
            y0 = (sh - new_h) // 2
            im = im.crop((0, y0, sw, y0 + new_h))
        im = im.resize((w_tgt, h_tgt), Image.Resampling.LANCZOS)
    else:
        im = im.resize((w_tgt, h_tgt), Image.Resampling.LANCZOS)

    rgb = np.asarray(im, dtype=np.float32) / 255.0
    if spec["tile"]:
        rgb = make_seamless_toroidal(rgb, border_frac=0.11)

    # Calibrate in linear Rec.709 light to match FPSGAME Temperate Hills contrast
    lin = srgb_to_lin(rgb)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    p50 = float(np.median(luma))
    gain = float(np.clip(spec["target_lin_p50"] / max(1e-4, p50), 0.35, 2.2))
    lin = lin * gain
    luma_cal = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    lin = lin * (1.0 - spec["desat"]) + luma_cal[..., None] * spec["desat"]

    # Subtle weathered damp darkening near bottom edge of non-tiling Tailor Banner
    if not spec["tile"]:
        yy = np.linspace(0.0, 1.0, h_tgt, dtype=np.float32)[:, None]
        xx = np.linspace(0.0, 1.0, w_tgt, dtype=np.float32)[None, :]
        rain_streak = 0.90 + 0.10 * np.sin(xx * 41.0) * np.cos(xx * 17.0 + 0.8)
        hem_darken = 1.0 - 0.26 * (yy ** 3.2) * rain_streak - 0.14 * ((1.0 - yy) ** 4.0)
        lin = lin * hem_darken[..., None]

    lin = np.clip(lin, 0.006, 0.62)
    bc_srgb = lin_to_srgb(lin)

    # Multi-scale heightfield for razor-sharp DirectX normal + crevice AO
    gray = np.clip(0.2126 * bc_srgb[..., 0] + 0.7152 * bc_srgb[..., 1] + 0.0722 * bc_srgb[..., 2], 0.0, 1.0)
    b_fine = box_blur_periodic(gray, 2)
    b_mid  = box_blur_periodic(gray, 8)
    b_mac  = box_blur_periodic(gray, 26)
    h_detail = (gray - b_fine) * 0.95 + (b_fine - b_mid) * 0.75 + (b_mid - b_mac) * 0.55 + gray * 0.35

    # Scharr gradients (wrap-safe)
    gx = (
        3.0 * np.roll(np.roll(h_detail, -1, 1), -1, 0) + 10.0 * np.roll(h_detail, -1, 1) + 3.0 * np.roll(np.roll(h_detail, -1, 1), 1, 0)
        - 3.0 * np.roll(np.roll(h_detail, 1, 1), -1, 0) - 10.0 * np.roll(h_detail, 1, 1) - 3.0 * np.roll(np.roll(h_detail, 1, 1), 1, 0)
    ) / 32.0
    gy = (
        3.0 * np.roll(np.roll(h_detail, -1, 0), -1, 1) + 10.0 * np.roll(h_detail, -1, 0) + 3.0 * np.roll(np.roll(h_detail, -1, 0), 1, 1)
        - 3.0 * np.roll(np.roll(h_detail, 1, 0), -1, 1) - 10.0 * np.roll(h_detail, 1, 0) - 3.0 * np.roll(np.roll(h_detail, 1, 0), 1, 1)
    ) / 32.0

    str_n = float(spec["n_strength"])
    nx = -gx * str_n
    ny =  gy * str_n  # DirectX -Y green channel convention for UE5!
    nz = np.ones_like(nx)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    n_rgb = np.stack([(nx / nlen) * 0.5 + 0.5, (ny / nlen) * 0.5 + 0.5, (nz / nlen) * 0.5 + 0.5], axis=-1)

    # Cavity AO (ORM.R)
    cavity = np.clip(0.84 + 1.45 * (gray - b_mid) + 0.55 * (b_mid - b_mac), 0.38, 1.0)

    # Physically motivated Roughness (ORM.G) & Metallic (ORM.B)
    r_lo, r_hi = spec["rough_range"]
    g_norm = np.clip((gray - float(np.percentile(gray, 5))) / max(1e-3, float(np.percentile(gray, 95) - np.percentile(gray, 5))), 0.0, 1.0)
    if spec["metallic"] == "iron":
        # Warm rust pits (higher R-B chroma) = rougher & less metallic; bright brushed peaks = smooth metallic
        rust_mask = np.clip((bc_srgb[..., 0] - bc_srgb[..., 2] - 0.025) * 8.5, 0.0, 1.0)
        rough = np.clip(r_lo + (1.0 - g_norm) * (r_hi - r_lo) * 0.65 + rust_mask * 0.32, r_lo, 0.92)
        metal = np.clip(0.88 - rust_mask * 0.62 - (1.0 - cavity) * 0.15, 0.18, 0.95)
    else:
        # Darker crevices / damp grime / pores -> varied roughness contrast (dR >= 0.30)
        rough = np.clip(r_lo + (0.55 * g_norm + 0.45 * (1.0 - cavity)) * (r_hi - r_lo), r_lo, r_hi)
        metal = np.zeros_like(rough)

    orm = np.stack([cavity, rough, metal], axis=-1)

    p_bc  = OUT_DIR / f"{spec['name']}_BC.png"
    p_n   = OUT_DIR / f"{spec['name']}_N.png"
    p_orm = OUT_DIR / f"{spec['name']}_ORM.png"
    Image.fromarray(np.clip(bc_srgb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_bc)
    Image.fromarray(np.clip(n_rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_n)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_orm)

    edge_disc = float(max(
        np.mean(np.abs(bc_srgb[0, :, :] - bc_srgb[-1, :, :])),
        np.mean(np.abs(bc_srgb[:, 0, :] - bc_srgb[:, -1, :])),
    )) if spec["tile"] else 0.0
    fin_luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    rec = {
        "name": spec["name"],
        "size": list(spec["size"]),
        "lin_p50": round(float(np.median(fin_luma)), 4),
        "rough_p05_p95": [round(float(np.percentile(rough, 5)), 3), round(float(np.percentile(rough, 95)), 3)],
        "edge_disc": round(edge_disc, 5),
        "bc": str(p_bc),
        "n": str(p_n),
        "orm": str(p_orm),
    }
    print(f"[AAA-TEX] {spec['name']} size={spec['size']} LinP50={rec['lin_p50']} R={rec['rough_p05_p95']} edge={rec['edge_disc']}", flush=True)
    return rec


def main():
    recs = [derive_pbr(s) for s in SPECS]
    (OUT_DIR / "textures_aaa_manifest.json").write_text(json.dumps(recs, indent=2), encoding="utf-8")
    print(f"AAA_TEX_PREP_OK sets={len(recs)} dir={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
