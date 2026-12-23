"""Post-process TX-800R Model R3 Dual-4K Cycles raw bakes into razor-sharp UE 5.8 TC_BC7 PBR textures:
  - Atlas 1 (Housing):
      * T_TX800R_Housing_BaseColor_4K.png (4096x4096 sRGB TC_BC7): Port flush laser-etched 1.5x/3x/8x arc & TX-800R LWIR + Clamp 'TX-800R · 1913-QD'!
      * T_TX800R_Housing_ORM_4K.png       (2048x2048 Linear TC_MASKS: R=AO, G=Roughness, B=Metallic)
      * T_TX800R_Housing_NormalDX_4K.png  (4096x4096 Linear TC_NORMALMAP + razor-crisp laser-etch micro-recess)
  - Atlas 2 (Controls + Selector):
      * T_TX800R_Controls_BaseColor_4K.png (4096x4096 sRGB TC_BC7): Starboard CR123A x2 + QR + Top Titanium Spec Plate!
      * T_TX800R_Controls_ORM_4K.png       (2048x2048 Linear TC_MASKS)
      * T_TX800R_Controls_NormalDX_4K.png  (4096x4096 Linear TC_NORMALMAP)
      * T_TX800R_Controls_Emissive_1K.png  (1024x1024 sRGB green sapphire status LED)
"""
import json, math, hashlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

OUT_ROOT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ThermalScope_20261223\Model_R3')
TEX_DIR  = OUT_ROOT / 'Textures'
RAW_DIR  = Path(r'D:\FPS3D\FPSGAME\Work\ThermalScope_20261223\Model_R3\RawBakes')
manifest = json.loads((OUT_ROOT / 'TX800R_R3_manifest.json').read_text(encoding='utf-8'))
zones    = manifest['planar_zones']
W, H = 4096, 4096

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

def finalize_atlas(prefix, etch_mask, red_mask, dark_mask=None, has_emissive=False):
    bc_img  = Image.open(RAW_DIR / f'TX800R_{prefix}_BaseColor.png').convert('RGB').resize((W, H), Image.LANCZOS)
    nrm_img = Image.open(RAW_DIR / f'TX800R_{prefix}_NormalDX.png').convert('RGB').resize((W, H), Image.LANCZOS)
    ao_img  = Image.open(RAW_DIR / f'TX800R_{prefix}_AO.png').convert('L').resize((2048, 2048), Image.LANCZOS)
    rgh_img = Image.open(RAW_DIR / f'TX800R_{prefix}_Roughness.png').convert('L').resize((2048, 2048), Image.LANCZOS)
    met_img = Image.open(RAW_DIR / f'TX800R_{prefix}_Metallic.png').convert('L').resize((2048, 2048), Image.LANCZOS)

    bc_np  = np.asarray(bc_img, dtype=np.float32)
    met_4k = np.asarray(met_img.resize((W, H), Image.BILINEAR), dtype=np.float32)[..., None] / 255.0

    # Calibrated UE ACES stealth gunmetal-charcoal finish (rich machined CNC readability in both daylight & shadow!)
    lum = (0.299 * bc_np[..., 0] + 0.587 * bc_np[..., 1] + 0.114 * bc_np[..., 2])[..., None] / 255.0
    dark_metal = np.clip((met_4k - 0.30) / 0.35, 0.0, 1.0) * np.clip((0.40 - lum) / 0.15, 0.0, 1.0)
    stealth_dark = np.clip(bc_np * 0.66, 0.0, 255.0)
    bc_np = bc_np * (1.0 - dark_metal) + stealth_dark * dark_metal

    # Composite laser-etched white/silver, dark titanium anneal, & crimson markings
    em = (np.asarray(etch_mask, dtype=np.float32) / 255.0)[..., None]
    rm = (np.asarray(red_mask,  dtype=np.float32) / 255.0)[..., None]
    bc_np = bc_np * (1.0 - em) + np.array([232.0, 238.0, 244.0], dtype=np.float32) * em
    if dark_mask is not None:
        dm = (np.asarray(dark_mask, dtype=np.float32) / 255.0)[..., None]
        bc_np = bc_np * (1.0 - dm) + np.array([20.0, 24.0, 30.0], dtype=np.float32) * dm
    bc_np = bc_np * (1.0 - rm) + np.array([228.0,  34.0,  34.0], dtype=np.float32) * rm
    Image.fromarray(np.clip(bc_np, 0, 255).astype(np.uint8)).save(TEX_DIR / f'T_TX800R_{prefix}_BaseColor_4K.png')

    # Add subtle razor-sharp laser-etch micro-recess to DirectX tangent normal map!
    comb_m = np.maximum(np.asarray(etch_mask, dtype=np.float32), np.asarray(red_mask, dtype=np.float32))
    if dark_mask is not None:
        comb_m = np.maximum(comb_m, np.asarray(dark_mask, dtype=np.float32))
    comb_m = comb_m / 255.0
    gx = np.zeros_like(comb_m); gy = np.zeros_like(comb_m)
    gx[:, 1:-1] = (comb_m[:, 2:] - comb_m[:, :-2]) * 0.5
    gy[1:-1, :] = (comb_m[2:, :] - comb_m[:-2, :]) * 0.5
    n_np = np.asarray(nrm_img, dtype=np.float32) / 255.0 * 2.0 - 1.0
    n_np[..., 0] = np.clip(n_np[..., 0] - gx * 0.28, -1.0, 1.0)
    n_np[..., 1] = np.clip(n_np[..., 1] - gy * 0.28, -1.0, 1.0)
    n_len = np.sqrt(np.maximum(1e-6, np.sum(n_np * n_np, axis=-1, keepdims=True)))
    n_np = (n_np / n_len) * 0.5 + 0.5
    Image.fromarray(np.clip(n_np * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / f'T_TX800R_{prefix}_NormalDX_4K.png')

    # Pack ORM (R=AO, G=Roughness, B=Metallic) at 2048x2048 with subtle AO contrast
    ao_np  = np.clip(np.asarray(ao_img, dtype=np.float32) / 255.0, 0.0, 1.0)
    ao_np  = np.clip(ao_np ** 1.15, 0.25, 1.0)
    rgh_np = np.asarray(rgh_img, dtype=np.float32) / 255.0
    met_np = np.asarray(met_img, dtype=np.float32) / 255.0
    em2k   = np.asarray(etch_mask.resize((2048, 2048), Image.BILINEAR), dtype=np.float32) / 255.0
    rgh_np = rgh_np * (1.0 - em2k * 0.45) + 0.58 * (em2k * 0.45)
    orm = np.stack([ao_np, rgh_np, met_np], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / f'T_TX800R_{prefix}_ORM_4K.png')

    if has_emissive:
        emi_img = Image.open(RAW_DIR / f'TX800R_{prefix}_Emissive.png').convert('RGB').resize((1024, 1024), Image.LANCZOS)
        emi_img.save(TEX_DIR / f'T_TX800R_{prefix}_Emissive_1K.png')
    print(f'FINALIZED_4K_ATLAS {prefix} -> {TEX_DIR}', flush=True)

# ==============================================================================
# 1) HOUSING ATLAS LASER MARKINGS (PortSide 1.5x/3x/8x + TX-800R + ClampPort 1913-QD!)
# ==============================================================================
h_etch = Image.new('L', (W, H), 0)
h_red  = Image.new('L', (W, H), 0)

# 1A) Port Side Armor (Viewer +X left -> -X right, then horizontal mirror into UV space!)
zp = zones['PortSide']
px0, py0, px1, py1 = uv_rect_px(zp)
pw, ph = px1 - px0, py1 - py0
pe_sub = Image.new('L', (pw, ph), 0)
pr_sub = Image.new('L', (pw, ph), 0)
dpe, dpr = ImageDraw.Draw(pe_sub), ImageDraw.Draw(pr_sub)

def port_px(x_mm, z_mm):
    return ((zp['x1'] - x_mm) / (zp['x1'] - zp['x0']) * pw,
            (zp['z1'] - z_mm) / (zp['z1'] - zp['z0']) * ph)

zc_x, zc_z = -10.0, 40.0
arc_pts = [port_px(zc_x + 12.4*math.cos(math.radians(d)), zc_z + 12.4*math.sin(math.radians(d))) for d in range(12, 160, 2)]
dpe.line(arc_pts, fill=175, width=4)
f_dial = load_font(52)
for deg, label, is_red, (tx_mm, tz_mm) in [
    (155.0, '1.5×', False, (-25.2, 46.8)),
    ( 85.0, '3×',   False, ( -4.2, 50.2)),
    ( 15.0, '8×',   True,  (  4.2, 44.0)),
]:
    a = math.radians(deg)
    r_in = 11.75 if deg == 85.0 else 11.95
    r_out = 12.40 if deg == 85.0 else 14.20
    p0 = port_px(zc_x + r_in*math.cos(a),  zc_z + r_in*math.sin(a))
    p1 = port_px(zc_x + r_out*math.cos(a), zc_z + r_out*math.sin(a))
    (dpr if is_red else dpe).line([p0, p1], fill=250, width=9)
    tx, ty = port_px(tx_mm, tz_mm)
    bb = dpe.textbbox((0, 0), label, font=f_dial)
    (dpr if is_red else dpe).text((tx - (bb[2]-bb[0])*0.5, ty - (bb[3]-bb[1])*0.55), label, fill=250, font=f_dial)

r0 = port_px(3.6, 27.7); r1 = port_px(2.3, 24.6)
dpr.rectangle([min(r0[0],r1[0]), min(r0[1],r1[1]), max(r0[0],r1[0]), max(r0[1],r1[1])], fill=250)
tx0, ty0 = port_px(1.2, 26.8)
dpe.text((tx0, ty0 - 30), 'TX-800R', fill=248, font=load_font(68))
tx1, ty1 = port_px(-13.8, 26.3)
dpe.text((tx1, ty1 - 17), 'LWIR 640×512', fill=205, font=load_font(36))

h_etch.paste(ImageOps.mirror(pe_sub), (px0, py0))
h_red.paste(ImageOps.mirror(pr_sub),  (px0, py0))

# 1B) Port Picatinny Clamp Laser Etch ('TX-800R · 1913-QD' between the twin Torx-20 bolts!)
zcl = zones['ClampPort']
cx0, cy0, cx1, cy1 = uv_rect_px(zcl)
cw, ch = cx1 - cx0, cy1 - cy0
ce_sub = Image.new('L', (cw, ch), 0)
cr_sub = Image.new('L', (cw, ch), 0)
dce, dcr = ImageDraw.Draw(ce_sub), ImageDraw.Draw(cr_sub)
def clamp_px(x_mm, z_mm):
    return ((zcl['x1'] - x_mm) / (zcl['x1'] - zcl['x0']) * cw,
            (zcl['z1'] - z_mm) / (zcl['z1'] - zcl['z0']) * ch)
p_cl = clamp_px(6.8, 2.2)
f_cl = load_font(46)
dce.text((p_cl[0], p_cl[1] - 24), 'TX-800R · 1913-QD', fill=235, font=f_cl)
r_cl0 = clamp_px(8.5, 3.6); r_cl1 = clamp_px(7.6, 0.8)
dcr.rectangle([min(r_cl0[0],r_cl1[0]), min(r_cl0[1],r_cl1[1]), max(r_cl0[0],r_cl1[0]), max(r_cl0[1],r_cl1[1])], fill=245)
h_etch.paste(ImageOps.mirror(ce_sub), (cx0, cy0))
h_red.paste(ImageOps.mirror(cr_sub),  (cx0, cy0))

finalize_atlas('Housing', h_etch, h_red, has_emissive=False)

# ==============================================================================
# 2) CONTROLS ATLAS LASER MARKINGS (Starboard CR123A x2 + QR + Top Titanium Spec Plate!)
# ==============================================================================
c_etch = Image.new('L', (W, H), 0)
c_red  = Image.new('L', (W, H), 0)
c_dark = Image.new('L', (W, H), 0)

# 2A) Starboard Battery Face (Viewer -X left -> +X right, then horizontal mirror into UV space!)
zb = zones['StbdBatt']
bx0, by0, bx1, by1 = uv_rect_px(zb)
bw, bh = bx1 - bx0, by1 - by0
be_sub = Image.new('L', (bw, bh), 0)
dbe = ImageDraw.Draw(be_sub)
def batt_px(x_mm, z_mm):
    return ((x_mm - zb['x0']) / (zb['x1'] - zb['x0']) * bw,
            (zb['z1'] - z_mm) / (zb['z1'] - zb['z0']) * bh)
p_b0 = batt_px(-5.5, 40.8)
dbe.text((p_b0[0], p_b0[1] - 26), 'CR123A ×2 · 6V DC', fill=240, font=load_font(56))
p_b1 = batt_px(-4.5, 31.1)
dbe.text((p_b1[0], p_b1[1] - 22), 'IP68 · 12μm VOX', fill=215, font=load_font(46))

qr0 = batt_px(-10.8, 33.4); qr1 = batt_px(-6.2, 30.2)
qx0, qy0 = min(qr0[0], qr1[0]), min(qr0[1], qr1[1])
qx1, qy1 = max(qr0[0], qr1[0]), max(qr0[1], qr1[1])
side_px = min(qx1 - qx0, qy1 - qy0)
cell = side_px / 10.0
hbytes = hashlib.sha256(b'TX-800R-SN-8041-RED-LWIR').digest()
for gy in range(10):
    for gx in range(10):
        on = (gx == 0 or gy == 9 or (gy == 0 and gx % 2 == 0) or (gx == 9 and gy % 2 == 1)
              or bool((hbytes[(gy * 10 + gx) // 8] >> ((gy * 10 + gx) % 8)) & 1))
        if on:
            dbe.rectangle([qx0 + gx*cell, qy0 + gy*cell, qx0 + (gx+1)*cell - 1, qy0 + (gy+1)*cell - 1], fill=235)
c_etch.paste(ImageOps.mirror(be_sub), (bx0, by0))

# 2B) Top Titanium Spec Plate (Proportionally exact 24.4 x 13.8 mm canvas -> dark laser-annealed on brushed titanium!)
zt = zones['TopDeck']
tx0, ty0, tx1, ty1 = uv_rect_px(zt)
tw_px, th_px = tx1 - tx0, ty1 - ty0
# Physical face is 24.4 mm wide (Y) x 13.8 mm tall (X) -> draw at exact physical aspect (1220 x 690 px) before rotating!
cw_phys, ch_phys = 1220, 690
tmp_e = Image.new('L', (cw_phys, ch_phys), 0)
tmp_r = Image.new('L', (cw_phys, ch_phys), 0)
dte, dtr = ImageDraw.Draw(tmp_e), ImageDraw.Draw(tmp_r)
dte.rectangle([135, 95, cw_phys - 135, ch_phys - 95], outline=215, width=7)
dte.text((175, 130), 'TX-800R', fill=250, font=load_font(128))
dtr.text((710, 145), '1.5·3·8×', fill=250, font=load_font(102))
dte.text((175, 315), 'SN-8041-RED · LWIR 640×512', fill=230, font=load_font(62))
dte.text((175, 425), 'THERMAL WEAPON SIGHT · 12μm', fill=205, font=load_font(52))
rot_e = tmp_e.rotate(90, expand=True).resize((tw_px, th_px), Image.LANCZOS)
rot_r = tmp_r.rotate(90, expand=True).resize((tw_px, th_px), Image.LANCZOS)
c_dark.paste(rot_e, (tx0, ty0), rot_e)
c_red.paste(rot_r,  (tx0, ty0), rot_r)

finalize_atlas('Controls', c_etch, c_red, dark_mask=c_dark, has_emissive=True)
print('TX800R_R3_FINISH_ALL_4K_DONE', flush=True)
