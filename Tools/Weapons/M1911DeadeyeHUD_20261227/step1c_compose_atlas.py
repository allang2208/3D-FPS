"""Step 1c (M1911DeadeyeHUD_20261227 — System Python + Pillow/NumPy):
Composite the Blender Cycles transparent PBR passes + mirror-symmetrized 18K Baroque crest into
the final zero-fringe UE 5.8 production textures + 4-state dark/daylight contrast QA preview:
  - T_N9DE_HUD_Frame.png       (2048x768 RGBA, sRGB)
  - T_N9DE_HUD_LitOverlay.png  (2048x768 RGBA, sRGB)
  - T_N9DE_HUD_FrameMask.png   (2048x768 RGBA, Linear: R=GoldScrolls, G=Star+Crown, B=Slots, A=Relief)
  - HUD_Blender_4State_Preview.png
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeHUD_20261227")
REV = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeHUD_20261227")
TEX_OUT = PROD / "Textures_HUD"
ART_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\c76f6280-bac9-4cf6-b1a2-5d0492531fff")

META = json.loads((PROD / "hud_layout_meta.json").read_text(encoding="utf-8"))
CW, CH = META["canvas"]
ROUND_XS = META["round_xs"]
ROUND_Y = META["round_y"]
ROUND_R = META["round_r"]
PIP_Y = META["pip_y"]
PIP_R_GEM = META["pip_r_gem"]
STAR_X = META["star_x"]
STAR_Y = META["star_y"]
STAR_R_OUT = META["star_r_out"]


def load_rgba(p: Path) -> np.ndarray:
    return np.asarray(Image.open(p).convert("RGBA"), dtype=np.float32) / 255.0


def alpha_over(dst: np.ndarray, src: np.ndarray) -> np.ndarray:
    sa = src[..., 3:4]
    da = dst[..., 3:4]
    out_a = sa + da * (1.0 - sa)
    out_rgb = (src[..., :3] * sa + dst[..., :3] * da * (1.0 - sa)) / np.maximum(out_a, 1e-5)
    return np.concatenate([np.clip(out_rgb, 0.0, 1.0), np.clip(out_a, 0.0, 1.0)], axis=2)


crest_rgba = load_rgba(PROD / "crest_sym_rgba.png")
pass_unlit_interior = load_rgba(PROD / "_pass_unlit_interior.png")
pass_lit_interior = load_rgba(PROD / "_pass_lit_interior.png")
pass_unlit_jewels = load_rgba(PROD / "_pass_unlit_jewels.png")
pass_lit_jewels = load_rgba(PROD / "_pass_lit_jewels.png")

yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)

# Tuck the royal blued-steel trough cleanly inside the Baroque inner gold frame
# (encloses all 7 bullets with generous navy margin, zero bleed past top/bottom filigree rails!)
CAP_W = META["cap_px"][4]
CAP_CY = META["cap_px"][6]
trough_r = 95.0
trough_half_s = CAP_W * 0.5 - 12.0 - trough_r
tdx = np.maximum(np.abs(xx - CW * 0.5) - trough_half_s, 0.0)
tdy = yy - CAP_CY
t_dist = np.sqrt(tdx * tdx + tdy * tdy) - trough_r
trough_clip = np.clip((2.0 - t_dist) / 4.0, 0.0, 1.0)
pass_unlit_interior[..., 3] *= trough_clip
pass_lit_interior[..., 3] *= trough_clip

# Soft drop-shadow behind entire crest + jewels for crisp daylight-sky readability
comb_shape = np.maximum(crest_rgba[..., 3], np.maximum(pass_unlit_interior[..., 3], pass_unlit_jewels[..., 3]))
sh_img = Image.fromarray(np.round(np.clip(comb_shape, 0, 1) * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius=9.0))
sh_a = (np.asarray(sh_img, dtype=np.float32) / 255.0) * 0.56
shadow_layer = np.zeros((CH, CW, 4), dtype=np.float32)
shadow_layer[4:, :, 3] = sh_a[:-4, :]

# T_N9DE_HUD_Frame.png: Shadow -> Blued Trough + 7 Unlit Bullets -> 18K Baroque Crest -> 3D Sheriff Star + 7 Unlit Gem Bezels
frame_comp = alpha_over(shadow_layer, pass_unlit_interior)
frame_comp = alpha_over(frame_comp, crest_rgba)
frame_comp = alpha_over(frame_comp, pass_unlit_jewels)

# T_N9DE_HUD_LitOverlay.png: Shadow -> Blued Trough + 7 Lit 24K Molten Bullets -> Crest -> Lit Sheriff Star + 7 Glowing Amber Gems
lit_comp = alpha_over(shadow_layer, pass_lit_interior)
lit_comp = alpha_over(lit_comp, crest_rgba)
lit_comp = alpha_over(lit_comp, pass_lit_jewels)

# T_N9DE_HUD_FrameMask.png (Linear RGBA)
mask_r = np.clip(np.maximum(crest_rgba[..., 3], pass_unlit_jewels[..., 3]), 0.0, 1.0)
crown_g = crest_rgba[..., 3] * np.clip(1.0 - np.abs(xx - CW * 0.5) / 145.0, 0.0, 1.0) * np.clip((305.0 - yy) / 45.0, 0.0, 1.0)
star_dist = np.sqrt((xx - STAR_X) ** 2 + (yy - STAR_Y) ** 2)
star_g = pass_unlit_jewels[..., 3] * np.clip((STAR_R_OUT + 18.0 - star_dist) / 16.0, 0.0, 1.0)
mask_g = np.clip(np.maximum(crown_g, star_g), 0.0, 1.0)

mask_b = np.zeros((CH, CW), dtype=np.float32)
for rx in ROUND_XS:
    dr_ = np.sqrt((xx - rx) ** 2 + (yy - ROUND_Y) ** 2)
    mask_b = np.maximum(mask_b, np.clip((ROUND_R + 6.0 - dr_) / 5.0, 0.0, 1.0))
    dp_ = np.sqrt((xx - rx) ** 2 + (yy - PIP_Y) ** 2)
    mask_b = np.maximum(mask_b, np.clip((PIP_R_GEM + 8.0 - dp_) / 5.0, 0.0, 1.0))
mask_r = np.clip(mask_r * (1.0 - mask_b * 0.85), 0.0, 1.0)
mask_a = np.clip(np.max(frame_comp[..., :3], axis=2), 0.0, 1.0)
frame_mask = np.stack([mask_r, mask_g, mask_b, mask_a], axis=2)

Image.fromarray(np.round(frame_comp * 255).astype(np.uint8), "RGBA").save(TEX_OUT / "T_N9DE_HUD_Frame.png")
Image.fromarray(np.round(lit_comp * 255).astype(np.uint8), "RGBA").save(TEX_OUT / "T_N9DE_HUD_LitOverlay.png")
Image.fromarray(np.round(frame_mask * 255).astype(np.uint8), "RGBA").save(TEX_OUT / "T_N9DE_HUD_FrameMask.png")
print("SAVED T_N9DE_HUD_{Frame,LitOverlay,FrameMask}.png", flush=True)


# 4-State Visual QA Preview (Dark & Daylight Sky Backdrops)
def simulate_hud_state(lit_count: int, armed: bool, finale_burst: bool) -> Image.Image:
    out = frame_comp.copy()
    slot_m = np.zeros((CH, CW), dtype=np.float32)
    for i in range(min(lit_count, 7)):
        rx = ROUND_XS[i]
        dr_ = np.sqrt((xx - rx) ** 2 + (yy - ROUND_Y) ** 2)
        dp_ = np.sqrt((xx - rx) ** 2 + (yy - PIP_Y) ** 2)
        slot_m = np.maximum(slot_m, np.clip((ROUND_R + 5.0 - dr_) / 4.0, 0.0, 1.0))
        slot_m = np.maximum(slot_m, np.clip((PIP_R_GEM + 8.0 - dp_) / 5.0, 0.0, 1.0))
    out[..., :3] = out[..., :3] * (1.0 - slot_m[..., None]) + lit_comp[..., :3] * slot_m[..., None]
    out[..., 3] = np.maximum(out[..., 3], lit_comp[..., 3] * slot_m)

    add_glow = np.zeros((CH, CW, 3), dtype=np.float32)
    for i in range(min(lit_count, 7)):
        rx = ROUND_XS[i]
        dp_ = np.sqrt((xx - rx) ** 2 + (yy - PIP_Y) ** 2)
        add_glow += np.exp(-(dp_ / 28.0) ** 2)[..., None] * np.array([1.0, 0.68, 0.14]) * 0.36
        dr_ = np.sqrt((xx - rx) ** 2 + (yy - ROUND_Y) ** 2)
        add_glow += np.exp(-(dr_ / 94.0) ** 2)[..., None] * np.array([1.0, 0.68, 0.14]) * (0.42 if finale_burst else 0.10)
    if armed or finale_burst:
        add_glow += mask_r[..., None] * np.array([1.0, 0.78, 0.30]) * (0.36 if finale_burst else 0.12)
        add_glow += mask_g[..., None] * np.array([1.0, 0.82, 0.36]) * (0.42 if finale_burst else 0.20)
    if finale_burst:
        hx_ = (xx - CW * 0.5) / 960.0
        hy_ = (yy - ROUND_Y) / 14.0
        wing = np.exp(-(hx_ * hx_) * 2.2) * np.exp(-(hy_ * hy_))
        add_glow += wing[..., None] * np.array([1.0, 0.88, 0.50]) * 0.82
    out[..., :3] = np.clip(out[..., :3] + add_glow, 0.0, 1.0)
    out[..., 3] = np.clip(np.maximum(out[..., 3], np.max(add_glow, axis=2) * 0.85), 0.0, 1.0)
    im_out = Image.fromarray(np.round(out * 255).astype(np.uint8), "RGBA")
    if armed and not finale_burst:
        halo_sz = 304
        halo_im = Image.open(TEX_OUT / "T_N9DE_HUD_HaloRing.png").convert("RGBA").resize((halo_sz, halo_sz), Image.LANCZOS)
        im_out.alpha_composite(halo_im, (int(ROUND_XS[6] - halo_sz // 2), int(ROUND_Y - halo_sz // 2)))
    return im_out


board = Image.new("RGB", (2048, 1620), (20, 24, 32))
dr_b = ImageDraw.Draw(board)
dr_b.rectangle([1024, 0, 2048, 1620], fill=(165, 178, 192))
states = [
    ("0/7 DORMANT (62% alpha)", 0, False, False, 0.65),
    ("3/7 STACKING (+60% Crit)", 3, False, False, 1.0),
    ("6/7 FINALE ARMED (7th Rotating Filigree Halo)", 6, True, False, 1.0),
    ("7/7 FINALE DETONATION BURST (x2 Weakpoint)", 7, False, True, 1.0),
]
for idx, (lbl, cnt, arm, fin, al) in enumerate(states):
    y0 = 20 + idx * 398
    im_s = simulate_hud_state(cnt, arm, fin).resize((1024, 384), Image.LANCZOS)
    if al < 1.0:
        r_, g_, b_, a_ = im_s.split()
        a_ = a_.point(lambda v: int(v * al))
        im_s = Image.merge("RGBA", (r_, g_, b_, a_))
    board.paste(im_s, (0, y0 + 12), im_s)
    board.paste(im_s, (1024, y0 + 12), im_s)
    dr_b.text((24, y0 + 2), f"[DARK BG]  {lbl}", fill=(235, 220, 180))
    dr_b.text((1048, y0 + 2), f"[DAYLIGHT BG]  {lbl}", fill=(22, 26, 36))

board.save(REV / "HUD_Blender_4State_Preview.png")
board.save(ART_DIR / "HUD_Blender_4State_Preview.png")
print("STEP1C_COMPOSE_ATLAS_COMPLETE", flush=True)
