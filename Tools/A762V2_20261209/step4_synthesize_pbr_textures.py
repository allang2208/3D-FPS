"""Step 4: Synthesize 4K/2K AAA PBR Textures & Razor-Sharp Laser Markings for A762 V2.0.

Reads Cycles-baked UV0 geometric maps from:
  F:/FPSGAMEData/ArtProduction/A762V2_20261209/Bake/*_{pos,nrm,pid,aoedge}.png
Writes streaming-ready PBR texture quads per slot (BC, R, N, Mask) to:
  F:/FPSGAMEData/ArtProduction/A762V2_20261209/Textures/T_A762V2_<Slot>_{BC,R,N,Mask}.png

All textures align with UE 5.8 M_WeaponSurface (MaskUVChannel=0, SourceColorWeight=1.0,
SourceRoughnessWeight=1.0, SourceRoughnessPivot=0.5, Roughness=0.5) so WeaponWetness
rain film & water beads work automatically with zero C++ or shader graph changes.
"""
import math
import os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762V2_20261209")
BAKE_DIR = PROD / "Bake"
TEX_DIR = PROD / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

SLOTS = [
    ("Body", 4096),
    ("Handguard", 2048),
    ("FactoryRearGrip", 2048),
    ("FactoryStock_Metal", 2048),
    ("FactoryStock_Rubber", 2048),
    ("Magazine", 2048),
    ("Flash_Hider", 1024),
    ("RearSight", 1024),
    ("FrontSight", 1024),
]

# Part-ID table matching step3_author_a762_v2_blender.py
# Final UE 5.8 ACES Filmic dark charcoal gunmetal calibration (Metallic=0.85 parkerized steel / 0.0 graphite polymer):
# Eliminates flat side-wall silver-gray wash while keeping 1P views & 3/4 views crisp, matching preview & attachments 1:1!
PID_SPECS = {
    # pid: (sRGB_BC_0_255, base_rough, edge_bc_srgb, micro_mode, brush_amp)
    10:  ((56, 60, 67),    0.42, (132, 138, 148), "steel_park",  0.036),  # Receiver deep dark charcoal parkerized steel
    15:  ((64, 68, 76),    0.36, (148, 154, 164), "steel_brush", 0.044),  # Dust cover satin brushed dark gunmetal
    20:  ((48, 52, 58),    0.44, (122, 128, 138), "anodized",    0.026),  # Picatinny dark hard-anodized rail
    30:  ((126, 132, 142), 0.26, (192, 198, 208), "steel_brush", 0.050),  # Bolt carrier gleaming brushed machined steel
    35:  ((84, 89, 98),    0.34, (152, 158, 168), "knurl",       0.028),  # Charging handle knurled steel
    40:  ((60, 64, 71),    0.36, (138, 144, 154), "steel_park",  0.030),  # Selector / Trigger / MagCatch
    45:  ((50, 54, 60),    0.34, (128, 134, 144), "steel_park",  0.024),  # Rivets & axis pins
    50:  ((54, 58, 65),    0.44, (124, 130, 140), "steel_park",  0.028),  # Slender barrel & balanced gas tube
    55:  ((64, 68, 76),    0.36, (142, 148, 158), "lathe",       0.034),  # CNC vertical cooling fins & collar rings
    60:  ((54, 58, 65),    0.38, (132, 138, 148), "steel_park",  0.026),  # Front/Rear sight base
    70:  ((12, 13, 16),    0.88, (20, 22, 26),    "cavity",      0.010),  # Deep dark interior ejection cavity
    80:  ((48, 51, 56),    0.52, (78, 83, 91),    "polymer",     0.028),  # Handguard deep matte charcoal polymer
    85:  ((39, 42, 47),    0.62, (66, 70, 78),    "stipple_hg",  0.036),  # Handguard diamond stipple panel
    90:  ((46, 49, 54),    0.54, (74, 79, 87),    "polymer",     0.028),  # Grip deep matte charcoal polymer
    95:  ((37, 40, 45),    0.63, (64, 68, 75),    "stipple_grip",0.038),  # Grip diamond checkering panel
    98:  ((42, 45, 50),    0.58, (70, 74, 82),    "polymer",     0.026),  # Grip base cap
    110: ((58, 62, 69),    0.36, (136, 142, 152), "steel_brush", 0.032),  # Stock hardened steel rods & collars
    120: ((46, 49, 54),    0.55, (74, 79, 87),    "polymer",     0.026),  # Stock butt frame polymer
    130: ((36, 38, 42),    0.72, (56, 59, 64),    "rubber",      0.030),  # Stock 14-rib matte rubber buttpad
    140: ((48, 51, 56),    0.51, (80, 85, 93),    "polymer",     0.030),  # Waffle 7.62x39 polymer magazine
    145: ((42, 45, 50),    0.55, (72, 76, 84),    "polymer",     0.026),  # Magazine stepped floorplate
    150: ((204, 166, 88),  0.26, (232, 204, 134), "steel_brush", 0.020),  # Top 7.62x39 brass cartridge
    160: ((54, 58, 65),    0.44, (124, 130, 140), "lathe",       0.032),  # Sleek 6P68 cylindrical muzzle compensator
    170: ((34, 37, 42),    0.58, (92, 97, 106),   "steel_park",  0.022),  # Anti-glare matte black manganese-phosphate CNC iron sights
}


def load_rgb16(path: Path):
    """Load 16-bit PNG saved by Blender into float32 [0,1] (H, W, 3)."""
    im = Image.open(path)
    arr = np.array(im)
    if arr.dtype == np.uint16:
        return arr.astype(np.float32) / 65535.0
    return arr.astype(np.float32) / 255.0


def load_rgb8(path: Path):
    return np.array(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0


def hash_noise_3d(x, y, z, scale=100.0):
    """Fast deterministic value noise in world 3D space (zero UV seams!)."""
    sx, sy, sz = x * scale, y * scale, z * scale
    ix, iy, iz = np.floor(sx), np.floor(sy), np.floor(sz)
    fx, fy, fz = sx - ix, sy - iy, sz - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)

    def h(a, b, c):
        v = np.sin(a * 127.1 + b * 311.7 + c * 74.7) * 43758.5453
        return v - np.floor(v)

    n000 = h(ix, iy, iz)
    n100 = h(ix + 1, iy, iz)
    n010 = h(ix, iy + 1, iz)
    n110 = h(ix + 1, iy + 1, iz)
    n001 = h(ix, iy, iz + 1)
    n101 = h(ix + 1, iy, iz + 1)
    n011 = h(ix, iy + 1, iz + 1)
    n111 = h(ix + 1, iy + 1, iz + 1)

    nx00 = n000 * (1 - ux) + n100 * ux
    nx10 = n010 * (1 - ux) + n110 * ux
    nx01 = n001 * (1 - ux) + n101 * ux
    nx11 = n011 * (1 - ux) + n111 * ux
    nxy0 = nx00 * (1 - uy) + nx10 * uy
    nxy1 = nx01 * (1 - uy) + nx11 * uy
    return nxy0 * (1 - uz) + nxy1 * uz


def load_font(size, bold=True):
    for p in (
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
        r"C:\Windows\Fonts\msyhbd.ttc",
    ):
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_receiver_right_decal():
    """Render ultra-crisp 2048x1024 planar decal for RIGHT receiver wall (Y in [-0.15, +0.06], Z in [0.015, 0.060])."""
    W, H = 2048, 512
    im_col = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im_col)

    def yz_to_px(y_m, z_m):
        # Map Y: [-0.150, +0.050] -> [0, W] (left=muzzle, right=stock? Wait: on right side looking at -X, +Y is left, -Y is right!)
        # Actually map Y monotonically: u = (y_m - (-0.150)) / 0.200 -> [0..W], v = (0.060 - z_m) / 0.045 -> [0..H]
        #Wait: looking at RIGHT side of rifle (muzzle on RIGHT, stock on LEFT!), -Y is RIGHT, +Y is LEFT!
        # So to read text left-to-right from stock(+Y) toward muzzle(-Y): u = (+0.050 - y_m) / 0.200!
        u = (0.050 - y_m) / 0.200
        v = (0.060 - z_m) / 0.045
        return int(round(u * W)), int(round(v * H))

    f_st = load_font(56, bold=True)
    f_sel = load_font(62, bold=True)
    f_small = load_font(34, bold=True)

    # 1) Laser-etched "6П68   7.62×39" above magwell (Y in [-0.128, -0.072], Z ~ 0.0295 m)
    # Wait: Arial Bold supports Cyrillic П cleanly! Verify crisp white-silver etched look
    x_m, y_m_px = yz_to_px(-0.072, 0.0325)
    dr.text((x_m, y_m_px), "6П68   7.62x39", fill=(232, 238, 246, 248), font=f_st)

    # 2) Selector markings beside sculpted selector hub (hub at Y=+0.028, Z=+0.0335)
    # Looking at right side: forward (-Y) is to the RIGHT of the hub! Keep cleanly clear of rivet at (Y=+0.004, Z=+0.032)
    xs, ys = yz_to_px(0.0185, 0.0465)
    dr.text((xs, ys), "S", fill=(238, 242, 248, 252), font=f_sel)
    x1, y1 = yz_to_px(0.0135, 0.0385)
    dr.text((x1, y1), "1", fill=(242, 64, 58, 250), font=f_sel)
    x30, y30 = yz_to_px(0.0165, 0.0280)
    dr.text((x30, y30), "30", fill=(242, 64, 58, 250), font=f_sel)

    # Engraved detent notches along selector arc
    for yy, zz in [(0.020, 0.0415), (0.0165, 0.0345), (0.0185, 0.0265)]:
        dx, dy = yz_to_px(yy, zz)
        dr.ellipse([dx - 7, dy - 7, dx + 7, dy + 7], fill=(170, 178, 188, 160))

    # Subtle factory proof diamond + serial behind ejection port
    xp, yp = yz_to_px(0.042, 0.053)
    dr.text((xp, yp), "A762-068", fill=(165, 172, 182, 140), font=f_small)

    return np.array(im_col, dtype=np.float32) / 255.0


def build_rail_numbers_decal():
    """Render crisp white MIL-STD Picatinny slot numbers (T04..T28) for top of rail (Y in [-0.33, +0.035], X in [-0.011, +0.011])."""
    W, H = 2048, 128
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    f = load_font(22, bold=True)
    # Map Y from +0.035 (rear, left) to -0.330 (front, right): u = (0.035 - y) / 0.365
    y_start = -0.3275
    for ti in range(36):
        yc = y_start + ti * 0.0100
        if yc > 0.032 or ti % 2 != 0:
            continue
        num = 36 - ti
        if num < 2 or num > 34:
            continue
        u = (0.035 - yc) / 0.365
        px = int(u * W) - 18
        dr.text((px, 10), f"T{num:02d}", fill=(200, 206, 214, 185), font=f)
    return np.array(im, dtype=np.float32) / 255.0


def build_mag_decal():
    """Subtle molded triangle mark + '7.62x39' near lower flank of magazine."""
    W, H = 1024, 1024
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    f = load_font(30, bold=True)
    # Right/left lower magazine corner near Y=-0.165, Z=-0.105
    # Map Y in [-0.21, -0.06] -> u, Z in [-0.14, +0.03] -> v
    # Molded factory triangle mark
    cx, cy = 340, 810
    dr.polygon([(cx, cy - 26), (cx - 24, cy + 18), (cx + 24, cy + 18)], outline=(95, 100, 108, 175), width=4)
    dr.line([(cx, cy - 12), (cx, cy + 10)], fill=(95, 100, 108, 175), width=3)
    dr.text((480, 165), "7.62x39", fill=(92, 98, 106, 150), font=f)
    return np.array(im, dtype=np.float32) / 255.0


DECAL_RIGHT = build_receiver_right_decal()
DECAL_RAIL = build_rail_numbers_decal()
DECAL_MAG = build_mag_decal()


def sample_decal(decal, u, v, valid_mask):
    """Sample RGBA decal at normalized (u, v) in [0,1] where valid_mask is True."""
    H, W, _ = decal.shape
    out = np.zeros((*u.shape, 4), dtype=np.float32)
    m = valid_mask & (u >= 0.0) & (u < 1.0) & (v >= 0.0) & (v < 1.0)
    if not np.any(m):
        return out
    ix = np.clip((u[m] * (W - 1)).astype(np.int32), 0, W - 1)
    iy = np.clip((v[m] * (H - 1)).astype(np.int32), 0, H - 1)
    out[m] = decal[iy, ix]
    return out


def compute_tangent_normal_from_height(height, strength=1.0):
    """Convert UV0-space scalar micro-height field directly into crisp DirectX tangent-space normalmap [0,1]."""
    # DirectX normal: +X right (du), +Y down (dv, matching UE DirectX green-down convention!)
    gy, gx = np.gradient(height)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(height)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-10)
    nx *= inv_l
    ny *= inv_l
    nz *= inv_l
    return np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)


def synthesize_slot(slot_name, res):
    print(f"SYNTHESIZING PBR: {slot_name} ({res}x{res})...", flush=True)
    pos_npy = BAKE_DIR / f"{slot_name}_pos.npy"
    if pos_npy.exists():
        pos_raw = np.load(pos_npy).astype(np.float32)
        wx, wy, wz = pos_raw[..., 0], pos_raw[..., 1], pos_raw[..., 2]
    else:
        pos_raw = load_rgb16(BAKE_DIR / f"{slot_name}_pos.png")
        wx = -0.10 + pos_raw[..., 0] * 0.20
        wy = -0.65 + pos_raw[..., 1] * 1.05
        wz = -0.20 + pos_raw[..., 2] * 0.40
    nrm_raw = load_rgb8(BAKE_DIR / f"{slot_name}_nrm.png")
    pid_raw = load_rgb8(BAKE_DIR / f"{slot_name}_pid.png")
    aoe_raw = load_rgb8(BAKE_DIR / f"{slot_name}_aoedge.png")

    # Decode world normal
    wnx = nrm_raw[..., 0] * 2.0 - 1.0
    wny = nrm_raw[..., 1] * 2.0 - 1.0
    wnz = nrm_raw[..., 2] * 2.0 - 1.0

    # Decode Cycles baked Edge (R), Cavity (G), Seated AO (B)
    edge = np.clip(aoe_raw[..., 0], 0.0, 1.0)
    cavity = np.clip(aoe_raw[..., 1], 0.0, 1.0)
    ao = np.clip(aoe_raw[..., 2], 0.0, 1.0)

    # Quantize PartID cleanly (nearest known PID!)
    pid_val = np.rint(pid_raw[..., 0] * 255.0).astype(np.int32)
    known_pids = np.array(sorted(PID_SPECS.keys()), dtype=np.int32)
    # Fast nearest-PID lookup table (0..255)
    lut = np.zeros(256, dtype=np.int32)
    for v in range(256):
        lut[v] = known_pids[np.argmin(np.abs(known_pids - v))]
    pid = lut[np.clip(pid_val, 0, 255)]

    # Base output buffers (sRGB 0..1 for BC, linear 0..1 for R, micro-height for N)
    bc = np.zeros((res, res, 3), dtype=np.float32)
    rough = np.full((res, res), 0.45, dtype=np.float32)
    edge_bc = np.zeros((res, res, 3), dtype=np.float32)
    height = np.zeros((res, res), dtype=np.float32)

    # Precompute multi-scale seamless 3D world noises (zero UV seams!)
    # 1) Fine micro-grain (sub-mm phosphate/polymer grain)
    n_fine = hash_noise_3d(wx, wy, wz, scale=520.0) - 0.5
    # 2) Directional horizontal brushed steel streaks along Y (compressed in X/Z, stretched 14x along Y!)
    n_brush = hash_noise_3d(wx * 1.4, wy * 0.075, wz * 1.4, scale=420.0) - 0.5
    # 3) Subtle macro surface wear / oil variation (~2-4 cm scale)
    n_macro = hash_noise_3d(wx, wy, wz, scale=32.0) - 0.5
    # 4) Lathe radial turning lines (high freq along Y, low around circumference)
    n_lathe = np.sin(wy * 4200.0) * 0.5 + (hash_noise_3d(wx * 0.2, wy * 4.5, wz * 0.2, scale=180.0) - 0.5)

    # Assign per-PID base albedo, roughness, edge tint, and micro-normal height!
    unique_pids = np.unique(pid)
    for p_code in unique_pids:
        mask = (pid == p_code)
        bc_rgb, r0, e_rgb, mode, b_amp = PID_SPECS[int(p_code)]
        bc[mask] = np.array(bc_rgb, dtype=np.float32) / 255.0
        edge_bc[mask] = np.array(e_rgb, dtype=np.float32) / 255.0
        rough[mask] = r0

        if mode == "steel_park":
            # Satin parkerized gunmetal: subtle phosphate grain + gentle longitudinal machining + macro oil depth
            bc[mask] *= (1.0 + (n_macro[mask, None] * 0.10) + (n_brush[mask, None] * 0.05) + (n_fine[mask, None] * 0.03))
            rough[mask] += n_brush[mask] * b_amp + n_fine[mask] * 0.025 + n_macro[mask] * 0.040
            height[mask] = n_brush[mask] * 0.14 + n_fine[mask] * 0.16
        elif mode == "steel_brush":
            # Brushed dust cover & bolt carrier: unmistakable directional machined streaks!
            bc[mask] *= (1.0 + n_brush[mask, None] * 0.12 + n_macro[mask, None] * 0.08)
            rough[mask] += n_brush[mask] * b_amp + n_macro[mask] * 0.030
            height[mask] = n_brush[mask] * 0.30 + n_fine[mask] * 0.08
        elif mode == "anodized":
            bc[mask] *= (1.0 + n_fine[mask, None] * 0.04 + n_macro[mask, None] * 0.06)
            rough[mask] += n_fine[mask] * 0.03 + n_macro[mask] * 0.025
            height[mask] = n_fine[mask] * 0.18
        elif mode == "lathe":
            bc[mask] *= (1.0 + n_lathe[mask, None] * 0.06 + n_macro[mask, None] * 0.07)
            rough[mask] += n_lathe[mask] * 0.022 + n_macro[mask] * 0.03
            height[mask] = n_lathe[mask] * 0.24
        elif mode == "knurl":
            # Crisp 45-degree CNC diamond knurling on charging handle & windage drum!
            k_a = np.abs(((wy[mask] + wz[mask]) * 950.0) % 1.0 - 0.5) * 2.0
            k_b = np.abs(((wy[mask] - wz[mask]) * 950.0) % 1.0 - 0.5) * 2.0
            kn = np.minimum(k_a, k_b)
            bc[mask] *= (0.86 + 0.26 * kn[:, None])
            rough[mask] += (0.5 - kn) * 0.08
            height[mask] = kn * 1.15
        elif mode == "polymer":
            # Molded glass-filled tactical polymer pebble grain
            n_peb = hash_noise_3d(wx[mask], wy[mask], wz[mask], scale=850.0) - 0.5
            bc[mask] *= (1.0 + n_peb[:, None] * 0.06 + n_macro[mask, None] * 0.06)
            rough[mask] += n_peb * 0.04 + n_macro[mask] * 0.035
            height[mask] = n_peb * 0.36
        elif mode in ("stipple_hg", "stipple_grip"):
            # Razor-sharp recessed diamond checkering / pyramid stippling (1.45 mm pitch in YZ!)
            pitch_inv = 680.0 if mode == "stipple_hg" else 760.0
            # Rotate 45 deg in (Y, Z) plane
            u_d = (wy[mask] + wz[mask]) * pitch_inv
            v_d = (wy[mask] - wz[mask]) * pitch_inv
            d1 = 1.0 - np.abs((u_d % 1.0) - 0.5) * 2.0
            d2 = 1.0 - np.abs((v_d % 1.0) - 0.5) * 2.0
            pyr = np.minimum(d1, d2)
            # Crisp faceted checkering relief + valley darkening
            bc[mask] *= (0.78 + 0.34 * pyr[:, None])
            rough[mask] += (0.5 - pyr) * 0.08
            height[mask] = pyr * 1.65
        elif mode == "rubber":
            n_rub = hash_noise_3d(wx[mask], wy[mask], wz[mask], scale=700.0) - 0.5
            bc[mask] *= (1.0 + n_rub[:, None] * 0.05)
            rough[mask] += n_rub * 0.04
            height[mask] = n_rub * 0.42
        elif mode == "cavity":
            height[mask] = 0.0

    # Subtle heat-carbon darkening near muzzle tip (for Flash_Hider)
    if slot_name == "Flash_Hider":
        tip_t = np.clip((-0.555 - wy) / 0.032, 0.0, 1.0)
        bc *= (1.0 - 0.28 * tip_t[..., None])
        rough += 0.10 * tip_t

    # Bake subtle crisp machined edge-sheen & crevice darkening directly into BC + R (clean tactical wear, NOT dirty!)
    # Edge wear mask modulated gently by macro noise so bevels gleam realistically under studio & 1P light!
    edge_w = np.clip((edge - 0.14) * 1.45, 0.0, 1.0) * (0.65 + 0.35 * np.clip(n_macro * 2.0 + 0.5, 0.0, 1.0))
    is_cav = (pid == 70)
    edge_w[is_cav] = 0.0
    bc = bc * (1.0 - edge_w[..., None] * 0.52) + edge_bc * (edge_w[..., None] * 0.52)
    rough = rough - edge_w * 0.095 + cavity * 0.085
    # Gentle crevice darkening in BC (physical UE AO is handled cleanly by SurfaceMask.B -> AMBIENT_OCCLUSION, avoid double-darkening!)
    bc *= (1.0 - cavity[..., None] * 0.16) * (0.85 + 0.15 * ao[..., None])

    # Apply RAZOR-SHARP LASER MARKINGS on Body & Magazine!
    if slot_name == "Body":
        # 1) Outer right receiver wall ONLY (wx < CX - 0.0155): "6П68   7.62x39" + white "S" + red "1" / "30" + serial
        right_wall = (pid == 10) & (wnx < -0.75) & (wx < (0.00056 - 0.0150))
        u_r = (0.050 - wy) / 0.200
        v_r = (0.060 - wz) / 0.045
        dec = sample_decal(DECAL_RIGHT, u_r, v_r, right_wall)
        a_d = dec[..., 3:4]
        bc = bc * (1.0 - a_d) + dec[..., :3] * a_d
        rough = rough * (1.0 - dec[..., 3] * 0.5) + 0.58 * (dec[..., 3] * 0.5)
        height -= dec[..., 3] * 0.35

        # 2) Picatinny top rail tooth numbers ("T04..T34")
        rail_top = (pid == 20) & (wnz > 0.85) & (wz > 0.0982)
        u_t = (0.035 - wy) / 0.365
        v_t = (wx - (0.00056 - 0.010)) / 0.020
        dec_t = sample_decal(DECAL_RAIL, u_t, v_t, rail_top)
        a_t = dec_t[..., 3:4] * 0.78
        bc = bc * (1.0 - a_t) + dec_t[..., :3] * a_t

    elif slot_name == "Magazine":
        # Subtle molded factory mark on right & left mag walls (non-mirrored on BOTH sides!)
        right_m = (pid == 140) & (wnx < -0.65)
        left_m = (pid == 140) & (wnx > 0.65)
        u_mr = (-0.060 - wy) / 0.150
        u_ml = (wy - (-0.210)) / 0.150
        v_m = (0.030 - wz) / 0.170
        dec_mr = sample_decal(DECAL_MAG, u_mr, v_m, right_m)
        dec_ml = sample_decal(DECAL_MAG, u_ml, v_m, left_m)
        dec_m = np.where(right_m[..., None], dec_mr, dec_ml)
        height += dec_m[..., 3] * 0.55
        bc = bc * (1.0 - dec_m[..., 3:4] * 0.12) + dec_m[..., :3] * (dec_m[..., 3:4] * 0.12)

    # Convert micro-height into crisp DirectX normal map
    nrm_out = compute_tangent_normal_from_height(height, strength=0.75 if res >= 2048 else 0.65)

    # Pack SurfaceMask RGBA: R=ConvexEdge, G=Cavity, B=SeatedAO, A=Exposure(1-Cavity)
    mask_rgba = np.stack([
        np.clip(edge, 0.0, 1.0),
        np.clip(cavity, 0.0, 1.0),
        np.clip(ao, 0.0, 1.0),
        np.clip(1.0 - cavity, 0.0, 1.0),
    ], axis=-1)

    # Save crisp PNGs!
    bc_u8 = np.clip(bc * 255.0, 0, 255).astype(np.uint8)
    r_u8 = np.clip(rough * 255.0, 12, 250).astype(np.uint8)
    n_u8 = np.clip(nrm_out * 255.0, 0, 255).astype(np.uint8)
    m_u8 = np.clip(mask_rgba * 255.0, 0, 255).astype(np.uint8)

    Image.fromarray(bc_u8, "RGB").save(TEX_DIR / f"T_A762V2_{slot_name}_BC.png")
    Image.fromarray(r_u8, "L").save(TEX_DIR / f"T_A762V2_{slot_name}_R.png")
    Image.fromarray(n_u8, "RGB").save(TEX_DIR / f"T_A762V2_{slot_name}_N.png")
    Image.fromarray(m_u8, "RGBA").save(TEX_DIR / f"T_A762V2_{slot_name}_Mask.png")
    print(f"SAVED_TEX_QUAD: T_A762V2_{slot_name}_{{BC,R,N,Mask}}.png", flush=True)


def main():
    sights_only = os.environ.get("A762_SIGHTS_ONLY", "0") == "1"
    scope = os.environ.get("A762_REBUILD_SCOPE", "sights" if sights_only else "all").lower()
    if scope == "sights":
        target_slots = [s for s in SLOTS if s[0] in ("RearSight", "FrontSight")]
    elif scope == "body_sights":
        target_slots = [s for s in SLOTS if s[0] in ("Body", "RearSight", "FrontSight")]
    else:
        target_slots = SLOTS
    for slot_name, res in target_slots:
        synthesize_slot(slot_name, res)
    print("A762_V2_TEXTURES_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
