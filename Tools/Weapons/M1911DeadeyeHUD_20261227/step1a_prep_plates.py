"""Step 1a (M1911DeadeyeHUD_20261227 — System Python + Pillow/NumPy):
Prepare exact pixel-aligned relief plates & headstamp bump maps for Blender 5.1:
  - hud_layout_meta.json (shared mathematical constants for Blender, UE 5.8 HLSL, and C++)
  - crest_sym_rgba.png (2048x768 mirror-symmetrized 18K Baroque crest, un-premultiplied alpha)
  - T_N9DE_HUD_HaloRing.png (512x512 D4-symmetrized rotating Baroque filigree halo ring)
  - headstamp_std_bump.png & headstamp_7th_bump.png (1024x1024 CNC lathe + .45 ACP / DEADEYE bump)
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeHUD_20261227")
REV = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeHUD_20261227")
TEX_OUT = PROD / "Textures_HUD"
ART_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\c76f6280-bac9-4cf6-b1a2-5d0492531fff")
for d in (PROD, REV, TEX_OUT):
    d.mkdir(parents=True, exist_ok=True)

CREST_SRC = ART_DIR / "baroque_gold_crest_frame_v2_1798389169120.jpg"
HALO_SRC = ART_DIR / "baroque_halo_ring_18k_gold_v3_1798389218677.jpg"
assert CREST_SRC.is_file(), f"Missing crest source: {CREST_SRC}"
assert HALO_SRC.is_file(), f"Missing halo source: {HALO_SRC}"

CW, CH = 2048, 768
CREST_X0, CREST_Y0 = 154, 111
CREST_W, CREST_H = 1740, 546
SCALE_CREST = CREST_W / 1202.0

CAP_X0 = CREST_X0 + (243 - 71) * SCALE_CREST
CAP_X1 = CREST_X0 + (1099 - 71) * SCALE_CREST
CAP_Y0 = CREST_Y0 + (321 - 186) * SCALE_CREST
CAP_Y1 = CREST_Y0 + (491 - 186) * SCALE_CREST
CAP_CY = 0.5 * (CAP_Y0 + CAP_Y1)
CAP_H = CAP_Y1 - CAP_Y0
CAP_W = CAP_X1 - CAP_X0

ROUND_Y = CAP_CY
ROUND_R = 76.0
ROUND_STEP = 170.0
ROUND_XS = [CW * 0.5 + (i - 3) * ROUND_STEP for i in range(7)]

PIP_Y = CAP_Y0 - 20.0
PIP_R_BEZEL = 26.0
PIP_R_GEM = 18.0

STAR_X = CW * 0.5
STAR_Y = CREST_Y0 + (540 - 186) * SCALE_CREST
STAR_R_OUT = 68.0
STAR_R_IN = 27.5

LAYOUT_META = {
    "canvas": [CW, CH],
    "crest_rect": [CREST_X0, CREST_Y0, CREST_W, CREST_H],
    "cap_px": [CAP_X0, CAP_Y0, CAP_X1, CAP_Y1, CAP_W, CAP_H, CAP_CY],
    "round_xs": ROUND_XS,
    "round_y": ROUND_Y,
    "round_r": ROUND_R,
    "round_step": ROUND_STEP,
    "pip_y": PIP_Y,
    "pip_r_bezel": PIP_R_BEZEL,
    "pip_r_gem": PIP_R_GEM,
    "star_x": STAR_X,
    "star_y": STAR_Y,
    "star_r_out": STAR_R_OUT,
    "star_r_in": STAR_R_IN,
    # Normalized UVs shared with UE 5.8 HLSL & C++
    "round_u": [x / CW for x in ROUND_XS],
    "round_v": ROUND_Y / CH,
    "round_step_u": ROUND_STEP / CW,
    "round_r_u": ROUND_R / CW,
    "round_r_v": ROUND_R / CH,
    "pip_v": PIP_Y / CH,
    "pip_r_u": PIP_R_GEM / CW,
    "pip_r_v": PIP_R_GEM / CH,
    "star_uv": [STAR_X / CW, STAR_Y / CH],
    "cap_uv": [CAP_X0 / CW, CAP_Y0 / CH, CAP_X1 / CW, CAP_Y1 / CH],
}
(PROD / "hud_layout_meta.json").write_text(json.dumps(LAYOUT_META, indent=2), encoding="utf-8")


def extract_clean_gold_on_black(rgb_f: np.ndarray, lo: float = 0.032, hi: float = 0.145):
    """Extract gold jewelry on pure black #000000 with silky anti-aliasing and zero dark fringe."""
    lum = np.max(rgb_f, axis=2)
    alpha = np.clip((lum - lo) / (hi - lo), 0.0, 1.0)
    alpha = alpha * alpha * (3.0 - 2.0 * alpha)
    # Clean un-premultiply near silhouette so bright daylight sky never gets dark fringe
    safe_a = np.maximum(alpha, 0.14)[..., None]
    unpre = np.clip(rgb_f / np.power(safe_a, 0.72), 0.0, 1.0)
    rgb_clean = rgb_f * alpha[..., None] + unpre * (1.0 - alpha[..., None])
    # Subtle warm 18K gold contrast polish
    rgb_clean = np.clip(rgb_clean, 0.0, 1.0)
    return rgb_clean, alpha


# 1A. Symmetrized Baroque Crest -> 2048x768 RGBA
crest_raw = Image.open(CREST_SRC).convert("RGB")
crop = crest_raw.crop((71, 186, 1273, 563)).resize((CREST_W, CREST_H), Image.LANCZOS)
arr_c = np.asarray(crop, dtype=np.float32) / 255.0
arr_c = 0.5 * (arr_c + arr_c[:, ::-1, :])
rgb_c, alpha_c = extract_clean_gold_on_black(arr_c, lo=0.034, hi=0.145)

crest_rgba = np.zeros((CH, CW, 4), dtype=np.float32)
crest_rgba[CREST_Y0:CREST_Y0 + CREST_H, CREST_X0:CREST_X0 + CREST_W, :3] = rgb_c
crest_rgba[CREST_Y0:CREST_Y0 + CREST_H, CREST_X0:CREST_X0 + CREST_W, 3] = alpha_c

# Clear any dust deep inside the pill capsule interior (>5 px inside inner gold rim)
yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
cap_r_in = CAP_H * 0.5 - 2.0
cap_dx = np.maximum(np.abs(xx - CW * 0.5) - (CAP_W * 0.5 - cap_r_in), 0.0)
cap_dy = yy - CAP_CY
cap_dist = np.sqrt(cap_dx * cap_dx + cap_dy * cap_dy) - cap_r_in
deep_in = np.clip((-cap_dist - 5.0) / 4.0, 0.0, 1.0)
crest_rgba[..., 3] *= (1.0 - deep_in)

Image.fromarray(np.round(np.clip(crest_rgba, 0, 1) * 255).astype(np.uint8), "RGBA").save(PROD / "crest_sym_rgba.png")

# 1B. 4-Fold Radially Symmetrized 512x512 Rotating Baroque Halo Ring
halo_raw = Image.open(HALO_SRC).convert("RGB").resize((512, 512), Image.LANCZOS)
arr_h = np.asarray(halo_raw, dtype=np.float32) / 255.0
acc = np.zeros_like(arr_h)
for k in range(4):
    rk = np.rot90(arr_h, k)
    acc += rk + rk[:, ::-1, :]
arr_h = acc / 8.0
rgb_h, alpha_h = extract_clean_gold_on_black(arr_h, lo=0.042, hi=0.175)
hy, hx = np.mgrid[0:512, 0:512].astype(np.float32)
hr = np.sqrt((hx - 255.5) ** 2 + (hy - 255.5) ** 2) / 256.0
alpha_h *= np.clip((hr - 0.50) / 0.03, 0.0, 1.0) * np.clip((0.97 - hr) / 0.04, 0.0, 1.0)
halo_rgba = np.concatenate([rgb_h, alpha_h[..., None]], axis=2)
Image.fromarray(np.round(np.clip(halo_rgba, 0, 1) * 255).astype(np.uint8), "RGBA").save(TEX_OUT / "T_N9DE_HUD_HaloRing.png")


# 1C. High-res CNC Lathe + Micro-Engraved .45 ACP / DEADEYE Headstamp Bump Maps
def build_headstamp_bump(size: int = 1024, is_star_7th: bool = False) -> Path:
    c = size * 0.5
    yy_, xx_ = np.mgrid[0:size, 0:size].astype(np.float32)
    rr = np.sqrt((xx_ - c) ** 2 + (yy_ - c) ** 2) / (size * 0.5)
    ang = np.arctan2(yy_ - c, xx_ - c)
    lathe = 128.0 + 11.0 * np.sin(rr * 195.0) + 5.0 * np.sin(rr * 420.0 + 0.7)
    lathe += 4.0 * np.sin(ang * 140.0) * np.clip((rr - 0.32) / 0.15, 0.0, 1.0)
    ring1 = np.exp(-((rr - 0.73) / 0.011) ** 2) * 40.0
    ring2 = np.exp(-((rr - 0.41) / 0.010) ** 2) * 34.0
    arr = np.clip(lathe - ring1 - ring2, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr, "L")

    try:
        font = ImageFont.truetype("C:/Windows/Fonts/georgiab.ttf", int(size * 0.084))
    except Exception:
        font = ImageFont.load_default()

    def draw_arched_text(text: str, radius_frac: float, start_deg: float, step_deg: float, flip_bottom: bool = False):
        r_px = radius_frac * (size * 0.5)
        for idx, ch in enumerate(text):
            deg = start_deg + idx * step_deg
            rad = math.radians(deg)
            tx = c + r_px * math.cos(rad)
            ty = c + r_px * math.sin(rad)
            glyph = Image.new("L", (128, 128), 0)
            gd = ImageDraw.Draw(glyph)
            bbox = gd.textbbox((0, 0), ch, font=font)
            gw, gh = bbox[2] - bbox[0], bbox[3] - bbox[1]
            gd.text((64 - gw * 0.5 - bbox[0], 64 - gh * 0.5 - bbox[1]), ch, fill=255, font=font)
            rot_deg = -(deg + (90.0 if not flip_bottom else -90.0))
            glyph = glyph.rotate(rot_deg, resample=Image.BICUBIC)
            garr = np.asarray(glyph, dtype=np.float32) / 255.0
            x0, y0 = int(round(tx - 64)), int(round(ty - 64))
            x1, y1 = x0 + 128, y0 + 128
            if x0 >= 0 and y0 >= 0 and x1 <= size and y1 <= size:
                sub = np.asarray(im.crop((x0, y0, x1, y1)), dtype=np.float32)
                sub = np.clip(sub - garr * 78.0, 0, 255)
                im.paste(Image.fromarray(sub.astype(np.uint8), "L"), (x0, y0))

    draw_arched_text(".45 ACP", 0.575, -126.0, 12.0, flip_bottom=False)
    draw_arched_text("DEADEYE", 0.575, 124.0, -11.5, flip_bottom=True)

    dr = ImageDraw.Draw(im)
    for ang_d in (0.0, 180.0):
        sx = c + 0.575 * (size * 0.5) * math.cos(math.radians(ang_d))
        sy = c + 0.575 * (size * 0.5) * math.sin(math.radians(ang_d))
        s = size * 0.023
        dr.polygon([(sx, sy - s), (sx + s * 0.45, sy), (sx, sy + s), (sx - s * 0.45, sy)], fill=48)

    if is_star_7th:
        for k in range(36):
            rad = math.radians(k * 10.0)
            px_ = c + 0.895 * (size * 0.5) * math.cos(rad)
            py_ = c + 0.895 * (size * 0.5) * math.sin(rad)
            dr.ellipse([px_ - 6, py_ - 6, px_ + 6, py_ + 6], fill=195)

    im = im.filter(ImageFilter.GaussianBlur(radius=0.8))
    out_p = PROD / ("headstamp_7th_bump.png" if is_star_7th else "headstamp_std_bump.png")
    im.save(out_p)
    return out_p


build_headstamp_bump(1024, False)
build_headstamp_bump(1024, True)
print("STEP1A_PREP_PLATES_COMPLETE", flush=True)
