"""Post-process VX-16 1-6x24 LPVO Dual-4K OptiX Raw Bakes into Matte Silver-Gray x Matte Dark Gunmetal UE 5.8 PBR Sets:
  - Atlas 1 (VX16_Tube):
      * T_VX16_Tube_BaseColor_4K.png (4096x4096 sRGB TC_BC7): Matte bead-blasted silver-gray + laser-etched
        'UP / 0.2 MRAD' elevation cap, 'R / 0.2 MRAD' windage cap, 'CR2032 3V +' battery cap, 'VX-16 1-6×24' ocular top!
      * T_VX16_Tube_ORM_4K.png       (2048x2048 Linear TC_BC7: R=AO, G=Roughness [matte 0.56-0.66], B=Metallic [0.34-0.42])
      * T_VX16_Tube_NormalDX_4K.png  (4096x4096 Linear TC_NORMALMAP DX -Y + laser-etch micro-recess!)
  - Atlas 2 (VX16_Mount + ZoomRing + M16/ASH12 Saddles):
      * T_VX16_Mount_BaseColor_4K.png (4096x4096 sRGB TC_BC7): Matte dark gunmetal + crisp rotating '1 2 3 4 5 6'
        magnification numerals on ZoomRing + 'VX-16 · 1913-QD · 18 IN-LBS' on rail clamp!
      * T_VX16_Mount_ORM_4K.png       (2048x2048 Linear TC_BC7: R=AO, G=Roughness [matte 0.54-0.64], B=Metallic)
      * T_VX16_Mount_NormalDX_4K.png  (4096x4096 Linear TC_NORMALMAP DX -Y)
"""
import json, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

OUT_ROOT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LPVO1to6X_20261223\Model_R1')
TEX_DIR  = OUT_ROOT / 'Textures'
RAW_DIR  = Path(r'D:\FPS3D\FPSGAME\Work\LPVO1to6X_20261223\Model_R1\RawBakes')
manifest = json.loads((OUT_ROOT / 'VX16_R1_manifest.json').read_text(encoding='utf-8'))
zones    = manifest['planar_zones']
W, H     = 4096, 4096

def load_font(size):
    for p in [
        r'C:\Windows\Fonts\bahnschrift.ttf',
        r'C:\Windows\Fonts\consolab.ttf',
        r'C:\Windows\Fonts\arialbd.ttf',
        r'C:\Windows\Fonts\segoeui.ttf',
    ]:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def uv_rect_px(z):
    x0 = int(round(z['u0'] * W)); x1 = int(round(z['u1'] * W))
    y0 = int(round((1.0 - z['v1']) * H)); y1 = int(round((1.0 - z['v0']) * H))
    return x0, y0, x1, y1

def draw_centered_text(draw, xy, text, font, fill):
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((xy[0] - tw * 0.5, xy[1] - th * 0.55), text, fill=fill, font=font)

def srgb_to_lin(x):
    x = np.clip(x / 255.0, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))

def lin_to_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1.0 / 2.4) - 0.055) * 255.0

def tile_grain(size, seed=16):
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    for freq, amp in ((128, 0.30), (512, 0.40), (1024, 0.30)):
        g = rng.uniform(0.0, 1.0, (freq, freq)).astype(np.float32)
        im = Image.fromarray((g * 65535.0).astype(np.uint16), mode='I;16')
        acc += (np.asarray(im.resize((size, size), Image.BILINEAR), dtype=np.float32) / 65535.0) * amp
    return (acc - acc.mean()) / max(acc.std(), 1e-5)

def finalize_atlas(prefix, etch_dark_mask, etch_white_mask, red_mask):
    bc_img  = Image.open(RAW_DIR / f'VX16_{prefix}_BaseColor.png').convert('RGB').resize((W, H), Image.LANCZOS)
    nrm_img = Image.open(RAW_DIR / f'VX16_{prefix}_NormalDX.png').convert('RGB').resize((W, H), Image.LANCZOS)
    ao_img  = Image.open(RAW_DIR / f'VX16_{prefix}_AO.png').convert('L').resize((2048, 2048), Image.LANCZOS)
    rgh_img = Image.open(RAW_DIR / f'VX16_{prefix}_Roughness.png').convert('L').resize((2048, 2048), Image.LANCZOS)
    met_img = Image.open(RAW_DIR / f'VX16_{prefix}_Metallic.png').convert('L').resize((2048, 2048), Image.LANCZOS)

    bc_lin = srgb_to_lin(np.asarray(bc_img, dtype=np.float32))
    r_c, g_c, b_c = bc_lin[..., 0], bc_lin[..., 1], bc_lin[..., 2]
    is_crimson = np.clip((r_c - np.maximum(g_c, b_c) - 0.06) / 0.12, 0.0, 1.0)[..., None]
    met_4k = np.asarray(met_img.resize((W, H), Image.BILINEAR), dtype=np.float32)[..., None] / 255.0
    is_steel = np.clip((met_4k - 0.68) / 0.14, 0.0, 1.0)
    grain = tile_grain(W, seed=101 if prefix == 'Tube' else 202)[..., None]

    # Calibrate true tactical MATTE bead-blasted finish (eliminates chalky white & washes):
    # - Tube: rich tactical matte bead-blasted silver-gray (linear ~0.10-0.14, sRGB ~#626B74 .. #7E8791) + dark charcoal EPDM!
    # - Mount: deep tactical matte dark gunmetal (linear ~0.028-0.040, sRGB ~#2A3038 .. #363D46), preserving stainless Torx & crimson!
    if prefix == 'Tube':
        # UE 5.8 ACES Filmic calibrated TRUE MATTE SILVER-GRAY (reads cleanly silver-gray against black rifles & dark gunmetal mount!)
        dark_scale = 0.94
        # Keep EPDM rubber & dark slate collars rich charcoal while silver-gray tube/turrets stay crisp matte silver-gray!
        lum = (0.299 * r_c + 0.587 * g_c + 0.114 * b_c)[..., None]
        is_dark_zone = np.clip((0.12 - lum) / 0.06, 0.0, 1.0)
        sc = dark_scale * (1.0 - is_dark_zone * 0.52)
        bc_cal = bc_lin * (sc * (1.0 - is_crimson) + 0.78 * is_crimson)
        bc_cal = np.clip(bc_cal * (1.0 + grain * 0.032), 0.005, 0.88)
    else:
        # Deep tactical dark gunmetal on mount/rings, while keeping bright steel Torx bolts & crimson safety locks crisp!
        lum = (0.299 * r_c + 0.587 * g_c + 0.114 * b_c)[..., None]
        is_zoom_silver = np.clip((lum - 0.08) / 0.06, 0.0, 1.0) * (1.0 - is_steel) * (1.0 - is_crimson)
        mount_sc = 0.34 * (1.0 - is_zoom_silver) + 0.46 * is_zoom_silver
        sc = mount_sc * (1.0 - is_steel) + 0.72 * is_steel
        sc = sc * (1.0 - is_crimson) + 0.78 * is_crimson
        bc_cal = np.clip(bc_lin * sc * (1.0 + grain * 0.035), 0.005, 0.85)

    bc_np = lin_to_srgb(bc_cal)

    # Composite crisp dark laser-anneal, crisp white laser-etch, & deep crimson accents
    dm = (np.asarray(etch_dark_mask,  dtype=np.float32) / 255.0)[..., None]
    wm = (np.asarray(etch_white_mask, dtype=np.float32) / 255.0)[..., None]
    rm = (np.asarray(red_mask,        dtype=np.float32) / 255.0)[..., None]
    bc_np = bc_np * (1.0 - dm) + np.array([22.0,  26.0,  32.0],  dtype=np.float32) * dm
    bc_np = bc_np * (1.0 - wm) + np.array([224.0, 230.0, 236.0], dtype=np.float32) * wm
    bc_np = bc_np * (1.0 - rm) + np.array([196.0,  28.0,  30.0], dtype=np.float32) * rm
    Image.fromarray(np.clip(bc_np, 0, 255).astype(np.uint8)).save(TEX_DIR / f'T_VX16_{prefix}_BaseColor_4K.png')

    # Crisp micro-recessed laser-etch normal detail (DirectX -Y) + fine matte bead-blast micro-normal
    comb_m = np.maximum(np.maximum(np.asarray(etch_dark_mask, dtype=np.float32),
                                   np.asarray(etch_white_mask, dtype=np.float32)),
                        np.asarray(red_mask, dtype=np.float32)) / 255.0
    gx = np.zeros_like(comb_m); gy = np.zeros_like(comb_m)
    gx[:, 1:-1] = (comb_m[:, 2:] - comb_m[:, :-2]) * 0.5
    gy[1:-1, :] = (comb_m[2:, :] - comb_m[:-2, :]) * 0.5
    n_np = np.asarray(nrm_img, dtype=np.float32) / 255.0 * 2.0 - 1.0
    n_np[..., 0] = np.clip(n_np[..., 0] - gx * 0.28, -1.0, 1.0)
    n_np[..., 1] = np.clip(n_np[..., 1] - gy * 0.28, -1.0, 1.0)
    n_len = np.sqrt(np.maximum(1e-6, np.sum(n_np * n_np, axis=-1, keepdims=True)))
    n_np = (n_np / n_len) * 0.5 + 0.5
    Image.fromarray(np.clip(n_np * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / f'T_VX16_{prefix}_NormalDX_4K.png')

    # Pack Linear ORM at 2048x2048:
    # True MATTE bead-blasted metallic aluminum: Metallic ~0.52-0.58 (Tube) / ~0.50 (Mount), Roughness ~0.56-0.66 (MATTE, zero mirror glare!)
    ao_np  = np.clip(np.asarray(ao_img, dtype=np.float32) / 255.0, 0.0, 1.0)
    ao_np  = np.clip(ao_np ** 1.18, 0.24, 1.0)
    rgh_np = np.asarray(rgh_img, dtype=np.float32) / 255.0
    met_np = np.asarray(met_img, dtype=np.float32) / 255.0
    valid  = rgh_np > 0.05
    # Boost anodized silver/gunmetal metallic slightly from 0.38->0.56 so it reads as real bead-blasted anodized METAL (not flat plastic!)
    # while keeping Roughness firmly MATTE at 0.56-0.68!
    is_anod = (met_np > 0.20) & (met_np < 0.70)
    met_np = np.where(is_anod, np.clip(met_np * 1.42, 0.45, 0.62), met_np)
    rgh_np = np.where(is_anod, np.clip(rgh_np * 1.04, 0.54, 0.72), rgh_np)

    m2k = np.asarray(Image.fromarray(np.clip(comb_m * 255.0, 0, 255).astype(np.uint8)).resize((2048, 2048), Image.BILINEAR), dtype=np.float32) / 255.0
    rgh_np = rgh_np * (1.0 - m2k * 0.6) + 0.70 * (m2k * 0.6)
    met_np = met_np * (1.0 - m2k * 0.85)

    orm = np.stack([ao_np, rgh_np, met_np], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / f'T_VX16_{prefix}_ORM_4K.png')
    print(f'FINALIZED_MATTE_4K_ATLAS {prefix} -> {TEX_DIR} | ValidRgh={rgh_np[valid].mean():.3f} ValidMet={met_np[valid].mean():.3f}', flush=True)

# ==============================================================================
# 1) ATLAS 1 (VX16_Tube): DARK LASER-ANNEALED LEGENDS ON MATTE SILVER-GRAY CAPS & BELL!
# ==============================================================================
t_dark  = Image.new('L', (W, H), 0)
t_white = Image.new('L', (W, H), 0)
t_red   = Image.new('L', (W, H), 0)

# 1A) Elevation Turret Cap Top Crown ('UP' + '1 CLICK = 0.2 MRAD' + directional arc)
ze = zones['ElevCapTop']
x0, y0, x1, y1 = uv_rect_px(ze)
ew, eh = x1 - x0, y1 - y0
sub_d = Image.new('L', (ew, eh), 0)
sub_w = Image.new('L', (ew, eh), 0)
dd, dw = ImageDraw.Draw(sub_d), ImageDraw.Draw(sub_w)
cx, cy = ew * 0.5, eh * 0.5
rr = min(ew, eh) * 0.42
# Crisp dark-annealed dial circle + directional arrow + legends (high contrast against matte slate-silver crown!)
dw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=210, width=7)
dw.arc([cx - rr * 0.78, cy - rr * 0.78, cx + rr * 0.78, cy + rr * 0.78], start=205, end=335, fill=240, width=9)
draw_centered_text(dw, (cx, cy - rr * 0.34), 'UP', load_font(120), 248)
draw_centered_text(dw, (cx, cy + rr * 0.14), '0.2 MRAD', load_font(68), 230)
draw_centered_text(dw, (cx, cy + rr * 0.44), '1 CLICK', load_font(46), 195)
# Rotate 90° so 'UP' reads upright to shooter looking forward (+X is right in UV -> rotate -90!)
t_white.paste(sub_w.rotate(-90, expand=False), (x0, y0))

# 1B) Windage Turret Cap Face ('R' + '0.2 MRAD')
zw = zones['WindCapFace']
x0, y0, x1, y1 = uv_rect_px(zw)
ww, wh = x1 - x0, y1 - y0
sub_w = Image.new('L', (ww, wh), 0)
dw = ImageDraw.Draw(sub_w)
cx, cy = ww * 0.5, wh * 0.5
rr = min(ww, wh) * 0.42
dw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=210, width=7)
dw.arc([cx - rr * 0.78, cy - rr * 0.78, cx + rr * 0.78, cy + rr * 0.78], start=205, end=335, fill=240, width=9)
draw_centered_text(dw, (cx, cy - rr * 0.34), 'RIGHT', load_font(86), 248)
draw_centered_text(dw, (cx, cy + rr * 0.16), '0.2 MRAD', load_font(66), 230)
draw_centered_text(dw, (cx, cy + rr * 0.46), 'WINDAGE', load_font(44), 195)
t_white.paste(sub_w, (x0, y0))

# 1C) Port CR2032 Battery Cap Face ('CR2032 3V +' above/below horizontal coin slot!)
zb = zones['BatteryCapFace']
x0, y0, x1, y1 = uv_rect_px(zb)
bw, bh = x1 - x0, y1 - y0
sub_d = Image.new('L', (bw, bh), 0)
sub_r = Image.new('L', (bw, bh), 0)
dd, dr = ImageDraw.Draw(sub_d), ImageDraw.Draw(sub_r)
cx, cy = bw * 0.5, bh * 0.5
rr = min(bw, bh) * 0.42
dd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=215, width=7)
draw_centered_text(dd, (cx, cy - rr * 0.46), 'CR2032 3V', load_font(68), 240)
draw_centered_text(dr, (cx, cy + rr * 0.48), '+  ILLUM', load_font(66), 240)
t_dark.paste(ImageOps.mirror(sub_d), (x0, y0))
t_red.paste(ImageOps.mirror(sub_r),  (x0, y0))

# 1D) Ocular Top Brand Strip ('VX-16  1-6×24' + 'SFP · 30mm' dark laser-annealed on matte silver-gray!)
zo = zones['OcularTopBrand']
x0, y0, x1, y1 = uv_rect_px(zo)
ow, oh = x1 - x0, y1 - y0
sub_d = Image.new('L', (ow, oh), 0)
sub_r = Image.new('L', (ow, oh), 0)
dd, dr = ImageDraw.Draw(sub_d), ImageDraw.Draw(sub_r)
# Note: in OcularTopBrand UV, u runs X=[-102.5 -> -84.5] (rear->front), v runs Y=[-16 -> +16] (right->left in UE!)
# Draw upright text readable from shooter's eye (-X looking toward +X), then rotate 90°!
can_d = Image.new('L', (oh, ow), 0)
can_r = Image.new('L', (oh, ow), 0)
dcd, dcr = ImageDraw.Draw(can_d), ImageDraw.Draw(can_r)
draw_centered_text(dcd, (oh * 0.5, ow * 0.36), 'VX-16  1-6×24', load_font(86), 242)
draw_centered_text(dcd, (oh * 0.5, ow * 0.64), 'SFP · 30MM · MATTE TI', load_font(44), 210)
dcr.rectangle([oh * 0.16, ow * 0.25, oh * 0.20, ow * 0.72], fill=245)
t_dark.paste(can_d.rotate(90, expand=True).resize((ow, oh), Image.LANCZOS), (x0, y0))
t_red.paste(can_r.rotate(90, expand=True).resize((ow, oh), Image.LANCZOS), (x0, y0))

finalize_atlas('Tube', t_dark, t_white, t_red)

# ==============================================================================
# 2) ATLAS 2 (VX16_Mount + ZoomRing): ROTATING '1 2 3 4 5 6' SCALE + CLAMP SPEC!
# ==============================================================================
m_dark  = Image.new('L', (W, H), 0)
m_white = Image.new('L', (W, H), 0)
m_red   = Image.new('L', (W, H), 0)

# 2A) Rotating ZoomRing Scale Strip (u = angle/360 where 90 deg = 12 o'clock top (+Z)!)
# When DisplayedLPVOMagnification goes 1x..6x, Ring rotates Roll = (M - 1) * 24 deg ->
# Placing '1, 2, 3, 4, 5, 6' spaced every 24 deg starting at 90 deg (+Z, aligned with fixed crimson index pointer!)
# makes the CURRENT magnification numeral rotate directly under the fixed red index pointer in real-time!!
zz = zones['ZoomRingScale']
x0, y0, x1, y1 = uv_rect_px(zz)
zw, zh = x1 - x0, y1 - y0
sub_w = Image.new('L', (zw, zh), 0)
sub_r = Image.new('L', (zw, zh), 0)
dw, dr = ImageDraw.Draw(sub_w), ImageDraw.Draw(sub_r)
f_num = load_font(128)
# At 1x (Roll=0): numeral '1' sits at 90 deg (top center); as Roll rotates clockwise/CCW by 24 deg/step, '2..6' pass under pointer!
for idx, num_str in enumerate(['1', '2', '3', '4', '5', '6']):
    deg = (90.0 + idx * 24.0) % 360.0
    ux = (deg / 360.0) * zw
    is_end = num_str in ('1', '6')
    draw_centered_text(dr if is_end else dw, (ux, zh * 0.52), num_str, f_num, 248)
    # Crisp fine tick mark beside each numeral
    (dr if is_end else dw).rectangle([ux - 6, zh * 0.08, ux + 6, zh * 0.24], fill=240)
m_white.paste(sub_w, (x0, y0))
m_red.paste(sub_r,   (x0, y0))

# 2B) Starboard 1913 Clamp Spec centered cleanly in the open bay BETWEEN the two hex nuts (X = -5 .. +18 mm -> u = 0.42..0.80!)
zc = zones['ClampStbd']
x0, y0, x1, y1 = uv_rect_px(zc)
cw, ch = x1 - x0, y1 - y0
sub_w = Image.new('L', (cw, ch), 0)
sub_r = Image.new('L', (cw, ch), 0)
dw, dr = ImageDraw.Draw(sub_w), ImageDraw.Draw(sub_r)
draw_centered_text(dw, (cw * 0.60, ch * 0.36), 'VX-16 · 1913-QD', load_font(62), 240)
draw_centered_text(dw, (cw * 0.60, ch * 0.66), '18 IN-LBS · 7075-T6', load_font(42), 200)
dr.rectangle([cw * 0.37, ch * 0.24, cw * 0.39, ch * 0.56], fill=240)
m_white.paste(sub_w, (x0, y0))
m_red.paste(sub_r,   (x0, y0))

finalize_atlas('Mount', m_dark, m_white, m_red)
print('VX16_4K_MATTE_PBR_FINISH_DONE', flush=True)
