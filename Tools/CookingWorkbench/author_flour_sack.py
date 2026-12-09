"""Blender 5.1 AAA Photorealistic Authoring — Milled Flour Sack (SM_Ingredient_Flour) + 2x2 Inventory Icon (V2 Fine Cloth).

Follows FPSGAME storage rules (WORKFLOW.md §4.1), clothing/fabric SKILL standards
(glove-clothing-surface-production.md & BanditMarksmanSet20261209 V4 linen/stitch recipes),
and prop-color-contrast-standard.md:
  - Calibrated 2048x2048 PBR texture atlas + 512x512 seamless micro-linen fiber detail normal (NeverStream=False):
      * T_Cook_FlourSack_BC.png          (linear-light calibrated fine woven unbleached flax-linen,
                                          yarn-dyed twin madder-rust stripes, aspect-true woodcut mill seal,
                                          delicate collar/pleat flour dusting, oiled 3-ply hemp twine,
                                          velvety fine milled flour bed — ZERO muddy blotches!)
      * T_Cook_FlourSack_N.png           (RNM-blended multi-scale DirectX normal: soft cloth tension drape
                                          + physically square high-thread woven linen + analytic curved
                                          waxed-thread `stitch_run` seams & collar hem + 3-ply hemp strands)
      * T_Cook_FlourSack_ORM.png         (TC_MASKS: R=AO, G=Roughness 0.78..0.97, B=Metallic 0.0)
      * T_Cook_FlourWeaveDetail_N.png    (512x512 seamless high-frequency flax fiber detail normal for UE5 RNM blend)
  - 3 explicit watertight LODs (LOD0 hero ~14.5k tris, LOD1 ~5.5k tris, LOD2 ~2.1k tris; Non-Nanite, 1 slot):
      * Piecewise density-clustered neck/collar rings for zero hard faceting
      * Seamlessly tucked concave/drifted fine flour powder bed inside ruffled throat (0 gap, 0 poke-through)
      * 3-coil braided hemp twine + interlocking double reef knot + 4-strand frayed tassel tips
  - 1 studio 512x512 RGBA transparent 2x2 inventory icon: Content/ColdSteelData/Icons/flour.png
  - 1 multi-angle QA contact sheet: F:/FPSGAMEData/ArtReviews/CookingWorkbench/FlourSack20261209/FlourSack_Blender_QA.png

Usage:
  1. Generate 2K PBR textures + 512 micro-linen detail normal (host Python / PIL):
       python Tools/CookingWorkbench/author_flour_sack.py --gen-textures
  2. Author 3-LOD FBX + .blend + 512x512 icon + QA views (Blender 5.1):
       blender --background --python-exit-code 1 --python Tools/CookingWorkbench/author_flour_sack.py
  3. Compose 4-panel QA contact sheet (host Python / PIL):
       python Tools/CookingWorkbench/author_flour_sack.py --compose-sheet
"""
from __future__ import annotations

import json
import math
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
SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/CookingWorkbench/FlourSack20261209")
TEX_DIR = SRC_ROOT / "Textures"
EXPORT_DIR = SRC_ROOT / "Export"
ICON_SRC_DIR = SRC_ROOT / "Icons"
ICON_GAME_DIR = REPO_ROOT / "Content" / "ColdSteelData" / "Icons"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench/FlourSack20261209")
QA_TMP_DIR = REVIEW_DIR / "_tmp_blender"

for _d in (SRC_ROOT, TEX_DIR, EXPORT_DIR, ICON_SRC_DIR, ICON_GAME_DIR, REVIEW_DIR, QA_TMP_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# UV Atlas Constants (Blender V=0 bottom -> PIL y=H-1; V=1 top -> PIL y=0)
#   Body + Ruffled Collar : U [0.000, 0.65625], V [0.000, 1.000]  (PIL x 0..1344,    y 0..2048)
#   Inner Flour Bed       : U [0.65625, 1.000], V [0.500, 1.000]  (PIL x 1344..2048, y 0..1024)
#   Braided Hemp Rope     : U [0.65625, 0.840], V [0.000, 0.500]  (PIL x 1344..1720, y 1024..2048)
#   Side Seam Piping Welt : U [0.840, 1.000],   V [0.000, 0.500]  (PIL x 1720..2048, y 1024..2048)
# ---------------------------------------------------------------------------
BODY_U_MAX = 1344.0 / 2048.0  # 0.65625
ROPE_U_MIN = 1356.0 / 2048.0
ROPE_U_MAX = 1708.0 / 2048.0
SEAM_U_MIN = 1732.0 / 2048.0
SEAM_U_MAX = 2036.0 / 2048.0
FLOUR_U_MIN = 1360.0 / 2048.0
FLOUR_U_MAX = 2032.0 / 2048.0


# =============================================================================
# 0. Clothing SKILL PBR Primitives (periodic_fbm, stitch_run, RNM normal blend)
#    Directly aligned with BanditMarksmanSet20261209/author_bm_textures.py
# =============================================================================
def _smooth(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(float(e1 - e0), 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _gauss(x: np.ndarray, mu: float, sig: float) -> np.ndarray:
    return np.exp(-0.5 * ((x - mu) / max(float(sig), 1e-8)) ** 2)


def _periodic_fbm_rect(h: int, w: int, freqs=(4, 8, 16, 32, 64),
                       weights=(0.40, 0.26, 0.17, 0.11, 0.06),
                       seed: int = 101, aniso=(1.0, 1.0)) -> np.ndarray:
    """Seamless periodic FFT fBm supporting rectangular (h, w) cloth atlases & anisotropic yarn slubs."""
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


def _height_to_dx_normal_vec(h: np.ndarray, strength: float = 1.0) -> np.ndarray:
    """Height -> unit tangent-space DirectX normal vector (-1..1, +X right, +Y down, +Z up)."""
    hf = h.astype(np.float32)
    dh_du = (np.roll(hf, -1, axis=1) - np.roll(hf, 1, axis=1)) * 0.5 * float(strength)
    dh_dv = (np.roll(hf, -1, axis=0) - np.roll(hf, 1, axis=0)) * 0.5 * float(strength)
    nx = -dh_du
    ny = -dh_dv
    nz = np.ones_like(hf, dtype=np.float32)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv, ny * inv, nz * inv], axis=-1)


def _rnm_blend(n_base: np.ndarray, n_detail: np.ndarray) -> np.ndarray:
    """Reoriented Normal Mapping (RNM) — blends macro drape + fine linen weave + stitch relief faithfully."""
    t = n_base.copy()
    t[..., 2] += 1.0
    u = n_detail.copy()
    u[..., 0] = -u[..., 0]
    u[..., 1] = -u[..., 1]
    dot = np.sum(t * u, axis=-1, keepdims=True)
    r = t * (dot / np.maximum(t[..., 2:3], 1e-5)) - u
    r /= np.linalg.norm(r, axis=-1, keepdims=True).clip(1e-6)
    return r


def _stitch_run(distance: np.ndarray, arc: np.ndarray, pitch: float = 0.25, width: float = 0.022) -> dict:
    """Analytic curved waxed-thread saddle stitch with twin needle pinholes, recessed seam bed, and cloth pucker."""
    s = np.mod(arc, pitch) - pitch * 0.5
    ratio = pitch / 0.25
    stroke = 1.0 - _smooth(0.062 * ratio, 0.090 * ratio, np.abs(s))
    yarn = _gauss(distance, 0.0, width) * stroke
    ends = _gauss(s, -0.084 * ratio, 0.017 * ratio) + _gauss(s, 0.084 * ratio, 0.017 * ratio)
    hole = np.clip(_gauss(distance, 0.0, width * 1.15) * ends, 0.0, 1.0)
    variation = 0.90 + 0.10 * np.sin(np.floor(arc / pitch) * 1.91 + 0.4)
    arch = 0.016 + 0.008 * (1.0 - _smooth(0.016 * ratio, 0.066 * ratio, np.abs(s)))
    bed = _gauss(distance, 0.0, width * 2.2)
    fine = yarn * arch * variation - 0.017 * hole - 0.0045 * bed
    pucker = _gauss(np.abs(distance), width * 2.8, width * 1.6) * (0.45 + 0.55 * stroke)
    return dict(thread=np.clip(yarn, 0.0, 1.0), hole=hole, bed=bed, fine=fine, pucker=pucker)


def _calibrate_linear_pbr(bc: np.ndarray, lin_sat: float = 0.84, luma_scale: float = 0.84,
                          v_cap: float = 0.82, v_floor: float = 0.06) -> tuple[np.ndarray, dict]:
    """Physical linear-light calibration per Docs/Art/prop-color-contrast-standard.md §3."""
    s = np.clip(bc.astype(np.float32), 0.0, 1.0)
    lin = np.power(s, 2.2)
    L = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    lin_d = L[..., None] + (lin - L[..., None]) * lin_sat
    lin_cal = np.clip(lin_d * luma_scale, 0.0, 1.0)
    out = np.power(lin_cal, 1.0 / 2.2)
    # Soft shoulder compression above 0.72 so lightest flour powder never clips pure white
    vmax = np.max(out, axis=-1, keepdims=True)
    shoulder_start = 0.72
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


def _load_stamp_font(size: int, bold: bool = True):
    candidates = [
        r"D:/FPS3D/FPSGAME/Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf",
        r"C:/Windows/Fonts/msyhbd.ttc" if bold else r"C:/Windows/Fonts/msyh.ttc",
        r"C:/Windows/Fonts/simhei.ttf",
        r"C:/Windows/Fonts/simsun.ttc",
        r"C:/Windows/Fonts/georgia.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _render_mill_emblem_mask(w: int, h: int) -> np.ndarray:
    """High-resolution 1024x1024 vintage woodblock windmill + wheat wreath + '面粉' ink seal.
    Resized to UV aspect-compensated (w, h) so it projects as a TRUE CIRCLE on the 3D sack belly!
    """
    S = 1024
    img = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(img)
    cx, cy = S // 2, S // 2

    # Crisp double outer seal border + fine radial millstone ticks
    r_out = int(S * 0.445)
    r_mid = int(S * 0.408)
    r_in = int(S * 0.325)
    d.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], outline=245, width=14)
    d.ellipse([cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid], outline=215, width=6)

    for i in range(44):
        ang = i * (2.0 * math.pi / 44.0)
        x0 = cx + math.cos(ang) * (r_mid - 18)
        y0 = cy + math.sin(ang) * (r_mid - 18)
        x1 = cx + math.cos(ang) * (r_mid - 5)
        y1 = cy + math.sin(ang) * (r_mid - 5)
        d.line([(x0, y0), (x1, y1)], fill=195, width=4)

    # Top miniature windmill icon (stone tower + pitched cap + 4 crisp lattice sails)
    wx, wy = cx, cy - int(S * 0.175)
    tower = [(wx - 34, wy + 56), (wx + 34, wy + 56), (wx + 22, wy - 14), (wx - 22, wy - 14)]
    d.polygon(tower, fill=242)
    d.polygon([(wx - 30, wy - 14), (wx + 30, wy - 14), (wx, wy - 44)], fill=250)
    # Tiny arched mill doorway cutout for woodcut charm
    d.pieslice([wx - 11, wy + 22, wx + 11, wy + 58], 180, 360, fill=0)
    d.rectangle([wx - 11, wy + 40, wx + 11, wy + 58], fill=0)

    hub_y = wy - 10
    sail_len = 102
    for k in range(4):
        ang = math.radians(45 + k * 90)
        ex = wx + math.cos(ang) * sail_len
        ey = hub_y + math.sin(ang) * sail_len
        px = -math.sin(ang) * 20.0
        py = math.cos(ang) * 20.0
        d.line([(wx, hub_y), (ex, ey)], fill=255, width=10)
        sx0 = wx + math.cos(ang) * 24
        sy0 = hub_y + math.sin(ang) * 24
        d.polygon([(sx0, sy0), (ex, ey), (ex + px, ey + py), (sx0 + px, sy0 + py)], outline=240, width=5)
        for frac in (0.40, 0.58, 0.76, 0.90):
            bx = wx + math.cos(ang) * (sail_len * frac)
            by = hub_y + math.sin(ang) * (sail_len * frac)
            d.line([(bx, by), (bx + px, by + py)], fill=215, width=4)

    # Flanking curved wheat ears (left & right arcs)
    for side in (-1, 1):
        pts = []
        for s_i in range(24):
            u = s_i / 23.0
            ang = math.radians(148 - u * 82) if side < 0 else math.radians(32 + u * 82)
            rad = r_in * (0.96 + 0.04 * math.sin(u * math.pi))
            px = cx + math.cos(ang) * rad
            py = cy + math.sin(ang) * rad + 36
            pts.append((px, py))
        d.line(pts, fill=235, width=8)
        for s_i in range(3, 21, 2):
            px, py = pts[s_i]
            nx, ny = pts[s_i + 1]
            tx, ty = nx - px, ny - py
            ln = math.hypot(tx, ty) + 1e-6
            tx /= ln; ty /= ln
            qx, qy = -ty, tx
            for kside in (-1, 1):
                gx = px + (tx * 13.0 + qx * 14.0 * kside)
                gy = py + (ty * 13.0 + qy * 14.0 * kside)
                d.ellipse([gx - 11.0, gy - 7.5, gx + 11.0, gy + 7.5], fill=240)
                d.line([(gx, gy), (gx + tx * 22 + qx * 9 * kside, gy + ty * 22 + qy * 9 * kside)], fill=195, width=3)

    # Ornamental woodcut divider rules
    d.line([(cx - 224, cy - 22), (cx + 224, cy - 22)], fill=230, width=6)
    d.line([(cx - 196, cy + 150), (cx + 196, cy + 150)], fill=230, width=6)

    # Bold Chinese mill stamp: "面 粉"
    f_main = _load_stamp_font(148, bold=True)
    txt_main = "面 粉"
    bb = d.textbbox((0, 0), txt_main, font=f_main)
    d.text((cx - (bb[2] - bb[0]) // 2, cy - 10), txt_main, font=f_main, fill=255)

    # Subtitle: "林溪风车磨坊"
    f_sub = _load_stamp_font(58, bold=True)
    txt_sub = "林溪风车磨坊"
    bb2 = d.textbbox((0, 0), txt_sub, font=f_sub)
    d.text((cx - (bb2[2] - bb2[0]) // 2, cy + 174), txt_sub, font=f_sub, fill=236)

    # Lower seal mark: "石碾精磨"
    f_tiny = _load_stamp_font(42, bold=True)
    txt_tiny = "石碾精磨"
    bb3 = d.textbbox((0, 0), txt_tiny, font=f_tiny)
    d.text((cx - (bb3[2] - bb3[0]) // 2, cy + 252), txt_tiny, font=f_tiny, fill=210)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
    img = img.resize((w, h), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32) / 255.0


def generate_micro_linen_detail_normal() -> Path:
    """Synthesize a seamless 512x512 high-frequency flax-yarn micro-weave DirectX normal map.
    Blended in UE5 SM6 via RNM (BlendAngleCorrectedNormals) strictly on the linen cloth zone
    so even 10 cm macro close-ups display crisp individual woven linen threads with zero pixelation!
    """
    D = 512
    lin = np.linspace(0.0, 1.0, D, endpoint=False, dtype=np.float32)
    U, V = np.meshgrid(lin, lin)

    # Anisotropic flax yarn slubs + fine micro-twist fiber filaments
    slub_u = _periodic_fbm_rect(D, D, freqs=(12, 32, 72), weights=(0.30, 0.42, 0.28), seed=5101, aniso=(0.18, 5.5))
    slub_v = _periodic_fbm_rect(D, D, freqs=(12, 32, 72), weights=(0.30, 0.42, 0.28), seed=5102, aniso=(5.5, 0.18))
    twist = _periodic_fbm_rect(D, D, freqs=(40, 96, 180), weights=(0.25, 0.40, 0.35), seed=5103, aniso=(1.4, 0.8))

    # Crisp 64x64 woven plain/basket flax threads per 512 tile (8 px/thread = razor sharp, zero aliasing!)
    freq = 64.0
    wu = np.cos(U * (2.0 * math.pi * freq))
    wv = np.cos(V * (2.0 * math.pi * freq))
    # Over/under basket weave modulation
    over = np.sin(U * (math.pi * freq)) * np.sin(V * (math.pi * freq))
    # Fine multi-ply sub-rib along each thread crown
    sub_u = np.cos(U * (2.0 * math.pi * freq * 2.0) + 1.2 * slub_u) * np.clip(0.5 + 0.5 * wu, 0.0, 1.0)
    sub_v = np.cos(V * (2.0 * math.pi * freq * 2.0) + 1.2 * slub_v) * np.clip(0.5 + 0.5 * wv, 0.0, 1.0)

    h_micro = (
        0.50
        + 0.21 * wu * (0.80 + 0.38 * slub_u)
        + 0.21 * wv * (0.80 + 0.38 * slub_v)
        + 0.09 * over
        + 0.04 * (sub_u + sub_v)
        + 0.05 * (twist - 0.5)
    )
    n_micro = _height_to_dx_normal_vec(np.clip(h_micro, 0.0, 1.0), strength=4.2)
    n_u8 = np.clip(np.round((n_micro * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    out_p = TEX_DIR / "T_Cook_FlourWeaveDetail_N.png"
    Image.fromarray(n_u8, "RGB").save(out_p, optimize=True)
    print("FLOUR_MICRO_WEAVE_DETAIL_N_OK:", out_p)
    return out_p


def generate_flour_sack_atlas() -> tuple[Path, Path, Path, Path]:
    """Synthesize V2 fine tailored linen 2048x2048 BC / RNM Normal / ORM atlas + 512 micro detail normal."""
    S = 2048
    W_BODY = 1344
    bc = np.zeros((S, S, 3), dtype=np.float32)
    n_atlas = np.zeros((S, S, 3), dtype=np.float32)
    n_atlas[..., 2] = 1.0
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.86, dtype=np.float32)
    metal = np.zeros((S, S), dtype=np.float32)

    # =========================================================================
    # 1. BODY + RUFFLED COLLAR (PIL x=0..1344, y=0..2048; y=0 top rim, y=2047 bottom)
    #    Strictly follows BanditMarksmanSet20261209 V4 fine linen recipe:
    #    - Physically square high-thread-count woven linen (320 warp x 200 weft -> ~2.2mm crisp yarn!)
    #    - Anisotropic flax slubs + restrained natural melange (ZERO muddy camo blotches!)
    #    - RNM-blended multi-scale normals (soft cloth tension folds + crisp weave + analytic stitch_run!)
    # =========================================================================
    yy_b = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]      # 0=top collar lip, 1=bottom
    xx_b = np.linspace(0.0, 1.0, W_BODY, dtype=np.float32)[None, :]  # 0..1 around sack; 0.50 = FRONT

    # Anisotropic yarn slubs (Warp runs vertically along Y, Weft runs horizontally along X)
    slub_warp = _periodic_fbm_rect(S, W_BODY, freqs=(18, 52, 128), weights=(0.32, 0.40, 0.28), seed=4101, aniso=(6.0, 0.16))
    slub_weft = _periodic_fbm_rect(S, W_BODY, freqs=(18, 52, 128), weights=(0.32, 0.40, 0.28), seed=4102, aniso=(0.16, 6.0))
    # Restrained natural linen melange patina + soft fabric tension creases (NO dark mold spots, NO round clouds!)
    patina = _periodic_fbm_rect(S, W_BODY, freqs=(2, 4, 8), weights=(0.56, 0.30, 0.14), seed=4103)
    soft_drape = _periodic_fbm_rect(S, W_BODY, freqs=(3, 7, 15), weights=(0.48, 0.34, 0.18), seed=4104, aniso=(2.5, 0.55))
    fine_nap = _periodic_fbm_rect(S, W_BODY, freqs=(48, 128, 280), weights=(0.26, 0.40, 0.34), seed=4105)

    # Physically square woven heavy linen (circumference ~72 cm -> 320 warp; arc height ~45 cm -> 200 weft)
    warp_freq = 320.0
    weft_freq = 200.0
    u_warp = xx_b * warp_freq + 0.14 * (patina - 0.5)
    v_weft = yy_b * weft_freq + 0.14 * (soft_drape - 0.5)

    wu = np.cos(u_warp * (2.0 * math.pi))
    wv = np.cos(v_weft * (2.0 * math.pi))
    # Authentic crisp over-under plain linen weave interlock
    checker = np.sin(u_warp * math.pi) * np.sin(v_weft * math.pi)
    weave = np.clip(
        0.50
        + 0.22 * wu * (0.82 + 0.36 * slub_warp)
        + 0.22 * wv * (0.82 + 0.36 * slub_weft)
        + 0.10 * checker
        + 0.04 * (fine_nap - 0.5),
        0.0, 1.0,
    )
    over_warp = np.clip(0.5 + 0.5 * checker, 0.0, 1.0)

    # Refined warm unbleached flax-oatmeal linen grain sack (rich warm natural flax, ZERO blotchy noise!)
    tone = (0.94 + 0.09 * patina) * (0.89 + 0.20 * weave)
    base_col = np.stack([
        0.640 * tone + 0.024 * (slub_warp - 0.5) + 0.016 * (slub_weft - 0.5),
        0.556 * tone + 0.020 * (slub_warp - 0.5) + 0.014 * (slub_weft - 0.5),
        0.422 * tone + 0.015 * (slub_warp - 0.5) + 0.010 * (slub_weft - 0.5),
    ], axis=-1)

    # Traditional French/medieval grain-sack woven ticking stripes (yarn-dyed directly into warp threads!)
    # Twin madder-rust outer pinstripes + crisp center charcoal-indigo thread band at xx = 0.345 and 0.655
    s_dist = np.minimum(np.abs(xx_b - 0.345), np.abs(xx_b - 0.655))
    stripe_band_v = _smooth(0.16, 0.23, yy_b) * (1.0 - _smooth(0.87, 0.94, yy_b))
    red_stripe = (
        np.exp(-(s_dist / 0.0042) ** 2)
        + 0.80 * np.exp(-((s_dist - 0.0102) / 0.0024) ** 2)
    ) * stripe_band_v
    # Modulate strictly by warp thread crown so natural cream weft threads visibly cross OVER the dyed warp!
    warp_thread_vis = np.clip(0.42 + 0.58 * np.clip(0.5 + 0.5 * wu, 0.0, 1.0) * (0.55 + 0.45 * over_warp), 0.0, 1.0)
    red_m = np.clip(red_stripe * warp_thread_vis * 0.78, 0.0, 0.80)
    madder_col = np.array([0.38, 0.175, 0.145], dtype=np.float32)
    base_col = base_col * (1.0 - red_m[..., None]) + madder_col * red_m[..., None]

    # Secondary fine dark-slate pinstripe flanking the madder band
    ink_stripe = np.exp(-((s_dist - 0.0155) / 0.0016) ** 2) * stripe_band_v * warp_thread_vis * 0.52
    slate_col = np.array([0.20, 0.19, 0.18], dtype=np.float32)
    base_col = base_col * (1.0 - ink_stripe[..., None]) + slate_col * ink_stripe[..., None]

    # Aspect-true circular woodblock mill emblem (212w x 560h -> exact 1:1 physical circle ~12.2 cm on 3D belly!)
    # Horizontally flipped here so viewing front (+Y Blender / -Y UE) reads crisp LEFT-TO-RIGHT!
    stamp_w, stamp_h = 212, 560
    stamp_raw = _render_mill_emblem_mask(stamp_w, stamp_h)[:, ::-1]
    stamp_canvas = np.zeros((S, W_BODY), dtype=np.float32)
    sx0 = int(W_BODY * 0.50) - stamp_w // 2
    sy0 = int(S * 0.560) - stamp_h // 2
    stamp_canvas[sy0:sy0 + stamp_h, sx0:sx0 + stamp_w] = stamp_raw
    # Woodblock ink seats authentically onto linen thread crests with crisp fabric pore break-up
    ink_grain = np.clip(0.74 + 0.36 * weave + 0.10 * (fine_nap - 0.5), 0.48, 1.0)
    ink_alpha = np.clip(stamp_canvas * ink_grain * 0.90, 0.0, 0.92)
    ink_col = np.array([0.145, 0.115, 0.092], dtype=np.float32)
    base_col = base_col * (1.0 - ink_alpha[..., None]) + ink_col * ink_alpha[..., None]

    # Analytic curved waxed-linen `stitch_run` seams:
    #   (A) Twin vertical hand-sewn saddle stitches flanking left/right gusset seams (xx = 0.25 & 0.75)
    seam_d = np.minimum(np.abs(xx_b - 0.25), np.abs(xx_b - 0.75))
    seam_v_mask = _smooth(0.24, 0.29, yy_b) * (1.0 - _smooth(0.91, 0.96, yy_b))
    seam_groove = _gauss(seam_d, 0.0, 0.0036) * seam_v_mask
    d_flank_st = np.abs(seam_d - 0.0088)
    st_flank = _stitch_run(d_flank_st, yy_b * 18.0, pitch=0.24, width=0.0018)
    for k in st_flank:
        st_flank[k] = st_flank[k] * seam_v_mask

    #   (B) Delicate rolled collar hem double topstitch running neatly around the flared top collar lip!
    d_hem_st = np.minimum(np.abs(yy_b - 0.048), np.abs(yy_b - 0.064))
    st_hem = _stitch_run(d_hem_st, xx_b * 30.0, pitch=0.25, width=0.0016)
    hem_crease = _gauss(yy_b, 0.056, 0.0030)

    # Combine stitched thread coloring, subtle needle pinholes & delicate seam shadow
    st_thread = np.clip(st_flank["thread"] + st_hem["thread"], 0.0, 1.0)
    st_hole = np.clip(st_flank["hole"] + st_hem["hole"], 0.0, 1.0)
    st_bed = np.clip(st_flank["bed"] + st_hem["bed"], 0.0, 1.0)
    st_fine = st_flank["fine"] + st_hem["fine"]

    base_col = base_col * (1.0 - 0.20 * st_hole - 0.05 * st_bed - 0.10 * seam_groove - 0.05 * hem_crease)[..., None]
    stitch_yarn_col = np.array([0.42, 0.35, 0.26], dtype=np.float32)  # crisp dry waxed-linen stitch thread
    base_col = base_col * (1.0 - 0.65 * st_thread[..., None]) + stitch_yarn_col * (0.65 * st_thread[..., None])

    # Soft cinched-neck shadow band where the hemp rope gathers the cloth (PIL y ~ 0.24..0.32)
    neck_ao = np.exp(-((yy_b - 0.280) / 0.036) ** 2)
    pleat_wave = 0.5 + 0.5 * np.sin(xx_b * 2.0 * math.pi * 10.0 + 0.35 * np.sin(xx_b * 2.0 * math.pi * 3.0))
    pleat_env = np.exp(-((yy_b - 0.280) / 0.14) ** 2)
    neck_pleat_ao = pleat_env * (1.0 - pleat_wave) * 0.22

    # Mild warm grounded mill-floor contact shadow at very bottom base (PIL y > 0.89)
    base_grime = _smooth(0.87, 0.99, yy_b) ** 1.35
    base_col = base_col * (1.0 - 0.14 * base_grime[..., None]) + np.array([0.38, 0.33, 0.26], dtype=np.float32) * (0.08 * base_grime[..., None])

    # SILKY NATURAL FLOUR DUSTING — soft seamless gradient inside top ruffled collar throat & lip
    # plus whisper-soft flour bloom caught in upper weave valleys (ZERO hard seam, ZERO patchy camo!)
    dust_lo = _periodic_fbm_rect(S, W_BODY, freqs=(2, 5, 11), weights=(0.55, 0.30, 0.15), seed=4110)
    dust_hi = _periodic_fbm_rect(S, W_BODY, freqs=(14, 36, 84), weights=(0.35, 0.38, 0.27), seed=4111)
    # Fixed smooth descending collar dust: richest at top inner/outer collar lip (yy=0..0.12), fading smoothly to 0 by yy=0.22!
    collar_dust = (1.0 - _smooth(0.02, 0.22, yy_b)) ** 1.25 * (0.42 + 0.32 * dust_lo)
    # Ultra-subtle powdery handling bloom along upper shoulders (smooth low-contrast mist, never blotchy spots!)
    shoulder_dust = (
        np.exp(-((yy_b - 0.34) / 0.18) ** 2)
        * (0.10 + 0.16 * dust_lo)
        * (0.65 + 0.35 * dust_hi)
    )
    # Fine flour caught gently in weave interstices across upper half
    crevice_flour = (1.0 - weave) * (0.35 + 0.65 * dust_hi) * (1.0 - _smooth(0.32, 0.78, yy_b)) * 0.14
    emblem_clear = 1.0 - 0.75 * np.clip(stamp_canvas * 1.5, 0.0, 1.0)
    flour_mask = np.clip((collar_dust * 0.50 + shoulder_dust * 0.55 + crevice_flour) * emblem_clear, 0.0, 0.52)

    flour_col = np.array([0.855, 0.832, 0.788], dtype=np.float32)  # warm creamy wheat-flour ivory
    base_col = base_col * (1.0 - flour_mask[..., None]) + flour_col * flour_mask[..., None]

    # Multi-scale RNM-blended DirectX Normal Map for Body + Collar!
    #   Layer 1: soft fabric drape + cinched-neck pleat undulations
    h_drape = soft_drape * 0.65 + pleat_env * pleat_wave * 0.35
    n_drape = _height_to_dx_normal_vec(h_drape, strength=2.6)
    #   Layer 2: crisp physically square woven heavy linen warp/weft yarn normal
    n_weave = _height_to_dx_normal_vec(weave * 0.88 + fine_nap * 0.12, strength=6.2)
    #   Layer 3: analytic curved saddle stitches + needle pinholes + recessed seam/hem groove
    h_st = st_fine * 11.5 - seam_groove * 0.095 - hem_crease * 0.055
    n_stitch = _height_to_dx_normal_vec(h_st, strength=20.0)
    n_body = _rnm_blend(n_drape, _rnm_blend(n_weave, n_stitch))

    b_ao = np.clip(
        0.96
        - 0.15 * (1.0 - weave)
        - 0.20 * neck_ao
        - neck_pleat_ao
        - 0.18 * seam_groove
        - 0.34 * st_hole
        - 0.10 * hem_crease
        - 0.12 * base_grime,
        0.38, 1.0,
    )
    b_r = np.clip(
        0.85
        + 0.06 * (1.0 - weave)
        + 0.08 * flour_mask
        + 0.08 * st_hole
        - 0.04 * ink_alpha,
        0.78, 0.97,
    )

    bc[:, :W_BODY] = np.clip(base_col, 0.0, 1.0)
    n_atlas[:, :W_BODY] = n_body
    ao[:, :W_BODY] = b_ao
    rough[:, :W_BODY] = b_r

    # =========================================================================
    # 2. INNER SILKY MILLED FLOUR POWDER BED (PIL x=1344..2048, y=0..1024)
    #    Ultra-matte velvety soft flour drifts + fine powdery micro-grain!
    # =========================================================================
    FW = S - W_BODY  # 704
    FH = 1024
    nf_drift = _periodic_fbm_rect(FH, FW, freqs=(3, 7, 16), weights=(0.50, 0.32, 0.18), seed=4201, aniso=(1.4, 0.8))
    nf_clump = _periodic_fbm_rect(FH, FW, freqs=(24, 56, 128), weights=(0.34, 0.38, 0.28), seed=4202)
    nf_dust = _periodic_fbm_rect(FH, FW, freqs=(120, 240, 420), weights=(0.25, 0.40, 0.35), seed=4203)

    # Soft powdery scoop ridges + ultra-fine velvety micro-grain (ZERO glossy smooth plastic!)
    n_fl_drift = _height_to_dx_normal_vec(nf_drift, strength=3.0)
    n_fl_grain = _height_to_dx_normal_vec(nf_clump * 0.55 + nf_dust * 0.45, strength=4.8)
    n_flour = _rnm_blend(n_fl_drift, n_fl_grain)

    fl_col = np.stack([
        0.865 + 0.032 * (nf_drift - 0.5) + 0.022 * (nf_clump - 0.5) + 0.015 * (nf_dust - 0.5),
        0.842 + 0.030 * (nf_drift - 0.5) + 0.020 * (nf_clump - 0.5) + 0.014 * (nf_dust - 0.5),
        0.792 + 0.026 * (nf_drift - 0.5) + 0.018 * (nf_clump - 0.5) + 0.012 * (nf_dust - 0.5),
    ], axis=-1)
    # Soft natural concave collar-throat edge shadowing
    fyy = np.linspace(-1.0, 1.0, FH, dtype=np.float32)[:, None]
    fxx = np.linspace(-1.0, 1.0, FW, dtype=np.float32)[None, :]
    frad = np.sqrt(fxx * fxx + fyy * fyy)
    edge_ao = np.clip(1.0 - 0.38 * (_smooth(0.55, 1.00, frad) ** 1.3), 0.52, 1.0)

    bc[:FH, W_BODY:] = np.clip(fl_col, 0.0, 1.0)
    n_atlas[:FH, W_BODY:] = n_flour
    ao[:FH, W_BODY:] = np.clip(edge_ao * (0.90 + 0.10 * nf_clump), 0.48, 1.0)
    rough[:FH, W_BODY:] = np.clip(0.93 + 0.05 * (1.0 - nf_dust), 0.90, 0.98)

    # =========================================================================
    # 3. BRAIDED 3-PLY HEMP CORDAGE (PIL x=1344..1720, y=1024..2048)
    #    Directly uses BanditMarksmanSet20261209 build_rawhide_cord recipe!
    # =========================================================================
    RW = 1720 - W_BODY  # 376
    RH = 1024
    ryy = np.linspace(0.0, 1.0, RH, dtype=np.float32)[:, None]  # along rope length
    rxx = np.linspace(0.0, 1.0, RW, dtype=np.float32)[None, :]  # around circumference

    ply = np.cos((rxx * 3.0 + ryy * 28.0) * (2.0 * math.pi))
    strand = np.power(np.clip(0.5 + 0.5 * ply, 0.0, 1.0), 0.68)
    # Fine anisotropic longitudinal hemp bast fibers running diagonally along each twisted ply
    bast = _periodic_fbm_rect(RH, RW, freqs=(24, 64, 150), weights=(0.28, 0.40, 0.32), seed=4301, aniso=(0.35, 4.5))
    fine_str = 0.5 + 0.5 * np.sin((rxx * 42.0 + ryy * 392.0 + 1.8 * bast) * (2.0 * math.pi))

    # Rich warm raw-hemp/jute contrast against paler oatmeal linen sack
    r_tone = (0.72 + 0.40 * strand) * (0.86 + 0.24 * bast)
    rope_col = np.stack([
        0.445 * r_tone + 0.032 * (fine_str - 0.5),
        0.340 * r_tone + 0.026 * (fine_str - 0.5),
        0.222 * r_tone + 0.018 * (fine_str - 0.5),
    ], axis=-1)
    # Subtle flour dust settled in rope twist valleys
    rope_flour = (1.0 - strand) * _smooth(0.45, 0.85, bast) * 0.26
    rope_col = rope_col * (1.0 - rope_flour[..., None]) + flour_col * rope_flour[..., None]

    n_rope = _rnm_blend(
        _height_to_dx_normal_vec(strand * 0.78, strength=20.0),
        _height_to_dx_normal_vec(bast * 0.55 + fine_str * 0.45, strength=6.5),
    )

    bc[FH:, W_BODY:1720] = np.clip(rope_col, 0.0, 1.0)
    n_atlas[FH:, W_BODY:1720] = n_rope
    ao[FH:, W_BODY:1720] = np.clip(0.48 + 0.52 * _smooth(0.05, 0.65, strand), 0.36, 1.0)
    rough[FH:, W_BODY:1720] = np.clip(0.84 - strand * 0.07 + (0.5 - bast) * 0.07, 0.76, 0.96)

    # =========================================================================
    # 4. HAND-STITCHED GUSSET SEAM PIPING WELT (PIL x=1720..2048, y=1024..2048)
    #    Fine folded linen bias binding + crisp analytic waxed-thread stitch_run!
    # =========================================================================
    SW = S - 1720  # 328
    SH = 1024
    syy = np.linspace(0.0, 1.0, SH, dtype=np.float32)[:, None]
    sxx = np.linspace(0.0, 1.0, SW, dtype=np.float32)[None, :]
    ns_slub = _periodic_fbm_rect(SH, SW, freqs=(16, 44, 110), weights=(0.34, 0.38, 0.28), seed=4401)
    # Tight diagonal bias-cut woven linen piping
    welt_weave = np.clip(
        0.50 + 0.24 * np.cos((sxx * 44.0 + syy * 120.0) * (2.0 * math.pi))
        + 0.22 * np.cos((sxx * 44.0 - syy * 120.0) * (2.0 * math.pi)),
        0.0, 1.0,
    )
    # Twin analytic curved waxed-linen running stitches along welt crest
    st_welt = _stitch_run(np.abs(np.abs(sxx - 0.50) - 0.14), syy * 16.0, pitch=0.25, width=0.026)

    seam_col = np.stack([
        0.615 + 0.055 * (welt_weave - 0.5) + 0.040 * (ns_slub - 0.5),
        0.545 + 0.048 * (welt_weave - 0.5) + 0.035 * (ns_slub - 0.5),
        0.432 + 0.040 * (welt_weave - 0.5) + 0.028 * (ns_slub - 0.5),
    ], axis=-1)
    seam_col = seam_col * (1.0 - 0.28 * st_welt["hole"] - 0.12 * st_welt["bed"])[..., None]
    seam_col = seam_col * (1.0 - 0.72 * st_welt["thread"][..., None]) + stitch_yarn_col * (0.72 * st_welt["thread"][..., None])

    n_seam = _rnm_blend(
        _height_to_dx_normal_vec(welt_weave, strength=5.5),
        _height_to_dx_normal_vec(st_welt["fine"] * 12.0, strength=22.0),
    )

    bc[FH:, 1720:] = np.clip(seam_col, 0.0, 1.0)
    n_atlas[FH:, 1720:] = n_seam
    ao[FH:, 1720:] = np.clip(0.84 + 0.14 * welt_weave - 0.36 * st_welt["hole"], 0.44, 1.0)
    rough[FH:, 1720:] = np.clip(0.86 + 0.06 * (1.0 - welt_weave) + 0.06 * st_welt["hole"], 0.78, 0.96)

    # =========================================================================
    # 5. PHYSICAL LINEAR-LIGHT CALIBRATION + TEXTURE EXPORT
    # =========================================================================
    bc_cal, cal_stats = _calibrate_linear_pbr(bc, lin_sat=0.84, luma_scale=0.83, v_cap=0.82, v_floor=0.06)
    print("FLOUR_SACK_PBR_CALIBRATION:", json.dumps(cal_stats, ensure_ascii=False))

    # Assert prop-color-contrast-standard.md §3 quantitative gates!
    assert cal_stats["LinLuma_P95"] <= 0.56, f"LinLuma_P95 too high: {cal_stats}"
    assert cal_stats["sRGB_P98_V"] <= 0.85, f"sRGB_P98_V too high: {cal_stats}"

    nrm_u8 = np.clip(np.round((n_atlas * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    orm_u8 = np.stack([
        np.clip(np.round(ao * 255.0), 0, 255),
        np.clip(np.round(rough * 255.0), 0, 255),
        np.clip(np.round(metal * 255.0), 0, 255),
    ], axis=-1).astype(np.uint8)

    p_bc = TEX_DIR / "T_Cook_FlourSack_BC.png"
    p_n = TEX_DIR / "T_Cook_FlourSack_N.png"
    p_orm = TEX_DIR / "T_Cook_FlourSack_ORM.png"
    Image.fromarray((np.clip(bc_cal, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB").save(p_bc, optimize=True)
    Image.fromarray(nrm_u8, "RGB").save(p_n, optimize=True)
    Image.fromarray(orm_u8, "RGB").save(p_orm, optimize=True)

    p_detail = generate_micro_linen_detail_normal()

    (SRC_ROOT / "pbr_calibration.json").write_text(json.dumps(cal_stats, indent=2), encoding="utf-8")
    print("FLOUR_SACK_TEXTURES_OK:", p_bc, p_n, p_orm, p_detail)
    return p_bc, p_n, p_orm, p_detail


# =============================================================================
# 2. Blender 5.1 Sculpted 3D Geometry + Cycles Icon & QA Rendering
# =============================================================================
def _smoothstep_s(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-8)))
    return t * t * (3.0 - 2.0 * t)


def _sack_surface_point(t: float, theta: float) -> tuple[float, float, float]:
    """Parametric sculpted flour sack point in UE cm (X=width, Y=depth, -Y=front facing viewer, Z=up).

    C1-smooth transitions across bottom -> slumped belly -> cinched neck -> flared ruffled collar -> thick rolled hem!
    t in [0.0, 1.0]:
      0.000 .. 0.050 : grounded pillow bottom footprint (Z=0.0..0.4 cm)
      0.050 .. 0.640 : plump slumped woven-linen belly (rx ~13.4 cm, ry ~10.3 cm, Z=0.4..24.1 cm)
      0.640 .. 0.770 : C1-smooth cinched pleated waist under 3-coil hemp twine (r ~4.0 cm, Z=24.1..27.4 cm)
      0.770 .. 0.935 : organic flared ruffled collar frill (r ~6.2..7.6 cm, Z=27.4..34.8 cm)
      0.935 .. 1.000 : thick rolled stitched hem turning smoothly over and down into inner throat (Z=34.8..27.4 cm)
    """
    # Organic top rim undulation
    rim_wave = (
        0.72 * math.sin(3.0 * theta + 0.5)
        + 0.42 * math.cos(5.0 * theta - 0.9)
        + 0.24 * math.sin(8.0 * theta + 1.2)
    )

    # Height profile Z(t) in cm (smooth C1 joins)
    if t <= 0.050:
        u = t / 0.050
        z = 0.35 * (u ** 1.8)
    elif t <= 0.640:
        u = (t - 0.050) / (0.640 - 0.050)
        z = 0.35 + 23.85 * (u ** 0.93)
    elif t <= 0.770:
        u = (t - 0.640) / (0.770 - 0.640)
        z = 24.20 + 3.20 * u
    elif t <= 0.935:
        u = (t - 0.770) / (0.935 - 0.770)
        z = 27.40 + 7.25 * u + rim_wave * (u ** 1.35)
    else:
        u = (t - 0.935) / 0.065  # 0..1: smooth rolled thick cloth hem
        if u < 0.28:
            a = u / 0.28
            z = 34.65 + rim_wave + 0.34 * math.sin(a * math.pi)
        else:
            a = (u - 0.28) / 0.72
            z = (34.65 + rim_wave) * (1.0 - a) + 27.45 * a

    # Radial envelope (rx along X, ry along Y) — EXACT C0/C1 CONTINUOUS across belly -> cinched neck -> collar!
    # End values at t=0.640 (u=1.0) are computed analytically so ZERO horizontal step lip ever forms under rope!
    _end_belly_f = (0.86 + 0.24 * math.sin(0.88 * math.pi + 0.14)) * (1.0 + 0.16 * math.exp(-((1.0 - 0.24) / 0.24) ** 2)) * (1.0 - 0.56)
    _rx_64 = 12.2 * _end_belly_f  # ~4.92 cm
    _ry_64 = 9.3 * _end_belly_f   # ~3.75 cm
    _rx_77 = 4.18 * 1.07          # 4.47 cm (exact match with flare start at t=0.770!)
    _ry_77 = 4.18 * 0.94          # 3.93 cm

    if t <= 0.050:
        u = t / 0.050
        r_scale = 0.20 + 0.75 * (u ** 0.62)
        rx = 12.6 * r_scale
        ry = 9.5 * r_scale
    elif t <= 0.640:
        u = (t - 0.050) / (0.640 - 0.050)
        belly = math.sin(u * math.pi * 0.88 + 0.14)
        slump = 1.0 + 0.16 * math.exp(-((u - 0.24) / 0.24) ** 2)
        taper = 1.0 - 0.56 * (max(0.0, u - 0.54) / 0.46) ** 1.65
        rx = 12.2 * (0.86 + 0.24 * belly) * slump * taper
        ry = 9.3 * (0.86 + 0.24 * belly) * slump * taper
    elif t <= 0.770:
        u = (t - 0.640) / (0.770 - 0.640)
        # C1-continuous Hermite cinch smoothly connecting (_rx_64, _ry_64) -> (_rx_77, _ry_77)!
        s_u = u * u * (3.0 - 2.0 * u)
        pinch = math.sin(u * math.pi) ** 1.35
        rx = _rx_64 * (1.0 - s_u) + _rx_77 * s_u - 0.52 * pinch
        ry = _ry_64 * (1.0 - s_u) + _ry_77 * s_u - 0.36 * pinch
    elif t <= 0.935:
        u = (t - 0.770) / (0.935 - 0.770)
        flare = 4.18 + 3.22 * (u ** 0.88)
        rx = flare * 1.07
        ry = flare * 0.94
    else:
        u = (t - 0.935) / 0.065
        if u < 0.28:
            a = u / 0.28
            # Smooth rounded rolled-hem lip (thickness ~0.58 cm -> soft cloth feel, not sharp paper!)
            flare = 7.40 - 0.58 * (0.5 - 0.5 * math.cos(a * math.pi))
        else:
            a = (u - 0.28) / 0.72
            flare = 6.82 * (1.0 - a) + 3.25 * a
        rx = flare * 1.07
        ry = flare * 0.94

    ct = math.cos(theta)
    st = math.sin(theta)
    # Squircle pillow fullness + subtle bottom folded-cloth corner ears
    body_w = math.exp(-((t - 0.34) / 0.30) ** 2) if t < 0.72 else 0.0
    sq_boost = 1.0 + 0.052 * body_w * (math.cos(4.0 * theta - math.pi) * 0.5 + 0.5)
    ear_w = math.exp(-((t - 0.11) / 0.075) ** 2) * (abs(st) ** 5.0)
    ear_push = 1.0 + 0.082 * ear_w

    # Organic cloth pleats gathered tightly at cinched neck and radiating down shoulders + up into collar!
    if 0.34 < t < 0.998:
        pleat_env = math.exp(-((t - 0.85) / 0.21) ** 2) + 0.62 * math.exp(-((t - 0.70) / 0.14) ** 2)
        if t > 0.935:
            u_in = (t - 0.935) / 0.065
            pleat_env = math.exp(-((0.935 - 0.85) / 0.21) ** 2) * (1.0 - 0.62 * u_in)
        pleat_val = (
            0.54 * math.sin(10.0 * theta + 0.35 * math.sin(3.0 * theta))
            + 0.27 * math.cos(7.0 * theta - 0.7)
            + 0.13 * math.sin(15.0 * theta + 1.1)
        )
        # Smooth amplitude transition across t=0.77 (no sudden step!)
        collar_blend = _smoothstep_s(0.73, 0.81, t)
        pleat_amp = 0.082 * (1.0 - collar_blend) + 0.142 * collar_blend
        if t > 0.935:
            pleat_amp = 0.118
        pleat_scale = 1.0 + pleat_amp * pleat_env * pleat_val
    else:
        pleat_scale = 1.0

    # Natural weight folds & compression creases across belly (front emblem area stays calmer for crisp stamp!)
    if 0.06 < t < 0.68:
        fold_env = math.sin(((t - 0.06) / 0.62) * math.pi)
        h_fold = 0.026 * math.sin(t * 24.0 + 0.9 * st) * math.exp(-((t - 0.22) / 0.16) ** 2)
        front_calm = 1.0 - 0.58 * (max(0.0, ct) ** 2.2) * math.exp(-((t - 0.44) / 0.14) ** 2)
        d_fold = (
            0.020 * math.sin(4.0 * theta + t * 9.0 + 0.4)
            + 0.015 * math.cos(6.0 * theta - t * 7.0)
        ) * fold_env * front_calm
        belly_scale = 1.0 + h_fold + d_fold
    else:
        belly_scale = 1.0

    # Subtle natural lean/slouch
    lean_x = 0.52 * (max(0.0, t - 0.18) ** 1.35) if t < 0.95 else 0.52 * (0.77 ** 1.35)
    lean_y = 0.34 * (max(0.0, t - 0.25) ** 1.40) if t < 0.95 else 0.34 * (0.70 ** 1.40)

    rad_mul = sq_boost * ear_push * pleat_scale * belly_scale
    x = rx * rad_mul * st + lean_x
    y = -ry * rad_mul * ct + lean_y  # theta=0 -> -Y (UE front)
    return (x, y, max(0.0, z))


def _clustered_ring_ts(lod: int) -> list[float]:
    """Piecewise density-clustered ring parameters (extra rings at bottom, neck cinch & rolled collar lip!)."""
    if lod == 0:
        segs = [(0.000, 0.055, 6), (0.055, 0.620, 26), (0.620, 0.785, 16), (0.785, 0.935, 14), (0.935, 1.000, 12)]
    elif lod == 1:
        segs = [(0.000, 0.055, 4), (0.055, 0.620, 15), (0.620, 0.785, 10), (0.785, 0.935, 9), (0.935, 1.000, 7)]
    else:
        segs = [(0.000, 0.055, 3), (0.055, 0.620, 9), (0.620, 0.785, 6), (0.785, 0.935, 5), (0.935, 1.000, 4)]
    ts = [0.0]
    for a, b, cnt in segs:
        for i in range(1, cnt + 1):
            ts.append(a + (b - a) * (i / cnt))
    return ts


def _add_tube_ue(hc, pts_ue: list[tuple[float, float, float]], radii: list[float],
                 n_sides: int, u_range: tuple[float, float], v_range: tuple[float, float],
                 twist_rate: float = 0.0, cap_ends: bool = True, mat_idx: int = 0):
    """Build a smooth closed-end tube along 3D UE-cm centerline points with clean non-degenerate UVs."""
    hc.next_part()
    n_pts = len(pts_ue)
    if n_pts < 2:
        return
    P = [np.array(p, dtype=np.float64) for p in pts_ue]
    T = []
    for i in range(n_pts):
        if i == 0:
            v = P[1] - P[0]
        elif i == n_pts - 1:
            v = P[-1] - P[-2]
        else:
            v = P[i + 1] - P[i - 1]
        ln = np.linalg.norm(v)
        T.append(v / ln if ln > 1e-8 else np.array([0.0, 0.0, 1.0]))

    up = np.array([0.0, 0.0, 1.0]) if abs(T[0][2]) < 0.92 else np.array([1.0, 0.0, 0.0])
    N0 = np.cross(T[0], up)
    N0 /= (np.linalg.norm(N0) + 1e-8)
    B0 = np.cross(T[0], N0)
    Ns, Bs = [N0], [B0]
    for i in range(1, n_pts):
        prev_n = Ns[-1]
        proj = prev_n - np.dot(prev_n, T[i]) * T[i]
        ln = np.linalg.norm(proj)
        ni = proj / ln if ln > 1e-8 else prev_n
        bi = np.cross(T[i], ni)
        Ns.append(ni)
        Bs.append(bi)

    arcs = [0.0]
    for i in range(1, n_pts):
        arcs.append(arcs[-1] + float(np.linalg.norm(P[i] - P[i - 1])))
    tot_arc = max(1e-4, arcs[-1])

    rings = []
    for i in range(n_pts):
        r = radii[i]
        v_coord = v_range[0] + (v_range[1] - v_range[0]) * (arcs[i] / tot_arc)
        ring = []
        for s in range(n_sides):
            ang = 2.0 * math.pi * (s / n_sides)
            strand_mod = 1.0 + (0.11 * math.cos(3.0 * ang + twist_rate * arcs[i]) if twist_rate > 0.0 else 0.0)
            rr = r * strand_mod
            pt = P[i] + rr * (math.cos(ang) * Ns[i] + math.sin(ang) * Bs[i])
            u_coord = u_range[0] + (u_range[1] - u_range[0]) * (s / n_sides)
            ring.append((tuple(pt.tolist()), (u_coord, v_coord)))
        rings.append(ring)

    for i in range(n_pts - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            p00, uv00 = r0[s]
            p01, uv01 = r0[sn]
            p11, uv11 = r1[sn]
            p10, uv10 = r1[s]
            if sn == 0:
                uv01 = (u_range[1], uv01[1])
                uv11 = (u_range[1], uv11[1])
            hc.add_quad(p00, p01, p11, p10, uv00, uv01, uv11, uv10, mat_idx)

    if cap_ends:
        u_mid = 0.5 * (u_range[0] + u_range[1])
        u_rad = 0.24 * (u_range[1] - u_range[0])
        v_rad = 0.015
        c0 = tuple(P[0].tolist())
        r0 = rings[0]
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            a0 = 2.0 * math.pi * s / n_sides
            a1 = 2.0 * math.pi * sn / n_sides
            uv_c = (u_mid, v_range[0] + v_rad)
            uv_s = (u_mid + u_rad * math.cos(a0), v_range[0] + v_rad + v_rad * math.sin(a0))
            uv_n = (u_mid + u_rad * math.cos(a1), v_range[0] + v_rad + v_rad * math.sin(a1))
            hc.add_tri(c0, r0[sn][0], r0[s][0], uv_c, uv_n, uv_s, mat_idx)
        c1 = tuple(P[-1].tolist())
        r1 = rings[-1]
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            a0 = 2.0 * math.pi * s / n_sides
            a1 = 2.0 * math.pi * sn / n_sides
            uv_c = (u_mid, v_range[1] - v_rad)
            uv_s = (u_mid + u_rad * math.cos(a0), v_range[1] - v_rad + v_rad * math.sin(a0))
            uv_n = (u_mid + u_rad * math.cos(a1), v_range[1] - v_rad + v_rad * math.sin(a1))
            hc.add_tri(c1, r1[s][0], r1[sn][0], uv_c, uv_s, uv_n, mat_idx)


class FlourMeshBuilder(base_art.HighCraftMesh):
    """Welded smooth manifold bmesh builder over HighCraftMesh with exact UV assignment."""

    def __init__(self, name: str, mat_name: str = "CookFlourSack"):
        super().__init__(name)
        self.mi = self._mat_idx(mat_name)
        self._part_id = 0
        self._vmap: dict[tuple[int, int, int, int], object] = {}

    def next_part(self):
        self._part_id += 1

    def _v(self, pt_ue: tuple[float, float, float]):
        key = (self._part_id, int(round(pt_ue[0] * 200.0)), int(round(pt_ue[1] * 200.0)), int(round(pt_ue[2] * 200.0)))
        v = self._vmap.get(key)
        if v is None:
            v = self.bm.verts.new(base_art.ue_to_bl(pt_ue[0], pt_ue[1], pt_ue[2]))
            self._vmap[key] = v
        return v

    def add_quad(self, p0, p1, p2, p3, uv0, uv1, uv2, uv3, mat_idx: int = 0):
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
        f.material_index = self.mi
        for lp, uv in zip(f.loops, reversed(uniq_uv)):
            lp[self.uv_layer].uv = uv

    def add_tri(self, p0, p1, p2, uv0, uv1, uv2, mat_idx: int = 0):
        vs = [self._v(p0), self._v(p1), self._v(p2)]
        if len({vs[0], vs[1], vs[2]}) < 3:
            return
        try:
            f = self.bm.faces.new((vs[2], vs[1], vs[0]))
        except ValueError:
            return
        f.smooth = True
        f.material_index = self.mi
        for lp, uv in zip(f.loops, (uv2, uv1, uv0)):
            lp[self.uv_layer].uv = uv

    def finish(self, mats, seat_z0: bool = True):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        return super().finish(mats, seat_z0=seat_z0)


def build_flour_sack(lod: int = 0):
    """Build watertight 3-LOD sculpted flour sack (single material slot 'CookFlourSack')."""
    hc = FlourMeshBuilder("SM_Ingredient_Flour", "CookFlourSack")

    if lod == 0:
        n_theta = 84
        n_rope_sides, n_coil_pts, n_tail_pts = 12, 72, 24
        n_seam_sides, n_seam_pts = 8, 38
        n_mound_rings, n_mound_seg = 12, 40
        rope_twist = 1.75
        n_fray_strands = 4
    elif lod == 1:
        n_theta = 48
        n_rope_sides, n_coil_pts, n_tail_pts = 8, 44, 14
        n_seam_sides, n_seam_pts = 6, 22
        n_mound_rings, n_mound_seg = 7, 24
        rope_twist = 0.90
        n_fray_strands = 2
    else:
        n_theta = 28
        n_rope_sides, n_coil_pts, n_tail_pts = 6, 26, 10
        n_seam_sides, n_seam_pts = 5, 12
        n_mound_rings, n_mound_seg = 5, 16
        rope_twist = 0.0
        n_fray_strands = 0

    # -------------------------------------------------------------------------
    # 1. Main Sack Body + Flared Ruffled Collar + Rolled Stitched Inner Hem
    # -------------------------------------------------------------------------
    ts = _clustered_ring_ts(lod)
    n_rings = len(ts)

    grid_pts = []
    grid_uvs = []
    for t in ts:
        ring_p, ring_uv = [], []
        if t <= 0.935:
            v_uv = 0.015 + (t / 0.935) * 0.965
        else:
            v_uv = 0.980 - ((t - 0.935) / 0.065) * 0.14
        for j in range(n_theta + 1):
            frac = j / n_theta
            theta = (frac - 0.5) * 2.0 * math.pi
            pt = _sack_surface_point(t, theta)
            u_uv = frac * BODY_U_MAX
            ring_p.append(pt)
            ring_uv.append((u_uv, v_uv))
        grid_pts.append(ring_p)
        grid_uvs.append(ring_uv)

    for i in range(n_rings - 1):
        for j in range(n_theta):
            hc.add_quad(
                grid_pts[i][j], grid_pts[i][j + 1], grid_pts[i + 1][j + 1], grid_pts[i + 1][j],
                grid_uvs[i][j], grid_uvs[i][j + 1], grid_uvs[i + 1][j + 1], grid_uvs[i + 1][j], 0
            )

    # Close bottom center cleanly at Z=0.0 with valid disk UVs (zero degenerate tangents!)
    bot_c = (0.0, 0.0, 0.0)
    bot_uv = (0.5 * BODY_U_MAX, 0.05)
    for j in range(n_theta):
        a0 = 2.0 * math.pi * (j / n_theta)
        a1 = 2.0 * math.pi * ((j + 1) / n_theta)
        u0 = (0.5 * BODY_U_MAX + 0.04 * math.cos(a0), 0.05 + 0.04 * math.sin(a0))
        u1 = (0.5 * BODY_U_MAX + 0.04 * math.cos(a1), 0.05 + 0.04 * math.sin(a1))
        hc.add_tri(bot_c, grid_pts[0][j + 1], grid_pts[0][j], bot_uv, u1, u0, 0)

    # Close inner throat floor cleanly inside the sack (underneath the flour bed)
    top_inner_ring = grid_pts[-1]
    inner_c = (
        sum(p[0] for p in top_inner_ring[:-1]) / n_theta,
        sum(p[1] for p in top_inner_ring[:-1]) / n_theta,
        27.0,
    )
    inner_uv = (0.5 * BODY_U_MAX, 0.84)
    for j in range(n_theta):
        a0 = 2.0 * math.pi * (j / n_theta)
        a1 = 2.0 * math.pi * ((j + 1) / n_theta)
        u0 = (0.5 * BODY_U_MAX + 0.035 * math.cos(a0), 0.84 + 0.035 * math.sin(a0))
        u1 = (0.5 * BODY_U_MAX + 0.035 * math.cos(a1), 0.84 + 0.035 * math.sin(a1))
        hc.add_tri(inner_c, top_inner_ring[j], top_inner_ring[j + 1], inner_uv, u0, u1, 0)

    # -------------------------------------------------------------------------
    # 2. Inner Drifted Fine Flour Bed — EXACT MID-WALL MATCHED AT SAME Z!
    #    Places flour perimeter dead-center between inner collar wall (t=0.980) and
    #    outer collar wall (t=0.838) at matching Z (~30.4 cm), sloping softly down into
    #    the wall thickness so every pleat clips the powder organically:
    #    100% ZERO shadow gap, 100% ZERO floating star rim, 100% ZERO outer poke-through!
    # -------------------------------------------------------------------------
    hc.next_part()
    t_inner_seat = 0.980
    t_outer_match = 0.838
    inner_pts = [_sack_surface_point(t_inner_seat, (si / n_mound_seg - 0.5) * 2.0 * math.pi) for si in range(n_mound_seg)]
    outer_pts = [_sack_surface_point(t_outer_match, (si / n_mound_seg - 0.5) * 2.0 * math.pi) for si in range(n_mound_seg)]
    fc_x = sum(p[0] for p in inner_pts) / n_mound_seg
    fc_y = sum(p[1] for p in inner_pts) / n_mound_seg
    base_seat_z = sum(p[2] for p in inner_pts) / n_mound_seg  # ~30.5 cm

    fl_rings, fl_uvs = [], []
    for ri in range(1, n_mound_rings + 1):
        rr_f = ri / n_mound_rings
        ring_p, ring_u = [], []
        for si in range(n_mound_seg):
            ang = (si / n_mound_seg - 0.5) * 2.0 * math.pi
            ix, iy, iz = inner_pts[si]
            ox, oy, _ = outer_pts[si]
            # Midpoint between inner & outer wall at exact same angle & Z (guaranteed inside wall thickness!)
            mx = 0.55 * ix + 0.45 * ox
            my = 0.55 * iy + 0.45 * oy
            px = fc_x + (mx - fc_x) * rr_f
            py = fc_y + (my - fc_y) * rr_f
            # Soft organically settled loose flour bed: gentle asymmetric mound & scoop ripples in center,
            # tapering smoothly DOWN into iz - 0.25 at rr_f = 1.0 so the inner pleated cloth rises seamlessly out of the powder!
            inner_fade = (1.0 - rr_f * rr_f)
            bank = 0.52 * math.sin(ang + 0.85) * rr_f * inner_fade
            drift = (
                0.24 * math.sin(2.0 * ang + rr_f * 3.8 + 0.4)
                + 0.14 * math.cos(3.0 * ang - rr_f * 5.0)
                + 0.08 * math.sin(5.0 * ang + rr_f * 6.5)
            ) * math.sin(rr_f * math.pi) * (0.45 + 0.55 * inner_fade)
            # Softly settled pillow crown in interior, tucking cleanly below iz at rim
            pz = iz * (rr_f ** 1.5) + (base_seat_z + 0.22) * (1.0 - rr_f ** 1.5) - 0.28 * (rr_f ** 2.6) + bank + drift
            u_c = 0.5 * (FLOUR_U_MIN + FLOUR_U_MAX) + 0.46 * (FLOUR_U_MAX - FLOUR_U_MIN) * rr_f * math.sin(ang)
            v_c = 0.75 + 0.23 * rr_f * math.cos(ang)
            ring_p.append((px, py, pz))
            ring_u.append((u_c, v_c))
        fl_rings.append(ring_p)
        fl_uvs.append(ring_u)

    apex_p = (fc_x, fc_y, base_seat_z + 0.24)
    apex_uv = (0.5 * (FLOUR_U_MIN + FLOUR_U_MAX), 0.75)
    for si in range(n_mound_seg):
        sn = (si + 1) % n_mound_seg
        hc.add_tri(apex_p, fl_rings[0][si], fl_rings[0][sn], apex_uv, fl_uvs[0][si], fl_uvs[0][sn], 0)
    for ri in range(n_mound_rings - 1):
        for si in range(n_mound_seg):
            sn = (si + 1) % n_mound_seg
            hc.add_quad(
                fl_rings[ri][si], fl_rings[ri + 1][si], fl_rings[ri + 1][sn], fl_rings[ri][sn],
                fl_uvs[ri][si], fl_uvs[ri + 1][si], fl_uvs[ri + 1][sn], fl_uvs[ri][sn], 0
            )
    # Close flour bed bottom disk cleanly underneath (100% watertight!)
    fl_bot = (fc_x, fc_y, base_seat_z - 0.85)
    for si in range(n_mound_seg):
        sn = (si + 1) % n_mound_seg
        hc.add_tri(fl_bot, fl_rings[-1][sn], fl_rings[-1][si], apex_uv, fl_uvs[-1][sn], fl_uvs[-1][si], 0)

    # -------------------------------------------------------------------------
    # 3. Proud Hand-Stitched Side-Seam Piping Welts (Left & Right Flanks at +-X)
    # -------------------------------------------------------------------------
    for side_theta in (-0.5 * math.pi, 0.5 * math.pi):
        seam_pts, seam_rads = [], []
        for k in range(n_seam_pts):
            u = k / (n_seam_pts - 1)
            t = 0.08 + u * 0.61
            px, py, pz = _sack_surface_point(t, side_theta)
            nx = 1.0 if side_theta > 0 else -1.0
            seam_pts.append((px + nx * 0.12, py, pz))
            end_t = math.sin(u * math.pi) ** 0.35
            seam_rads.append(0.28 * (0.45 + 0.55 * end_t))
        _add_tube_ue(hc, seam_pts, seam_rads, n_seam_sides, (SEAM_U_MIN, SEAM_U_MAX), (0.02, 0.48), 0.0, True, 0)

    # -------------------------------------------------------------------------
    # 4. Multi-Coil Braided Hemp Rope Tie + Double Reef Knot + Frayed Tassel Tails
    #    (Honors MillKeeper's lore: "你看绳头。面包屋的打两个结"!)
    # -------------------------------------------------------------------------
    coil_pts, coil_rads = [], []
    total_turns = 3.05
    for k in range(n_coil_pts):
        u = k / (n_coil_pts - 1)
        theta = math.radians(42.0) + u * total_turns * 2.0 * math.pi
        t_neck = 0.692 + u * 0.062 + 0.004 * math.sin(theta * 2.0)
        sx, sy, sz = _sack_surface_point(t_neck, theta)
        cx_n, cy_n = 0.30, 0.16
        dx, dy = sx - cx_n, sy - cy_n
        dlen = math.hypot(dx, dy) + 1e-6
        coil_pts.append((sx + (dx / dlen) * 0.40, sy + (dy / dlen) * 0.40, sz))
        coil_rads.append(0.45 + 0.03 * math.sin(u * 19.0))
    _add_tube_ue(hc, coil_pts, coil_rads, n_rope_sides, (ROPE_U_MIN, ROPE_U_MAX), (0.02, 0.48), rope_twist, True, 0)

    # Interlocking Double Reef Knot on upper-left shoulder
    knot_theta = math.radians(42.0)
    kx, ky, kz = _sack_surface_point(0.724, knot_theta)
    kdx, kdy = kx - 0.30, ky - 0.16
    kdlen = math.hypot(kdx, kdy) + 1e-6
    knx, kny = kdx / kdlen, kdy / kdlen
    ktx, kty = -kny, knx

    for loop_idx, (t_off, z_off, tilt) in enumerate([(-0.62, 0.22, 0.42), (0.62, -0.20, -0.45)]):
        k_pts, k_rads = [], []
        n_kl = 16 if lod == 0 else (10 if lod == 1 else 7)
        for i in range(n_kl):
            ang = (i / (n_kl - 1)) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            loc_t = t_off + 0.72 * ca
            loc_z = z_off + 0.56 * sa * math.cos(tilt) + 0.22 * ca * math.sin(tilt)
            loc_n = 0.74 + 0.42 * math.sin(ang + 0.4 * loop_idx)
            px = kx + knx * loc_n + ktx * loc_t
            py = ky + kny * loc_n + kty * loc_t
            pz = kz + loc_z
            k_pts.append((px, py, pz))
            k_rads.append(0.47)
        _add_tube_ue(hc, k_pts, k_rads, max(6, n_rope_sides - 2), (ROPE_U_MIN, ROPE_U_MAX), (0.04, 0.26), rope_twist, True, 0)

    # Two natural drooping braided twine tails + separated curved frayed hemp tassel strands!
    tail_specs = [
        (-0.52, 34.0, 0.46, -1.2, 0.58),
        (0.52, 58.0, 0.49, 1.4, 0.64),
    ]
    for tail_idx, (t_off, end_deg, end_t, sway, stand_off) in enumerate(tail_specs):
        t_pts, t_rads = [], []
        for i in range(n_tail_pts):
            u = i / (n_tail_pts - 1)
            th_i = math.radians(42.0 + (end_deg - 42.0) * (u ** 0.85) + sway * math.sin(u * math.pi * 1.4))
            t_i = 0.715 * (1.0 - u) + end_t * u
            sx, sy, sz = _sack_surface_point(t_i, th_i)
            dx, dy = sx - 0.30, sy - 0.16
            dl = math.hypot(dx, dy) + 1e-6
            lift = (1.08 * ((1.0 - u) ** 1.6) + stand_off * (0.65 + 0.35 * math.sin(u * math.pi)) + 0.15 * (u ** 3))
            t_pts.append((sx + (dx / dl) * lift, sy + (dy / dl) * lift, sz + 0.30 * (1.0 - u)))
            # Gentle pinch near whipped knot exit, slender smooth taper toward frayed brush tip
            t_rads.append(0.42 * (1.0 - 0.28 * u))
        _add_tube_ue(hc, t_pts, t_rads, max(6, n_rope_sides - 2), (ROPE_U_MIN, ROPE_U_MAX), (0.04, 0.42), rope_twist, True, 0)

        # Frayed multi-strand hemp tassel fanning organically from the tail tip (LOD0/LOD1)!
        if n_fray_strands > 0:
            p_end = np.array(t_pts[-1], dtype=np.float64)
            p_prev = np.array(t_pts[-2], dtype=np.float64)
            t_dir = p_end - p_prev
            t_dir /= (np.linalg.norm(t_dir) + 1e-8)
            out_v = np.array([p_end[0] - 0.30, p_end[1] - 0.16, 0.0], dtype=np.float64)
            out_v /= (np.linalg.norm(out_v) + 1e-8)
            side_v = np.cross(t_dir, out_v)
            side_v /= (np.linalg.norm(side_v) + 1e-8)
            for fi in range(n_fray_strands):
                ang = (fi / n_fray_strands) * 2.0 * math.pi + 0.65 * tail_idx
                f_len = 1.65 + 0.38 * math.sin(fi * 2.1 + tail_idx)
                f_pts, f_rads = [], []
                for fk in range(6):
                    fu = fk / 5.0
                    splay = 0.48 * (fu ** 1.35)
                    pt = (
                        p_end
                        - t_dir * 0.22
                        + t_dir * (f_len * fu)
                        + out_v * (0.28 * (fu ** 1.2) + 0.22 * math.cos(ang) * splay)
                        + side_v * (0.44 * math.sin(ang) * splay)
                    )
                    f_pts.append(tuple(pt.tolist()))
                    f_rads.append(0.15 * (1.0 - 0.72 * fu))
                _add_tube_ue(hc, f_pts, f_rads, 5, (ROPE_U_MIN, ROPE_U_MAX), (0.36, 0.48), 0.0, True, 0)

    return hc


def build_cycles_flour_material(tex_bc: Path, tex_n: Path, tex_orm: Path, tex_detail_n: Path):
    """Build Blender 5.1 Cycles Principled BSDF matching UE5 SM6 M_Cook_FlourSack (fine woven linen + detail normal + matte specular 0.14)."""
    mat = bpy.data.materials.new("CookFlourSack")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.14
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.24
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.72
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # BaseColor * subtle AO parity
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
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Primary 2K DirectX normal -> OpenGL normal + cloth-masked tiled micro-linen detail normal
    uv_node = nt.nodes.new("ShaderNodeTexCoord")
    uv_sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv_node.outputs["UV"], uv_sep.inputs["Vector"])
    # Cloth mask: 1.0 on body/collar (U < 0.652), 0.0 on inner flour & rope (U >= 0.656)
    cloth_m = nt.nodes.new("ShaderNodeMapRange")
    cloth_m.clamp = True
    cloth_m.inputs["From Min"].default_value = 0.656
    cloth_m.inputs["From Max"].default_value = 0.648
    cloth_m.inputs["To Min"].default_value = 0.0
    cloth_m.inputs["To Max"].default_value = 0.48
    nt.links.new(uv_sep.outputs["X"], cloth_m.inputs["Value"])

    # Helper to load DX normal -> GL vector
    def add_dx_nrm_tex(img_path: Path, uv_in=None):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(img_path), check_existing=True)
        tex.image.colorspace_settings.name = "Non-Color"
        if uv_in is not None:
            nt.links.new(uv_in, tex.inputs["Vector"])
        s_c = nt.nodes.new("ShaderNodeSeparateColor")
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        cmb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(tex.outputs["Color"], s_c.inputs["Color"])
        nt.links.new(s_c.outputs["Red"], cmb.inputs["Red"])
        nt.links.new(s_c.outputs["Green"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], cmb.inputs["Green"])
        nt.links.new(s_c.outputs["Blue"], cmb.inputs["Blue"])
        return cmb.outputs["Color"]

    base_n_col = add_dx_nrm_tex(tex_n)

    # Tiled physically square micro-linen detail UV (U*14.0, V*8.8)
    det_map = nt.nodes.new("ShaderNodeMapping")
    det_map.inputs["Scale"].default_value = (14.0, 8.8, 1.0)
    nt.links.new(uv_node.outputs["UV"], det_map.inputs["Vector"])
    det_n_col = add_dx_nrm_tex(tex_detail_n, det_map.outputs["Vector"])

    # Overlay micro-linen normal smoothly onto base normal on cloth zone only
    n_mix = nt.nodes.new("ShaderNodeMix")
    n_mix.data_type = "RGBA"
    n_mix.blend_type = "OVERLAY"
    nt.links.new(cloth_m.outputs["Result"], n_mix.inputs["Factor"])
    nt.links.new(base_n_col, n_mix.inputs["A"])
    nt.links.new(det_n_col, n_mix.inputs["B"])

    n_map = nt.nodes.new("ShaderNodeNormalMap")
    n_map.inputs["Strength"].default_value = 1.0
    nt.links.new(n_mix.outputs["Result"], n_map.inputs["Color"])
    nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])

    return {"CookFlourSack": mat}


def render_flour_studio(obj, out_png: Path, elev_deg: float, azim_deg: float,
                        dist_mul: float = 2.55, res: int = 512, samples: int = 64,
                        z_bias: float = 0.0):
    """Cycles AgX Base Contrast 3-point warm-tavern studio render per prop-color-contrast-standard.md §4."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.resolution_x = res
    scene.render.resolution_y = res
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
        bg.inputs["Color"].default_value = (0.16, 0.155, 0.148, 1.0)
        bg.inputs["Strength"].default_value = 0.40

    for o in list(bpy.data.objects):
        if o.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(o, do_unlink=True)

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
    cam_data.lens = 58.0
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

    cam_dir = (cam_pos - center).normalized()
    right = Vector((0.0, 0.0, 1.0)).cross(cam_dir).normalized()
    up = Vector((0.0, 0.0, 1.0))
    add_area("KeyLight",  center + cam_dir * (dist * 1.15) - right * (dist * 0.95) + up * (dist * 0.95), 40.0, (1.00, 0.96, 0.90), dist * 1.15)
    add_area("FillLight", center + cam_dir * (dist * 0.95) + right * (dist * 1.10) + up * (dist * 0.50), 19.0, (0.88, 0.92, 0.98), dist * 1.40)
    add_area("RimLight",  center - cam_dir * (dist * 1.05) + right * (dist * 0.65) + up * (dist * 1.15), 24.0, (1.00, 0.90, 0.78), dist * 0.95)

    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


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
    """Compose 4-panel Blender QA contact sheet including Cold-Steel 2x2 inventory slot preview."""
    panels = [
        (QA_TMP_DIR / "flour_front_34.png", "正面 3/4 主视角 · 细密亚麻织纹/织染彩条/正圆磨坊印"),
        (QA_TMP_DIR / "flour_side_back.png", "侧背 3/4 视角 · 柔顺垂坠/缝线滚边/分股散尾麻绳"),
        (QA_TMP_DIR / "flour_top_collar.png", "俯视特写 · 卷边缝线扎口/贴壁沉降细腻粉床"),
        (ICON_GAME_DIR / "flour.png", "2×2 背包图标预览 · flour.png (512² RGBA)"),
    ]
    cols, rows = 2, 2
    cell, bar, pad = 480, 44, 18
    W = cols * cell + (cols + 1) * pad
    H = rows * (cell + bar) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (18, 21, 26))
    draw = ImageDraw.Draw(sheet)
    f_lbl = _load_stamp_font(19, bold=True)

    for idx, (img_path, title) in enumerate(panels):
        c, r = idx % cols, idx // cols
        x = pad + c * (cell + pad)
        y = pad + r * (cell + bar + pad)
        draw.rectangle([x, y, x + cell, y + cell + bar], fill=(28, 32, 39), outline=(110, 102, 86), width=2)
        if idx == 3:
            gx0, gy0 = x + 36, y + 36
            gsz = cell - 72
            draw.rectangle([gx0, gy0, gx0 + gsz, gy0 + gsz], fill=(22, 26, 32), outline=(88, 96, 110), width=2)
            draw.line([(gx0 + gsz // 2, gy0), (gx0 + gsz // 2, gy0 + gsz)], fill=(48, 54, 66), width=1)
            draw.line([(gx0, gy0 + gsz // 2), (gx0 + gsz, gy0 + gsz // 2)], fill=(48, 54, 66), width=1)
            if img_path.exists():
                im = Image.open(img_path).convert("RGBA").resize((gsz - 12, gsz - 12), Image.Resampling.LANCZOS)
                sheet.paste(im, (gx0 + 6, gy0 + 6), im)
        else:
            if img_path.exists():
                im = Image.open(img_path).convert("RGBA").resize((cell - 16, cell - 16), Image.Resampling.LANCZOS)
                sheet.paste(im, (x + 8, y + 8), im)
        bb = draw.textbbox((0, 0), title, font=f_lbl)
        draw.text((x + (cell - (bb[2] - bb[0])) // 2, y + cell + 10), title, font=f_lbl, fill=(230, 214, 174))

    out_sheet = REVIEW_DIR / "FlourSack_Blender_QA.png"
    sheet.save(out_sheet)
    print("FLOUR_SACK_QA_SHEET_DONE:", out_sheet)


def main():
    if IS_TEX_ONLY:
        generate_flour_sack_atlas()
        return
    if IS_SHEET_ONLY:
        compose_qa_sheet()
        return

    tex_bc = TEX_DIR / "T_Cook_FlourSack_BC.png"
    tex_n = TEX_DIR / "T_Cook_FlourSack_N.png"
    tex_orm = TEX_DIR / "T_Cook_FlourSack_ORM.png"
    tex_detail_n = TEX_DIR / "T_Cook_FlourWeaveDetail_N.png"
    for tp in (tex_bc, tex_n, tex_orm, tex_detail_n):
        if not tp.exists():
            raise FileNotFoundError(f"Missing texture {tp}; run --gen-textures first!")

    lods = []
    slots = []
    size_cm = [0.0, 0.0, 0.0]
    colliders = []
    topo_audit = {}

    for lod in (0, 1, 2):
        base_art.clear_scene()
        mats = build_cycles_flour_material(tex_bc, tex_n, tex_orm, tex_detail_n)
        hc = build_flour_sack(lod)
        obj = hc.finish(mats, seat_z0=True)
        topo = audit_mesh_topology(obj)
        topo_audit[f"LOD{lod}"] = topo
        assert topo["open_edges"] == 0, f"LOD{lod} has open_edges={topo['open_edges']}"

        fbx_out = EXPORT_DIR / f"SM_Ingredient_Flour_LOD{lod}.fbx"
        base_art.export_fbx(obj, fbx_out)
        lods.append({"file": str(fbx_out), "tris": topo["tris"]})

        if lod == 0:
            slots = list(hc.mat_slots)
            xs = [v.co.x * 100.0 for v in obj.data.vertices]
            ys = [-v.co.y * 100.0 for v in obj.data.vertices]
            zs = [v.co.z * 100.0 for v in obj.data.vertices]
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)
            min_z, max_z = min(zs), max(zs)
            size_cm = [round(max_x - min_x, 2), round(max_y - min_y, 2), round(max_z - min_z, 2)]
            colliders = [{
                "center": [round((min_x + max_x) * 0.5, 2), round((min_y + max_y) * 0.5, 2), round((min_z + max_z) * 0.5, 2)],
                "size": [round((max_x - min_x) * 0.90, 2), round((max_y - min_y) * 0.90, 2), round((max_z - min_z) * 0.96, 2)],
                "yaw": 0.0,
            }]

            blend_out = SRC_ROOT / "SM_Ingredient_Flour_Master.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
            print("SAVED_BLEND:", blend_out)

            # Render crisp 512x512 RGBA transparent 2x2 inventory icon
            icon_src = ICON_SRC_DIR / "flour.png"
            render_flour_studio(obj, icon_src, elev_deg=23.0, azim_deg=-12.0, dist_mul=4.05, res=512, samples=96, z_bias=0.002)
            shutil.copy2(icon_src, ICON_GAME_DIR / "flour.png")
            print("FLOUR_ICON_OK:", ICON_GAME_DIR / "flour.png")

            # Render 3 multi-angle Blender QA views
            render_flour_studio(obj, QA_TMP_DIR / "flour_front_34.png", elev_deg=20.0, azim_deg=-18.0, dist_mul=4.10, res=512, samples=64)
            render_flour_studio(obj, QA_TMP_DIR / "flour_side_back.png", elev_deg=18.0, azim_deg=142.0, dist_mul=4.10, res=512, samples=64)
            render_flour_studio(obj, QA_TMP_DIR / "flour_top_collar.png", elev_deg=56.0, azim_deg=-10.0, dist_mul=2.95, res=512, samples=64, z_bias=0.072)

    manifest = {
        "textures": {
            "bc": str(tex_bc),
            "n": str(tex_n),
            "orm": str(tex_orm),
            "detail_n": str(tex_detail_n),
        },
        "icon": str(ICON_GAME_DIR / "flour.png"),
        "blend": str(SRC_ROOT / "SM_Ingredient_Flour_Master.blend"),
        "topology_audit": topo_audit,
        "assets": {
            "SM_Ingredient_Flour": {
                "lods": lods,
                "size_cm": size_cm,
                "slots": slots,
                "colliders": colliders,
            }
        },
    }
    man_path = EXPORT_DIR / "flour_sack_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("FLOUR_SACK_BLENDER_DONE:", man_path, "TRIS:", [l["tris"] for l in lods], "SIZE_CM:", size_cm)


if __name__ == "__main__":
    main()
