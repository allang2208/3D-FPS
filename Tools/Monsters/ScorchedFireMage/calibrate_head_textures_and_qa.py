"""Calibrate 4K extracted Meshy head PBR textures to 2K UE5 streaming PBR (BC/N/ORM),
synthesize a 3D-space UV-gated 2K realistic magic-crystal scorch Emissive map
(`T_ScorchedFireMage_Head_Emissive.png` — eerie sapphire subdermal veins + frosted left iris ONLY,
0.000% bleed onto healthy right cheek/right eye/hair), and stitch the V5 QA & glow audit sheets."""
from __future__ import annotations

import gzip
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw

TEMP_DIR = Path(r"C:\Users\allan\AppData\Local\Temp\opencode\scorched_head_qa")
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ScorchedFireMage")
TEX_DIR = SRC_ROOT / "Textures"
HEAD_JSON = SRC_ROOT / "Authored" / "scorched_head_Jason.json.gz"
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ScorchedFireMage_20261211")
TEX_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)


def srgb_to_lin(x: np.ndarray) -> np.ndarray:
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def rasterize_3d_burn_and_iris_masks(size: int = 2048) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Rasterize 3D UE-space spatial masks onto the 2K UV atlas directly from `scorched_head_Jason.json.gz`
    so the healthy right side of face, right eye, and all hair strands stay 100.000% excluded (0.000)!"""
    data = json.loads(gzip.decompress(HEAD_JSON.read_bytes()))
    pos = np.asarray(data["positions"], dtype=np.float64)
    tris = np.asarray(data["triangles"], dtype=np.int32)
    uvs = np.asarray(data["uv"], dtype=np.float64)  # (T, 3, 2) UE space (V=0 top!)

    # Compute 3D triangle centroids in UE space (+X=Left [SCORCHED], +Y=Front, +Z=Up)
    tri_c = pos[tris].mean(axis=1)
    # 1. Anatomical Left Scorched Face / Ear / Neck zone
    #    - Strictly X > +0.65 cm (zero bleed onto healthy right half)
    #    - Excludes mouth & chin-cleft shadow (X < 2.6 & Y > 8.2 & Z < 158.5 -> zero blue dot under lower lip!)
    #    - Excludes upper-left hair hairline overhang
    is_mouth_chin_cleft = (tri_c[:, 0] < 2.8) & (tri_c[:, 1] > 7.8) & (tri_c[:, 2] < 158.8) & (tri_c[:, 2] > 150.0)
    is_left_zone = (
        (tri_c[:, 0] > 0.65)
        & (tri_c[:, 1] > -3.0)
        & (tri_c[:, 2] > 144.3)
        & (tri_c[:, 2] < 170.8)
        & (~is_mouth_chin_cleft)
    )
    # 2. Tight 3D Left Eye / Frosted Iris zone (measured on scale=17.8: nose=(0, 12.25, 160.65), left eye ~(3.1, 9.6, 163.0))
    is_left_eye = (
        (tri_c[:, 0] > 1.8)
        & (tri_c[:, 0] < 4.9)
        & (tri_c[:, 1] > 7.4)
        & (tri_c[:, 2] > 161.2)
        & (tri_c[:, 2] < 164.8)
    )
    # 3. Sacred Hair Mask (back/crown/sides dark hair area)
    is_hair_zone = (tri_c[:, 1] < -2.2) | (tri_c[:, 2] > 170.5) | ((np.abs(tri_c[:, 0]) > 7.6) & (tri_c[:, 1] < 2.2))

    # Rasterize at 1024 then upscale smoothly to 2048
    rs = 1024
    m_burn = np.zeros((rs, rs), dtype=np.uint8)
    m_eye = np.zeros((rs, rs), dtype=np.uint8)
    m_hair = np.zeros((rs, rs), dtype=np.uint8)

    pts_px = np.stack([
        np.clip((uvs[:, :, 0] * (rs - 1)).astype(np.int32), 0, rs - 1),
        np.clip((uvs[:, :, 1] * (rs - 1)).astype(np.int32), 0, rs - 1),
    ], axis=-1)

    for idx in np.where(is_left_zone)[0]:
        cv2.fillConvexPoly(m_burn, pts_px[idx], 255)
    for idx in np.where(is_left_eye)[0]:
        cv2.fillConvexPoly(m_eye, pts_px[idx], 255)
    for idx in np.where(is_hair_zone)[0]:
        cv2.fillConvexPoly(m_hair, pts_px[idx], 255)

    # Dilate hair protection slightly so zero stray edge pixels bleed onto hair
    m_hair = cv2.dilate(m_hair, np.ones((5, 5), np.uint8), iterations=1)
    m_burn[m_hair > 0] = 0
    # Smoothly feather the 3D zone boundaries
    f_burn = cv2.GaussianBlur(m_burn.astype(np.float32) / 255.0, (9, 9), 2.5)
    f_eye = cv2.GaussianBlur(m_eye.astype(np.float32) / 255.0, (7, 7), 1.8)
    f_hair = (m_hair > 0).astype(np.float32)

    if rs != size:
        f_burn = cv2.resize(f_burn, (size, size), interpolation=cv2.INTER_LINEAR)
        f_eye = cv2.resize(f_eye, (size, size), interpolation=cv2.INTER_LINEAR)
        f_hair = cv2.resize(f_hair, (size, size), interpolation=cv2.INTER_NEAREST)

    return f_burn, f_eye, f_hair


def build_realistic_burn_emissive(bc_srgb: np.ndarray, bc_lin: np.ndarray) -> tuple[np.ndarray, dict]:
    """Synthesize photorealistic 2K eerie sapphire-blue magic crystal burn emissive texture:
      - Extracts ONLY the seared blue-indigo fissures & fine spiderweb burn cracks on the scorched left half
        of Pavel's face/ear/neck + his frosted ice-blue left iris.
      - Keeps matte dead charcoal patches dark (creating dramatic glowing-ember-in-charred-cracks realism!).
      - 0.000% bleed onto healthy right cheek, right eye, or dark hair strands!
    """
    h, w = bc_srgb.shape[:2]
    f_burn, f_eye, f_hair = rasterize_3d_burn_and_iris_masks(size=h)

    R = bc_srgb[:, :, 0]
    G = bc_srgb[:, :, 1]
    B = bc_srgb[:, :, 2]
    lum_srgb = 0.299 * R + 0.587 * G + 0.114 * B

    # 1. Detect seared blue/indigo scorch coloration in left burn zone
    #    Healthy skin has R > B (warm, B - R around -0.18..-0.06); magic-crystal scorched flesh has cool indigo/blue shift!
    cool_shift = B - 0.88 * R           # positive in blue/indigo scorched zones, negative on warm healthy skin!
    blue_excess = B - 0.50 * (R + G)    # specifically peaks in royal/cobalt blue scorched veins!

    # Broad scorched-region gate (smoothly excludes healthy warm flesh while catching forehead, cheek, ear & neck indigo-black scorch!)
    scorch_region = np.clip((cool_shift + 0.080) / 0.115, 0.0, 1.0) * np.clip((0.56 - lum_srgb) / 0.26, 0.0, 1.0)
    scorch_region = cv2.GaussianBlur(scorch_region, (15, 15), 4.0) * f_burn * (1.0 - f_hair)

    # 2. Multi-scale dark-crack fissure extractor (highlights fine spiderweb scorched cracks INSIDE scorch_region!)
    blur_fine = cv2.GaussianBlur(lum_srgb, (11, 11), 2.4)
    blur_mid = cv2.GaussianBlur(lum_srgb, (27, 27), 6.5)
    crack_fine = np.clip((blur_fine - lum_srgb) / 0.070, 0.0, 1.0)
    crack_mid = np.clip((blur_mid - lum_srgb) / 0.105, 0.0, 1.0)
    crack_veins = np.clip(crack_fine * 0.78 + crack_mid * 0.55, 0.0, 1.0)
    crack_veins = np.power(crack_veins, 1.28) * scorch_region

    # 3. Direct cobalt-blue seared vein signal (glows softly along indigo/blue scorch channels!)
    blue_veins = np.clip((blue_excess - 0.004) / 0.065, 0.0, 1.0) * np.clip((0.48 - lum_srgb) / 0.22, 0.0, 1.0)
    blue_veins = np.power(blue_veins, 1.15) * f_burn * (1.0 - f_hair)

    # Combine razor-thin crack cores + subtle seared blue channels + soft subdermal halo (eerie, NOT blown-out!)
    # Raise crack_veins power to 1.65 so only the deepest narrowest scorch fissures carry core luminance,
    # keeping charred carbon crust richly dark & realistic!
    fine_cracks = np.power(crack_veins, 1.35)
    vein_core = np.clip(fine_cracks * 0.88 + blue_veins * 0.55, 0.0, 1.0)
    subdermal_halo = cv2.GaussianBlur(vein_core, (27, 27), 6.5) * scorch_region
    burn_intensity = np.clip(vein_core * 0.82 + subdermal_halo * 0.34, 0.0, 1.0)

    # 4. Frosted crystalline left iris glow (restrained eerie ice-blue eye shimmer, zero skin!)
    iris_cool = np.clip((B - 0.94 * R + 0.03) / 0.09, 0.0, 1.0)
    iris_bright = np.clip((lum_srgb - 0.18) / 0.24, 0.0, 1.0) * np.clip((0.86 - lum_srgb) / 0.18, 0.0, 1.0)
    iris_glow = np.power(iris_cool * iris_bright, 1.15) * f_eye * 0.70

    # Deep eerie sapphire color ramp ("幽幽蓝光" — haunting deep cobalt-sapphire, NEVER blown-out white!)
    total_i = np.clip(np.maximum(burn_intensity, iris_glow), 0.0, 1.0)
    hot = np.clip(np.power(total_i, 2.0) + iris_glow * 0.30, 0.0, 1.0)

    # Deep abyssal cobalt (0.015, 0.10, 0.72) -> haunted cold sapphire core (0.09, 0.42, 1.00)
    em_r = (0.015 * (1.0 - hot) + 0.090 * hot) * total_i
    em_g = (0.100 * (1.0 - hot) + 0.420 * hot) * total_i
    em_b = (0.720 * (1.0 - hot) + 1.000 * hot) * total_i

    em_lin = np.stack([em_r, em_g, em_b], axis=2)
    em_srgb_u8 = (lin_to_srgb(em_lin) * 255.0 + 0.5).clip(0, 255).astype(np.uint8)

    # Save 2K emissive texture
    out_path = TEX_DIR / "T_ScorchedFireMage_Head_Emissive.png"
    Image.fromarray(em_srgb_u8, mode="RGB").save(out_path, optimize=True)

    active_pct = float((total_i > 0.06).mean() * 100.0)
    peak_pct = float((total_i > 0.45).mean() * 100.0)
    stats = {
        "emissive_path": str(out_path),
        "active_area_pct": round(active_pct, 3),
        "core_vein_pct": round(peak_pct, 3),
        "max_intensity": round(float(total_i.max()), 4),
    }
    print("[EMISSIVE-OK]", json.dumps(stats), flush=True)
    return em_srgb_u8, stats


def calibrate_textures():
    bc_raw = Image.open(TEMP_DIR / "raw_bc.png").convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    n_raw = Image.open(TEMP_DIR / "raw_normal.png").convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    mr_raw = Image.open(TEMP_DIR / "raw_mr.png").convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)

    bc_srgb = np.asarray(bc_raw, dtype=np.float32) / 255.0
    bc_lin = srgb_to_lin(bc_srgb)

    lum_before = 0.2126 * bc_lin[:, :, 0] + 0.7152 * bc_lin[:, :, 1] + 0.0722 * bc_lin[:, :, 2]
    p50_before = float(np.percentile(lum_before, 50))
    p95_before = float(np.percentile(lum_before, 95))
    bc_lin_cal = np.where(bc_lin > 0.45, 0.45 + (bc_lin - 0.45) * 0.72, bc_lin * 0.96)
    bc_out_srgb = (lin_to_srgb(bc_lin_cal) * 255.0 + 0.5).clip(0, 255).astype(np.uint8)
    Image.fromarray(bc_out_srgb, mode="RGB").save(TEX_DIR / "T_ScorchedFireMage_Head_BC.png", optimize=True)

    # DirectX -Y Normal Map for UE5
    n_arr = np.asarray(n_raw, dtype=np.float32) / 255.0 * 2.0 - 1.0
    n_arr[:, :, 1] = -n_arr[:, :, 1]
    n_arr[:, :, 2] = np.maximum(n_arr[:, :, 2], 0.05)
    n_arr /= np.maximum(np.linalg.norm(n_arr, axis=2, keepdims=True), 1e-6)
    n_u8 = ((n_arr * 0.5 + 0.5) * 255.0 + 0.5).clip(0, 255).astype(np.uint8)
    Image.fromarray(n_u8, mode="RGB").save(TEX_DIR / "T_ScorchedFireMage_Head_N.png", optimize=True)

    # ORM
    mr_arr = np.asarray(mr_raw, dtype=np.float32) / 255.0
    raw_r = mr_arr[:, :, 1]
    lum_cal = 0.2126 * bc_lin_cal[:, :, 0] + 0.7152 * bc_lin_cal[:, :, 1] + 0.0722 * bc_lin_cal[:, :, 2]
    b_minus_r = bc_srgb[:, :, 2] - bc_srgb[:, :, 0]

    is_blue_burn = (b_minus_r > 0.04) & (lum_cal < 0.14)
    is_charred = (lum_cal < 0.045) & (b_minus_r > -0.02)
    is_hair_or_dark = lum_cal < 0.09

    r_cal = np.clip(0.38 + (raw_r - 0.35) * 0.75, 0.40, 0.88)
    r_cal = np.where(is_hair_or_dark & (~is_charred) & (~is_blue_burn), np.clip(r_cal * 0.86, 0.38, 0.56), r_cal)
    r_cal = np.where(is_charred, np.clip(0.78 + (raw_r - 0.5) * 0.20, 0.74, 0.92), r_cal)
    r_cal = np.where(is_blue_burn, np.clip(0.46 + (raw_r - 0.5) * 0.16, 0.42, 0.62), r_cal)

    ao_cal = np.clip(0.72 + 0.28 * np.sqrt(np.clip(lum_cal / 0.18, 0.0, 1.0)), 0.68, 1.0)
    met_cal = np.zeros_like(ao_cal)

    orm_u8 = np.stack([
        (ao_cal * 255.0 + 0.5).clip(0, 255).astype(np.uint8),
        (r_cal * 255.0 + 0.5).clip(0, 255).astype(np.uint8),
        (met_cal * 255.0 + 0.5).clip(0, 255).astype(np.uint8),
    ], axis=2)
    Image.fromarray(orm_u8, mode="RGB").save(TEX_DIR / "T_ScorchedFireMage_Head_ORM.png", optimize=True)

    # Synthesize 3D-UV-gated 2K eerie blue burn emissive map!
    em_u8, _ = build_realistic_burn_emissive(bc_srgb, bc_lin_cal)

    # Save visual audit comparing BC vs Emissive UV atlas side-by-side!
    comp = Image.new("RGB", (1024, 512), (16, 18, 22))
    im_bc_s = Image.fromarray(bc_out_srgb).resize((512, 512), Image.Resampling.LANCZOS)
    im_em_s = Image.fromarray(em_u8).resize((512, 512), Image.Resampling.LANCZOS)
    ImageDraw.Draw(im_bc_s).text((10, 10), "2K BaseColor (Calibrated)", fill=(255, 230, 80))
    ImageDraw.Draw(im_em_s).text((10, 10), "2K Scorched Blue Glow Emissive (3D-Gated)", fill=(120, 230, 255))
    comp.paste(im_bc_s, (0, 0))
    comp.paste(im_em_s, (512, 0))
    comp.save(QA_DIR / "04_Head_EmissiveAtlas_Audit.png")

    p50_after = float(np.percentile(lum_cal, 50))
    p95_after = float(np.percentile(lum_cal, 95))
    r_p05, r_p95 = float(np.percentile(r_cal, 5)), float(np.percentile(r_cal, 95))
    print("[TEX-CAL-OK]", json.dumps({
        "bc_size": [2048, 2048],
        "lin_luma_p50_after": round(p50_after, 4),
        "lin_luma_p95_after": round(p95_after, 4),
        "delta_r": round(r_p95 - r_p05, 4),
    }), flush=True)


def stitch_qa():
    names = [
        "01_Front_CollarFit",
        "02_LeftScorched_Robe",
        "03_Back_HairDrape",
        "04_RightProfile_Robe",
        "05_BackHair_CloseUp",
        "06_TopCrown_CloseUp",
    ]
    sheet = Image.new("RGB", (512 * 3, 512 * 2), (26, 30, 36))
    for i, n in enumerate(names):
        fp = TEMP_DIR / f"{n}.png"
        if not fp.exists():
            continue
        im = Image.open(fp).convert("RGB")
        ImageDraw.Draw(im).text((12, 12), n, fill=(255, 225, 90))
        sheet.paste(im, ((i % 3) * 512, (i // 3) * 512))
    out = QA_DIR / "01_Head_Repair_And_Collar_QA_6View.png"
    sheet.save(out)
    print(f"[QA-SHEET-OK] {out}", flush=True)


if __name__ == "__main__":
    calibrate_textures()
    stitch_qa()
