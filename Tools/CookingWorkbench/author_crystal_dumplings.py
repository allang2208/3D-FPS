"""Blender 5.1 AAA Authoring — Crystal Steamed Dumplings (水晶粉饺 / SM_Dish_CrystalDumplings & SM_CookingPiece_Dumpling).

Follows FPSGAME storage rules (WORKFLOW.md §4.1), prop-color-contrast-standard.md,
and user-confirmed specs (2026-12-09):
  - Reuses the exact existing artisan stoneware shallow plate geometry & M_Cook_FoodDish slot
    (100% compatible with SM_CookingPlate tabletop slot & 1P/3P PlateSpoonMotion grip, zero clipping!).
  - 8 individually sculpted true-3D crescent pleated crystal dumplings nested organically inside the plate:
      * 7 whole plump crescent dumplings with 8-9 hand-pinched radiating fan pleats & thin 2mm crimped top flange
      * 1 hero foreground sliced cross-section dumpling exposing the 2.2mm translucent crystal wrapper ring +
        juicy minced pork & green scallion filling (instantly iconic even in 2x1 inventory icons!)
      * Plus delicate flat-lying bright-green scallion accents & moist steamer-glaze sheen on plate floor
  - 1 standalone live steaming dumpling piece (SM_CookingPiece_Dumpling, 3 LODs) used inside SM_CookingClayPot
    with live CookFactor (0=chalky raw dough -> 1=luminous crystal translucent steamed skin!).
  - 1 calibrated 2048x2048 PBR + Subsurface atlas (NeverStream=False, TMGS_SHARPEN2):
      * T_Cook_CrystalDumpling_BC.png   (Beer-Lambert thickness-attenuated translucent skin showing soft-blurred
                                         savory pork & scallion core + pearl-jade pleated ridges + sliced meat face)
      * T_Cook_CrystalDumpling_N.png    (RNM-blended crescent belly tension + pinched pleat valleys + flange crimps)
      * T_Cook_CrystalDumpling_ORM.png  (R=AO, G=Roughness 0.16..0.44 moist bounce, B=SSS Translucency Mask!)
  - 1 wide-horizontal 704x320 RGBA 2x1 inventory icon matching existing cooked dishes:
      Content/ColdSteelData/Icons/CookingWorkbench20261207/dish_crystal_dumplings.png
  - 1 sepia pen-and-watercolor Cooking Manual etching (512x512 RGBA):
      F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures/T_CookIllust_dish_crystal_dumplings.png
      F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures/T_CookIllust_flour.png
  - 1 4-panel Blender QA contact sheet:
      F:/FPSGAMEData/ArtReviews/CookingWorkbench/CrystalDumplings20261209/CrystalDumplings_Blender_QA.png

Usage:
  1. Generate 2K PBR/SSS textures + Manual sepia illustrations:
       python Tools/CookingWorkbench/author_crystal_dumplings.py --gen-textures
  2. Author 3-LOD FBXs + .blend + 704x320 2x1 icon + QA views (Blender 5.1):
       blender --background --python-exit-code 1 --python Tools/CookingWorkbench/author_crystal_dumplings.py
  3. Compose 4-panel Blender QA sheet:
       python Tools/CookingWorkbench/author_crystal_dumplings.py --compose-sheet
"""
from __future__ import annotations

import json
import math
import random
import shutil
import sys
from pathlib import Path

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

IS_TEX_ONLY = ("--gen-textures" in sys.argv)
IS_SHEET_ONLY = ("--compose-sheet" in sys.argv)

if IS_TEX_ONLY or IS_SHEET_ONLY:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
else:
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector

import author_aaa_seasonings_and_dish as base_art

REPO_ROOT = base_art.REPO_ROOT
SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/CookingWorkbench/CrystalDumplings20261209")
TEX_DIR = SRC_ROOT / "Textures"
EXPORT_DIR = SRC_ROOT / "Export"
ICON_SRC_DIR = SRC_ROOT / "Icons"
ICON_GAME_DIR = REPO_ROOT / "Content" / "ColdSteelData" / "Icons" / "CookingWorkbench20261207"
MANUAL_TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench/CrystalDumplings20261209")
QA_TMP_DIR = REVIEW_DIR / "_tmp_blender"

for _d in (SRC_ROOT, TEX_DIR, EXPORT_DIR, ICON_SRC_DIR, ICON_GAME_DIR, MANUAL_TEX_DIR, REVIEW_DIR, QA_TMP_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# UV Atlas Constants (Blender V=0 bottom -> PIL y=H-1; V=1 top -> PIL y=0)
#   Crystal Skin Wrapper (all whole + outer half) : U [0.000, 0.720], V [0.000, 1.000]  (PIL x 0..1474, y 0..2048)
#   Exposed Minced Pork & Scallion Cut Filling    : U [0.730, 0.990], V [0.510, 0.990]  (PIL x 1495..2028, y 20..1004)
#   Exposed 2.2mm Translucent Cut Skin Cross-Ring : U [0.730, 0.990], V [0.010, 0.490]  (PIL x 1495..2028, y 1044..2028)
# ---------------------------------------------------------------------------
SKIN_U_MAX = 1474.0 / 2048.0  # 0.7197265625
FILL_U_MIN = 1500.0 / 2048.0
FILL_U_MAX = 2024.0 / 2048.0
FILL_V_MIN = 0.515
FILL_V_MAX = 0.985
RING_V_MIN = 0.015
RING_V_MAX = 0.485


# =============================================================================
# 0. Shared Signal & Physical Linear-Light Calibration Primitives
# =============================================================================
def _smooth(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(float(e1 - e0), 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _periodic_fbm_rect(h: int, w: int, freqs=(4, 8, 16, 32, 64),
                       weights=(0.40, 0.26, 0.17, 0.11, 0.06),
                       seed: int = 101, aniso=(1.0, 1.0)) -> np.ndarray:
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h) * h
    fx = np.fft.rfftfreq(w) * w
    FX, FY = np.meshgrid(fx, fy)
    rad = np.sqrt((FX / float(aniso[0])) ** 2 + (FY / float(aniso[1])) ** 2)
    spec = np.zeros((h, w // 2 + 1), dtype=np.complex64)
    for f, wt in zip(freqs, weights):
        bw = max(float(f) * 0.48, 1.5)
        band = np.exp(-0.5 * ((rad - float(f)) / bw) ** 2)
        phase = rng.uniform(0.0, 2.0 * np.pi, size=spec.shape).astype(np.float32)
        mag = rng.normal(0.0, 1.0, size=spec.shape).astype(np.float32)
        spec += (float(wt) * band * mag) * np.exp(1j * phase)
    spec[0, 0] = 0.0
    img = np.fft.irfft2(spec, s=(h, w)).astype(np.float32)
    std = float(np.std(img)) + 1e-6
    return np.clip(img / (std * 2.8) + 0.5, 0.0, 1.0)


def _blur2d_rect(arr: np.ndarray, radius_px: float) -> np.ndarray:
    h, w = arr.shape
    fy = np.fft.fftfreq(h).astype(np.float32)[:, None]
    fx = np.fft.rfftfreq(w).astype(np.float32)[None, :]
    sigma = max(0.5, float(radius_px) * 0.5)
    g = np.exp(-2.0 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(arr.astype(np.float32)) * g, s=(h, w)).astype(np.float32)


def _height_to_dx_normal_vec(h: np.ndarray, strength: float = 1.0) -> np.ndarray:
    hf = h.astype(np.float32)
    dh_du = (np.roll(hf, -1, axis=1) - np.roll(hf, 1, axis=1)) * 0.5 * float(strength)
    dh_dv = (np.roll(hf, -1, axis=0) - np.roll(hf, 1, axis=0)) * 0.5 * float(strength)
    nx = -dh_du
    ny = -dh_dv
    nz = np.ones_like(hf, dtype=np.float32)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv, ny * inv, nz * inv], axis=-1)


def _rnm_blend(n_base: np.ndarray, n_detail: np.ndarray) -> np.ndarray:
    t = n_base.copy()
    t[..., 2] += 1.0
    u = n_detail.copy()
    u[..., 0] = -u[..., 0]
    u[..., 1] = -u[..., 1]
    dot = np.sum(t * u, axis=-1, keepdims=True)
    r = t * (dot / np.maximum(t[..., 2:3], 1e-5)) - u
    r /= np.linalg.norm(r, axis=-1, keepdims=True).clip(1e-6)
    return r


def _calibrate_linear_pbr(bc: np.ndarray, lin_sat: float = 0.88, luma_scale: float = 0.82,
                          v_cap: float = 0.82, v_floor: float = 0.06) -> tuple[np.ndarray, dict]:
    """Physical linear-light calibration per Docs/Art/prop-color-contrast-standard.md §3."""
    s = np.clip(bc.astype(np.float32), 0.0, 1.0)
    lin = np.power(s, 2.2)
    L = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    lin_d = L[..., None] + (lin - L[..., None]) * lin_sat
    lin_cal = np.clip(lin_d * luma_scale, 0.0, 1.0)
    out = np.power(lin_cal, 1.0 / 2.2)
    vmax = np.max(out, axis=-1, keepdims=True)
    shoulder_start = 0.73
    over = np.maximum(0.0, vmax - shoulder_start)
    compressed = shoulder_start + (v_cap - shoulder_start) * (1.0 - np.exp(-over / max(1e-4, v_cap - shoulder_start)))
    scale = np.where(vmax > shoulder_start, compressed / np.maximum(vmax, 1e-5), 1.0)
    out = np.clip(out * scale, v_floor, v_cap)

    lin_final = np.power(out, 2.2)
    L_final = 0.2126 * lin_final[..., 0] + 0.7152 * lin_final[..., 1] + 0.0722 * lin_final[..., 2]
    srgb_v = np.max(out, axis=-1)
    srgb_min = np.min(out, axis=-1)
    srgb_sat = np.where(srgb_v > 1e-4, (srgb_v - srgb_min) / np.maximum(srgb_v, 1e-4), 0.0)
    stats = {
        "LinLuma_P50": round(float(np.percentile(L_final, 50)), 4),
        "LinLuma_P95": round(float(np.percentile(L_final, 95)), 4),
        "sRGB_P98_V": round(float(np.percentile(srgb_v, 98)), 4),
        "MeanSat": round(float(np.mean(srgb_sat)), 4),
        "MaxSat_P98": round(float(np.percentile(srgb_sat, 98)), 4),
    }
    return out, stats


def _load_cjk_font(size: int):
    for p in (
        r"D:/FPS3D/FPSGAME/Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf",
        r"C:/Windows/Fonts/msyhbd.ttc",
        r"C:/Windows/Fonts/simhei.ttf",
    ):
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# =============================================================================
# 1. 2K Crystal-Translucent SSS PBR Texture Atlas Generator
# =============================================================================
def generate_crystal_dumpling_atlas() -> tuple[Path, Path, Path]:
    """Synthesize calibrated 2048x2048 BC / RNM DirectX Normal / ORM(B=SSS Mask) for 水晶粉饺."""
    S = 2048
    W_SKIN = 1474
    bc = np.zeros((S, S, 3), dtype=np.float32)
    n_atlas = np.zeros((S, S, 3), dtype=np.float32)
    n_atlas[..., 2] = 1.0
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.24, dtype=np.float32)
    sss_mask = np.full((S, S), 0.72, dtype=np.float32)

    # =========================================================================
    # A. CRYSTAL TRANSLUCENT PLEATED SKIN (PIL x=0..1474, y=0..2048)
    #    PIL y=0 -> Blender V=1.0 (top crimped fan-flange crest!)
    #    PIL y=0.22..0.78 -> stretched crescent belly with 9 pinched fan pleats!
    #    PIL y=0.78..1.00 -> soft thick steamed bottom base resting on plate!
    #    PIL x=0.50 -> front plump pleated belly; x=0/1 -> smooth crescent back!
    # =========================================================================
    vv_up = np.linspace(1.0, 0.0, S, dtype=np.float32)[:, None]  # Blender V: 1.0=top flange, 0.0=base
    uu = np.linspace(0.0, 1.0, W_SKIN, dtype=np.float32)[None, :]

    # Front-face mask (strongest pleats on front half uu in [0.16..0.84], smoother stretched back near 0/1)
    front_m = np.clip(0.5 - 0.5 * np.cos(uu * 2.0 * math.pi), 0.0, 1.0) ** 0.72

    # 9 asymmetric hand-pinched radiating fan pleats (matching exact geometry phase!)
    pleat_angle = (uu - 0.5) * 2.0 * math.pi * 8.5
    pleat_wave = np.sin(pleat_angle) + 0.34 * np.sin(2.0 * pleat_angle - 0.55)
    pleat_crest = np.clip(0.5 + 0.42 * pleat_wave, 0.0, 1.0)  # 1=thick folded ridge, 0=stretched translucent valley
    # Pleats peak gracefully across upper pinched shoulder (V=0.45..0.80) and fade softly into plump translucent belly!
    pleat_env = _smooth(0.28, 0.54, vv_up) * (1.0 - _smooth(0.76, 0.90, vv_up)) * (0.20 + 0.80 * front_m)

    # Top crimped fan-flange zone (V > 0.76: double-pinched pure crystal starch, NO meat behind!)
    flange_m = _smooth(0.74, 0.83, vv_up)
    # Fine vertical finger-press crimp striations along the top thin fan-flange
    crimp_wave = 0.5 + 0.5 * np.sin((uu * 46.0) * 2.0 * math.pi)
    # Bottom thick steamed resting skirt (V < 0.16)
    base_thick = 1.0 - _smooth(0.06, 0.22, vv_up)

    # Organic steamed-starch micro-texture & inner minced-meat filling scattering core!
    n_core_lo = _periodic_fbm_rect(S, W_SKIN, freqs=(3, 7, 14), weights=(0.52, 0.32, 0.16), seed=6101)
    n_core_chunk = _periodic_fbm_rect(S, W_SKIN, freqs=(8, 18, 36), weights=(0.44, 0.36, 0.20), seed=6102)
    n_scallion = _periodic_fbm_rect(S, W_SKIN, freqs=(14, 28, 52), weights=(0.38, 0.38, 0.24), seed=6103)
    n_moisture = _periodic_fbm_rect(S, W_SKIN, freqs=(6, 16, 38), weights=(0.45, 0.35, 0.20), seed=6104)
    n_starch = _periodic_fbm_rect(S, W_SKIN, freqs=(18, 44, 96), weights=(0.35, 0.40, 0.25), seed=6105)

    # Synthesize the SAVORY MINCED PORK + SCALLION FILLING visible THROUGH the thin crystal skin!
    # Rich braised-pork amber-brown core (just like reference photo!) soft-blurred by ~12 px optical starch scatter!
    meat_morsel = _smooth(0.36, 0.72, n_core_chunk)
    dark_soy = _smooth(0.58, 0.85, n_core_lo * 0.58 + n_core_chunk * 0.42)
    scallion_bit = _smooth(0.79, 0.89, n_scallion) * _smooth(0.40, 0.68, n_core_lo)

    core_r = 0.545 + 0.085 * meat_morsel - 0.165 * dark_soy - 0.24 * scallion_bit
    core_g = 0.365 + 0.062 * meat_morsel - 0.125 * dark_soy + 0.04 * scallion_bit
    core_b = 0.215 + 0.040 * meat_morsel - 0.082 * dark_soy - 0.09 * scallion_bit
    core_col = np.stack([
        _blur2d_rect(core_r, 13.0),
        _blur2d_rect(core_g, 13.0),
        _blur2d_rect(core_b, 13.0),
    ], axis=-1)

    # Pure luminous steamed crystal wheat-starch skin color (warm translucent milky-jade pearl)
    skin_pure = np.stack([
        0.865 + 0.022 * (n_moisture - 0.5) + 0.012 * (n_starch - 0.5),
        0.858 + 0.020 * (n_moisture - 0.5) + 0.011 * (n_starch - 0.5),
        0.822 + 0.018 * (n_moisture - 0.5) + 0.010 * (n_starch - 0.5),
    ], axis=-1)

    # Physical Optical Thickness T(u,v) in [0.20..1.0] (silky pearl-jade translucency, ZERO zebra stripes!):
    #   - Plump stretched belly: T ~ 0.22..0.34 -> cohesive warm braised pork ball glows softly through milky crystal skin
    #   - Upper pinched pleat creases: T ~ 0.56..0.76 -> delicate luminous pearl-white shoulder pleats
    #   - Top thin crimped fan-flange (no meat!): T ~ 0.92..0.99 -> translucent silky white crystal ruff
    belly_dome = _smooth(0.12, 0.30, vv_up) * (1.0 - _smooth(0.64, 0.78, vv_up))
    # Subtle soft radial vignette at outer crescent corners so the meat ball reads centered inside the translucent pouch!
    end_thicken = 0.24 * (np.abs(np.sin(uu * 2.0 * math.pi)) ** 2.4)
    skin_thickness = (
        0.23
        + 0.38 * pleat_env * (pleat_crest ** 1.15)
        + 0.82 * flange_m
        + 0.58 * base_thick
        + end_thicken
        + 0.14 * (1.0 - belly_dome)
        + 0.04 * (n_moisture - 0.5)
    )
    skin_thickness = np.clip(skin_thickness, 0.20, 1.0)

    veil_alpha = np.clip(1.0 - np.exp(-2.25 * (skin_thickness ** 1.20)), 0.28, 0.96)
    veil_alpha = np.clip(veil_alpha + 0.92 * flange_m, 0.0, 0.98)

    skin_bc = core_col * (1.0 - veil_alpha[..., None]) + skin_pure * veil_alpha[..., None]
    top_edge_glow = _smooth(0.84, 0.98, vv_up) * (0.75 + 0.25 * crimp_wave)
    skin_bc = skin_bc * (1.0 - 0.18 * top_edge_glow[..., None]) + np.array([0.88, 0.875, 0.848], dtype=np.float32) * (0.18 * top_edge_glow[..., None])

    # Silky-smooth steamed crystal skin normal (crisp radiating pleats + delicate flange crimps, ZERO rough pebbles!)
    n_pleat = _height_to_dx_normal_vec(pleat_env * pleat_crest * 0.82 + flange_m * crimp_wave * 0.14, strength=5.8)
    n_gel = _height_to_dx_normal_vec(n_moisture * 0.72 + n_starch * 0.28, strength=0.60)
    n_skin = _rnm_blend(n_pleat, n_gel)

    # Organic AO (warm soft tuck inside pleat valleys, bright luminous crests & flange)
    skin_ao = np.clip(0.97 - 0.18 * pleat_env * (1.0 - pleat_crest) - 0.08 * base_thick - 0.04 * flange_m * (1.0 - crimp_wave), 0.66, 1.0)
    # Steamed wet crystal sheen: taut belly ultra-glossy bouncy (R=0.14..0.22), pinched creases softly moist (0.24..0.34)
    skin_r = np.clip(
        0.15
        + 0.10 * pleat_env * (1.0 - pleat_crest)
        + 0.07 * flange_m * (1.0 - 0.4 * crimp_wave)
        + 0.04 * (n_moisture - 0.5),
        0.13, 0.36,
    )
    # Subsurface Translucency Mask (stored in ORM.B!):
    skin_sss = np.clip(0.82 + 0.16 * flange_m - 0.18 * base_thick - 0.08 * pleat_env * pleat_crest, 0.44, 0.97)

    bc[:, :W_SKIN] = np.clip(skin_bc, 0.0, 1.0)
    n_atlas[:, :W_SKIN] = n_skin
    ao[:, :W_SKIN] = skin_ao
    rough[:, :W_SKIN] = skin_r
    sss_mask[:, :W_SKIN] = skin_sss

    # =========================================================================
    # B. EXPOSED JUICY COHESIVE MINCED PORK & SCALLION CUT FILLING (PIL x=1474..2048, y=0..1024)
    #    Rich braised-amber savory minced pork paste + glistening fat & sparse fresh scallion bits!
    # =========================================================================
    FW = S - W_SKIN  # 574
    FH = 1024
    nf_chunk = _periodic_fbm_rect(FH, FW, freqs=(3, 7, 15, 28), weights=(0.42, 0.32, 0.18, 0.08), seed=6201)
    nf_fat = _periodic_fbm_rect(FH, FW, freqs=(5, 11, 22), weights=(0.45, 0.35, 0.20), seed=6202)
    nf_scal = _periodic_fbm_rect(FH, FW, freqs=(6, 13, 24), weights=(0.42, 0.38, 0.20), seed=6203)
    nf_grit = _periodic_fbm_rect(FH, FW, freqs=(24, 52, 96), weights=(0.35, 0.40, 0.25), seed=6204)

    fat_m = _smooth(0.68, 0.85, nf_fat) * 0.42
    scal_m = _smooth(0.81, 0.89, nf_scal) * (1.0 - fat_m) * 0.86
    cavity = _smooth(0.42, 0.16, nf_chunk)

    pork_lean = np.stack([
        0.565 + 0.085 * (nf_chunk - 0.5) - 0.15 * cavity + 0.03 * (nf_grit - 0.5),
        0.375 + 0.065 * (nf_chunk - 0.5) - 0.11 * cavity + 0.025 * (nf_grit - 0.5),
        0.220 + 0.042 * (nf_chunk - 0.5) - 0.075 * cavity + 0.018 * (nf_grit - 0.5),
    ], axis=-1)
    fat_col = np.array([0.78, 0.68, 0.50], dtype=np.float32)
    scal_col = np.array([0.16, 0.38, 0.13], dtype=np.float32)

    fill_col = pork_lean * (1.0 - fat_m[..., None]) + fat_col * fat_m[..., None]
    fill_col = fill_col * (1.0 - scal_m[..., None]) + scal_col * scal_m[..., None]

    n_fill = _rnm_blend(
        _height_to_dx_normal_vec(nf_chunk * 0.78 + fat_m * 0.22, strength=4.8),
        _height_to_dx_normal_vec(nf_grit, strength=2.0),
    )
    fill_ao = np.clip(0.92 - 0.30 * cavity, 0.50, 1.0)
    fill_r = np.clip(0.24 - 0.09 * fat_m - 0.05 * cavity + 0.06 * (1.0 - nf_grit), 0.15, 0.38)
    fill_sss = np.full((FH, FW), 0.18, dtype=np.float32)

    bc[:FH, W_SKIN:] = np.clip(fill_col, 0.0, 1.0)
    n_atlas[:FH, W_SKIN:] = n_fill
    ao[:FH, W_SKIN:] = fill_ao
    rough[:FH, W_SKIN:] = fill_r
    sss_mask[:FH, W_SKIN:] = fill_sss

    # =========================================================================
    # C. EXPOSED 2.2mm CRYSTAL WRAPPER CROSS-SECTION RING (PIL x=1474..2048, y=1024..2048)
    # =========================================================================
    RH = S - FH
    ry = np.linspace(0.0, 1.0, RH, dtype=np.float32)[:, None]
    nr_gel = _periodic_fbm_rect(RH, FW, freqs=(6, 16, 36), weights=(0.45, 0.35, 0.20), seed=6301)

    inner_stain = (1.0 - _smooth(0.0, 0.34, ry)) * 0.34
    ring_col = np.stack([
        0.875 + 0.018 * (nr_gel - 0.5),
        0.870 + 0.017 * (nr_gel - 0.5),
        0.842 + 0.015 * (nr_gel - 0.5),
    ], axis=-1)
    ring_col = ring_col * (1.0 - inner_stain[..., None]) + np.array([0.64, 0.50, 0.35], dtype=np.float32) * inner_stain[..., None]

    n_ring = _height_to_dx_normal_vec(nr_gel, strength=0.75)
    bc[FH:, W_SKIN:] = np.clip(ring_col, 0.0, 1.0)
    n_atlas[FH:, W_SKIN:] = n_ring
    ao[FH:, W_SKIN:] = np.clip(0.95 - 0.15 * inner_stain, 0.72, 1.0)
    rough[FH:, W_SKIN:] = np.clip(0.17 + 0.06 * nr_gel, 0.14, 0.28)
    sss_mask[FH:, W_SKIN:] = np.clip(0.86 - 0.18 * inner_stain, 0.62, 0.94)

    # =========================================================================
    # D. PHYSICAL LINEAR-LIGHT CALIBRATION + EXPORT
    # =========================================================================
    bc_cal, cal_stats = _calibrate_linear_pbr(bc, lin_sat=0.90, luma_scale=0.77, v_cap=0.80, v_floor=0.06)
    print("CRYSTAL_DUMPLING_PBR_CALIBRATION:", json.dumps(cal_stats, ensure_ascii=False))
    assert cal_stats["LinLuma_P95"] <= 0.56, f"LinLuma_P95 too high: {cal_stats}"
    assert cal_stats["sRGB_P98_V"] <= 0.85, f"sRGB_P98_V too high: {cal_stats}"

    nrm_u8 = np.clip(np.round((n_atlas * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    orm_u8 = np.stack([
        np.clip(np.round(ao * 255.0), 0, 255),
        np.clip(np.round(rough * 255.0), 0, 255),
        np.clip(np.round(sss_mask * 255.0), 0, 255),
    ], axis=-1).astype(np.uint8)

    p_bc = TEX_DIR / "T_Cook_CrystalDumpling_BC.png"
    p_n = TEX_DIR / "T_Cook_CrystalDumpling_N.png"
    p_orm = TEX_DIR / "T_Cook_CrystalDumpling_ORM.png"
    Image.fromarray((np.clip(bc_cal, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB").save(p_bc, optimize=True)
    Image.fromarray(nrm_u8, "RGB").save(p_n, optimize=True)
    Image.fromarray(orm_u8, "RGB").save(p_orm, optimize=True)

    (SRC_ROOT / "pbr_calibration.json").write_text(json.dumps(cal_stats, indent=2), encoding="utf-8")
    print("CRYSTAL_DUMPLING_TEXTURES_OK:", p_bc, p_n, p_orm)
    return p_bc, p_n, p_orm


def generate_manual_sepia_etchings():
    """Generate Spellbook-style sepia pen-and-watercolor RGBA illustrations for 《主厨手记》:
      - T_CookIllust_dish_crystal_dumplings.png
      - T_CookIllust_flour.png
    """
    S = 512

    # 1. Crystal Dumplings plate etching (sepia ink linework + warm parchment watercolor wash on transparent bg)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ink = (56, 38, 24, 235)
    ink_soft = (88, 64, 44, 185)
    wash_plate = (196, 174, 142, 165)
    wash_jade = (232, 224, 206, 210)
    wash_meat = (158, 114, 78, 195)
    wash_green = (96, 126, 74, 190)

    # Shallow oval ceramic plate
    d.ellipse([44, 195, 468, 425], fill=wash_plate, outline=ink, width=5)
    d.ellipse([68, 216, 444, 402], outline=ink_soft, width=3)

    # 5 pleated crescent dumplings sketched on the plate
    dump_specs = [
        (170, 265, 62, 42, -16),
        (268, 248, 64, 44, 4),
        (356, 274, 60, 40, 22),
        (185, 330, 66, 44, -8),
        (325, 336, 62, 42, 14),
    ]
    for cx, cy, rx, ry, ang_d in dump_specs:
        # Plump crescent body + subtle warm translucent meat shadow inside
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=wash_jade, outline=ink, width=4)
        d.ellipse([cx - int(rx * 0.62), cy - int(ry * 0.35), cx + int(rx * 0.62), cy + int(ry * 0.65)], fill=wash_meat)
        # Crimped fan-flange arc + radiating hand-pinched pleat lines
        pts_top = []
        for k in range(13):
            u = k / 12.0
            a = math.pi * (0.14 + 0.72 * u)
            r_sc = 1.0 + 0.08 * math.sin(u * math.pi * 8.0)
            px = cx - math.cos(a) * rx * 0.96 * r_sc
            py = cy - math.sin(a) * ry * 1.18 * r_sc
            pts_top.append((px, py))
        d.line(pts_top, fill=ink, width=4)
        for k in range(2, 11, 2):
            px, py = pts_top[k]
            d.line([(px, py + 4), (cx + (px - cx) * 0.55, cy + ry * 0.35)], fill=ink_soft, width=2)

    # Foreground hero cross-section half dumpling exposing savory minced pork + green scallion flecks
    hx, hy = 258, 344
    d.ellipse([hx - 54, hy - 36, hx + 54, hy + 36], fill=wash_jade, outline=ink, width=5)
    d.ellipse([hx - 38, hy - 22, hx + 38, hy + 24], fill=wash_meat, outline=ink_soft, width=2)
    for sx, sy in [(hx - 14, hy - 4), (hx + 12, hy + 6), (hx + 2, hy - 10), (hx - 6, hy + 10)]:
        d.ellipse([sx - 5, sy - 3, sx + 5, sy + 3], fill=wash_green)

    # Delicate rising steam curls above dumplings
    for sx in (165, 255, 345):
        pts = [(sx + 12 * math.sin(i * 0.8), 182 - i * 16) for i in range(7)]
        d.line(pts, fill=(108, 86, 66, 130), width=3)

    p_dump = MANUAL_TEX_DIR / "T_CookIllust_dish_crystal_dumplings.png"
    img.save(p_dump, optimize=True)

    # 2. Flour sack sepia etching for ingredients list in 《主厨手记》
    img2 = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(img2)
    # Ruffled collar
    d2.polygon([(195, 170), (168, 92), (218, 108), (256, 86), (294, 108), (344, 92), (317, 170)], fill=(214, 198, 170, 210), outline=ink, width=5)
    # Plump sack belly
    d2.ellipse([116, 176, 396, 444], fill=(208, 188, 156, 215), outline=ink, width=5)
    # Braided neck rope + double knot tails
    d2.rectangle([188, 162, 324, 186], fill=(142, 104, 68, 235), outline=ink, width=4)
    d2.line([(204, 182), (162, 266)], fill=ink, width=6)
    d2.line([(216, 182), (186, 282)], fill=ink, width=5)
    # Mill emblem circle + "面粉"
    d2.ellipse([192, 246, 320, 374], outline=ink, width=4)
    f_lbl = _load_cjk_font(40)
    bb = d2.textbbox((0, 0), "面粉", font=f_lbl)
    d2.text((256 - (bb[2] - bb[0]) // 2, 290), "面粉", font=f_lbl, fill=ink)
    p_flour = MANUAL_TEX_DIR / "T_CookIllust_flour.png"
    img2.save(p_flour, optimize=True)
    print("MANUAL_ETCHINGS_OK:", p_dump, p_flour)


# =============================================================================
# 2. Blender 5.1 True-3D Crescent Pleated Crystal Dumpling Geometry Builders
# =============================================================================
class WeldedMeshBuilder(base_art.HighCraftMesh):
    """Smooth manifold bmesh builder with per-part vertex welding & outward normal guarantee."""

    def __init__(self, name: str):
        super().__init__(name)
        self._part_id = 0
        self._vmap: dict[tuple[int, int, int, int], object] = {}

    def next_part(self):
        self._part_id += 1

    def _v(self, pt_ue: tuple[float, float, float]):
        key = (self._part_id, int(round(pt_ue[0] * 1000.0)), int(round(pt_ue[1] * 1000.0)), int(round(pt_ue[2] * 1000.0)))
        v = self._vmap.get(key)
        if v is None:
            v = self.bm.verts.new(base_art.ue_to_bl(pt_ue[0], pt_ue[1], pt_ue[2]))
            self._vmap[key] = v
        return v

    def add_quad_uv(self, p0, p1, p2, p3, uv0, uv1, uv2, uv3, mi: int):
        vs = [self._v(p0), self._v(p1), self._v(p2), self._v(p3)]
        uniq, uniq_uv = [], []
        for v, uv in zip(vs, (uv0, uv1, uv2, uv3)):
            if not uniq or uniq[-1] != v:
                uniq.append(v); uniq_uv.append(uv)
        if len(uniq) > 1 and uniq[0] == uniq[-1]:
            uniq.pop(); uniq_uv.pop()
        if len(uniq) < 3:
            return
        try:
            f = self.bm.faces.new(tuple(reversed(uniq)))
        except ValueError:
            return
        f.smooth = True
        f.material_index = mi
        for lp, uv in zip(f.loops, reversed(uniq_uv)):
            lp[self.uv_layer].uv = uv

    def add_tri_uv(self, p0, p1, p2, uv0, uv1, uv2, mi: int):
        vs = [self._v(p0), self._v(p1), self._v(p2)]
        if len({vs[0], vs[1], vs[2]}) < 3:
            return
        try:
            f = self.bm.faces.new((vs[2], vs[1], vs[0]))
        except ValueError:
            return
        f.smooth = True
        f.material_index = mi
        for lp, uv in zip(f.loops, (uv2, uv1, uv0)):
            lp[self.uv_layer].uv = uv

    def add_quad_verts(self, v0, v1, v2, v3, uv0, uv1, uv2, uv3, mi: int):
        f = self.bm.faces.new((v3, v2, v1, v0))
        f.smooth = True
        f.material_index = mi
        for lp, uv in zip(f.loops, (uv3, uv2, uv1, uv0)):
            lp[self.uv_layer].uv = uv

    def add_tri_verts(self, v0, v1, v2, uv0, uv1, uv2, mi: int):
        f = self.bm.faces.new((v2, v1, v0))
        f.smooth = True
        f.material_index = mi
        for lp, uv in zip(f.loops, (uv2, uv1, uv0)):
            lp[self.uv_layer].uv = uv

    def finish(self, mats, seat_z0: bool = True):
        # All parts are constructed directly with exact manifold vertex topology — skip global remove_doubles
        # so nearby dumplings or thin 1.5mm crystal flanges never weld accidentally!
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        if seat_z0 and len(me.vertices) > 0:
            min_z = min(v.co.z for v in me.vertices)
            if abs(min_z) > 1e-6:
                for v in me.vertices:
                    v.co.z -= min_z
        me.update()
        obj = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(obj)
        for mname in self.mat_slots:
            if mname in mats:
                obj.data.materials.append(mats[mname])
        return obj


def _dumpling_local_pt(v_t: float, theta: float, length_cm: float = 6.3,
                       width_cm: float = 3.7, height_cm: float = 3.45,
                       arch_cm: float = 0.85, n_pleats: float = 8.5,
                       seed_phase: float = 0.0) -> tuple[float, float, float]:
    """Parametric sculpted Cantonese crystal dumpling (水晶粉饺) in local UE cm:
      v_t in [0.0, 1.0]:
        0.00 .. 0.14 : soft steam-settled flat base resting cleanly on plate
        0.14 .. 0.72 : plump crescent belly with 8-9 asymmetric hand-pinched radiating front pleats
        0.72 .. 0.94 : thin translucent crimped fan-crest flange (~2.0 mm thick) rising along crescent spine
        0.94 .. 1.00 : softly rounded top ruffled crest lip closing cleanly at apex
      theta in [-pi, +pi]:
        theta = 0   -> +Y (plump pleated front belly)
        theta = +-pi -> -Y (smooth crescent curved back)
        theta = +-pi/2 -> +-X (tapered crescent tips)
    """
    ct = math.cos(theta)  # +1 front belly, -1 smooth back
    st = math.sin(theta)  # -1..+1 along dumpling length!
    front_w = max(0.0, 0.5 + 0.5 * ct) ** 0.85

    half_l = length_cm * 0.5
    half_w = width_cm * 0.5

    # Vertical profile Z(v_t) and radial belly/flange pinch
    if v_t <= 0.14:
        u = v_t / 0.14
        z = 0.18 * (u ** 1.6)
        rx = half_l * (0.28 + 0.64 * (u ** 0.58))
        ry = half_w * (0.28 + 0.64 * (u ** 0.58))
    elif v_t <= 0.72:
        u = (v_t - 0.14) / (0.72 - 0.14)
        # Plump belly dome peaking around u=0.38, pinching smoothly toward crimp seam at u=1.0
        z = 0.18 + (height_cm * 0.72) * (u ** 0.86)
        bulge = math.sin(u * math.pi * 0.84 + 0.24)
        # Length stays wide across crescent shoulders; front-to-back pinches cleanly into the 2.2mm top flange!
        rx = half_l * (0.92 + 0.10 * bulge) * (1.0 - 0.14 * (u ** 2.2))
        pinch_y = 1.0 - 0.80 * (max(0.0, u - 0.35) / 0.65) ** 1.65
        ry = half_w * (0.92 + 0.14 * bulge) * pinch_y
    elif v_t <= 0.94:
        u = (v_t - 0.72) / (0.94 - 0.72)
        # Soft hand-pressed translucent crystal veil crest (gentle organic wave, ZERO sharp sawtooth spikes!)
        arch_dome = math.cos(st * math.pi * 0.42) ** 0.65
        scallop = (0.045 * math.sin(st * 4.2 * math.pi + seed_phase) + 0.025 * math.cos(st * 2.5 * math.pi)) * (u ** 1.2)
        z = (0.18 + height_cm * 0.72) + (height_cm * 0.22) * u * arch_dome + scallop
        rx = half_l * (0.86 + 0.05 * u)
        ry = (0.28 * (1.0 - u) + 0.12 * u) * (0.78 + 0.22 * math.cos(st * math.pi * 0.45))
    else:
        u = (v_t - 0.94) / 0.06
        arch_dome = math.cos(st * math.pi * 0.42) ** 0.65
        scallop = 0.045 * math.sin(st * 4.2 * math.pi + seed_phase) + 0.025 * math.cos(st * 2.5 * math.pi)
        z = (0.18 + height_cm * 0.72) + (height_cm * 0.22) * arch_dome + scallop + 0.07 * math.sin(u * math.pi * 0.5)
        rx = half_l * 0.91 * (1.0 - 0.04 * u)
        ry = 0.12 * (1.0 - 0.35 * u)

    # Crescent arch curve in Y (classic half-moon dumpling silhouette: back hugs inward, ends sweep back!)
    x_raw = rx * st
    x_norm = max(-1.0, min(1.0, x_raw / max(half_l, 1e-4)))
    crescent_y = arch_cm * (1.0 - x_norm * x_norm) - 0.35 * arch_cm

    # Asymmetric front belly fullness (front bulges further than concave crescent back)
    y_dir = ct * (1.14 if ct > 0.0 else 0.86)
    y_raw = ry * y_dir

    # Hand-pinched radiating Cantonese Har-Gow / Shuijing-Jiao fan pleats!
    if 0.14 < v_t < 0.95:
        pleat_env = math.sin(((v_t - 0.14) / 0.81) * math.pi) ** 0.85
        # Pleats strongest across front plump shoulder & upper belly
        shoulder_boost = math.exp(-((v_t - 0.56) / 0.24) ** 2)
        p_ang = (theta / math.pi) * n_pleats * math.pi + seed_phase
        # Asymmetric overlapping thumb-pinched pleat profile
        p_wave = math.sin(p_ang) + 0.34 * math.sin(2.0 * p_ang - 0.55)
        p_amp = (0.17 * shoulder_boost + 0.07 * pleat_env) * front_w * (1.0 - 0.45 * (x_norm * x_norm))
        y_raw += p_amp * p_wave * (1.0 if ct >= 0.0 else 0.25)
        # Subtle organic wavy hand-pressed flange sway
        if v_t > 0.70:
            fl_u = (v_t - 0.70) / 0.25
            y_raw += 0.09 * fl_u * math.sin(st * 4.2 * math.pi + seed_phase)

    # Gentle organic soft contact slump
    slump_x = 0.06 * math.sin(v_t * 6.0 + seed_phase) * (1.0 - v_t)
    return (x_raw + slump_x, y_raw + crescent_y, max(0.0, z))


def _xform_pt(pt: tuple[float, float, float], pos: tuple[float, float, float],
              rot_deg: tuple[float, float, float], scale: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> tuple[float, float, float]:
    # Apply scale, then Euler XYZ (pitch, roll, yaw in degrees) -> translate
    x, y, z = pt[0] * scale[0], pt[1] * scale[1], pt[2] * scale[2]
    rx, ry, rz = map(math.radians, rot_deg)
    # Rx
    y1 = y * math.cos(rx) - z * math.sin(rx)
    z1 = y * math.sin(rx) + z * math.cos(rx)
    # Ry
    x2 = x * math.cos(ry) + z1 * math.sin(ry)
    z2 = -x * math.sin(ry) + z1 * math.cos(ry)
    # Rz
    x3 = x2 * math.cos(rz) - y1 * math.sin(rz)
    y3 = x2 * math.sin(rz) + y1 * math.cos(rz)
    return (x3 + pos[0], y3 + pos[1], z2 + pos[2])


def add_whole_crystal_dumpling(hc: WeldedMeshBuilder, mi: int, lod: int,
                               pos: tuple[float, float, float],
                               rot_deg: tuple[float, float, float],
                               scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
                               length_cm: float = 6.3, width_cm: float = 3.7, height_cm: float = 3.45,
                               arch_cm: float = 0.85, n_pleats: float = 8.5, seed_phase: float = 0.0):
    """Add one mathematically watertight sculpted crescent pleated crystal dumpling into hc (direct bmesh vert grid)."""
    if lod == 0:
        n_theta, n_rings = 52, 26
    elif lod == 1:
        n_theta, n_rings = 32, 16
    else:
        n_theta, n_rings = 20, 10

    v_ts = [i / (n_rings - 1) for i in range(n_rings)]
    grid_v, grid_uv = [], []
    for vt in v_ts:
        rv, ruv = [], []
        for j in range(n_theta):
            frac = j / n_theta
            theta = (frac - 0.5) * 2.0 * math.pi
            lp = _dumpling_local_pt(vt, theta, length_cm, width_cm, height_cm, arch_cm, n_pleats, seed_phase)
            wp = _xform_pt(lp, pos, rot_deg, scale)
            rv.append(hc.bm.verts.new(base_art.ue_to_bl(wp[0], wp[1], wp[2])))
            ruv.append((frac * SKIN_U_MAX, 0.02 + vt * 0.96))
        rv.append(rv[0])
        ruv.append((SKIN_U_MAX, 0.02 + vt * 0.96))
        grid_v.append(rv)
        grid_uv.append(ruv)

    for i in range(n_rings - 1):
        for j in range(n_theta):
            hc.add_quad_verts(
                grid_v[i][j], grid_v[i][j + 1], grid_v[i + 1][j + 1], grid_v[i + 1][j],
                grid_uv[i][j], grid_uv[i][j + 1], grid_uv[i + 1][j + 1], grid_uv[i + 1][j], mi
            )

    # Watertight bottom cap (non-degenerate disk UVs!)
    bot_p = _xform_pt((0.0, 0.0, 0.0), pos, rot_deg, scale)
    bot_v = hc.bm.verts.new(base_art.ue_to_bl(bot_p[0], bot_p[1], bot_p[2]))
    bu0, bv0 = 0.5 * SKIN_U_MAX, 0.04
    for j in range(n_theta):
        a0 = 2.0 * math.pi * (j / n_theta)
        a1 = 2.0 * math.pi * ((j + 1) / n_theta)
        uv0 = (bu0 + 0.03 * math.cos(a0), bv0 + 0.02 * math.sin(a0))
        uv1 = (bu0 + 0.03 * math.cos(a1), bv0 + 0.02 * math.sin(a1))
        hc.add_tri_verts(bot_v, grid_v[0][j + 1], grid_v[0][j], (bu0, bv0), uv1, uv0, mi)

    # Watertight crimped top ridge seam zipper (clean front-to-back quads across thin 1.5mm fan-crest!)
    top_v = grid_v[-1]
    top_uv = grid_uv[-1]
    q_start = n_theta // 4
    half_t = n_theta // 2
    for k in range(half_t):
        jf0 = (q_start + k) % n_theta
        jf1 = (q_start + k + 1) % n_theta
        jb0 = (q_start - k) % n_theta
        jb1 = (q_start - k - 1) % n_theta
        if k == 0:
            hc.add_tri_verts(top_v[jf0], top_v[jf1], top_v[jb1], top_uv[jf0], top_uv[jf1], top_uv[jb1], mi)
        elif k == half_t - 1:
            hc.add_tri_verts(top_v[jf0], top_v[jf1], top_v[jb0], top_uv[jf0], top_uv[jf1], top_uv[jb0], mi)
        else:
            hc.add_quad_verts(top_v[jf0], top_v[jf1], top_v[jb1], top_v[jb0],
                              top_uv[jf0], top_uv[jf1], top_uv[jb1], top_uv[jb0], mi)


def add_sliced_hero_dumpling(hc: WeldedMeshBuilder, mi: int, lod: int,
                             pos: tuple[float, float, float],
                             rot_deg: tuple[float, float, float],
                             scale: tuple[float, float, float] = (1.04, 1.04, 1.04)):
    """Add the iconic foreground halved/sliced crystal dumpling (direct bmesh vert grid -> 100% manifold watertight!)."""
    if lod == 0:
        n_arc, n_rings = 28, 22
    elif lod == 1:
        n_arc, n_rings = 16, 14
    else:
        n_arc, n_rings = 10, 8

    L_cm, W_cm, H_cm, A_cm = 6.5, 4.0, 3.65, 0.80
    v_ts = [i / (n_rings - 1) for i in range(n_rings)]

    grid_v, grid_lp, grid_uv = [], [], []
    for vt in v_ts:
        rv, rlp, ruv = [], [], []
        for j in range(n_arc + 1):
            frac = j / n_arc
            theta = frac * math.pi
            lp = _dumpling_local_pt(vt, theta, L_cm, W_cm, H_cm, A_cm, 8.5, 0.35)
            if j == 0 or j == n_arc:
                lp = (0.0, lp[1], lp[2])
            wp = _xform_pt(lp, pos, rot_deg, scale)
            rv.append(hc.bm.verts.new(base_art.ue_to_bl(wp[0], wp[1], wp[2])))
            rlp.append(lp)
            ruv.append(((0.5 + 0.5 * frac) * SKIN_U_MAX, 0.02 + vt * 0.96))
        grid_v.append(rv)
        grid_lp.append(rlp)
        grid_uv.append(ruv)

    for i in range(n_rings - 1):
        for j in range(n_arc):
            hc.add_quad_verts(
                grid_v[i][j], grid_v[i][j + 1], grid_v[i + 1][j + 1], grid_v[i + 1][j],
                grid_uv[i][j], grid_uv[i][j + 1], grid_uv[i + 1][j + 1], grid_uv[i + 1][j], mi
            )

    bot_p = _xform_pt((0.0, 0.15, 0.0), pos, rot_deg, scale)
    bot_v = hc.bm.verts.new(base_art.ue_to_bl(bot_p[0], bot_p[1], bot_p[2]))
    bu0, bv0 = 0.5 * SKIN_U_MAX, 0.04
    for j in range(n_arc):
        a0 = math.pi * (j / n_arc)
        a1 = math.pi * ((j + 1) / n_arc)
        uv0 = (bu0 + 0.03 * math.cos(a0), bv0 + 0.02 * math.sin(a0))
        uv1 = (bu0 + 0.03 * math.cos(a1), bv0 + 0.02 * math.sin(a1))
        hc.add_tri_verts(bot_v, grid_v[0][j + 1], grid_v[0][j], (bu0, bv0), uv1, uv0, mi)

    top_v = grid_v[-1]
    top_uv = grid_uv[-1]
    half_a = n_arc // 2
    for k in range(half_a):
        jf0, jf1 = k, k + 1
        jb0, jb1 = n_arc - k, n_arc - k - 1
        if k == half_a - 1:
            hc.add_tri_verts(top_v[jf0], top_v[jf1], top_v[jb0], top_uv[jf0], top_uv[jf1], top_uv[jb0], mi)
        else:
            hc.add_quad_verts(top_v[jf0], top_v[jf1], top_v[jb1], top_v[jb0],
                              top_uv[jf0], top_uv[jf1], top_uv[jb1], top_uv[jb0], mi)

    # Exposed cross-section cut face at X=0 sharing EXACT bmesh vertices with outer shell!
    perim_local = [(0.0, 0.15, 0.0)]
    perim_v = [bot_v]
    for i in range(n_rings):
        perim_local.append(grid_lp[i][0])
        perim_v.append(grid_v[i][0])
    for i in range(n_rings - 1, -1, -1):
        perim_local.append(grid_lp[i][n_arc])
        perim_v.append(grid_v[i][n_arc])

    cy_core, cz_core = 0.24, 1.38
    n_perim = len(perim_local)
    inner_local, inner_v = [], []
    for _, py, pz in perim_local:
        dy, dz = py - cy_core, pz - cz_core
        shrink = 0.72 if pz < 2.55 else 0.56
        iy = cy_core + dy * shrink
        iz = min(2.42, cz_core + dz * shrink)
        ilp = (-0.14, iy, iz)
        inner_local.append(ilp)
        iwp = _xform_pt(ilp, pos, rot_deg, scale)
        inner_v.append(hc.bm.verts.new(base_art.ue_to_bl(iwp[0], iwp[1], iwp[2])))

    core_p = _xform_pt((-0.26, cy_core, cz_core), pos, rot_deg, scale)
    core_v = hc.bm.verts.new(base_art.ue_to_bl(core_p[0], core_p[1], core_p[2]))

    for k in range(n_perim):
        kn = (k + 1) % n_perim
        u0 = FILL_U_MIN + (FILL_U_MAX - FILL_U_MIN) * (k / n_perim)
        u1 = FILL_U_MIN + (FILL_U_MAX - FILL_U_MIN) * ((k + 1) / n_perim)
        hc.add_quad_verts(
            perim_v[k], perim_v[kn], inner_v[kn], inner_v[k],
            (u0, RING_V_MAX), (u1, RING_V_MAX), (u1, RING_V_MIN), (u0, RING_V_MIN), mi
        )

    fu_c = 0.5 * (FILL_U_MIN + FILL_U_MAX)
    fv_c = 0.5 * (FILL_V_MIN + FILL_V_MAX)
    fu_r = 0.44 * (FILL_U_MAX - FILL_U_MIN)
    fv_r = 0.44 * (FILL_V_MAX - FILL_V_MIN)
    for k in range(n_perim):
        kn = (k + 1) % n_perim
        _, iy0, iz0 = inner_local[k]
        _, iy1, iz1 = inner_local[kn]
        uv0 = (fu_c + fu_r * max(-1.0, min(1.0, (iy0 - cy_core) / 1.85)),
               fv_c + fv_r * max(-1.0, min(1.0, (iz0 - cz_core) / 1.45)))
        uv1 = (fu_c + fu_r * max(-1.0, min(1.0, (iy1 - cy_core) / 1.85)),
               fv_c + fv_r * max(-1.0, min(1.0, (iz1 - cz_core) / 1.45)))
        hc.add_tri_verts(core_v, inner_v[k], inner_v[kn], (fu_c, fv_c), uv0, uv1, mi)


def build_plated_crystal_dumplings(lod: int = 0) -> WeldedMeshBuilder:
    """Build SM_Dish_CrystalDumplings reusing the exact existing stoneware plate (slot 0 = CookFood)
    + 8 sculpted crystal dumplings (slot 1 = CookCrystalDumpling)!
    """
    hc = WeldedMeshBuilder("SM_Dish_CrystalDumplings")

    # Slot 0: Exact same artisan stoneware shallow plate as SM_Dish_TomatoStirFryPork & SM_Dish_TomatoScrambledEggs!
    segs = (48, 28, 16)[lod]
    prof = [
        (0.0, 7.6), (0.38, 8.1), (0.95, 10.2), (1.85, 12.15), (2.75, 13.45), (3.15, 13.75),
    ]
    hc.add_hollow_vessel(0.0, 0.0, 0.0, prof, wall=0.58, segs=segs, mat="CookFood",
                         uv_rect=base_art.UV_PLATE, rib_amp=0.04 if lod == 0 else 0.0,
                         rib_freq=10.0, radial_uv=True)

    # Slot 1: Crystal Translucent Dumplings (7 whole naturally nestled + 1 foreground hero sliced cross-section!)
    mi_dump = hc._mat_idx("CookCrystalDumpling")
    plate_floor_z = 0.82  # Seated firmly on inner basin floor (~0.90 cm -> subtle natural cushion embed, 0 float!)

    # Plump, organically spaced dim-sum crescent layout inside r <= 9.2 cm (ZERO interpenetration, ZERO floating!)
    # Note: -Y is front facing viewer in UE (maps to +Y in Blender Cycles!)
    whole_specs = [
        # Back-center hero plump crescent facing forward (-Y)
        (( 0.0,  5.6, plate_floor_z + 0.06), (  3.0,   1.0,  178.0), (1.02, 1.04, 1.04), 6.4, 3.85, 3.50, 0.85, 8.5, 0.20),
        # Back-left curving cleanly along stoneware rim
        ((-5.6,  3.6, plate_floor_z + 0.08), (  5.0,  -3.0, -134.0), (1.00, 1.02, 1.02), 6.2, 3.75, 3.45, 0.84, 8.5, 1.15),
        # Back-right curving cleanly along stoneware rim
        (( 5.7,  3.5, plate_floor_z + 0.08), (  4.0,   4.0,  130.0), (1.00, 1.01, 1.02), 6.2, 3.75, 3.45, 0.84, 8.5, 2.10),
        # Mid-left crescent hugging left curve (clear of front-left!)
        ((-6.6, -1.7, plate_floor_z + 0.06), ( -3.0,  -5.0,  -78.0), (0.99, 1.02, 1.00), 6.1, 3.68, 3.38, 0.82, 8.0, 3.05),
        # Mid-right crescent hugging right curve (clear of front-right!)
        (( 6.6, -1.6, plate_floor_z + 0.06), ( -3.0,   5.0,   76.0), (0.99, 1.01, 1.01), 6.1, 3.70, 3.40, 0.82, 8.5, 4.00),
        # Front-left crescent angled neatly with pleated belly facing viewer!
        (( 3.3, -5.8, plate_floor_z + 0.05), (  4.0,  -2.0,  204.0), (0.98, 1.00, 1.00), 6.0, 3.65, 3.34, 0.80, 8.0, 5.10),
        # Center-hero plump dumpling nestled cleanly in middle-back (high 3D silhouette!)
        (( 0.2,  0.6, plate_floor_z + 0.42), ( 11.0,  -3.0,  168.0), (1.04, 1.05, 1.06), 6.5, 3.92, 3.58, 0.88, 9.0, 0.75),
    ]
    for pos, rot, scl, l_cm, w_cm, h_cm, a_cm, n_pl, ph in whole_specs:
        add_whole_crystal_dumpling(hc, mi_dump, lod, pos, rot, scl, l_cm, w_cm, h_cm, a_cm, n_pl, ph)

    # Foreground Hero Sliced Half-Dumpling on front-left-center: exposed cut face (-X local) facing viewer cleanly!
    # Shows 2.4mm glossy milky crystal wrapper ring + rich savory braised pork & scallion cross-section (ZERO overlap!)
    add_sliced_hero_dumpling(
        hc, mi_dump, lod,
        pos=(-2.4, -4.6, plate_floor_z + 0.22),
        rot_deg=(10.0, -12.0, 118.0),
        scale=(1.08, 1.08, 1.08),
    )

    return hc


def build_single_cooking_dumpling_piece(lod: int = 0) -> WeldedMeshBuilder:
    """Build SM_CookingPiece_Dumpling: single watertight crescent crystal dumpling for live clay-pot steaming!"""
    hc = WeldedMeshBuilder("SM_CookingPiece_Dumpling")
    mi = hc._mat_idx("CookCrystalDumpling")
    add_whole_crystal_dumpling(hc, mi, lod, pos=(0.0, 0.0, 0.0), rot_deg=(0.0, 0.0, 180.0),
                               length_cm=5.6, width_cm=3.35, height_cm=3.15, arch_cm=0.78, n_pleats=8.5, seed_phase=0.4)
    return hc


# =============================================================================
# 3. Blender 5.1 Cycles Materials + Wide 704x320 2x1 Icon & 4-Panel QA Renderer
# =============================================================================
def _make_simple_pbr_mat(name: str, bc_p: Path, n_p: Path, orm_p: Path):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(bc_p), check_existing=True)
    t_bc.image.colorspace_settings.name = "sRGB"

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(orm_p), check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    ao_m = nt.nodes.new("ShaderNodeMix")
    ao_m.data_type = "RGBA"
    ao_m.blend_type = "MULTIPLY"
    ao_m.inputs["Factor"].default_value = 0.45
    nt.links.new(t_bc.outputs["Color"], ao_m.inputs["A"])
    nt.links.new(sep.outputs["Red"], ao_m.inputs["B"])
    nt.links.new(ao_m.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(str(n_p), check_existing=True)
    t_n.image.colorspace_settings.name = "Non-Color"
    ns = nt.nodes.new("ShaderNodeSeparateColor")
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nc = nt.nodes.new("ShaderNodeCombineColor")
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_n.outputs["Color"], ns.inputs["Color"])
    nt.links.new(ns.outputs["Red"], nc.inputs["Red"])
    nt.links.new(ns.outputs["Green"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], nc.inputs["Green"])
    nt.links.new(ns.outputs["Blue"], nc.inputs["Blue"])
    nt.links.new(nc.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def build_cycles_materials(tex_bc: Path, tex_n: Path, tex_orm: Path):
    """Build Cycles materials matching UE5 M_Cook_FoodDish (stoneware plate) & M_Cook_CrystalDumpling (SSS translucent jade)."""
    food_tex_dir = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Textures")
    m_food = _make_simple_pbr_mat(
        "CookFood",
        food_tex_dir / "T_Cook_FoodDish_BC.png",
        food_tex_dir / "T_Cook_FoodDish_N.png",
        food_tex_dir / "T_Cook_FoodDish_ORM.png",
    )

    # 2. Crystal Translucent Dumpling material (Principled BSDF matching UE5 MSM_Subsurface + steamed gloss!)
    mat = bpy.data.materials.new("CookCrystalDumpling")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.56
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.62
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.16
    # Restrained Cycles SSS (2.2 mm physical scatter -> keeps rich amber meat visible through skin, ZERO white washout!)
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.0022
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.78, 0.54)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    n_bc = nt.nodes.new("ShaderNodeTexImage")
    n_bc.image = bpy.data.images.load(str(tex_bc), check_existing=True)
    n_bc.image.colorspace_settings.name = "sRGB"

    n_orm = nt.nodes.new("ShaderNodeTexImage")
    n_orm.image = bpy.data.images.load(str(tex_orm), check_existing=True)
    n_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(n_orm.outputs["Color"], sep.inputs["Color"])

    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.45
    nt.links.new(n_bc.outputs["Color"], ao_mix.inputs["A"])
    nt.links.new(sep.outputs["Red"], ao_mix.inputs["B"])
    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])

    if "Subsurface Weight" in bsdf.inputs:
        sss_mul = nt.nodes.new("ShaderNodeMath")
        sss_mul.operation = "MULTIPLY"
        sss_mul.inputs[1].default_value = 0.22
        nt.links.new(sep.outputs["Blue"], sss_mul.inputs[0])
        nt.links.new(sss_mul.outputs["Value"], bsdf.inputs["Subsurface Weight"])

    # DirectX normal -> OpenGL normal
    n_nrm = nt.nodes.new("ShaderNodeTexImage")
    n_nrm.image = bpy.data.images.load(str(tex_n), check_existing=True)
    n_nrm.image.colorspace_settings.name = "Non-Color"
    n_sep = nt.nodes.new("ShaderNodeSeparateColor")
    n_inv = nt.nodes.new("ShaderNodeMath")
    n_inv.operation = "SUBTRACT"
    n_inv.inputs[0].default_value = 1.0
    n_comb = nt.nodes.new("ShaderNodeCombineColor")
    n_map = nt.nodes.new("ShaderNodeNormalMap")
    n_map.inputs["Strength"].default_value = 1.0
    nt.links.new(n_nrm.outputs["Color"], n_sep.inputs["Color"])
    nt.links.new(n_sep.outputs["Red"], n_comb.inputs["Red"])
    nt.links.new(n_sep.outputs["Green"], n_inv.inputs[1])
    nt.links.new(n_inv.outputs["Value"], n_comb.inputs["Green"])
    nt.links.new(n_sep.outputs["Blue"], n_comb.inputs["Blue"])
    nt.links.new(n_comb.outputs["Color"], n_map.inputs["Color"])
    nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])

    return {"CookFood": m_food, "CookCrystalDumpling": mat}


def render_studio_view(obj, out_png: Path, elev_deg: float, azim_deg: float,
                       dist_mul: float, res_x: int, res_y: int, samples: int = 64,
                       lens_mm: float = 65.0, z_bias: float = 0.0, scale_xy: tuple[float, float] = (1.0, 1.0)):
    """Cycles AgX Base Contrast warm-tavern studio render matching render_dish_icons_2x1_topdown.py & prop-color-contrast-standard.md §4."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.08

    if not scene.world:
        scene.world = bpy.data.worlds.new("StudioWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.135, 0.128, 1.0)
        bg.inputs["Strength"].default_value = 0.35

    for o in list(bpy.data.objects):
        if o.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(o, do_unlink=True)

    orig_scale = obj.scale.copy()
    obj.scale = (scale_xy[0], scale_xy[1], 1.0)
    bpy.context.view_layer.update()

    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    min_v = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    max_v = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    center = 0.5 * (min_v + max_v) + Vector((0.0, 0.0, z_bias))
    size = max_v - min_v
    radius = max(size.x, size.y, size.z) * 0.5

    el = math.radians(elev_deg)
    az = math.radians(azim_deg)
    dist = radius * dist_mul
    cam_pos = center + Vector((
        dist * math.cos(el) * math.sin(az),
        dist * math.cos(el) * math.cos(az),
        dist * math.sin(el),
    ))
    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = lens_mm
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (center - cam_pos).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    def add_area(name, pos, energy, color, sz):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.color = color
        ld.size = sz
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_euler = (center - pos).to_track_quat("-Z", "Y").to_euler()

    # Grounded warm-tavern 3-point lighting matching dish_tomato_stir_fry_pork.png (ZERO blown-out white plate!)
    cam_dir = (cam_pos - center).normalized()
    right = Vector((0.0, 0.0, 1.0)).cross(cam_dir).normalized()
    up = Vector((0.0, 0.0, 1.0))
    # Energy scaled proportionally to dist^2 so close-up macro & full-plate views keep IDENTICAL tavern exposure!
    d2 = max(0.08, dist * dist)
    add_area("KeyLight",  center + cam_dir * (dist * 1.10) - right * (dist * 0.90) + up * (dist * 0.95), 42.0 * d2, (1.00, 0.95, 0.87), dist * 1.15)
    add_area("FillLight", center + cam_dir * (dist * 0.90) + right * (dist * 1.15) + up * (dist * 0.45), 14.0 * d2, (0.86, 0.91, 0.98), dist * 1.35)
    add_area("RimBack",   center - cam_dir * (dist * 0.95) + right * (dist * 0.45) + up * (dist * 1.10), 28.0 * d2, (1.00, 0.89, 0.74), dist * 0.90)

    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)

    obj.scale = orig_scale
    bpy.context.view_layer.update()


def audit_mesh_topology(obj) -> dict:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.edges.ensure_lookup_table()
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    non_manifold = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    verts = len(obj.data.vertices)
    bm.free()
    return {"verts": verts, "tris": tris, "open_edges": open_edges, "non_manifold": non_manifold}


def compose_qa_sheet():
    """Compose 4-panel Blender QA contact sheet including wide 704x320 2x1 backpack icon preview!"""
    # Downsample 2x supersampled icon 1408x640 -> 704x320 RGBA & copy to game dir
    hi_icon = QA_TMP_DIR / "dish_crystal_dumplings_hi.png"
    icon_src = ICON_SRC_DIR / "dish_crystal_dumplings.png"
    icon_game = ICON_GAME_DIR / "dish_crystal_dumplings.png"
    if hi_icon.exists():
        im_hi = Image.open(hi_icon).convert("RGBA")
        # Auto tight crop alpha with subtle 4% padding and fit cleanly onto 704x320 transparent canvas
        alpha = np.asarray(im_hi)[..., 3]
        ys, xs = np.where(alpha > 8)
        if len(xs) > 0 and len(ys) > 0:
            x0, x1 = max(0, int(xs.min()) - 8), min(im_hi.width, int(xs.max()) + 9)
            y0, y1 = max(0, int(ys.min()) - 8), min(im_hi.height, int(ys.max()) + 9)
            cropped = im_hi.crop((x0, y0, x1, y1))
            canvas = Image.new("RGBA", (704, 320), (0, 0, 0, 0))
            scale = min(676.0 / cropped.width, 304.0 / cropped.height)
            nw, nh = max(1, int(round(cropped.width * scale))), max(1, int(round(cropped.height * scale)))
            resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas.paste(resized, ((704 - nw) // 2, (320 - nh) // 2), resized)
            canvas.save(icon_src, optimize=True)
            shutil.copy2(icon_src, icon_game)
            print("CRYSTAL_DUMPLINGS_ICON_2X1_OK:", icon_game, f"fill={nw}x{nh}")

    panels = [
        (QA_TMP_DIR / "dump_hero_34.png",  "正面 3/4 主视角 · 复用素陶浅盘 + 8只水晶月牙粉饺"),
        (QA_TMP_DIR / "dump_macro_cut.png", "近距微距 · 半透褶皱薄皮透肉馅 + 前景切口断面"),
        (QA_TMP_DIR / "dump_top_down.png", "俯视构图 · 荷叶裙边捏褶 / 葱花点缀 / 零穿盘"),
        (icon_game,                        "2×1 背包图标预览 · dish_crystal_dumplings.png (704×320)"),
    ]
    cols, rows = 2, 2
    cell, bar, pad = 500, 44, 18
    W = cols * cell + (cols + 1) * pad
    H = rows * (cell + bar) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (18, 21, 26))
    draw = ImageDraw.Draw(sheet)
    font = _load_cjk_font(19)

    for idx, (img_path, title) in enumerate(panels):
        c, r = idx % cols, idx // cols
        x = pad + c * (cell + pad)
        y = pad + r * (cell + bar + pad)
        draw.rectangle([x, y, x + cell, y + cell + bar], fill=(28, 32, 39), outline=(112, 102, 86), width=2)
        if idx == 3:
            # Cold-Steel 2x1 horizontal inventory slot preview card!
            cw, ch = cell - 40, int((cell - 40) * 320 / 704)
            gx0 = x + 20
            gy0 = y + (cell - ch) // 2
            draw.rectangle([gx0, gy0, gx0 + cw, gy0 + ch], fill=(22, 26, 32), outline=(92, 102, 118), width=2)
            draw.line([(gx0 + cw // 2, gy0), (gx0 + cw // 2, gy0 + ch)], fill=(50, 56, 68), width=1)
            if img_path.exists():
                im = Image.open(img_path).convert("RGBA").resize((cw - 8, ch - 8), Image.Resampling.LANCZOS)
                sheet.paste(im, (gx0 + 4, gy0 + 4), im)
        else:
            if img_path.exists():
                im = Image.open(img_path).convert("RGBA").resize((cell - 16, cell - 16), Image.Resampling.LANCZOS)
                sheet.paste(im, (x + 8, y + 8), im)
        bb = draw.textbbox((0, 0), title, font=font)
        draw.text((x + (cell - (bb[2] - bb[0])) // 2, y + cell + 10), title, font=font, fill=(232, 215, 174))

    out_sheet = REVIEW_DIR / "CrystalDumplings_Blender_QA.png"
    sheet.save(out_sheet)
    print("CRYSTAL_DUMPLINGS_BLENDER_QA_OK:", out_sheet)


def main():
    if IS_TEX_ONLY:
        generate_crystal_dumpling_atlas()
        generate_manual_sepia_etchings()
        return
    if IS_SHEET_ONLY:
        compose_qa_sheet()
        return

    tex_bc = TEX_DIR / "T_Cook_CrystalDumpling_BC.png"
    tex_n = TEX_DIR / "T_Cook_CrystalDumpling_N.png"
    tex_orm = TEX_DIR / "T_Cook_CrystalDumpling_ORM.png"
    for tp in (tex_bc, tex_n, tex_orm):
        if not tp.exists():
            raise FileNotFoundError(f"Missing texture {tp}; run --gen-textures first!")

    assets_manifest = {}
    topo_audit = {}

    # 1. Hero Plated Dish: SM_Dish_CrystalDumplings (3 watertight LODs, 2 slots: CookFood + CookCrystalDumpling)
    dish_lods, dish_slots, dish_size, dish_col = [], [], [0.0, 0.0, 0.0], []
    for lod in (0, 1, 2):
        base_art.clear_scene()
        mats = build_cycles_materials(tex_bc, tex_n, tex_orm)
        hc = build_plated_crystal_dumplings(lod)
        obj = hc.finish(mats, seat_z0=True)
        topo = audit_mesh_topology(obj)
        topo_audit[f"SM_Dish_CrystalDumplings_LOD{lod}"] = topo
        assert topo["open_edges"] == 0, f"Dish LOD{lod} open_edges={topo['open_edges']}"

        fbx_out = EXPORT_DIR / f"SM_Dish_CrystalDumplings_LOD{lod}.fbx"
        base_art.export_fbx(obj, fbx_out)
        dish_lods.append({"file": str(fbx_out), "tris": topo["tris"]})

        if lod == 0:
            dish_slots = list(hc.mat_slots)
            xs = [v.co.x * 100.0 for v in obj.data.vertices]
            ys = [-v.co.y * 100.0 for v in obj.data.vertices]
            zs = [v.co.z * 100.0 for v in obj.data.vertices]
            min_x, max_x, min_y, max_y, min_z, max_z = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
            dish_size = [round(max_x - min_x, 2), round(max_y - min_y, 2), round(max_z - min_z, 2)]
            dish_col = [{
                "center": [round((min_x + max_x) * 0.5, 2), round((min_y + max_y) * 0.5, 2), round((min_z + max_z) * 0.5, 2)],
                "size": [round((max_x - min_x) * 0.94, 2), round((max_y - min_y) * 0.94, 2), round((max_z - min_z) * 0.96, 2)],
                "yaw": 0.0,
            }]
            blend_out = SRC_ROOT / "SM_Dish_CrystalDumplings_Master.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
            print("SAVED_BLEND:", blend_out)

            # Render 2x supersampled wide-horizontal 2x1 hero icon (1408x640 -> 704x320) showing FULL uncropped plate rim!
            render_studio_view(obj, QA_TMP_DIR / "dish_crystal_dumplings_hi.png",
                               elev_deg=29.0, azim_deg=-6.0, dist_mul=5.10,
                               res_x=1408, res_y=640, samples=72, lens_mm=90.0,
                               z_bias=0.002, scale_xy=(1.14, 0.92))

            # Render 3 multi-angle Blender QA shots
            render_studio_view(obj, QA_TMP_DIR / "dump_hero_34.png", elev_deg=30.0, azim_deg=-10.0, dist_mul=3.20, res_x=512, res_y=512, samples=64)
            render_studio_view(obj, QA_TMP_DIR / "dump_macro_cut.png", elev_deg=22.0, azim_deg=-20.0, dist_mul=1.85, res_x=512, res_y=512, samples=64, z_bias=0.012)
            render_studio_view(obj, QA_TMP_DIR / "dump_top_down.png", elev_deg=76.0, azim_deg=0.0, dist_mul=3.05, res_x=512, res_y=512, samples=56)

    assets_manifest["SM_Dish_CrystalDumplings"] = {
        "lods": dish_lods, "size_cm": dish_size, "slots": dish_slots, "colliders": dish_col,
    }

    # 2. Single Live Steaming Dumpling Piece: SM_CookingPiece_Dumpling (3 watertight LODs)
    pc_lods, pc_slots, pc_size, pc_col = [], [], [0.0, 0.0, 0.0], []
    for lod in (0, 1, 2):
        base_art.clear_scene()
        mats = build_cycles_materials(tex_bc, tex_n, tex_orm)
        hc = build_single_cooking_dumpling_piece(lod)
        obj = hc.finish(mats, seat_z0=True)
        topo = audit_mesh_topology(obj)
        topo_audit[f"SM_CookingPiece_Dumpling_LOD{lod}"] = topo
        assert topo["open_edges"] == 0, f"Piece LOD{lod} open_edges={topo['open_edges']}"

        fbx_out = EXPORT_DIR / f"SM_CookingPiece_Dumpling_LOD{lod}.fbx"
        base_art.export_fbx(obj, fbx_out)
        pc_lods.append({"file": str(fbx_out), "tris": topo["tris"]})
        if lod == 0:
            pc_slots = list(hc.mat_slots)
            xs = [v.co.x * 100.0 for v in obj.data.vertices]
            ys = [-v.co.y * 100.0 for v in obj.data.vertices]
            zs = [v.co.z * 100.0 for v in obj.data.vertices]
            pc_size = [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)]
            pc_col = [{
                "center": [round((min(xs) + max(xs)) * 0.5, 2), round((min(ys) + max(ys)) * 0.5, 2), round((min(zs) + max(zs)) * 0.5, 2)],
                "size": [round(pc_size[0] * 0.9, 2), round(pc_size[1] * 0.9, 2), round(pc_size[2] * 0.9, 2)],
                "yaw": 0.0,
            }]

    assets_manifest["SM_CookingPiece_Dumpling"] = {
        "lods": pc_lods, "size_cm": pc_size, "slots": pc_slots, "colliders": pc_col,
    }

    manifest = {
        "textures": {"bc": str(tex_bc), "n": str(tex_n), "orm": str(tex_orm)},
        "icon": str(ICON_GAME_DIR / "dish_crystal_dumplings.png"),
        "blend": str(SRC_ROOT / "SM_Dish_CrystalDumplings_Master.blend"),
        "topology_audit": topo_audit,
        "assets": assets_manifest,
    }
    man_path = EXPORT_DIR / "crystal_dumplings_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("CRYSTAL_DUMPLINGS_BLENDER_DONE:", man_path, "DISH_TRIS:", [l["tris"] for l in dish_lods], "SIZE_CM:", dish_size)


if __name__ == "__main__":
    main()
