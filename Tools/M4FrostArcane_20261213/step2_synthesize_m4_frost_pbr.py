"""Step 2 (V3 Photoreal Forged Frost-Titanium & Concept-Faithful Hairline Filigree Edition):
Synthesizes 4K Body + 2K Handguard AAA PBR + v3.2 Micro-POM Engraved Height Maps (H)
+ 1K Glacial Crystal Fracture Map for M4A1 Legendary "Frost Arcane" (霜穹秘仪枪身系统 · V3).

V3 Upgrades directly resolving user critique ("偏卡通/廉价、符文较卡通、还原设计图"):
  1. Authentic Forged Brushed Frost-Titanium Metal Palette (NO milky toy-white plastic!):
     - Deep satin cool titanium base sRGB (84, 98, 114) with rich multi-scale anodized mottling,
       longitudinal CNC milling grain, subtle handling micro-scuffs, deep dark steel cavity AO,
       and crisp bright silver-steel chamfer edge wear (matching Concept_V2_01..04).
     - Dark weathered smoked titanium-bronze brass deflector (NO butter-yellow cartoon gold!).
     - Oil-rubbed machined stainless bolt carrier (NO flat white chrome!).
  2. Authentic Concept-V2 Ultra-Fine Laser/CNC Hairline Filigree (0.24mm precision grooves):
     - Completely REMOVES invented giant cartoon magwell snowflake, thick box frames, eye & arrow doodles!
     - Replaces with graceful smooth-sampled flowing double-wave frost lemniscate on left upper front
       (Concept_V2_01/04), slender dignified vertical Nordic spear filigree on right magwell rear panel
       (Concept_V2_02), minimal billet chamfer accents on left magwell & rear shoulder (Concept_V2_03),
       and crisp nested double-triangle CNC emblem on front shroud cheeks (Concept_V2_04).
     - Deep dark etched metal cavity walls + whisper-subtle glacial metallic catch-light (NOT neon marker lines!).
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213")
BAKE_DIR = PROD / "Bake"
TEX_DIR = PROD / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

# V3.2 Calibrated Photoreal Forged Satin Gunmetal-Titanium Palette (1:1 Concept_V2_01..04 under UE 5.8 ACES)
PID_SPECS = {
    # pid: (base_rgb_srgb,   rough, edge_rgb_srgb,   mode,          metallic)
    25:  ((82,   92, 104),   0.39,  (204, 218, 232), "frost_ti",    0.85),  # Forged Satin Frost-Titanium Gunmetal (rich cool steel!)
    40:  ((124, 134, 146),   0.26,  (222, 234, 246), "frost_bright",0.91),  # Machined Satin Steel Accents / Crush Washer / Latch
    65:  ((28,   33,  40),   0.42,  (124, 136, 150), "cryo_slate",  0.82),  # Deep Matte Anodized Midnight Gunmetal (Rails, Dust Cover, Controls)
    80:  ((30,   35,  42),   0.36,  (118, 130, 144), "barrel_steel",0.86),  # Parkerized Heavy 6-Flute Cryo Barrel Steel
    95:  ((6,     9,  14),   0.92,  (16,   20,  28), "cavity",      0.08),  # Deep Shadow Interior Cage Baffle
    115: ((108, 114, 122),   0.30,  (196, 206, 218), "bolt_steel",  0.90),  # Brushed Oil-Rubbed Machined Steel Fluted Bolt Carrier
    135: ((54,   48,  40),   0.43,  (128, 116,  94), "brass_ti",    0.84),  # Dark Weathered Smoked Titanium-Bronze Brass Deflector
    160: ((82,   92, 104),   0.39,  (204, 218, 232), "rune_panel",  0.85),  # Forged Satin Titanium Receiver + Ultra-Fine CNC Filigree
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
    return (n00 * (1.0 - su) + n10 * su) * (1.0 - sv) + (n01 * (1.0 - su) + n11 * su) * sv


def fbm_3d(wx, wy, wz, freq=40.0, seed=7):
    a = value_noise_2d(wx * freq + wz * 0.37 * freq, wy * freq, seed)
    b = value_noise_2d(wy * freq * 2.1, wz * freq * 2.1 + wx * 0.41 * freq, seed + 19)
    c = value_noise_2d(wx * freq * 4.3, wz * freq * 4.3 + wy * 0.29 * freq, seed + 53)
    return 0.54 * a + 0.30 * b + 0.16 * c


def sd_segments_2d(py, pz, segments):
    """Exact analytic minimum Euclidean distance in metres from (py, pz) to a list of ((y0,z0),(y1,z1)) segments."""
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


def build_concept_v2_hairline_filigree():
    """Author refined, museum-grade hairline CNC engravings faithfully reproducing Concept_V2_01..04.
    ZERO giant cartoon snowflakes, ZERO thick box frames, ZERO goofy eye/arrow doodles!
    """
    segs_left_body = []
    segs_right_body = []
    segs_both_body = []
    segs_both_hg = []

    def add_diamond(target, cy, cz, ry, rz):
        add_polyline(target, [(cy - ry, cz), (cy, cz + rz), (cy + ry, cz), (cy, cz - rz)], closed=True)

    # 1. LEFT UPPER RECEIVER FRONT CHEEK (Concept_V2_01 & Concept_V2_04!):
    #    Graceful flowing intertwined double-strand frost wave (smooth 24-segment curves!) running into crystal core
    #    + subtle forward 4-point arcane star + crisp miniature geometric 'M' crest along the upper shoulder bevel.
    wave_a, wave_b = [], []
    n_pts = 24
    for i in range(n_pts + 1):
        t = i / float(n_pts)
        y = -0.146 + t * 0.044  # -0.146 -> -0.102 leading cleanly into crystal bezel!
        # Graceful tapering intertwined double ribbon wave (exact silhouette in Concept_V2_04!)
        env = math.sin(t * math.pi) ** 0.75 * (0.65 + 0.35 * math.sin(t * math.pi * 1.35))
        dz = 0.0042 * math.sin(t * math.pi * 1.85 - 0.35) * env
        wave_a.append((y, 0.0706 + dz))
        wave_b.append((y, 0.0706 - dz * 0.88))
    add_polyline(segs_left_body, wave_a)
    add_polyline(segs_left_body, wave_b)
    # Delicate slender 4-point Nordic star-diamond anchoring the left tail of the wave (Concept_V2_04!)
    add_diamond(segs_left_body, -0.1505, 0.0706, 0.0036, 0.0044)
    segs_left_body += [
        ((-0.1552, 0.0706), (-0.1458, 0.0706)),
        ((-0.1505, 0.0762), (-0.1505, 0.0650)),
        # Crisp geometric 'M' micro-engraving centered cleanly inside the 3D beveled M-crest boss (Concept_V2_04!)
        ((-0.1540, 0.0802), (-0.1380, 0.0802)),
        ((-0.1210, 0.0802), (-0.0970, 0.0802)),
        ((-0.1332, 0.0820), (-0.1314, 0.0858)),
        ((-0.1314, 0.0858), (-0.1295, 0.0830)),
        ((-0.1295, 0.0830), (-0.1276, 0.0858)),
        ((-0.1276, 0.0858), (-0.1258, 0.0820)),
    ]

    # 2. RIGHT MAGWELL REAR RECESSED PANEL (Concept_V2_02!):
    #    Slender, refined vertical Nordic spear-diamond filigree tucked neatly inside the pocket (ZERO cartoon look!)
    my_c = -0.1125
    segs_right_body += [
        # Slender vertical central spear axis
        ((my_c, 0.0115), (my_c, 0.0390)),
        # Upper delicate Nordic chevron ticks
        ((my_c - 0.0052, 0.0348), (my_c, 0.0390)),
        ((my_c + 0.0052, 0.0348), (my_c, 0.0390)),
        ((my_c - 0.0038, 0.0306), (my_c, 0.0338)),
        ((my_c + 0.0038, 0.0306), (my_c, 0.0338)),
        # Lower mirrored slender frost spear barbs
        ((my_c - 0.0044, 0.0165), (my_c, 0.0124)),
        ((my_c + 0.0044, 0.0165), (my_c, 0.0124)),
    ]
    add_diamond(segs_right_body, my_c, 0.0245, 0.0036, 0.0056)
    add_diamond(segs_right_body, my_c, 0.0245, 0.0016, 0.0026)

    # 3. LEFT MAGWELL PANEL (Concept_V2_01 & Concept_V2_04!):
    #    Pure clean forged-titanium billet surface — ONLY subtle angled lower flare seam & crisp upper corner chamfer!
    segs_left_body += [
        ((-0.156, 0.0036), (-0.118, 0.0002)),
        ((-0.118, 0.0002), (-0.112, 0.0030)),
        ((-0.0915, 0.0075), (-0.0915, 0.0385)),
        ((-0.0915, 0.0385), (-0.1025, 0.0435)),
    ]

    # 4. LOWER RECEIVER & 1P RIGHT REAR SHOULDER (Concept_V2_01 & Concept_V2_03!):
    #    Minimal crisp architectural CNC billet trace lines (ZERO cartoon chevrons, ZERO eye/arrow doodles!)
    segs_left_body += [
        ((-0.070, 0.0454), (-0.023, 0.0454)),
        ((-0.023, 0.0454), (-0.017, 0.0406)),
        ((-0.070, 0.0454), (-0.074, 0.0412)),
        ((-0.082, 0.0320), (-0.074, 0.0355)),
    ]
    segs_right_body += [
        # Sleek fine geometric trace under rail & behind brass deflector (1P Hero view Concept_V2_03!)
        ((-0.042, 0.0858), (-0.022, 0.0858)),
        ((-0.042, 0.0858), (-0.037, 0.0828)),
        # Minimal Nordic hourglass micro-hallmark on right rear lower corner (Concept_V2_03!)
        ((0.0102, 0.0442), (0.0138, 0.0468)),
        ((0.0138, 0.0468), (0.0138, 0.0416)),
        ((0.0138, 0.0416), (0.0102, 0.0442)),
        # Crisp minimal architectural line along lower receiver pocket top edge
        ((-0.066, 0.0454), (-0.025, 0.0454)),
        ((-0.025, 0.0454), (-0.018, 0.0408)),
    ]

    # 5. HANDGUARD FRONT SHROUD CHEEK & REAR COLLAR (Concept_V2_04!):
    #    Razor-crisp nested double-triangle CNC emblem on the flat angled front shroud cheek!
    add_polyline(segs_both_hg, [(-0.3652, 0.0888), (-0.3522, 0.0888), (-0.3587, 0.0828)], closed=True)
    add_polyline(segs_both_hg, [(-0.3622, 0.0875), (-0.3552, 0.0875), (-0.3587, 0.0844)], closed=True)
    # Matching subtle lower cheek single-triangle accent (Concept_V2_04!)
    add_polyline(segs_both_hg, [(-0.3642, 0.0558), (-0.3532, 0.0558), (-0.3587, 0.0604)], closed=True)
    # Subtle rear handguard collar architectural mark above QD socket
    segs_both_hg += [
        ((-0.1835, 0.0872), (-0.1795, 0.0902)),
        ((-0.1795, 0.0902), (-0.1755, 0.0872)),
    ]

    return segs_left_body, segs_right_body, segs_both_body, segs_both_hg


SEGS_L_BODY, SEGS_R_BODY, SEGS_BOTH_BODY, SEGS_BOTH_HG = build_concept_v2_hairline_filigree()


def compute_tangent_normal_from_height(h_map, strength=1.25):
    gx = (np.roll(h_map, -1, axis=1) - np.roll(h_map, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h_map, -1, axis=0) - np.roll(h_map, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = gy  # DirectX -Y green convention for UE 5.8!
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)


def synthesize_slot(slot_name: str, res: int):
    print(f"SYNTHESIZING V3 PHOTOREAL FORGED TITANIUM PBR + HAIRLINE FILIGREE: {slot_name} ({res}x{res})...", flush=True)
    pos = np.load(BAKE_DIR / f"{slot_name}_pos.npy")
    nrm = load_rgb8(BAKE_DIR / f"{slot_name}_nrm.png") * 2.0 - 1.0
    pid_raw = load_rgb8(BAKE_DIR / f"{slot_name}_pid.png")[..., 0]
    aoe = load_rgb8(BAKE_DIR / f"{slot_name}_aoedge.png")

    wx, wy, wz = pos[..., 0], pos[..., 1], pos[..., 2]
    nx_w = nrm[..., 0]
    ao_raw = np.clip(aoe[..., 0], 0.08, 1.0)
    # Deepen realistic forged-metal crevice contrast (eliminates flat CG shadow washout!)
    ao = np.clip(ao_raw ** 1.38, 0.14, 1.0)
    edge = np.clip(aoe[..., 1], 0.0, 1.0)
    edge_crisp = np.clip(edge ** 1.25, 0.0, 1.0)
    cavity = np.clip(1.0 - ao, 0.0, 1.0)

    pid_i = np.rint(pid_raw * 255.0).astype(np.int32)
    known = np.array(sorted(PID_SPECS.keys()), dtype=np.int32)
    pid = known[np.argmin(np.abs(pid_i[..., None] - known[None, None, :]), axis=-1)]

    bc = np.zeros((res, res, 3), dtype=np.float32)
    rough = np.full((res, res), 0.38, dtype=np.float32)
    metal = np.full((res, res), 0.88, dtype=np.float32)
    height = np.full((res, res), 0.78, dtype=np.float32)
    rune_glow = np.zeros((res, res), dtype=np.float32)

    # Ultra-fine bead-blasted & precision-brushed gunsmith titanium breakup (ZERO coarse woodgrain bands!)
    n_patina = fbm_3d(wx, wy, wz, 14.0, seed=17) - 0.5          # Broad subtle anodized forging tone clouding
    n_med    = fbm_3d(wx, wy, wz, 52.0, seed=29) - 0.5          # Soft satin sheen / oil patina variation
    n_fine   = fbm_3d(wx, wy, wz, 280.0, seed=43) - 0.5         # Micro bead-blasted titanium metal grain
    brush_long = value_noise_2d(wy * 48.0, wz * 1850.0 + wx * 920.0, seed=91) - 0.5  # Hair-fine CNC brush
    scuff_diag = value_noise_2d(wy * 68.0 + wz * 340.0, wz * 62.0 - wy * 250.0, seed=149) - 0.5
    micro_frost = fbm_3d(wx, wy, wz, 480.0, seed=131) - 0.5

    # Exact analytic vector-SDF for refined Concept V2 hairline filigree on outward side flanks ONLY
    side_mask = np.abs(nx_w) > 0.72
    left_side = nx_w > 0.72
    right_side = nx_w < -0.72

    d_rune = np.full((res, res), 1.0, dtype=np.float32)
    if slot_name == "Body":
        d_both = sd_segments_2d(wy, wz, SEGS_BOTH_BODY)
        d_left = sd_segments_2d(wy, wz, SEGS_L_BODY)
        d_right = sd_segments_2d(wy, wz, SEGS_R_BODY)
        d_rune = np.where(side_mask, d_both, d_rune)
        d_rune = np.where(left_side, np.minimum(d_rune, d_left), d_rune)
        d_rune = np.where(right_side, np.minimum(d_rune, d_right), d_rune)
    else:
        d_hg = sd_segments_2d(wy, wz, SEGS_BOTH_HG)
        outer_hg = (np.abs(nx_w) > 0.62) & (np.abs(wx) > 0.0145)
        d_rune = np.where(outer_hg, d_hg, d_rune)

    # Anti-aliased 0.25mm precision CNC hairline engraving (real milled steel bevel — ZERO thick black marker ink!)
    groove_w = 0.00025
    t_g = np.clip(d_rune / groove_w, 0.0, 1.0)
    rune_carve = 0.5 * (1.0 + np.cos(math.pi * t_g))
    # Crisp 0.16mm electric frost-blue inlaid hairline glow nestled inside the 0.25mm CNC steel groove
    t_i = np.clip(d_rune / 0.00016, 0.0, 1.0)
    rune_inlay = (0.5 * (1.0 + np.cos(math.pi * t_i))) * 0.80
    armor_rune_ok = (pid == 160) | ((slot_name == "Handguard") & (pid == 25))
    rune_carve = np.where(armor_rune_ok, rune_carve, 0.0)
    rune_inlay = np.where(armor_rune_ok, rune_inlay, 0.0)

    for k, (rgb, r_base, edge_rgb, mode, met_v) in PID_SPECS.items():
        m = (pid == k)
        if not np.any(m):
            continue
        col = np.array(rgb, dtype=np.float32) / 255.0
        ecol = np.array(edge_rgb, dtype=np.float32) / 255.0

        if mode in ("frost_ti", "rune_panel"):
            # Silky bead-blasted & hair-brushed forged titanium (albedo calm & clean; tactile variation lives in roughness & AO!)
            var_albedo = 1.0 + n_patina * 0.10 + n_med * 0.06 + brush_long * 0.032 + n_fine * 0.032 + scuff_diag * 0.020
            c_loc = col[None, None, :] * var_albedo[..., None]
            # Deep dark cavity AO + subtle cool steel tint in shadowed CNC pockets (no muddy blue saturation on flats!)
            c_loc = c_loc * (0.36 + 0.64 * ao[..., None])
            frost_patina = np.clip(cavity * 0.50 + micro_frost * 0.10, 0.0, 0.42)[..., None]
            cold_shadow = np.array([0.16, 0.22, 0.30], dtype=np.float32)[None, None, :]
            c_loc = c_loc * (1.0 - frost_patina * 0.20) + cold_shadow * (frost_patina * 0.16)
            # Photoreal roughness breakup drives genuine gunsmith light response without noisy albedo stripes!
            r_loc = r_base + n_patina * 0.11 + n_med * 0.070 + brush_long * 0.030 + scuff_diag * 0.042 + cavity * 0.25
            h_loc = 0.80 + brush_long * 0.012 + n_fine * 0.016 - cavity * 0.22

            if np.any(rune_carve[m] > 0.01):
                rc = rune_carve[..., None]
                ri = rune_inlay[..., None]
                # Authentic CNC-milled titanium groove + vivid icy-blue arcane hairline inlay!
                groove_wall = np.array([0.07, 0.14, 0.24], dtype=np.float32)[None, None, :]
                inlay_col = np.array([0.14, 0.72, 1.00], dtype=np.float32)[None, None, :]
                c_loc = c_loc * (1.0 - rc * 0.50) + groove_wall * (rc * 0.50)
                c_loc = c_loc * (1.0 - ri * 0.62) + inlay_col * (ri * 0.62)
                r_loc = r_loc * (1.0 - rune_carve * 0.28) + 0.22 * (rune_carve * 0.28)
                h_loc = h_loc - rune_carve * 0.44  # Crisp 0.80 -> 0.36 Micro-POM precision milled groove!
                rune_glow[m] = np.maximum(rune_glow[m], rune_inlay[m])

        elif mode == "frost_bright":
            var_a = 1.0 + brush_long * 0.07 + n_patina * 0.10 + n_fine * 0.03
            c_loc = col[None, None, :] * var_a[..., None] * (0.42 + 0.58 * ao[..., None])
            r_loc = r_base + brush_long * 0.04 + n_patina * 0.07 + cavity * 0.20
            h_loc = 0.82 + brush_long * 0.018 - cavity * 0.16

        elif mode == "bolt_steel":
            # Authentic oil-rubbed machined stainless steel bolt carrier (dark oil inside vertical serrations!)
            var_a = 1.0 + brush_long * 0.09 + n_med * 0.12 + scuff_diag * 0.06
            c_loc = col[None, None, :] * var_a[..., None] * (0.28 + 0.72 * ao[..., None])
            r_loc = r_base + brush_long * 0.045 + n_med * 0.08 + cavity * 0.30
            h_loc = 0.78 + brush_long * 0.020 - cavity * 0.25

        elif mode == "cryo_slate":
            # Matte dark anodized aerospace gunmetal (Picatinny rails, controls, sights — with metallic chamfer wear!)
            var_a = 1.0 + n_patina * 0.15 + n_fine * 0.06 + scuff_diag * 0.04
            c_loc = col[None, None, :] * var_a[..., None] * (0.38 + 0.62 * ao[..., None])
            r_loc = r_base + n_patina * 0.09 + n_fine * 0.045 + cavity * 0.22
            h_loc = 0.72 + n_fine * 0.024 - cavity * 0.24

        elif mode == "barrel_steel":
            # Parkerized heavy fluted barrel steel with radial lathe turning rings & dark oil flutes
            lathe = value_noise_2d(wy * 460.0, wz * 34.0, seed=67) - 0.5
            var_a = 1.0 + lathe * 0.07 + n_patina * 0.12 + n_med * 0.08
            c_loc = col[None, None, :] * var_a[..., None] * (0.34 + 0.66 * ao[..., None])
            r_loc = r_base + lathe * 0.04 + n_patina * 0.08 + cavity * 0.24
            h_loc = 0.70 + lathe * 0.022 - cavity * 0.24

        elif mode == "brass_ti":
            # Weathered smoked dark titanium-bronze brass deflector (subtle warm steel patina — ZERO yellow cartoon gold!)
            var_a = 1.0 + brush_long * 0.08 + n_patina * 0.16 + scuff_diag * 0.08
            c_loc = col[None, None, :] * var_a[..., None] * (0.38 + 0.62 * ao[..., None])
            r_loc = r_base + n_patina * 0.10 + scuff_diag * 0.06 + cavity * 0.22
            h_loc = 0.78 + brush_long * 0.020 - cavity * 0.18

        else:  # cavity
            c_loc = np.broadcast_to(col[None, None, :], (res, res, 3)).copy()
            r_loc = np.full((res, res), 0.90, dtype=np.float32)
            h_loc = np.full((res, res), 0.12, dtype=np.float32)

        # Crisp machined bare-steel chamfer edge wear (makes every CNC bevel gleam crisply against satin gunmetal!)
        ew_scale = 0.48 if mode == "cryo_slate" else (0.44 if mode in ("frost_ti", "rune_panel", "barrel_steel", "brass_ti") else 0.34)
        ew = np.clip(edge_crisp * ew_scale * (0.82 + 0.36 * (n_med + 0.5)), 0.0, 0.56)[..., None]
        c_loc = c_loc * (1.0 - ew) + ecol[None, None, :] * ew
        r_loc = np.clip(r_loc - edge_crisp * 0.16, 0.15, 0.92)

        bc[m] = c_loc[m]
        rough[m] = r_loc[m]
        metal[m] = met_v
        height[m] = h_loc[m]

    nrm_out = compute_tangent_normal_from_height(height, strength=1.28)
    mean_nz = float(np.mean(nrm_out[..., 2] * 2.0 - 1.0))
    mask_rgba = np.stack([
        np.clip(edge, 0.0, 1.0),
        np.clip(metal, 0.0, 1.0),
        np.clip(ao, 0.0, 1.0),
        np.clip(rune_glow, 0.0, 1.0),
    ], axis=-1)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"T_M4Frost_{slot_name}_BC.png")
    Image.fromarray(np.clip(rough * 255.0, 14, 248).astype(np.uint8), "L").save(TEX_DIR / f"T_M4Frost_{slot_name}_R.png")
    Image.fromarray(np.clip(nrm_out * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"T_M4Frost_{slot_name}_N.png")
    Image.fromarray(np.clip(mask_rgba * 255.0, 0, 255).astype(np.uint8), "RGBA").save(TEX_DIR / f"T_M4Frost_{slot_name}_Mask.png")

    h_im = Image.fromarray(np.clip(height * 255.0, 0, 255).astype(np.uint8), "L")
    if res > 1024:
        h_im = h_im.resize((1024, 1024), Image.Resampling.LANCZOS)
    h_im.save(TEX_DIR / f"T_M4Frost_{slot_name}_H.png")
    rune_pct = float(np.mean(rune_glow > 0.08) * 100.0)
    print(f"SAVED_FROST_TEX_V3: T_M4Frost_{slot_name} ({res}px) mean_nz={mean_nz:.4f} rune_px={rune_pct:.3f}%", flush=True)


def synthesize_crystal_fracture_map():
    """Seamless 1024x1024 Glacial Ice-Crystal Internal Refraction & Frost-Cleavage Texture (RGBA)."""
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / float(S)

    def periodic_voronoi(n_pts, seed_offset):
        r_loc = np.random.default_rng(20261214 + seed_offset)
        px = r_loc.uniform(0.0, 1.0, n_pts).astype(np.float32)
        py = r_loc.uniform(0.0, 1.0, n_pts).astype(np.float32)
        pv = r_loc.uniform(0.32, 0.94, n_pts).astype(np.float32)
        d1 = np.full((S, S), 1e9, dtype=np.float32)
        d2 = np.full((S, S), 1e9, dtype=np.float32)
        cv = np.zeros((S, S), dtype=np.float32)
        for i in range(n_pts):
            dx = np.abs(xx - px[i]); dx = np.minimum(dx, 1.0 - dx)
            dy = np.abs(yy - py[i]); dy = np.minimum(dy, 1.0 - dy)
            dist = np.sqrt(dx * dx + dy * dy + 1e-8)
            m = dist < d1
            d2 = np.where(m, d1, np.minimum(d2, dist))
            d1 = np.where(m, dist, d1)
            cv = np.where(m, pv[i], cv)
        return d1, d2 - d1, cv

    d1_lo, ed_lo, cv_lo = periodic_voronoi(22, 11)
    d1_hi, ed_hi, cv_hi = periodic_voronoi(68, 103)

    caustic_n = value_noise_2d(xx * 16.0, yy * 16.0, seed=41) * 0.55 + value_noise_2d(xx * 31.0, yy * 31.0, seed=79) * 0.45
    facet_smooth = np.clip(0.34 * cv_lo + 0.36 * cv_hi + 0.30 * caustic_n, 0.0, 1.0)
    veins = np.clip(np.exp(-ed_lo * 54.0) * 0.88 + np.exp(-ed_hi * 76.0) * 0.55, 0.0, 1.0)
    depth = np.clip(1.0 - (d1_lo * 2.6 + d1_hi * 4.0), 0.0, 1.0)
    sp_n = value_noise_2d(xx * 58.0, yy * 58.0, seed=61) * value_noise_2d(xx * 96.0 + 0.2, yy * 96.0 + 0.6, seed=97)
    sparkle = np.clip((sp_n - 0.56) / 0.44, 0.0, 1.0) ** 3.0

    rgba = np.stack([
        np.clip(facet_smooth, 0.0, 1.0),
        np.clip(veins, 0.0, 1.0),
        np.clip(depth, 0.0, 1.0),
        np.clip(sparkle, 0.0, 1.0),
    ], axis=-1)
    out_p = TEX_DIR / "T_M4Frost_Crystal_Fracture.png"
    Image.fromarray(np.clip(rgba * 255.0, 0, 255).astype(np.uint8), "RGBA").save(out_p)
    print(f"SAVED_FROST_CRYSTAL_FRACTURE: {out_p} (1024px RGBA)", flush=True)


if __name__ == "__main__":
    synthesize_slot("Body", 4096)
    synthesize_slot("Handguard", 2048)
    synthesize_crystal_fracture_map()
    print("STEP2_M4_FROST_PBR_SYNTHESIS_V3_COMPLETE", flush=True)
