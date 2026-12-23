"""ZM-762S 止鸣 — Dual-Resolution 4K Body + 2K Jewelry Final PBR Finisher & Laser-Engraving Painter.

Inputs : D:\FPS3D\FPSGAME\Work\SniperZhiming_20261223\Model_R1\RawBakes\ZM762S_{Body,Jewelry}_*.png
Outputs: F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperZhiming_20261223\Model_R1\Textures\
  - T_ZM762S_Body_BaseColor_4K.png  (4096x4096 sRGB — Matte Obsidian DLC + Gunmetal + Guilloche + Crisp 4K Laser Engravings)
  - T_ZM762S_Body_ORM_4K.png        (4096x4096 Linear — R=AO, G=Roughness, B=Metallic)
  - T_ZM762S_Body_NormalDX_4K.png   (4096x4096 Linear DirectX -Y — OptiX Baked Normal + Micro Bead-Blast + Guilloche + Etch)
  - T_ZM762S_Jewelry_BaseColor_2K.png (2048x2048 sRGB — Champagne Gold + Rose Bronze + Satin Platinum-Ti)
  - T_ZM762S_Jewelry_ORM_2K.png       (2048x2048 Linear — R=AO, G=Roughness, B=Metallic)
  - T_ZM762S_Jewelry_NormalDX_2K.png  (2048x2048 Linear DirectX -Y — Baked Normal + Directional Brushed Grain)
"""
from pathlib import Path
import time
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

t0 = time.time()
RAW_DIR = Path(r'D:\FPS3D\FPSGAME\Work\SniperZhiming_20261223\Model_R1\RawBakes')
OUT_DIR = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperZhiming_20261223\Model_R1\Textures')
OUT_DIR.mkdir(parents=True, exist_ok=True)

def load_rgb_f(path):
    return np.asarray(Image.open(path).convert('RGB'), dtype=np.float32) / 255.0

def load_gray_f(path):
    return np.asarray(Image.open(path).convert('L'), dtype=np.float32) / 255.0

def load_font(size):
    for p in ('C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/consolab.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def add_height_to_normal_dx(nrm_rgb, height_f, strength=0.35):
    """RNM-style tangent-space height-field Sobel perturbation into DirectX (-Y) normal map."""
    h = height_f.astype(np.float32)
    gx = np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)
    gy = np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)
    nx = nrm_rgb[:, :, 0] * 2.0 - 1.0
    ny = nrm_rgb[:, :, 1] * 2.0 - 1.0
    nz = np.maximum(0.05, nrm_rgb[:, :, 2] * 2.0 - 1.0)
    # DirectX normal: +X right, -Y down in image UV (image row increases downward -> +gy aligns with -V)
    nx2 = nx - gx * strength
    ny2 = ny - gy * strength
    nz2 = nz
    inv = 1.0 / np.sqrt(nx2*nx2 + ny2*ny2 + nz2*nz2 + 1e-8)
    out = np.stack([nx2*inv*0.5+0.5, ny2*inv*0.5+0.5, nz2*inv*0.5+0.5], axis=-1)
    return np.clip(out, 0.0, 1.0)

def paint_body_4k():
    print('[FINISH] Processing 4K ZM762S_Body PBR set...', flush=True)
    H = W = 4096
    bc  = load_rgb_f(RAW_DIR / 'ZM762S_Body_BaseColor.png')
    ao  = load_gray_f(RAW_DIR / 'ZM762S_Body_AO.png')
    rgh = load_gray_f(RAW_DIR / 'ZM762S_Body_Roughness.png')
    met = load_gray_f(RAW_DIR / 'ZM762S_Body_Metallic.png')
    nrm = load_rgb_f(RAW_DIR / 'ZM762S_Body_NormalDX.png')

    # Clean AO contrast boost (preserves rich CNC recess depth in UE5!)
    ao = np.clip(np.power(np.clip(ao, 0.0, 1.0), 1.15) * 0.92 + 0.08, 0.14, 1.0)

    # Subtle isotropic micro bead-blast height field (adds physical Cerakote/DLC ceramic grain at macro!)
    rng = np.random.default_rng(76201)
    grain_lo = rng.normal(0.0, 1.0, (H // 2, W // 2)).astype(np.float32)
    grain_lo = np.repeat(np.repeat(grain_lo, 2, axis=0), 2, axis=1)
    grain_hi = rng.normal(0.0, 0.55, (H, W)).astype(np.float32)
    micro_h = (grain_lo * 0.55 + grain_hi * 0.45) * 0.14

    # Swiss watch micro-guilloche wave striations on Tile C (u=[0.60..0.99], v=[0.26..0.50] -> PIL y=[0.50..0.74]*H)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u_arr = xx / W
    v_arr = 1.0 - yy / H  # Blender V=0 at bottom, V=1 at top!
    mask_tile_c = (u_arr >= 0.602) & (u_arr <= 0.988) & (v_arr >= 0.258) & (v_arr <= 0.502)
    # Fine diagonal wave engine-turning pattern (crisp high-frequency watchmaking dial texture!)
    guilloche_wave = 0.5 + 0.5 * np.sin((u_arr * 620.0 + np.sin(v_arr * 95.0) * 1.4) * np.pi)
    micro_h = np.where(mask_tile_c, micro_h * 0.4 + guilloche_wave * 0.35, micro_h)
    rgh = np.where(mask_tile_c, np.clip(rgh + (guilloche_wave - 0.5) * 0.08, 0.32, 0.78), rgh)

    # Fine lathe turning micro-grooves along Tile B (wide bands / nose / QD mount)
    mask_tile_b = (u_arr >= 0.008) & (u_arr <= 0.585) & (v_arr >= 0.258) & (v_arr <= 0.502)
    lathe_rings = 0.5 + 0.5 * np.sin(u_arr * 1400.0 * np.pi)
    micro_h = np.where(mask_tile_b, micro_h * 0.7 + lathe_rings * 0.12, micro_h)

    # ------------------------------------------------------------------
    # CRISP 4K LASER NOMENCLATURE ON TILE A (CentralObsidianTube)
    # Tile A cylindrical map: u = 0.01 + 0.98 * (x - 61.5)/147.0
    #                         v = 0.52 + 0.47 * t_ang, where t_ang = ((atan2(z,y) + pi/2) % tau)/tau
    # Exact angles on cylinder:
    #   6 o'clock (-Z): t=0.00 / 1.00 | +Y Starboard: t=0.25 | 12 o'clock (+Z): t=0.50 | -Y Port: t=0.75
    #   Upper-Port Shoulder (+54 deg above -Y -> atan2 = +126 deg): t = (126+90)/360 = 0.600 -> v = 0.52 + 0.47*0.600 = 0.802!
    #     NOTE: Looking at -Y Port from outside, +X is RIGHT (+u) and +Z is UP (t decreases 0.75->0.50 => v DECREASES upward => PIL y INCREASES upward!! So text on Port is flipped vertically in PIL? Let's verify exact math!)
    #   Let's verify exact screen orientation of (u, v) on BOTH shoulders:
    #     - On -Y Port (t around 0.60..0.75):
    #         Viewer looks from -Y toward +Y with +Z up:
    #         Viewer RIGHT = +X -> u INCREASES left-to-right!
    #         Viewer UP    = +Z -> angle goes 180° -> 90° -> t DECREASES (0.75 -> 0.50) -> v DECREASES -> PIL y = (1-v)*H INCREASES going UP!
    #         So in PIL image coords (y grows DOWN), viewer UP is +y! Thus we draw text onto a temp canvas and FLIP VERTICALLY (Image.FLIP_TOP_BOTTOM) before pasting onto Port!
    #     - On +Y Starboard (t around 0.25..0.40, +54 deg above +Y -> atan2 = +54 deg -> t = (54+90)/360 = 0.400 -> v = 0.52 + 0.47*0.400 = 0.708):
    #         Viewer looks from +Y toward -Y with +Z up:
    #         Viewer RIGHT = -X -> u DECREASES left-to-right!
    #         Viewer UP    = +Z -> angle goes 0° -> 90° -> t INCREASES (0.25 -> 0.50) -> v INCREASES -> PIL y = (1-v)*H DECREASES going UP (standard PIL up)!
    #         So we FLIP HORIZONTALLY (Image.FLIP_LEFT_RIGHT) before pasting onto Starboard!
    # ------------------------------------------------------------------
    etch_mask = Image.new('L', (W, H), 0)

    def stamp_laser_block(u_center, v_center, flip_x=False, flip_y=False):
        cw, ch = 960, 260
        tmp = Image.new('L', (cw, ch), 0)
        dr = ImageDraw.Draw(tmp)
        f_big = load_font(62)
        f_sub = load_font(34)
        # Clean industrial slash + model code (ZERO Chinese characters!)
        for k in range(3):
            x0 = 185 + k * 24
            dr.polygon([(x0, 96), (x0 + 14, 96), (x0 + 34, 42), (x0 + 20, 42)], fill=235)
        dr.text((285, 36), 'ZM-762S', fill=245, font=f_big)
        dr.text((195, 114), '7.62 / .308 WIN  ·  TI-6AL-4V', fill=195, font=f_sub)
        dr.text((258, 160), 'ACOUSTIC DAMPENER · SN-0419', fill=150, font=load_font(26))
        if flip_x:
            tmp = tmp.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if flip_y:
            tmp = tmp.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        px = int(round(u_center * W - cw * 0.5))
        py = int(round((1.0 - v_center) * H - ch * 0.5))
        etch_mask.paste(tmp, (px, py), tmp)

    # Center X = 135 mm -> u = 0.01 + 0.98 * (135.0 - 61.5) / 147.0 = 0.500
    stamp_laser_block(u_center=0.500, v_center=0.808, flip_x=False, flip_y=True)   # Port (-Y) upper chamfer (+51 deg)
    stamp_laser_block(u_center=0.500, v_center=0.702, flip_x=True,  flip_y=False)  # Starboard (+Y) upper chamfer (+51 deg)

    em = np.asarray(etch_mask, dtype=np.float32) / 255.0
    # Subtle warm muted titanium-gold laser etch color (sRGB ~ 0.64, 0.61, 0.54)
    etch_col = np.array([0.66, 0.63, 0.55], dtype=np.float32)[None, None, :]
    bc = bc * (1.0 - em[:, :, None] * 0.85) + etch_col * (em[:, :, None] * 0.85)
    rgh = rgh * (1.0 - em * 0.5) + 0.44 * (em * 0.5)
    met = met * (1.0 - em * 0.4) + 0.55 * (em * 0.4)
    micro_h = micro_h - em * 0.28  # etched slightly recessed!

    # Apply combined micro-height detail into DirectX normal map
    nrm_final = add_height_to_normal_dx(nrm, micro_h, strength=0.32)

    # Save 4K Body maps
    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), 'RGB').save(OUT_DIR / 'T_ZM762S_Body_BaseColor_4K.png')
    orm = np.stack([ao, np.clip(rgh, 0.06, 0.96), np.clip(met, 0.0, 1.0)], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), 'RGB').save(OUT_DIR / 'T_ZM762S_Body_ORM_4K.png')
    Image.fromarray(np.clip(nrm_final * 255.0, 0, 255).astype(np.uint8), 'RGB').save(OUT_DIR / 'T_ZM762S_Body_NormalDX_4K.png')

    valid = (ao < 0.999) | (bc.mean(axis=2) > 0.02)
    print(f'  [4K BODY STATS] MeanLum={bc[valid].mean():.3f} ValidRgh={rgh[valid].mean():.3f} ValidMet={met[valid].mean():.3f} MeanAO={ao[valid].mean():.3f}', flush=True)

def paint_jewelry_2k():
    print('[FINISH] Processing 2K ZM762S_Jewelry PBR set...', flush=True)
    H = W = 2048
    bc  = load_rgb_f(RAW_DIR / 'ZM762S_Jewelry_BaseColor.png')
    ao  = load_gray_f(RAW_DIR / 'ZM762S_Jewelry_AO.png')
    rgh = load_gray_f(RAW_DIR / 'ZM762S_Jewelry_Roughness.png')
    met = load_gray_f(RAW_DIR / 'ZM762S_Jewelry_Metallic.png')
    nrm = load_rgb_f(RAW_DIR / 'ZM762S_Jewelry_NormalDX.png')

    # Rich jewelry crevice AO contrast
    ao = np.clip(np.power(np.clip(ao, 0.0, 1.0), 1.18) * 0.90 + 0.10, 0.16, 1.0)

    # Ultra-fine directional brushed satin grain (Swiss watchmaking brushed gold/platinum finish!)
    rng = np.random.default_rng(76202)
    streaks = rng.normal(0.0, 1.0, (H, W // 16)).astype(np.float32)
    streaks_im = Image.fromarray(np.clip(streaks * 45.0 + 128.0, 0, 255).astype(np.uint8), 'L').resize((W, H), Image.Resampling.BILINEAR)
    brushed = (np.asarray(streaks_im, dtype=np.float32) / 255.0 - 0.5) * 0.22
    rgh = np.clip(rgh + brushed * 0.14, 0.16, 0.48)
    nrm_final = add_height_to_normal_dx(nrm, brushed, strength=0.18)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), 'RGB').save(OUT_DIR / 'T_ZM762S_Jewelry_BaseColor_2K.png')
    orm = np.stack([ao, rgh, np.clip(met, 0.0, 1.0)], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), 'RGB').save(OUT_DIR / 'T_ZM762S_Jewelry_ORM_2K.png')
    Image.fromarray(np.clip(nrm_final * 255.0, 0, 255).astype(np.uint8), 'RGB').save(OUT_DIR / 'T_ZM762S_Jewelry_NormalDX_2K.png')

    valid = (met > 0.5)
    print(f'  [2K JEWELRY STATS] MeanLum={bc[valid].mean():.3f} ValidRgh={rgh[valid].mean():.3f} ValidMet={met[valid].mean():.3f} MeanAO={ao[valid].mean():.3f}', flush=True)

if __name__ == '__main__':
    paint_body_4k()
    paint_jewelry_2k()
    print(f'ZM762S_4K_2K_PBR_FINISH_DONE elapsed={time.time() - t0:.1f}s', flush=True)
