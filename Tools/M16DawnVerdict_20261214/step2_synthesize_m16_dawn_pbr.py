"""Step 2: Synthesize 4K AAA PBR textures (BaseColor, ORM, Normal, Height/Micro-POM) for Body & Handguard
+ 1K Golden-Amber Crystal Fracture Map for M16A2 "Dawn Verdict · Sacred Covenant" (V2).

Reads 4K Cycles OptiX linear bake maps from:
  F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/Bake/{Body,Handguard}_{pid,pos,nrm,ao}.png
Writes 4K streaming PBR textures to:
  F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/Textures/
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")
BAKE_DIR = PROD / "Bake"
TEX_DIR = PROD / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

# Exact position decode range matching step1_author_m16_dawn_blender.py
POS_MIN = np.array([-0.10, -0.80, -0.05], dtype=np.float32)
POS_RNG = np.array([ 0.20,  0.90,  0.30], dtype=np.float32)

# V2.2 Photoreal Calibrated Material Specs (EXACT 1:1 Concept_V2_01..04 mood under AgX / UE ACES — zero chalk blowout!)
# pid: (base_srgb, rough, edge_srgb, metallic, grain_mode)
PID_SPECS = {
    25:  ((158, 150, 134), 0.36, (206, 200, 184), 0.05, "ivory_ceramic"),
    55:  ((24,   27,  31), 0.44, (96,  102, 110), 0.78, "dark_gunmetal"),
    80:  ((30,   34,  40), 0.34, (118, 126, 138), 0.88, "barrel_steel"),
    115: ((164, 134,  76), 0.28, (226, 202, 142), 0.94, "antique_gold"),
    140: ((188, 158,  98), 0.24, (238, 218, 166), 0.95, "bolt_gold"),
    165: ((10,   12,  15), 0.76, (38,   42,  48), 0.35, "cavity_dark"),
    185: ((106,  98,  84), 0.52, (150, 142, 128), 0.12, "panel_groove"),
}
PID_KEYS = np.array(sorted(PID_SPECS.keys()), dtype=np.float32)


def load_rgb8(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0


def load_pos16(path: Path) -> np.ndarray:
    """Load 16-bit RGB PNG world position map accurately."""
    import cv2
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if im is None:
        arr = load_rgb8(path)
    elif im.dtype == np.uint16:
        # cv2 reads BGR; convert to RGB and normalize 0..1
        arr = im[:, :, ::-1].astype(np.float32) / 65535.0
    else:
        arr = im[:, :, ::-1].astype(np.float32) / 255.0
    return arr * POS_RNG[None, None, :] + POS_MIN[None, None, :]


def value_noise_2d(u: np.ndarray, v: np.ndarray, seed: int = 1) -> np.ndarray:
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
    return (n00 * (1.0 - su) + n10 * su) * (1.0 - sv) + (n01 * (1.0 - su) + n11 * su) * sv


def fbm_3d(wx, wy, wz, freq=48.0, seed=11):
    a = value_noise_2d(wx * freq + wz * 0.39 * freq, wy * freq, seed)
    b = value_noise_2d(wy * freq * 2.15, wz * freq * 2.15 + wx * 0.43 * freq, seed + 17)
    c = value_noise_2d(wx * freq * 4.4, wz * freq * 4.4 + wy * 0.31 * freq, seed + 47)
    return 0.54 * a + 0.30 * b + 0.16 * c


def sd_segments_2d(py, pz, segments):
    if not segments:
        return np.full_like(py, 1.0, dtype=np.float32)
    dmin = np.full_like(py, 1.0, dtype=np.float32)
    for (y0, z0), (y1, z1) in segments:
        dy = y1 - y0
        dz = z1 - z0
        denom = dy * dy + dz * dz + 1e-12
        t = np.clip(((py - y0) * dy + (pz - z0) * dz) / denom, 0.0, 1.0)
        ey = py - (y0 + t * dy)
        ez = pz - (z0 + t * dz)
        d = np.sqrt(ey * ey + ez * ez + 1e-12)
        dmin = np.minimum(dmin, d)
    return dmin


def add_polyline(target, pts, closed=False):
    n = len(pts)
    for i in range(n - 1):
        target.append((pts[i], pts[i + 1]))
    if closed and n > 2:
        target.append((pts[-1], pts[0]))


def build_v2_hairline_filigree():
    """Author EXACT Concept_V2_01..04 ultra-fine CNC champagne-gold & recessed ceramic hairline geometry!
    Coordinates in WPN_root metres (Y, Z).
    """
    # 1. Left Upper Receiver (subtle dark-gold architectural frame around the Golden Crystal Core)
    segs_left_upper = []
    CY, CZ = -0.1465, 0.0955
    # Concentric outer octagonal halo frame around crystal bezel (Concept_V2_01 & 04!)
    halo = []
    for i in range(8):
        a = math.radians(22.5 + i * 45.0)
        halo.append((CY + 0.0235 * math.cos(a), CZ + 0.0240 * math.sin(a)))
    add_polyline(segs_left_upper, halo, closed=True)
    # Clean architectural horizontal lines running rear & front from halo on left upper ivory receiver
    segs_left_upper += [
        ((-0.1235, 0.0955), (-0.0280, 0.0955)),
        ((-0.1300, 0.1125), (-0.0360, 0.1125)),
        ((-0.1840, 0.0955), (-0.1700, 0.0955)),
        ((-0.1840, 0.1100), (-0.1630, 0.1100)),
        ((-0.1235, 0.0820), (-0.0320, 0.0820)),
    ]

    # 2. Left Lower Receiver & Magwell (Champagne-Gold Hairline Geometric Inlay on Matte Dark Gunmetal!)
    #    EXACT match to Concept_V2_01 & Concept_V2_04:
    #    - Iconic symmetric inverted chevron triangle descending below crystal halo + vertical spear to collar!
    #    - Crisp geometric schematic lines framing safety selector & trigger pin bosses!
    segs_left_lower_gold = []
    # Main descending V-chevron + inner echo chevron + vertical spear down center of magwell flank
    add_polyline(segs_left_lower_gold, [(-0.1685, 0.0715), (-0.1465, 0.0395), (-0.1245, 0.0715)])
    add_polyline(segs_left_lower_gold, [(-0.1620, 0.0715), (-0.1465, 0.0485), (-0.1310, 0.0715)])
    segs_left_lower_gold += [
        ((-0.1465, 0.0395), (-0.1465, 0.0085)),
        # Clean vertical accent framing front magwell cheek behind the 3 glowing gills
        ((-0.1625, 0.0560), (-0.1625, 0.0110)),
        # Delicate technical schematic hairlines on left lower receiver (Y=-0.088..+0.022, Z=0.040..0.068)
        ((-0.0860, 0.0655), (-0.0480, 0.0655)),
        ((-0.0480, 0.0655), (-0.0350, 0.0540)),
        ((-0.0840, 0.0460), (-0.0560, 0.0460)),
        ((-0.0560, 0.0460), (-0.0420, 0.0580)),
        ((-0.0420, 0.0580), ( 0.0180, 0.0580)),
        ((-0.0740, 0.0655), (-0.0840, 0.0555)),
        ((-0.0840, 0.0555), (-0.0840, 0.0460)),
        ((-0.0150, 0.0655), ( 0.0240, 0.0655)),
        ((-0.0220, 0.0465), ( 0.0140, 0.0465)),
    ]

    # 3. Right Lower Receiver & Magwell (Champagne-Gold Hairline Geometric Inlay matching Concept_V2_02 & 03!)
    segs_right_lower_gold = []
    # Vertical cathedral-frame border lines on right magwell flank (clearly seen in Concept_V2_03!)
    add_polyline(segs_right_lower_gold, [
        (-0.1610, 0.0110), (-0.1610, 0.0620), (-0.1450, 0.0705),
        (-0.1290, 0.0620), (-0.1290, 0.0065),
    ])
    segs_right_lower_gold += [
        ((-0.1450, 0.0705), (-0.1450, 0.0090)),
        # Diagonal schematic chevron & pin frame lines on right rear lower receiver (Concept_V2_02 & 03!)
        ((-0.0820, 0.0660), (-0.0500, 0.0660)),
        ((-0.0500, 0.0660), (-0.0300, 0.0480)),
        ((-0.0300, 0.0480), ( 0.0160, 0.0480)),
        ((-0.0780, 0.0480), (-0.0480, 0.0480)),
        ((-0.0480, 0.0480), (-0.0260, 0.0640)),
        ((-0.0260, 0.0640), ( 0.0200, 0.0640)),
        ((-0.0650, 0.0660), (-0.0780, 0.0550)),
    ]

    # 4. Handguard recessed CNC hexagonal chamfer panel grooves (EXACT Concept_V2_04 signature detail!)
    #    Projects cleanly onto the 45° diagonal bevel facets (|nx| ~ 0.7, |nz| ~ 0.7) framing all 3 bays!
    segs_hg_seam = []
    bays = (-0.4715, -0.3760, -0.2805)
    for yc in bays:
        # Crisp horizontal border lines along the outer flat/chamfer transition on side & chamfer faces
        for z_line in (0.09155 + 0.0156, 0.09155 - 0.0156, 0.09155 + 0.0245, 0.09155 - 0.0245):
            segs_hg_seam.append(((yc - 0.036, z_line), (yc + 0.036, z_line)))
        # Crisp diagonal hexagonal facet seams at front & rear of each bay on the 45° bevels!
        for sgn in (1.0, -1.0):
            z_in = 0.09155 + sgn * 0.0156
            z_ou = 0.09155 + sgn * 0.0245
            segs_hg_seam.append(((yc - 0.0445, z_in), (yc - 0.0360, z_ou)))
            segs_hg_seam.append(((yc + 0.0445, z_in), (yc + 0.0360, z_ou)))
    # Transverse inter-bay seam lines separating Bay 1|2 and Bay 2|3
    for y_sep in (-0.4237, -0.3282):
        segs_hg_seam.append(((y_sep, 0.09155 - 0.0260), (y_sep, 0.09155 + 0.0260)))

    return segs_left_upper, segs_left_lower_gold, segs_right_lower_gold, segs_hg_seam


SEGS_LU, SEGS_LLG, SEGS_RLG, SEGS_HG = build_v2_hairline_filigree()


def sobel_normal_from_height(h_map: np.ndarray, strength: float = 2.6) -> np.ndarray:
    """Generate crisp tangent-space DirectX/UE-compatible normal map (R, G, B in 0..1) from height map."""
    gx = np.roll(h_map, -1, axis=1) - np.roll(h_map, 1, axis=1)
    gy = np.roll(h_map, -1, axis=0) - np.roll(h_map, 1, axis=0)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(h_map, dtype=np.float32)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    return np.stack([nx * inv_l * 0.5 + 0.5, ny * inv_l * 0.5 + 0.5, nz * inv_l * 0.5 + 0.5], axis=-1)


def synthesize_atlas(group_name: str):
    print(f"SYNTHESIZING 4K PBR: {group_name}...", flush=True)
    pid_raw = load_rgb8(BAKE_DIR / f"{group_name}_pid.png")[:, :, 0] * 255.0
    ao_map  = np.clip(load_rgb8(BAKE_DIR / f"{group_name}_ao.png")[:, :, 0], 0.0, 1.0)
    nrm_w   = load_rgb8(BAKE_DIR / f"{group_name}_nrm.png") * 2.0 - 1.0
    pos_w   = load_pos16(BAKE_DIR / f"{group_name}_pos.png")

    H, W = pid_raw.shape
    wx, wy, wz = pos_w[:, :, 0], pos_w[:, :, 1], pos_w[:, :, 2]

    # Snap each texel to nearest canonical PID
    diffs = np.abs(pid_raw[:, :, None] - PID_KEYS[None, None, :])
    nearest_idx = np.argmin(diffs, axis=-1)
    pid_snapped = PID_KEYS[nearest_idx].astype(np.int32)

    # Multi-scale 3D surface noise & directional metal brushing (strictly 3D world-space -> zero UV seams!)
    n_macro = fbm_3d(wx, wy, wz, freq=34.0, seed=13)
    n_micro = fbm_3d(wx, wy, wz, freq=185.0, seed=37)
    n_brush_y = value_noise_2d(wy * 42.0, (wx + wz) * 620.0, seed=71)  # fine longitudinal satin CNC brush grain!

    # Detect sharp geometric edge curvature from world normal gradient for realistic subtle bevel edge wear
    dnx = np.abs(np.roll(nrm_w, -1, axis=1) - np.roll(nrm_w, 1, axis=1)).sum(axis=-1)
    dny = np.abs(np.roll(nrm_w, -1, axis=0) - np.roll(nrm_w, 1, axis=0)).sum(axis=-1)
    edge_mask = np.clip((dnx + dny - 0.14) * 1.8, 0.0, 1.0)
    # Suppress edge wear across PID boundaries
    dpid = (np.abs(np.roll(pid_snapped, -1, axis=1) - pid_snapped) +
            np.abs(np.roll(pid_snapped,  1, axis=1) - pid_snapped) +
            np.abs(np.roll(pid_snapped, -1, axis=0) - pid_snapped) +
            np.abs(np.roll(pid_snapped,  1, axis=0) - pid_snapped))
    edge_mask = np.where(dpid > 0, 0.0, edge_mask)

    bc = np.zeros((H, W, 3), dtype=np.float32)
    rough = np.zeros((H, W), dtype=np.float32)
    metal = np.zeros((H, W), dtype=np.float32)
    height = np.full((H, W), 0.50, dtype=np.float32)

    for pid_val, (rgb_s, r_val, edge_s, m_val, mode) in PID_SPECS.items():
        mask = (pid_snapped == pid_val)
        if not np.any(mask):
            continue
        base_c = np.array(rgb_s, dtype=np.float32) / 255.0
        edge_c = np.array(edge_s, dtype=np.float32) / 255.0

        if mode == "ivory_ceramic":
            # Refined satin warm ivory ceramic with whisper-subtle mineral speckle & gentle warm-grey crevice shading
            tone = 0.955 + 0.055 * (n_macro - 0.5) + 0.025 * (n_micro - 0.5)
            col = base_c[None, None, :] * tone[:, :, None]
            r_loc = r_val + 0.06 * (n_micro - 0.5) + 0.04 * (1.0 - ao_map)
            e_blend = edge_mask * 0.24
            h_loc = 0.50 + 0.010 * (n_micro - 0.5)
        elif mode in ("antique_gold", "bolt_gold"):
            # Brushed antique champagne gold with fine longitudinal CNC satin sheen & warm bronze AO crevices
            grain = 0.93 + 0.11 * (n_brush_y - 0.5) + 0.05 * (n_macro - 0.5)
            col = base_c[None, None, :] * grain[:, :, None]
            # Oxidized warm antique bronze shading inside deep AO recesses
            crevice = np.clip((0.86 - ao_map) * 1.6, 0.0, 1.0)
            col = col * (1.0 - 0.42 * crevice[:, :, None])
            r_loc = r_val + 0.09 * (n_brush_y - 0.5) + 0.16 * crevice
            e_blend = edge_mask * 0.36
            h_loc = 0.50 + 0.018 * (n_brush_y - 0.5)
        elif mode == "dark_gunmetal":
            # Deep forged matte charcoal gunmetal with blasted tactical micro-texture & subtle silver-graphite bevel wear
            grain = 0.90 + 0.14 * (n_macro - 0.5) + 0.09 * (n_micro - 0.5)
            col = base_c[None, None, :] * grain[:, :, None]
            r_loc = r_val + 0.08 * (n_micro - 0.5) + 0.06 * (1.0 - ao_map)
            e_blend = edge_mask * 0.28
            h_loc = 0.50 + 0.016 * (n_micro - 0.5)
        elif mode == "barrel_steel":
            # Parkerized 6-flute dark steel barrel with longitudinal lathe/flute finish
            grain = 0.92 + 0.12 * (n_brush_y - 0.5) + 0.06 * (n_macro - 0.5)
            col = base_c[None, None, :] * grain[:, :, None]
            r_loc = r_val + 0.08 * (n_brush_y - 0.5)
            e_blend = edge_mask * 0.34
            h_loc = 0.50 + 0.015 * (n_brush_y - 0.5)
        else:
            col = base_c[None, None, :] * (0.94 + 0.08 * n_micro)[:, :, None]
            r_loc = np.full((H, W), r_val, dtype=np.float32)
            e_blend = edge_mask * 0.12
            h_loc = np.full((H, W), 0.50, dtype=np.float32)

        col = col * (1.0 - e_blend[:, :, None]) + edge_c[None, None, :] * e_blend[:, :, None]
        # Subtle physically plausible AO darkening in crevices (not heavy dirt!)
        ao_mul = 0.62 + 0.38 * np.power(ao_map, 0.85)
        col = np.clip(col * ao_mul[:, :, None], 0.0, 1.0)

        bc[mask] = col[mask]
        rough[mask] = np.clip(r_loc[mask], 0.14, 0.94)
        metal[mask] = m_val
        height[mask] = h_loc[mask]

    # ==========================================================================
    # APPLY RAZOR-SHARP V2 CONCEPT HAIRLINE FILIGREE & CNC ENGRAVINGS (0.24 mm!)
    # ==========================================================================
    gold_inlay_rgb = np.array([186.0, 154.0, 92.0], dtype=np.float32) / 255.0
    ceramic_seam_rgb = np.array([96.0, 88.0, 76.0], dtype=np.float32) / 255.0

    if group_name == "Body":
        # 1. Left Upper Receiver Ivory architectural linework (recessed fine dark-taupe hairline)
        is_left_up = (pid_snapped == 25) & (wx > 0.008) & (nrm_w[:, :, 0] > 0.55) & (wz >= 0.0725) & (wz < 0.122)
        if np.any(is_left_up):
            d_lu = sd_segments_2d(wy, wz, SEGS_LU)
            g_lu = np.clip(1.0 - (d_lu - 0.00024) / 0.00032, 0.0, 1.0) * is_left_up.astype(np.float32)
            bc = bc * (1.0 - 0.78 * g_lu[:, :, None]) + ceramic_seam_rgb[None, None, :] * (0.78 * g_lu[:, :, None])
            rough = np.where(g_lu > 0.2, 0.54, rough)
            height -= 0.22 * g_lu

        # 2. Left Lower Receiver & Magwell Matte Dark Gunmetal -> Razor-Fine Champagne-Gold Hairline Inlay!
        is_left_lo = (pid_snapped == 55) & (wx > 0.008) & (nrm_w[:, :, 0] > 0.55) & (wz < 0.0715) & (wz > 0.004)
        if np.any(is_left_lo):
            d_ll = sd_segments_2d(wy, wz, SEGS_LLG)
            g_ll = np.clip(1.0 - (d_ll - 0.00020) / 0.00026, 0.0, 1.0) * is_left_lo.astype(np.float32)
            bc = bc * (1.0 - 0.90 * g_ll[:, :, None]) + gold_inlay_rgb[None, None, :] * (0.90 * g_ll[:, :, None])
            metal = metal * (1.0 - g_ll) + 0.94 * g_ll
            rough = rough * (1.0 - g_ll) + 0.26 * g_ll
            height -= 0.14 * g_ll

        # 3. Right Lower Receiver & Magwell Matte Dark Gunmetal -> Razor-Fine Champagne-Gold Hairline Inlay!
        is_right_lo = (pid_snapped == 55) & (wx < -0.008) & (nrm_w[:, :, 0] < -0.55) & (wz < 0.0758) & (wz > 0.004)
        if np.any(is_right_lo):
            d_rl = sd_segments_2d(wy, wz, SEGS_RLG)
            g_rl = np.clip(1.0 - (d_rl - 0.00020) / 0.00026, 0.0, 1.0) * is_right_lo.astype(np.float32)
            bc = bc * (1.0 - 0.90 * g_rl[:, :, None]) + gold_inlay_rgb[None, None, :] * (0.90 * g_rl[:, :, None])
            metal = metal * (1.0 - g_rl) + 0.94 * g_rl
            rough = rough * (1.0 - g_rl) + 0.26 * g_rl
            height -= 0.14 * g_rl

        # 4. Brushed Champagne-Gold Bolt Carrier (pid == 140) -> TRUE RECESSED Machined Forward-Assist Notches & Gas Ports!
        #    Replaces blocky protruding boxes cleanly with razor-crisp recessed machined dark-bronze cavities!
        is_bolt_right = (pid_snapped == 140) & (wx < -0.009) & (nrm_w[:, :, 0] < -0.45)
        if np.any(is_bolt_right):
            # 6 subtle vertical recessed forward-assist scallop notches (Y = -0.102..-0.123, Z = 0.088..0.0955)
            bolt_notch = np.zeros((H, W), dtype=np.float32)
            for idx_n in range(6):
                ny_c = -0.103 - idx_n * 0.0038
                dy_n = np.abs(wy - ny_c)
                dz_n = np.maximum(0.0, np.abs(wz - 0.0915) - 0.0032)
                d_n = np.sqrt(np.maximum(0.0, dy_n - 0.00065) ** 2 + dz_n ** 2)
                bolt_notch = np.maximum(bolt_notch, np.clip(1.0 - d_n / 0.00045, 0.0, 1.0))
            # 2 crisp recessed circular gas relief ports (Y = -0.135, -0.143, Z = 0.0938, r = 1.6mm)
            bolt_port = np.zeros((H, W), dtype=np.float32)
            for py_c in (-0.134, -0.142):
                d_p = np.sqrt((wy - py_c) ** 2 + (wz - 0.0938) ** 2)
                bolt_port = np.maximum(bolt_port, np.clip(1.0 - (d_p - 0.0014) / 0.0004, 0.0, 1.0))
            cav_m = np.maximum(bolt_notch * 0.85, bolt_port) * is_bolt_right.astype(np.float32)
            dark_bolt_cav = np.array([28.0, 24.0, 18.0], dtype=np.float32) / 255.0
            bc = bc * (1.0 - cav_m[:, :, None]) + dark_bolt_cav[None, None, :] * cav_m[:, :, None]
            rough = rough * (1.0 - cav_m) + 0.65 * cav_m
            metal = metal * (1.0 - cav_m) + 0.45 * cav_m
            height -= 0.34 * cav_m

    elif group_name == "Handguard":
        # Crisp recessed CNC hexagonal panel seam grooves on ivory side & 45° chamfer faces (Concept_V2_04!)
        is_hg_ivory = (pid_snapped == 25) & (np.abs(nrm_w[:, :, 0]) > 0.42) & (wy > -0.535) & (wy < -0.218)
        if np.any(is_hg_ivory):
            d_hg = sd_segments_2d(wy, wz, SEGS_HG)
            g_hg = np.clip(1.0 - (d_hg - 0.00038) / 0.00040, 0.0, 1.0) * is_hg_ivory.astype(np.float32)
            bc = bc * (1.0 - 0.78 * g_hg[:, :, None]) + ceramic_seam_rgb[None, None, :] * (0.78 * g_hg[:, :, None])
            rough = np.where(g_hg > 0.2, 0.58, rough)
            height -= 0.30 * g_hg

    # Generate Normal map from combined micro-surface + hairline CNC engraving height
    nrm_ts = sobel_normal_from_height(height, strength=3.2)

    # Save 4K textures: BC (sRGB), ORM (R=AO, G=Rough, B=Metal), N (Normal), H (Height for v3.2 Micro-POM)
    bc_u8 = np.clip(bc * 255.0, 0, 255).astype(np.uint8)
    orm_u8 = np.clip(np.stack([ao_map, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    nrm_u8 = np.clip(nrm_ts * 255.0, 0, 255).astype(np.uint8)
    h_u8 = np.clip(height * 255.0, 0, 255).astype(np.uint8)

    Image.fromarray(bc_u8, "RGB").save(TEX_DIR / f"T_M16Dawn_{group_name}_BC.png")
    Image.fromarray(orm_u8, "RGB").save(TEX_DIR / f"T_M16Dawn_{group_name}_ORM.png")
    Image.fromarray(nrm_u8, "RGB").save(TEX_DIR / f"T_M16Dawn_{group_name}_N.png")
    Image.fromarray(h_u8, "L").save(TEX_DIR / f"T_M16Dawn_{group_name}_H.png")
    print(f"  SAVED 4K PBR SET: T_M16Dawn_{group_name}_{{BC,ORM,N,H}}.png", flush=True)


def synthesize_golden_crystal_fracture_map(res=1024):
    """Synthesize a crisp 1K Golden-Amber Crystal internal fracture & facet refraction map
    (R=facet sparkle veins, G=internal amber depth clouds, B=crystalline micro-cracks).
    """
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32) / float(res)
    # Voronoi-like crystalline fracture veins using multi-angle sharp ridge folds
    ridge = np.zeros((res, res), dtype=np.float32)
    for k, (ang, fq, w) in enumerate([(0.35, 9.0, 0.45), (1.42, 14.0, 0.35), (2.48, 22.0, 0.25), (0.92, 34.0, 0.15)]):
        u = xx * math.cos(ang) + yy * math.sin(ang)
        v = -xx * math.sin(ang) + yy * math.cos(ang)
        nv = value_noise_2d(u * fq, v * fq, seed=101 + k * 29)
        r = np.power(1.0 - np.abs(nv * 2.0 - 1.0), 4.5)
        ridge += r * w
    ridge = np.clip(ridge, 0.0, 1.0)
    clouds = np.clip(
        0.55 * value_noise_2d(xx * 6.0, yy * 6.0, seed=211) +
        0.30 * value_noise_2d(xx * 13.0, yy * 13.0, seed=223) +
        0.15 * value_noise_2d(xx * 27.0, yy * 27.0, seed=241),
        0.0, 1.0,
    )
    sparkle = np.clip(np.power(ridge, 2.2) * 1.4, 0.0, 1.0)
    rgb = np.clip(np.stack([sparkle, clouds, ridge], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    out = TEX_DIR / "T_M16Dawn_Crystal_Fracture.png"
    Image.fromarray(rgb, "RGB").save(out)
    print(f"  SAVED 1K CRYSTAL MAP: {out}", flush=True)


def main():
    synthesize_atlas("Body")
    synthesize_atlas("Handguard")
    synthesize_golden_crystal_fracture_map(1024)
    print("STEP2_M16_DAWN_PBR_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
