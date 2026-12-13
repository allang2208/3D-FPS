"""Step 3: Synthesize 2K AAA PBR Textures & Crisp Laser Markings for A762 V2.0 Magazines.

Matches A762 V2.0 rifle ACES Filmic dark charcoal gunmetal (sRGB 56/60/67, Metallic=0.86) and
matte tactical charcoal polymer (sRGB 48/51/56, Metallic=0.0) 1:1.
Outputs 16 streaming-ready PNGs (4 groups x BC/R/N/Mask) to:
  F:/FPSGAMEData/ArtProduction/A762MagsV2_20261209/Textures/T_A762V2_<Group>_{BC,R,N,Mask}.png
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762MagsV2_20261209")
BAKE_DIR = PROD / "Bake"
TEX_DIR = PROD / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

GROUPS = [
    ("ExtMag_Polymer", 2048),
    ("ExtMag_Metal",   2048),
    ("Drum_Steel",     2048),
    ("Drum_Polymer",   2048),
]

# Calibrated 1:1 with A762 V2.0 Rifle (v4/v5) ACES Filmic values — sleek satin stamped steel (zero orange-peel!)
PID_SPECS = {
    10:  ((64, 68, 76),    0.45, (144, 150, 160), "steel_park",  0.026),  # Parkerized satin charcoal stamped steel
    15:  ((74, 79, 88),    0.38, (158, 164, 174), "steel_brush", 0.032),  # Satin brushed steel rim/rib/hub accent
    35:  ((88, 94, 104),   0.35, (158, 164, 174), "knurl",       0.024),  # Knurled winding key / latch / button
    45:  ((52, 56, 62),    0.36, (132, 138, 148), "steel_park",  0.020),  # Rivets & hex bolts
    70:  ((12, 13, 16),    0.88, (20, 22, 26),    "cavity",      0.008),  # Deep dark interior recess
    85:  ((39, 42, 47),    0.62, (70, 74, 82),    "stipple",     0.036),  # Crisp 2.6mm diamond stipple grip zone
    140: ((48, 51, 56),    0.51, (82, 87, 95),    "polymer",     0.026),  # Waffle tactical polymer body
    145: ((42, 45, 50),    0.56, (74, 78, 86),    "polymer",     0.024),  # Extended bumper pad / floorplate
    150: ((216, 176, 94),  0.22, (242, 216, 148), "steel_brush", 0.018),  # Gleaming 7.62x39mm brass case
    155: ((206, 118, 70),  0.26, (236, 158, 112), "steel_brush", 0.018),  # Copper-jacketed FMJ bullet
}


def load_rgb8(path: Path):
    return np.array(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0


def hash_noise_3d(x, y, z, scale=100.0):
    sx, sy, sz = x * scale, y * scale, z * scale
    ix, iy, iz = np.floor(sx), np.floor(sy), np.floor(sz)
    fx, fy, fz = sx - ix, sy - iy, sz - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)

    def h(a, b, c):
        v = np.sin(a * 127.1 + b * 311.7 + c * 74.7) * 43758.5453
        return v - np.floor(v)

    n000, n100 = h(ix, iy, iz), h(ix + 1, iy, iz)
    n010, n110 = h(ix, iy + 1, iz), h(ix + 1, iy + 1, iz)
    n001, n101 = h(ix, iy, iz + 1), h(ix + 1, iy, iz + 1)
    n011, n111 = h(ix, iy + 1, iz + 1), h(ix + 1, iy + 1, iz + 1)
    nx00 = n000 * (1 - ux) + n100 * ux
    nx10 = n010 * (1 - ux) + n110 * ux
    nx01 = n001 * (1 - ux) + n101 * ux
    nx11 = n011 * (1 - ux) + n111 * ux
    return (nx00 * (1 - uy) + nx10 * uy) * (1 - uz) + (nx01 * (1 - uy) + nx11 * uy) * uz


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


def sample_decal(decal_arr, u, v, valid_mask):
    dh, dw, _ = decal_arr.shape
    out = np.zeros(u.shape + (4,), dtype=np.float32)
    in_b = valid_mask & (u >= 0.0) & (u <= 1.0) & (v >= 0.0) & (v <= 1.0)
    if not in_b.any():
        return out
    px = np.clip((u[in_b] * (dw - 1)).astype(np.int32), 0, dw - 1)
    py = np.clip((v[in_b] * (dh - 1)).astype(np.int32), 0, dh - 1)
    out[in_b] = decal_arr[py, px]
    return out


def compute_tangent_normal_from_height(height, strength=0.75):
    gx = np.zeros_like(height)
    gy = np.zeros_like(height)
    gx[:, 1:-1] = (height[:, 2:] - height[:, :-2]) * 0.5
    gy[1:-1, :] = (height[2:, :] - height[:-2, :]) * 0.5
    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(height)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-10)
    return np.stack([nx * inv_l * 0.5 + 0.5, ny * inv_l * 0.5 + 0.5, nz * inv_l * 0.5 + 0.5], axis=-1)


def build_drum_rear_decal():
    """Crisp laser-etched markings for Drum Rear Door (facing shooter, +Y_bl):
    Maps X in [CX_DRUM - 0.055, CX_DRUM + 0.055], Z in [CZ - 0.055, CZ + 0.055] -> 1024x1024.
    Looking at REAR face (+Y_bl looking toward -Y_bl): RIGHT on screen is -X, LEFT on screen is +X!
    Wait: looking from behind stock (+Y_bl) forward toward muzzle (-Y_bl):
      viewer's RIGHT is -X? Let's verify!
      In Blender WPN_root: -Y = forward, +Z = up -> forward x up = (0,-1,0) x (0,0,1) = (-1, 0, 0) = -X!
      YES!! -X is RIGHT, +X is LEFT!
      So reading LEFT-TO-RIGHT when looking at the rear door (+Y_bl): u = (CX + 0.055 - x) / 0.110 (left=+X -> u=0, right=-X -> u=1)!
    """
    S = 1024
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    f_big = load_font(46, True)
    f_mid = load_font(36, True)
    f_sm = load_font(28, True)

    # Top arc above central hub (cleanly on Drum_RearDoorRing band!): "6П68   7.62x39"
    dr.text((318, 268), "6П68   7.62x39", fill=(234, 240, 248, 245), font=f_big)
    # Below central hub: "60 RDS" + serial
    dr.text((438, 672), "60 RDS", fill=(234, 240, 248, 245), font=f_mid)
    dr.text((452, 722), "DR-068", fill=(198, 206, 216, 225), font=f_sm)
    # Capacity tick numbers beside lower rear witness window
    dr.text((665, 650), "45", fill=(236, 240, 248, 240), font=f_sm)
    dr.text((595, 768), "60", fill=(244, 68, 60, 248), font=f_sm)
    return np.array(im, dtype=np.float32) / 255.0


def build_drum_front_decal():
    """Crisp markings on Drum Front Face (-Y_bl looking toward +Y_bl):
    Looking from muzzle (-Y_bl) back toward stock (+Y_bl):
      viewer's LEFT is -X, viewer's RIGHT is +X!
      So reading LEFT-TO-RIGHT: u = (x - (CX - 0.055)) / 0.110!
    """
    S = 1024
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    f_mid = load_font(38, True)
    f_sm = load_font(28, True)
    dr.text((385, 720), "7.62x39  60", fill=(224, 230, 238, 225), font=f_mid)
    dr.text((635, 315), "WIND", fill=(215, 220, 228, 210), font=f_sm)
    return np.array(im, dtype=np.float32) / 255.0


def build_extmag_side_decal(flip_lr=False):
    """Crisp laser capacity marks & factory stamp for 40-round Extended Mag side walls.
    Uses identical (wy, wz) coordinate space for both sides:
      u = (0.085 - wy) / 0.185 (stock -> muzzle), v = (0.085 - wz) / 0.195 (top -> bottom).
    On the RIGHT side (-X), stock(+Y) is viewer-LEFT and muzzle(-Y) is viewer-RIGHT (normal text).
    On the LEFT side (+X), muzzle(-Y) is viewer-LEFT and stock(+Y) is viewer-RIGHT -> flip each text label horizontally
    in place at the EXACT same curve-following (x, y) bay so both sides are 100% symmetrical and non-mirrored!
    """
    W, H = 1024, 1024
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    f_num = load_font(38, True)
    f_st = load_font(30, True)

    def draw_label(cx, cy, txt, col, font):
        tmp = Image.new("RGBA", (380, 90), (0, 0, 0, 0))
        tdr = ImageDraw.Draw(tmp)
        bb = tdr.textbbox((0, 0), txt, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tdr.text((190 - tw // 2, 45 - th // 2), txt, fill=col, font=font)
        if flip_lr:
            tmp = tmp.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        im.alpha_composite(tmp, (cx - 190, cy - 45))

    draw_label(256, 495, "20", (234, 240, 248, 245), load_font(34, True))
    draw_label(312, 588, "30", (234, 240, 248, 245), load_font(34, True))
    draw_label(368, 668, "40", (244, 68, 60, 248), load_font(34, True))
    draw_label(318, 272, "6П68", (228, 234, 242, 238), load_font(26, True))
    draw_label(330, 344, "7.62x39", (222, 228, 238, 235), load_font(24, True))
    return np.array(im, dtype=np.float32) / 255.0


DECAL_DRUM_REAR = build_drum_rear_decal()
DECAL_DRUM_FRONT = build_drum_front_decal()
DECAL_EXT_SIDE_R = build_extmag_side_decal(flip_lr=False)
DECAL_EXT_SIDE_L = build_extmag_side_decal(flip_lr=True)


def synthesize_group(gname, res):
    print(f"SYNTHESIZING MAG PBR: {gname} ({res}x{res})...", flush=True)
    pos = np.load(BAKE_DIR / f"{gname}_pos.npy").astype(np.float32)
    wx, wy, wz = pos[..., 0], pos[..., 1], pos[..., 2]
    nrm_raw = load_rgb8(BAKE_DIR / f"{gname}_nrm.png")
    pid_raw = load_rgb8(BAKE_DIR / f"{gname}_pid.png")
    aoe_raw = load_rgb8(BAKE_DIR / f"{gname}_aoedge.png")

    wnx = nrm_raw[..., 0] * 2.0 - 1.0
    wny = nrm_raw[..., 1] * 2.0 - 1.0
    wnz = nrm_raw[..., 2] * 2.0 - 1.0
    edge = np.clip(aoe_raw[..., 0], 0.0, 1.0)
    cavity = np.clip(aoe_raw[..., 1], 0.0, 1.0)
    ao = np.clip(aoe_raw[..., 2], 0.0, 1.0)

    pid_val = np.rint(pid_raw[..., 0] * 255.0).astype(np.int32)
    known = np.array(sorted(PID_SPECS.keys()), dtype=np.int32)
    lut = np.array([known[np.argmin(np.abs(known - v))] for v in range(256)], dtype=np.int32)
    pid = lut[np.clip(pid_val, 0, 255)]

    bc = np.zeros((res, res, 3), dtype=np.float32)
    edge_bc = np.zeros((res, res, 3), dtype=np.float32)
    rough = np.full((res, res), 0.45, dtype=np.float32)
    height = np.zeros((res, res), dtype=np.float32)

    n_fine = hash_noise_3d(wx, wy, wz, scale=1450.0) - 0.5
    n_brush = hash_noise_3d(wx * 1.4, wy * 0.14, wz * 1.4, scale=520.0) - 0.5
    n_macro = hash_noise_3d(wx, wy, wz, scale=36.0) - 0.5

    for p_code in np.unique(pid):
        mask = (pid == p_code)
        bc_rgb, r0, e_rgb, mode, b_amp = PID_SPECS[int(p_code)]
        bc[mask] = np.array(bc_rgb, dtype=np.float32) / 255.0
        edge_bc[mask] = np.array(e_rgb, dtype=np.float32) / 255.0
        rough[mask] = r0

        if mode == "steel_park":
            # Tight fine stamped parkerized steel grain (ZERO coarse orange-peel bumps!)
            bc[mask] *= (1.0 + n_macro[mask, None] * 0.08 + n_brush[mask, None] * 0.04 + n_fine[mask, None] * 0.02)
            rough[mask] += n_brush[mask] * b_amp + n_fine[mask] * 0.018 + n_macro[mask] * 0.030
            height[mask] = n_brush[mask] * 0.05 + n_fine[mask] * 0.045
        elif mode == "steel_brush":
            bc[mask] *= (1.0 + n_brush[mask, None] * 0.09 + n_macro[mask, None] * 0.06)
            rough[mask] += n_brush[mask] * b_amp + n_macro[mask] * 0.025
            height[mask] = n_brush[mask] * 0.09 + n_fine[mask] * 0.03
        elif mode == "knurl":
            k_a = np.abs(((wx[mask] + wz[mask]) * 520.0) % 1.0 - 0.5) * 2.0
            k_b = np.abs(((wx[mask] - wz[mask]) * 520.0) % 1.0 - 0.5) * 2.0
            kn = np.minimum(k_a, k_b)
            bc[mask] *= (0.78 + 0.36 * kn[:, None])
            rough[mask] += (0.5 - kn) * 0.08
            height[mask] = kn * 0.95
        elif mode == "polymer":
            n_peb = hash_noise_3d(wx[mask], wy[mask], wz[mask], scale=1250.0) - 0.5
            bc[mask] *= (1.0 + n_peb[:, None] * 0.05 + n_macro[mask, None] * 0.05)
            rough[mask] += n_peb * 0.035 + n_macro[mask] * 0.030
            height[mask] = n_peb * 0.14
        elif mode == "stipple":
            # Crisp 2.6mm diamond checkering (zero Nyquist aliasing on 2K atlas!)
            u_d = (wy[mask] + wz[mask]) * 380.0
            v_d = (wy[mask] - wz[mask]) * 380.0
            d1 = 1.0 - np.abs((u_d % 1.0) - 0.5) * 2.0
            d2 = 1.0 - np.abs((v_d % 1.0) - 0.5) * 2.0
            pyr = np.minimum(d1, d2)
            bc[mask] *= (0.68 + 0.44 * pyr[:, None])
            rough[mask] += (0.5 - pyr) * 0.10
            height[mask] = pyr * 1.45
        elif mode == "cavity":
            height[mask] = 0.0

    edge_w = np.clip((edge - 0.14) * 1.45, 0.0, 1.0) * (0.65 + 0.35 * np.clip(n_macro * 2.0 + 0.5, 0.0, 1.0))
    edge_w[pid == 70] = 0.0
    bc = bc * (1.0 - edge_w[..., None] * 0.50) + edge_bc * (edge_w[..., None] * 0.50)
    rough = rough - edge_w * 0.09 + cavity * 0.08
    bc *= (1.0 - cavity[..., None] * 0.16) * (0.85 + 0.15 * ao[..., None])

    # Apply crisp non-mirrored laser markings!
    if gname == "Drum_Steel":
        CZ, CX_D = -0.0505, 0.00076
        # Rear hinged door (+Y_bl, allow BOTH outer plate PID 10 & inner ring PID 15!)
        rear_face = ((pid == 10) | (pid == 15)) & (wny > 0.80) & (wy > 0.0565)
        u_dr = (CX_D + 0.055 - wx) / 0.110
        v_dr = (CZ + 0.055 - wz) / 0.110
        dec_r = sample_decal(DECAL_DRUM_REAR, u_dr, v_dr, rear_face)
        a_r = dec_r[..., 3:4]
        bc = bc * (1.0 - a_r) + dec_r[..., :3] * a_r
        rough = rough * (1.0 - dec_r[..., 3] * 0.45) + 0.56 * (dec_r[..., 3] * 0.45)
        height -= dec_r[..., 3] * 0.20

        # Front face (-Y_bl, allow BOTH outer plate PID 10 & inner ring PID 15!)
        front_face = ((pid == 10) | (pid == 15)) & (wny < -0.80) & (wy < -0.0175)
        u_df = (wx - (CX_D - 0.055)) / 0.110
        v_df = (CZ + 0.055 - wz) / 0.110
        dec_f = sample_decal(DECAL_DRUM_FRONT, u_df, v_df, front_face)
        a_f = dec_f[..., 3:4]
        bc = bc * (1.0 - a_f) + dec_f[..., :3] * a_f
        height -= dec_f[..., 3] * 0.20

    elif gname == "ExtMag_Polymer":
        # Both right (-X) and left (+X) recessed waffle bays ONLY (|wx - CX| < 0.0121 excludes raised ribs!)
        flat_wall = (pid == 140) & (np.abs(wx - 0.00048) < 0.0121)
        rmask = flat_wall & (wnx < -0.78)
        lmask = flat_wall & (wnx > 0.78)
        u_e = (0.085 - wy) / 0.185
        v_e = (0.085 - wz) / 0.195
        dec_r = sample_decal(DECAL_EXT_SIDE_R, u_e, v_e, rmask)
        dec_l = sample_decal(DECAL_EXT_SIDE_L, u_e, v_e, lmask)
        dec = np.where(rmask[..., None], dec_r, dec_l)
        a_e = dec[..., 3:4]
        bc = bc * (1.0 - a_e) + dec[..., :3] * a_e
        height -= dec[..., 3] * 0.25

    nrm_out = compute_tangent_normal_from_height(height, strength=0.75)
    mask_rgba = np.stack([edge, cavity, ao, np.clip(1.0 - cavity, 0.0, 1.0)], axis=-1)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"T_A762V2_{gname}_BC.png")
    Image.fromarray(np.clip(rough * 255.0, 12, 250).astype(np.uint8), "L").save(TEX_DIR / f"T_A762V2_{gname}_R.png")
    Image.fromarray(np.clip(nrm_out * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"T_A762V2_{gname}_N.png")
    Image.fromarray(np.clip(mask_rgba * 255.0, 0, 255).astype(np.uint8), "RGBA").save(TEX_DIR / f"T_A762V2_{gname}_Mask.png")
    print(f"SAVED_MAG_TEX: T_A762V2_{gname}_{{BC,R,N,Mask}}.png", flush=True)


def main():
    for gname, res in GROUPS:
        synthesize_group(gname, res)
    print("A762_MAGS_V2_TEXTURES_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
