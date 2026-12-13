"""Step 2: Synthesize 4K/2K AAA PBR Textures (Body Titanium/Cobalt/Markings + Handguard 2x2 Twill
Carbon-Fiber & Burnished Wound Copper Coils) + 1K Emissive OLED/Amber-LED/Cyan-Rail Atlas for
A762 Legendary Electromagnetic Accelerator Rail System (A762EMRail_20261209).
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762EMRail_20261209")
V2_TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\A762V2_20261209\Textures")
BAKE_DIR = PROD / "Bake"
TEX_DIR = PROD / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

# Part-ID PBR table (V2.3 unified dark obsidian-titanium & carbon-graphite palette matching V2 concept under UE 5.8 ACES Filmic!)
PID_SPECS = {
    10:  ((31, 35, 41),    0.44, (104, 114, 128), "steel_park",  0.032),  # Deep dark parkerized gunmetal lower receiver
    15:  ((39, 44, 51),    0.37, (126, 138, 152), "steel_brush", 0.040),  # Satin CNC dark titanium-graphite armor shell
    20:  ((28, 32, 38),    0.46, (94, 104, 118),  "anodized",    0.024),  # Hard-anodized obsidian Picatinny rail
    30:  ((104, 114, 126), 0.25, (186, 198, 210), "steel_brush", 0.048),  # Machined bolt carrier steel
    40:  ((35, 39, 46),    0.38, (112, 122, 134), "steel_park",  0.028),  # Selector / Trigger / MagCatch
    45:  ((32, 36, 42),    0.34, (110, 120, 132), "steel_park",  0.022),  # Aerospace hex fasteners & QD bezels
    50:  ((36, 40, 46),    0.44, (102, 112, 124), "steel_park",  0.026),  # Barrel core
    55:  ((47, 53, 62),    0.33, (140, 152, 166), "steel_brush", 0.038),  # Satin titanium clamps, bezels, rod sleeves
    60:  ((34, 38, 45),    0.40, (110, 120, 132), "steel_park",  0.024),  # Sight bases & gas block
    70:  ((6, 7, 10),      0.92, (12, 14, 18),    "cavity",      0.006),  # Deep jet-black louver & port interior cavity!
    85:  ((26, 30, 35),    0.58, (58, 64, 74),    "anodized",    0.022),  # Matte rail panels
    180: ((24, 28, 33),    0.39, (76, 84, 96),    "carbon_2x2",  0.056),  # Deep rich 2x2 Twill Matte Carbon-Fiber Shroud!
    185: ((24, 108, 172),  0.27, (108, 192, 240), "anodized",    0.034),  # Rich Anodized Cobalt-Blue Titanium Charging Handle!
    190: ((188, 100, 46),  0.26, (242, 170, 110), "copper_coil", 0.052),  # Burnished Wound Bare-Copper Induction Coils!
}


def load_rgb8(path: Path):
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0


def value_noise_2d(u, v, seed=1):
    iu = np.floor(u).astype(np.int32)
    iv = np.floor(v).astype(np.int32)
    fu = u - iu
    fv = v - iv
    su = fu * fu * (3.0 - 2.0 * fu)
    sv = fv * fv * (3.0 - 2.0 * fv)

    def h(x, y):
        x64 = x.astype(np.int64)
        y64 = y.astype(np.int64)
        n = (x64 * 374761393 + y64 * 668265263 + int(seed) * 1442695041) & 0x7FFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0x7FFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF).astype(np.float32) / 65535.0

    n00 = h(iu, iv)
    n10 = h(iu + 1, iv)
    n01 = h(iu, iv + 1)
    n11 = h(iu + 1, iv + 1)
    return (n00 * (1 - su) + n10 * su) * (1 - sv) + (n01 * (1 - su) + n11 * su) * sv


def fbm_3d(wx, wy, wz, freq=40.0, seed=7):
    a = value_noise_2d(wx * freq + wz * 0.37 * freq, wy * freq, seed)
    b = value_noise_2d(wy * freq * 2.1, wz * freq * 2.1 + wx * 0.41 * freq, seed + 19)
    c = value_noise_2d(wx * freq * 4.3, wz * freq * 4.3 + wy * 0.29 * freq, seed + 53)
    return 0.54 * a + 0.30 * b + 0.16 * c


def compute_tangent_normal_from_height(h_map, strength=0.80):
    gx = (np.roll(h_map, -1, axis=1) - np.roll(h_map, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h_map, -1, axis=0) - np.roll(h_map, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = gy  # DirectX -Y green convention!
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)


def load_font(size):
    for fp in (r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def build_receiver_decals():
    # Crisp 6P68 7.62x39 & S / 1 / 30 selector markings positioned strictly on flat lower receiver panels!
    w, h = 1024, 384
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    f_big = load_font(62)
    f_med = load_font(42)
    dr.text((70, 56), "S", font=f_big, fill=(235, 240, 246, 255))
    dr.text((66, 142), "1", font=f_big, fill=(224, 52, 42, 255))
    dr.text((52, 222), "30", font=f_big, fill=(224, 52, 42, 255))
    dr.text((610, 150), "6\u041f68  7.62x39", font=f_med, fill=(215, 228, 240, 238))
    return np.asarray(im, dtype=np.float32) / 255.0


def build_rail_numbers():
    w, h = 2048, 128
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    f = load_font(34)
    for k in range(2, 48, 2):
        u = (k - 1) / 48.0
        px = int(u * (w - 90)) + 25
        dr.text((px, 44), f"T{k:02d}", font=f, fill=(220, 230, 240, 225))
    return np.asarray(im, dtype=np.float32) / 255.0


DECAL_REC = build_receiver_decals()
DECAL_RAIL = build_rail_numbers()


def sample_decal(decal, u, v, valid_mask):
    dh, dw, _ = decal.shape
    inb = valid_mask & (u >= 0.0) & (u <= 1.0) & (v >= 0.0) & (v <= 1.0)
    px = np.clip((u * (dw - 1)).astype(np.int32), 0, dw - 1)
    py = np.clip((v * (dh - 1)).astype(np.int32), 0, dh - 1)
    out = np.zeros(u.shape + (4,), dtype=np.float32)
    out[inb] = decal[py[inb], px[inb]]
    return out


def synthesize_slot(slot_name, res):
    print(f"SYNTHESIZING EM-RAIL PBR: {slot_name} ({res}x{res})...", flush=True)
    pos = np.load(BAKE_DIR / f"{slot_name}_pos.npy")
    nrm = load_rgb8(BAKE_DIR / f"{slot_name}_nrm.png") * 2.0 - 1.0
    pid_raw = load_rgb8(BAKE_DIR / f"{slot_name}_pid.png")[..., 0]
    aoe = load_rgb8(BAKE_DIR / f"{slot_name}_aoedge.png")

    wx, wy, wz = pos[..., 0], pos[..., 1], pos[..., 2]
    wnx, wny, wnz = nrm[..., 0], nrm[..., 1], nrm[..., 2]
    ao = np.clip(aoe[..., 0], 0.10, 1.0)
    edge = np.clip(aoe[..., 1], 0.0, 1.0)
    cavity = np.clip(1.0 - ao, 0.0, 1.0)

    # Quantize part IDs cleanly
    pid_i = np.rint(pid_raw * 255.0).astype(np.int32)
    known = np.array(sorted(PID_SPECS.keys()), dtype=np.int32)
    pid = known[np.argmin(np.abs(pid_i[..., None] - known[None, None, :]), axis=-1)]

    bc = np.zeros((res, res, 3), dtype=np.float32)
    rough = np.full((res, res), 0.45, dtype=np.float32)
    height = np.zeros((res, res), dtype=np.float32)

    # World-space micro patterns (use pure wz for satin brushing — NEVER wx+wz, which creates diagonal zebra stripes on tapered flanks!)
    n_macro = fbm_3d(wx, wy, wz, 22.0, seed=11) - 0.5
    n_fine  = fbm_3d(wx, wy, wz, 160.0, seed=31) - 0.5
    brush_y = value_noise_2d(wy * 42.0, wz * 520.0, seed=71) - 0.5

    # Procedural crisp 2x2 Twill Woven Carbon Fiber (exact 45-deg diagonal weave!)
    # Mapped cleanly along barrel Y & vertical Z+X wrap
    s_u = wy * 480.0
    s_v = (wz + np.abs(wx) * 0.85) * 480.0
    iu = np.floor(s_u).astype(np.int32)
    iv = np.floor(s_v).astype(np.int32)
    fu = s_u - iu
    fv = s_v - iv
    # 2x2 twill pattern: ((iu + iv) % 4) < 2 -> warp strand; else weft strand!
    twill = (((iu + iv) & 3) < 2).astype(np.float32)
    # Strand dome height & crisp specular sheen alternation!
    dome_u = np.sin(np.clip(fu, 0.0, 1.0) * math.pi)
    dome_v = np.sin(np.clip(fv, 0.0, 1.0) * math.pi)
    carbon_h = twill * dome_u + (1.0 - twill) * dome_v
    carbon_sheen = (twill - 0.5) * 0.24 + (carbon_h - 0.5) * 0.16

    # Wound Copper Coil fine strand texture (tight parallel wire ridges along each torus!)
    coil_h = np.sin((wy * 2800.0 + wz * 420.0)) * 0.5 + 0.5

    for k, (rgb, r_base, edge_rgb, mode, amp) in PID_SPECS.items():
        m = (pid == k)
        if not np.any(m):
            continue
        col = np.array(rgb, dtype=np.float32) / 255.0
        ecol = np.array(edge_rgb, dtype=np.float32) / 255.0

        if mode == "carbon_2x2":
            # Deep rich matte 2x2 twill carbon weave with crisp specular weave contrast!
            c_loc = col[None, None, :] * (1.0 + carbon_sheen[..., None] * 0.85 + n_macro[..., None] * 0.06)
            r_loc = r_base - (twill - 0.5) * 0.11 + (1.0 - carbon_h) * 0.08 + n_macro * 0.03
            h_loc = carbon_h * 0.95
        elif mode == "copper_coil":
            # Rich burnished metallic copper solenoid windings with subtle heat patina in crevices!
            patina = np.clip(cavity * 0.65, 0.0, 0.5)
            c_loc = col[None, None, :] * (1.0 - patina[..., None] * 0.35 + (coil_h[..., None] - 0.5) * 0.16 + n_macro[..., None] * 0.06)
            r_loc = r_base + patina * 0.20 + (1.0 - coil_h) * 0.07
            h_loc = coil_h * 0.85
        elif mode == "steel_brush":
            # Silky bead-blasted aerospace satin titanium (subtle micro-grain, ZERO zebra normal streaks on tapered CNC lofts!)
            c_loc = col[None, None, :] * (1.0 + brush_y[..., None] * 0.035 + n_fine[..., None] * 0.055 + n_macro[..., None] * 0.05)
            r_loc = r_base + brush_y * 0.020 + n_fine * 0.035 + n_macro * 0.035
            h_loc = brush_y * 0.08 + n_fine * 0.22
        elif mode == "steel_park":
            c_loc = col[None, None, :] * (1.0 + n_fine[..., None] * 0.08 + n_macro[..., None] * 0.05)
            r_loc = r_base + n_fine * 0.05 + n_macro * 0.04
            h_loc = n_fine * 0.45
        else:  # anodized / cavity
            c_loc = col[None, None, :] * (1.0 + n_macro[..., None] * 0.05)
            r_loc = r_base + n_fine * 0.04
            h_loc = n_fine * 0.25

        # Subtle physically plausible bevel highlight (NO chalky white painted outlines!) & seated AO crevice darkening
        ew = np.clip(edge * 0.22, 0.0, 0.30)[..., None]
        c_loc = c_loc * (1.0 - ew) + ecol[None, None, :] * ew
        c_loc *= (0.76 + 0.24 * ao[..., None])
        r_loc = np.clip(r_loc - edge * 0.06 + cavity * 0.10, 0.14, 0.94)

        bc[m] = c_loc[m]
        rough[m] = r_loc[m]
        height[m] = h_loc[m]

    if slot_name == "Body":
        # Laser markings strictly on flat right lower-receiver steel face (zero bevel/step overlap!)
        right_rec = (pid == 10) & (wnx < -0.75) & (wz < 0.044)
        u_r = (0.060 - wy) / 0.238
        v_r = (0.046 - wz) / 0.032
        dec_r = sample_decal(DECAL_REC, u_r, v_r, right_rec)
        a_r = dec_r[..., 3:4] * 0.90
        bc = bc * (1.0 - a_r) + dec_r[..., :3] * a_r
        rough = rough * (1.0 - a_r[..., 0] * 0.25) + 0.30 * (a_r[..., 0] * 0.25)

        # Crisp white T02..T46 numbers along continuous top Picatinny rail!
        rail_top = (pid == 20) & (wnz > 0.72) & (wz > 0.0975)
        u_t = (0.035 - wy) / 0.502
        v_t = (wx - (0.00056 - 0.010)) / 0.020
        dec_t = sample_decal(DECAL_RAIL, u_t, v_t, rail_top)
        a_t = dec_t[..., 3:4] * 0.80
        bc = bc * (1.0 - a_t) + dec_t[..., :3] * a_t

    nrm_out = compute_tangent_normal_from_height(height, strength=0.85 if slot_name == "Handguard" else 0.72)
    mask_rgba = np.stack([np.clip(edge, 0, 1), np.clip(cavity, 0, 1), np.clip(ao, 0, 1), np.clip(1.0 - cavity, 0, 1)], axis=-1)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"T_A762EM_{slot_name}_BC.png")
    Image.fromarray(np.clip(rough * 255.0, 12, 250).astype(np.uint8), "L").save(TEX_DIR / f"T_A762EM_{slot_name}_R.png")
    Image.fromarray(np.clip(nrm_out * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"T_A762EM_{slot_name}_N.png")
    Image.fromarray(np.clip(mask_rgba * 255.0, 0, 255).astype(np.uint8), "RGBA").save(TEX_DIR / f"T_A762EM_{slot_name}_Mask.png")
    print(f"SAVED_EM_TEX_QUAD: T_A762EM_{slot_name}_{{BC,R,N,Mask}}.png", flush=True)


def synthesize_emissive_atlas():
    """Synthesize crisp 1024x1024 Emissive Color + PulseMask texture:
       - Left half [0..512]: Razor-sharp Cyan OLED Telemetry Screen (charge bars + live waveform + 6P68-EM 4.2kV!)
       - Top-right [512..1024, 0..512]: Electric Cyan Lorentz Rails & Embedded Energy Seams
       - Bot-right [512..1024, 512..1024]: Warm Amber Capacitor Charge LEDs
    """
    S = 1024
    col_im = Image.new("RGB", (S, S), (4, 18, 28))
    dr = ImageDraw.Draw(col_im)

    # 1) Top-right (UV V in [0.5..1.0] -> image Y in [0..512] after V flip!): Electric Cyan Lorentz Rail Core!
    # Wait: in export_ue_bin, uv_v_ue = 1.0 - uv_v_blender!
    # So Blender V=0.75 (Cyan Rail) -> UE V=0.25 -> Image Y = 0.25 * 1024 = 256 (TOP-RIGHT)!
    # Blender V=0.25 (Amber LED) -> UE V=0.75 -> Image Y = 0.75 * 1024 = 768 (BOTTOM-RIGHT)!
    # Top-Right Sapphire-Cyan Lorentz Rail gradient (rich electric sapphire aura + hot cyan-white plasma filament!)
    dr.rectangle([512, 0, 1024, 512], fill=(12, 132, 255))
    for i in range(0, 512, 16):
        dr.line([(512 + i, 0), (512 + i, 512)], fill=(38, 188, 255), width=3)
    dr.rectangle([512, 196, 1024, 316], fill=(92, 224, 255))  # saturated cyan inner core
    dr.rectangle([512, 232, 1024, 280], fill=(176, 244, 255))  # razor-hot plasma filament center

    # Bottom-Right Warm Amber Capacitor Charge LEDs (V_ue = 0.75 -> Y = 768)
    dr.rectangle([512, 512, 1024, 1024], fill=(255, 138, 28))
    dr.ellipse([640, 640, 896, 896], fill=(255, 198, 92))

    # Left Half [0..512, 0..1024]: Ultra-Crisp Cyan OLED Telemetry Screen (Blender U 0.04..0.46, V 0.15..0.85 -> UE Y 154..870!)
    x0, y0, x1, y1 = 42, 154, 470, 870
    dr.rectangle([x0, y0, x1, y1], fill=(5, 24, 36), outline=(55, 210, 255), width=4)
    # Subtle tech grid lines
    for gx in range(x0 + 24, x1, 36):
        dr.line([(gx, y0 + 8), (gx, y1 - 8)], fill=(12, 54, 74), width=1)
    for gy in range(y0 + 24, y1, 36):
        dr.line([(x0 + 8, gy), (x1 - 8, gy)], fill=(12, 54, 74), width=1)

    f_hdr = load_font(34)
    f_sub = load_font(24)
    dr.text((x0 + 22, y0 + 26), "6\u041f68-EM  RAIL", font=f_hdr, fill=(140, 242, 255))
    dr.text((x0 + 22, y0 + 76), "CAP 4.20kV   RDY", font=f_sub, fill=(72, 216, 255))
    dr.line([(x0 + 18, y0 + 116), (x1 - 18, y0 + 116)], fill=(45, 195, 245), width=2)

    # Live voltage waveform oscilloscope trace (middle band)
    pts = []
    for i in range(44):
        px = x0 + 22 + int(i * (x1 - x0 - 44) / 43.0)
        wave = math.sin(i * 0.55) * 32.0 + math.sin(i * 1.9) * 18.0 * (1.0 if 14 <= i <= 28 else 0.25)
        py = int((y0 + 280) - wave)
        pts.append((px, py))
    dr.line(pts, fill=(130, 246, 255), width=5)

    # Ascending 7-bar electromagnetic charge gauge (bottom band — iconic from concept!)
    dr.line([(x0 + 18, y0 + 410), (x1 - 18, y0 + 410)], fill=(35, 165, 215), width=2)
    dr.text((x0 + 22, y0 + 428), "FLUX CHARGE 100%", font=f_sub, fill=(100, 232, 255))
    bar_base_y = y1 - 36
    for b in range(7):
        bx0 = x0 + 26 + b * 54
        bh = 54 + b * 28
        col = (60, 224, 255) if b < 5 else (165, 248, 255)
        dr.rectangle([bx0, bar_base_y - bh, bx0 + 40, bar_base_y], fill=col)

    # Pulse mask: R = animated pulse weight (1.0 on cyan rails/seams, 0.12 subtle flicker on OLED, 0.25 on amber LEDs)
    mask_im = Image.new("L", (S, S), 32)
    mdr = ImageDraw.Draw(mask_im)
    mdr.rectangle([512, 0, 1024, 512], fill=255)      # Full dynamic Lorentz pulse on cyan rails!
    mdr.rectangle([512, 512, 1024, 1024], fill=72)    # Gentle breathing on amber LEDs
    mdr.rectangle([0, 0, 512, 1024], fill=28)         # Steady ultra-readable OLED telemetry!

    col_im.save(TEX_DIR / "T_A762EM_Emissive_RGB.png")
    mask_im.save(TEX_DIR / "T_A762EM_Emissive_PulseMask.png")
    print("SAVED_EM_EMISSIVE_ATLAS: T_A762EM_Emissive_{RGB,PulseMask}.png", flush=True)


def synthesize_unified_factory_bc():
    """V2.3 Whole-Rifle Material Unification:
    Remap the 5 reused V2.0 factory BC textures (Grip, Stock Metal/Rubber, Waffle Magazine, Flash Hider)
    into the EXACT cool dark obsidian-titanium / carbon-graphite palette of A762 EM-Rail while preserving
    100% of their original micro-variation, waffle ribs, stippling, and edge wear (1024px streaming BC)!
    Standard factory MI_A762V2_* and SK_A762_Manny remain 100% untouched.
    """
    # (short_name, target_cool_rgb_at_mean, contrast_gain)
    specs = [
        ("FactoryRearGrip",     (18.5, 21.0, 25.0), 1.15),  # Deep obsidian matte graphite polymer matching receiver
        ("FactoryStock_Metal",  (26.0, 29.5, 35.0), 1.12),  # Matches EM-Rail dark titanium receiver & rod sleeves!
        ("FactoryStock_Rubber", (14.5, 16.5, 20.0), 1.08),  # Deep matte dark charcoal tactical rubber buttpad!
        ("Magazine",            (24.0, 27.5, 32.5), 1.22),  # Deep dark graphite waffle polymer (crisp rib contrast!)
        ("Flash_Hider",         (28.0, 32.0, 38.0), 1.12),  # Dark nitride gunmetal matching EM barrel/front sight
    ]
    for short, tgt_rgb, c_gain in specs:
        src_p = V2_TEX_DIR / f"T_A762V2_{short}_BC.png"
        if not src_p.exists():
            raise FileNotFoundError(f"Missing V2 source BC: {src_p}")
        im = Image.open(src_p).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
        arr = np.asarray(im, dtype=np.float32)
        # Preserve luminance detail (stippling, waffle AO, edge highlights) cleanly while neutralizing warm cast!
        lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
        mean_l = max(1.0, float(lum.mean()))
        rel = np.clip(1.0 + (lum / mean_l - 1.0) * c_gain, 0.45, 1.45)
        tgt = np.array(tgt_rgb, dtype=np.float32)[None, None, :]
        out = np.clip(tgt * rel[..., None], 6.0, 96.0).astype(np.uint8)
        out_p = TEX_DIR / f"T_A762EM_{short}_BC.png"
        Image.fromarray(out, "RGB").save(out_p)
        print(f"SAVED_UNIFIED_BC: {out_p.name} (mean_rgb=({out[...,0].mean():.1f},{out[...,1].mean():.1f},{out[...,2].mean():.1f}))", flush=True)


def main():
    synthesize_slot("Body", 4096)
    synthesize_slot("Handguard", 2048)
    synthesize_emissive_atlas()
    synthesize_unified_factory_bc()
    print("A762_EM_TEXTURES_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
