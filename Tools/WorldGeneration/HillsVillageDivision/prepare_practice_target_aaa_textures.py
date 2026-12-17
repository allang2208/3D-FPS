"""Prepare calibrated 2K DirectX PBR textures for AAA Practice Target (SM_PracticeTarget).

Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/Props/PracticeTarget20261002/TexturesAAA/:
  - T_PracticeTarget_Face_{BC(2048), N(2048 DirectX -Y), ORM(1024)}
  - T_PracticeTarget_StrawRim_{BC(1024), N(1024 DirectX -Y), ORM(512)}  (polar-unwrapped from outer raw straw ring!)
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

RAW_SRC = Path("C:/Users/allan/.gemini/antigravity/brain/00a491a6-4026-47fc-b028-196a3ef48b9e/normandy_straw_target_albedo_1797469687391.jpg")
OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Props/PracticeTarget20261002/TexturesAAA")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def srgb_to_lin(x: np.ndarray) -> np.ndarray:
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def blur(arr: np.ndarray, radius: float) -> np.ndarray:
    im = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="L")
    return np.asarray(im.filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32) / 255.0


def derive_normal_and_orm(rgb_srgb: np.ndarray, normal_strength: float, rough_lo: float, rough_hi: float, is_target_face: bool = True):
    """Derive crisp multi-scale DirectX (-Y) normal map & ORM (AO/Roughness/Metallic=0) from calibrated albedo."""
    lin = srgb_to_lin(rgb_srgb)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    # Normalize luma gently across painted colors so crimson rings still get strong straw-fiber normal relief!
    luma_macro = blur(luma, 28.0)
    local_detail = np.clip(0.5 + (luma - luma_macro) * 2.8, 0.0, 1.0)

    # Multi-scale height synthesis: fine straw fibers + mid coil grooves + deep bullet hole cavities
    h_fine = local_detail - blur(local_detail, 2.2)
    h_mid  = blur(local_detail, 2.2) - blur(local_detail, 9.0)
    h_broad = blur(local_detail, 9.0) - blur(local_detail, 26.0)
    # Dark bullet holes & deep coil shadow valleys sink sharply inward!
    cavity = np.clip((0.06 - luma) / 0.06, 0.0, 1.0) ** 1.35

    height = np.clip(0.50 + h_fine * 1.45 + h_mid * 1.35 + h_broad * 0.75 - cavity * 0.42, 0.0, 1.0)

    # Sobel / central-difference gradients (DirectX normal: +X right, -Y down -> invert dy!)
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    # Add slightly softer mid-scale gradient so coils look chunky and tactile at 1-4m viewing distance!
    h_soft = blur(height, 2.5)
    gx_s = (np.roll(h_soft, -2, axis=1) - np.roll(h_soft, 2, axis=1)) * 0.25
    gy_s = (np.roll(h_soft, -2, axis=0) - np.roll(h_soft, 2, axis=0)) * 0.25

    nx = -(gx * 0.65 + gx_s * 0.85) * normal_strength
    ny = +(gy * 0.65 + gy_s * 0.85) * normal_strength  # DirectX -Y convention!
    nz = np.ones_like(nx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    n_rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)

    # AO: darken coil crevices & bullet holes
    ao = np.clip(0.86 + (height - 0.50) * 0.52 - cavity * 0.55, 0.22, 1.0)

    # Roughness: dry matte straw (0.80..0.94), weathered painted ridges slightly tighter (0.64..0.80)
    if is_target_face:
        sat = np.max(rgb_srgb, axis=-1) - np.min(rgb_srgb, axis=-1)
        painted_mask = np.clip((sat - 0.14) * 2.5 + np.clip(luma - 0.20, 0, 0.3), 0.0, 1.0)
        rough = rough_hi - painted_mask * (rough_hi - rough_lo) * 0.55 - (height - 0.5) * 0.14 + cavity * 0.12
    else:
        rough = rough_hi - (height - 0.5) * 0.16 + cavity * 0.10
    rough = np.clip(rough, rough_lo, 0.96)
    metal = np.zeros_like(rough)
    orm = np.stack([ao, rough, metal], axis=-1)
    return n_rgb, orm


def extract_straw_rim_strip(face_rgb: np.ndarray, out_w: int = 1024, out_h: int = 1024) -> np.ndarray:
    """Polar-unwrap the raw unpainted braided golden straw outer coil (r in 0.90..0.98) into a seamless tileable rim texture!"""
    H, W = face_rgb.shape[:2]
    cy, cx = H * 0.5, W * 0.5
    # Sample 4 full turns stacked vertically into a clean woven-straw rim band
    u = np.linspace(0.0, 2.0 * np.pi, out_w, endpoint=False)
    v = np.linspace(0.0, 1.0, out_h, endpoint=False)
    # 5 stacked coils across V (matching the 5 cylindrical straw layers on the side rim!)
    v_coil = (v * 5.0) % 1.0
    # Mirror-fold v_coil smoothly between inner & outer edge of the raw outer straw ring (r = 0.915..0.985)
    tri = 1.0 - np.abs(2.0 * v_coil - 1.0)
    rad = (0.918 + tri * 0.064) * (W * 0.5)
    # Stagger angle slightly per coil layer so twine bindings don't line up artificially
    coil_idx = np.floor(v * 5.0)
    ang = u[None, :] + coil_idx[:, None] * 0.42
    sx = np.clip(cx + rad[:, None] * np.cos(ang), 0, W - 1).astype(np.int32)
    sy = np.clip(cy + rad[:, None] * np.sin(ang), 0, H - 1).astype(np.int32)
    strip = face_rgb[sy, sx].copy()
    # Darken coil-to-coil groove seam gently
    seam = np.exp(-((np.minimum(v_coil, 1.0 - v_coil) / 0.11) ** 2))
    strip *= (1.0 - 0.34 * seam[:, None, None])
    return np.clip(strip, 0.0, 1.0)


def main():
    if not RAW_SRC.exists():
        raise RuntimeError(f"Missing generated target albedo: {RAW_SRC}")
    shutil.copy2(RAW_SRC, OUT_DIR / "raw_normandy_straw_target_albedo.jpg")

    im = Image.open(RAW_SRC).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    rgb = np.asarray(im, dtype=np.float32) / 255.0

    # Gentle linear exposure calibration so bone-cream & crimson sit cleanly inside Normandy / Division 2 range
    lin = srgb_to_lin(rgb)
    p50_before = float(np.median(0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]))
    # Keep target readable in both bright 主神空间 AND overcast Normandy Hills (target median ~0.165)
    gain = np.clip(0.165 / max(0.03, p50_before), 0.72, 1.15)
    lin_cal = np.clip(lin * gain, 0.005, 0.78)
    rgb_cal = lin_to_srgb(lin_cal)
    p50_after = float(np.median(0.2126 * lin_cal[..., 0] + 0.7152 * lin_cal[..., 1] + 0.0722 * lin_cal[..., 2]))

    n_face, orm_face = derive_normal_and_orm(rgb_cal, normal_strength=7.2, rough_lo=0.64, rough_hi=0.92, is_target_face=True)

    # Save Face PBR: BC=2048, N=2048, ORM=1024 (saves streaming VRAM!)
    Image.fromarray((rgb_cal * 255.0).round().astype(np.uint8), "RGB").save(OUT_DIR / "T_PracticeTarget_Face_BC.png")
    Image.fromarray((n_face * 255.0).round().astype(np.uint8), "RGB").save(OUT_DIR / "T_PracticeTarget_Face_N.png")
    Image.fromarray((orm_face * 255.0).round().astype(np.uint8), "RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT_DIR / "T_PracticeTarget_Face_ORM.png")

    # Save Polar-Unwrapped Straw Rim PBR: BC=1024, N=1024, ORM=512
    rim_rgb = extract_straw_rim_strip(rgb_cal, 1024, 1024)
    n_rim, orm_rim = derive_normal_and_orm(rim_rgb, normal_strength=6.8, rough_lo=0.76, rough_hi=0.95, is_target_face=False)
    Image.fromarray((rim_rgb * 255.0).round().astype(np.uint8), "RGB").save(OUT_DIR / "T_PracticeTarget_StrawRim_BC.png")
    Image.fromarray((n_rim * 255.0).round().astype(np.uint8), "RGB").save(OUT_DIR / "T_PracticeTarget_StrawRim_N.png")
    Image.fromarray((orm_rim * 255.0).round().astype(np.uint8), "RGB").resize((512, 512), Image.Resampling.LANCZOS).save(OUT_DIR / "T_PracticeTarget_StrawRim_ORM.png")

    manifest = {
        "face_lin_p50_before": round(p50_before, 4),
        "face_lin_p50_after": round(p50_after, 4),
        "face_bc": str(OUT_DIR / "T_PracticeTarget_Face_BC.png"),
        "face_n": str(OUT_DIR / "T_PracticeTarget_Face_N.png"),
        "face_orm": str(OUT_DIR / "T_PracticeTarget_Face_ORM.png"),
        "rim_bc": str(OUT_DIR / "T_PracticeTarget_StrawRim_BC.png"),
        "rim_n": str(OUT_DIR / "T_PracticeTarget_StrawRim_N.png"),
        "rim_orm": str(OUT_DIR / "T_PracticeTarget_StrawRim_ORM.png"),
    }
    (OUT_DIR / "target_textures_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("TARGET_TEX_OK", json.dumps(manifest))


if __name__ == "__main__":
    main()
