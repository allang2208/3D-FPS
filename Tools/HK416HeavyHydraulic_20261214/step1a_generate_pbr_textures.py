"""
Step 1A (V4 Pass-5): Synthesize 4K AAA Baked-Curvature/AO PBR Textures for HK416
         "液压重锤重工系统" (HK416HeavyHydraulic_20261214) directly from Cycles OptiX
         linear bake maps (exact M16DawnVerdict Pass-5 pipeline!).

Reads:
  F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/Bake/HH_Armor_{pid,pos,nrm,ao}.png  (4096^2)
  F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/Bake/HH_Thermal_{pos,nrm,ao}.png   (2048^2)

Writes:
  F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/Textures/T_HK416_HeavyHydraulic_{BC,ORM,N}.png          (4096^2)
  F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/Textures/T_HK416_HeavyHydraulic_Thermal_{BC,ORM,N,Mask}.png (2048^2)
"""

from pathlib import Path
import numpy as np
from PIL import Image

PROD = Path(r"F:\FPSGAMEData\ArtProduction\HK416HeavyHydraulic_20261214")
BAKE_DIR = PROD / "Bake"
TEX_DIR = PROD / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

# Exact position decode range matching step1b_build_heavy_hydraulic_blender.py V5 long barrel (mm)
POS_MIN_MM = np.array([-60.0, -160.0, 20.0], dtype=np.float32)
POS_RNG_MM = np.array([120.0,  680.0, 140.0], dtype=np.float32)

# Calibrated Concept F Photoreal Material Specs (UE 5.8 ACES & Blender AgX 1:1 from ALL angles!)
# Real bead-blasted/Cerakote CNC billet stays warm gunmetal-titanium on vertical flanks (Metallic ~0.56)
# while convex machined CNC chamfers jump to bare metallic (0.90) catching crisp silver edge highlights!
# pid: (base_srgb, edge_wear_srgb, rough_base, metallic, mode)
PID_SPECS = {
    30:  ((134, 131, 122), (216, 212, 202), 0.34, 0.56, "tungsten"),   # Concept F Warm Satin Billet Gunmetal-Titanium
    70:  ((202, 142,  40), (244, 204, 112), 0.34, 0.38, "ochre"),      # Concept F Brushed Anodized Industrial Ochre-Brass
    110: ((160, 158, 152), (226, 224, 218), 0.27, 0.66, "titanium"),   # Bright Machined Aerospace Titanium Yokes/Bolts
    145: ((216, 220, 226), (246, 248, 252), 0.09, 0.96, "chrome"),     # Honed Mirror-Chrome Hydraulic Pistons
    175: ((136, 138, 144), (206, 208, 214), 0.34, 0.72, "knurl"),      # Diamond-Knurled Steel Couplings
    210: (( 70,  74,  80), (156, 160, 170), 0.38, 0.60, "dark_steel"), # Forged Gunmetal Steel (Tank Brake/Slots)
    242: (( 18,  20,  23), ( 44,  48,  54), 0.74, 0.26, "cavity"),     # Deep Shadow Recess / Bore Interior
}
PID_KEYS = np.array(sorted(PID_SPECS.keys()), dtype=np.float32)


def load_rgb8(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0


def load_pos16(path: Path) -> np.ndarray:
    try:
        import cv2
        im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if im is not None and im.dtype == np.uint16:
            arr = im[:, :, ::-1].astype(np.float32) / 65535.0
        elif im is not None:
            arr = im[:, :, ::-1].astype(np.float32) / 255.0
        else:
            arr = load_rgb8(path)
    except Exception:
        arr = load_rgb8(path)
    return arr * POS_RNG_MM[None, None, :] + POS_MIN_MM[None, None, :]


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


def box_blur_2d(arr: np.ndarray, radius: int = 2) -> np.ndarray:
    """Fast separable box blur using numpy cumulative sums."""
    if radius <= 0:
        return arr
    k = 2 * radius + 1
    p = np.pad(arr, ((radius, radius), (radius, radius)), mode="edge")
    cs = np.cumsum(p, axis=0, dtype=np.float64)
    cs = np.vstack([np.zeros((1, cs.shape[1]), dtype=np.float64), cs])
    v = (cs[k:, :] - cs[:-k, :]) / float(k)
    cs2 = np.cumsum(v, axis=1, dtype=np.float64)
    cs2 = np.hstack([np.zeros((cs2.shape[0], 1), dtype=np.float64), cs2])
    out = (cs2[:, k:] - cs2[:, :-k]) / float(k)
    return out.astype(np.float32)


def compute_normal_edge_wear(nrm01: np.ndarray, ao: np.ndarray) -> np.ndarray:
    """Compute crisp CNC chamfer edge-wear mask directly from baked normal discontinuities & AO!"""
    n = nrm01 * 2.0 - 1.0
    # Multi-scale Sobel-like gradient of object-space normal (radius 1px + radius 3px)
    gx1 = np.linalg.norm(np.roll(n, -1, axis=1) - np.roll(n, 1, axis=1), axis=2)
    gy1 = np.linalg.norm(np.roll(n, -1, axis=0) - np.roll(n, 1, axis=0), axis=2)
    g1 = np.sqrt(gx1 * gx1 + gy1 * gy1)

    gx3 = np.linalg.norm(np.roll(n, -3, axis=1) - np.roll(n, 3, axis=1), axis=2)
    gy3 = np.linalg.norm(np.roll(n, -3, axis=0) - np.roll(n, 3, axis=0), axis=2)
    g3 = np.sqrt(gx3 * gx3 + gy3 * gy3)

    # Combine fine crisp bevel crease + wider chamfer shoulder, suppressed inside deep concave AO cavities!
    edge_raw = np.clip(g1 * 1.15 + g3 * 0.55, 0.0, 1.5)
    edge_smooth = box_blur_2d(edge_raw, radius=2)
    convex_gate = np.clip((ao - 0.52) / 0.34, 0.0, 1.0)
    wear = np.clip((edge_smooth - 0.14) / 0.52, 0.0, 1.0) * convex_gate
    return wear.astype(np.float32)


def height_to_tangent_normal(h: np.ndarray, strength: float = 1.0) -> np.ndarray:
    """Convert scalar height field to OpenGL (+Y up) tangent-space normal RGB in [0, 1].
    (step2_import_heavy_hydraulic_ue.py sets flip_green_channel=True for UE DX convention!)
    """
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy  # OpenGL +Y up
    nz = np.ones_like(h, dtype=np.float32)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    return np.stack([nx * inv_l * 0.5 + 0.5, ny * inv_l * 0.5 + 0.5, nz * inv_l * 0.5 + 0.5], axis=-1)


def save_rgb8(arr01: np.ndarray, path: Path):
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(path, compress_level=4)
    print(f"WROTE_TEX: {path} ({u8.shape[1]}x{u8.shape[0]})", flush=True)


def synthesize_armor_4k():
    print("=== Synthesizing 4K Baked PBR Atlas (T_HK416_HeavyHydraulic_{BC,ORM,N}) ===", flush=True)
    pid_raw = load_rgb8(BAKE_DIR / "HH_Armor_pid.png")[:, :, 0] * 255.0
    pos_mm  = load_pos16(BAKE_DIR / "HH_Armor_pos.png")
    nrm_obj = load_rgb8(BAKE_DIR / "HH_Armor_nrm.png")
    ao_raw  = load_rgb8(BAKE_DIR / "HH_Armor_ao.png")[:, :, 0]

    H, W = pid_raw.shape
    px, py, pz = pos_mm[:, :, 0], pos_mm[:, :, 1], pos_mm[:, :, 2]

    # Snap each texel cleanly to nearest discrete PID
    diffs = np.abs(pid_raw[:, :, None] - PID_KEYS[None, None, :])
    nearest_idx = np.argmin(diffs, axis=2)
    pid_snapped = PID_KEYS[nearest_idx]

    # Smooth baked AO slightly & lift floor cleanly so crevices read rich without turning muddy black
    ao_clean = np.clip(box_blur_2d(ao_raw, radius=1), 0.14, 1.0)
    # Sculpted edge wear from real CNC chamfer normals!
    edge_wear = compute_normal_edge_wear(nrm_obj, ao_clean)

    # Seamless 3D rifle-space axial CNC brushing + bead-blast micro-grain + subtle oil mottling
    axial_grain = (
        0.55 * value_noise_2d(py * 0.085, (px + pz) * 1.45, seed=101)
        + 0.30 * value_noise_2d(py * 0.22, (px - pz) * 3.10, seed=202)
        + 0.15 * value_noise_2d(px * 2.4 + pz * 2.4, py * 0.9, seed=303)
    )
    bead_blast = (
        0.60 * value_noise_2d(px * 2.8 + py * 2.8, pz * 2.8 + py * 1.3, seed=404)
        + 0.40 * value_noise_2d(px * 6.5, py * 6.5 + pz * 3.7, seed=505)
    )
    macro_var = value_noise_2d(py * 0.018 + px * 0.02, pz * 0.025, seed=606)
    # Break edge wear organically with fine noise so bevel highlights look like real machined wear!
    wear_mod = np.clip(edge_wear * (0.72 + 0.56 * bead_blast), 0.0, 1.0)

    # 3D cylindrical diamond knurling pattern for PID_KNURL (175) hydraulic couplings!
    # Compute local angle around upper/lower piston rods (X=±25.4, Z=94.5 or 64.5)
    rx = np.abs(px) - 25.4
    rz_up = pz - 94.5
    rz_dn = pz - 64.5
    rz = np.where(np.abs(rz_up) < np.abs(rz_dn), rz_up, rz_dn)
    ang_rod = np.arctan2(rz, rx) * 4.35  # circumference arc-length in mm (~27.3mm / 2pi = 4.35mm)
    kn_u = (py + ang_rod) * 1.35
    kn_v = (py - ang_rod) * 1.35
    # Crisp 45-degree raised diamond pyramids
    du = np.abs(2.0 * (kn_u - np.floor(kn_u)) - 1.0)
    dv = np.abs(2.0 * (kn_v - np.floor(kn_v)) - 1.0)
    knurl_h = np.clip(1.0 - np.maximum(du, dv) * 1.08, 0.0, 1.0)

    bc    = np.zeros((H, W, 3), dtype=np.float32)
    rough = np.full((H, W), 0.35, dtype=np.float32)
    metal = np.full((H, W), 0.80, dtype=np.float32)
    ao_out = ao_clean.copy()
    bump_h = np.zeros((H, W), dtype=np.float32)

    for pid_val, (b_rgb, e_rgb, r_base, m_base, mode) in PID_SPECS.items():
        mask = (pid_snapped == pid_val)
        if not np.any(mask):
            continue
        b_col = np.array(b_rgb, dtype=np.float32) / 255.0
        e_col = np.array(e_rgb, dtype=np.float32) / 255.0

        ag = axial_grain[mask]
        bb = bead_blast[mask]
        mv = macro_var[mask]
        ao_m = ao_clean[mask]
        wm = wear_mod[mask]

        if mode == "tungsten":
            # Silky micro-bead-blasted 7075-T6 CNC aerospace billet gunmetal-titanium (zero streaky noise at 4x macro!)
            grain = 0.965 + 0.032 * ag + 0.030 * (bb - 0.5) + 0.035 * (mv - 0.5)
            col = b_col[None, :] * grain[:, None]
            # Crisp bright machined metallic edge wear along every CNC chamfer!
            col = col * (1.0 - wm[:, None] * 0.72) + e_col[None, :] * (wm[:, None] * 0.72)
            crev = np.clip(0.48 + 0.52 * ao_m, 0.40, 1.0)
            col *= crev[:, None]
            r_v = np.clip(r_base + 0.035 * (bb - 0.5) - 0.14 * wm + 0.14 * (1.0 - ao_m), 0.17, 0.58)
            m_v = np.clip(m_base + 0.34 * wm - 0.14 * (1.0 - ao_m), 0.40, 0.92)
            h_v = 0.025 * ag + 0.032 * bb + 0.08 * wm
        elif mode == "ochre":
            # Silky aerospace anodized industrial ochre-brass with champagne-gold chamfer edge wear!
            grain = 0.965 + 0.035 * ag + 0.025 * (bb - 0.5) + 0.035 * (mv - 0.5)
            col = b_col[None, :] * grain[:, None]
            col = col * (1.0 - wm[:, None] * 0.62) + e_col[None, :] * (wm[:, None] * 0.62)
            crev = np.clip(0.52 + 0.48 * ao_m, 0.44, 1.0)
            col *= crev[:, None]
            r_v = np.clip(r_base + 0.035 * (bb - 0.5) - 0.12 * wm + 0.14 * (1.0 - ao_m), 0.18, 0.56)
            m_v = np.clip(m_base + 0.40 * wm - 0.10 * (1.0 - ao_m), 0.26, 0.86)
            h_v = 0.028 * ag + 0.028 * bb + 0.07 * wm
        elif mode == "titanium":
            # Smooth machined titanium clevis clamps, gland collars & Torx socket bolts
            grain = 0.968 + 0.035 * ag + 0.025 * (bb - 0.5)
            col = b_col[None, :] * grain[:, None]
            col = col * (1.0 - wm[:, None] * 0.58) + e_col[None, :] * (wm[:, None] * 0.58)
            crev = np.clip(0.55 + 0.45 * ao_m, 0.45, 1.0)
            col *= crev[:, None]
            r_v = np.clip(r_base + 0.030 * (ag - 0.5) - 0.09 * wm + 0.12 * (1.0 - ao_m), 0.14, 0.46)
            m_v = np.clip(m_base + 0.26 * wm - 0.10 * (1.0 - ao_m), 0.54, 0.94)
            h_v = 0.030 * ag + 0.025 * bb
        elif mode == "chrome":
            # Mirror-honed hydraulic piston shafts with subtle axial linear motion streaks
            grain = 0.95 + 0.08 * ag
            col = b_col[None, :] * grain[:, None]
            crev = np.clip(0.76 + 0.24 * ao_m, 0.70, 1.0)
            col *= crev[:, None]
            r_v = np.clip(r_base + 0.045 * (ag - 0.5) + 0.06 * (1.0 - ao_m), 0.05, 0.22)
            m_v = np.full_like(r_v, m_base)
            h_v = 0.08 * ag
        elif mode == "knurl":
            # True 3D diamond-knurled stainless hydraulic micro-couplings!
            kh = knurl_h[mask]
            col = (b_col[None, :] * (0.48 + 0.62 * kh[:, None])) * (0.62 + 0.38 * ao_m[:, None])
            col = col * (1.0 - kh[:, None] * 0.25) + e_col[None, :] * (kh[:, None] * 0.25)
            r_v = np.clip(0.54 - 0.30 * kh + 0.10 * (1.0 - ao_m), 0.18, 0.65)
            m_v = np.clip(0.62 + 0.30 * kh, 0.58, 0.94)
            ao_out[mask] = np.clip(ao_m * (0.42 + 0.58 * kh), 0.14, 1.0)
            h_v = 1.65 * kh
        elif mode == "dark_steel":
            # Forged dark gunmetal steel (muzzle brake, rails, recessed slide tracks) with crisp edge silver!
            grain = 0.88 + 0.16 * ag + 0.08 * (bb - 0.5)
            col = b_col[None, :] * grain[:, None]
            col = col * (1.0 - wm[:, None] * 0.55) + e_col[None, :] * (wm[:, None] * 0.55)
            crev = np.clip(0.42 + 0.58 * ao_m, 0.30, 1.0)
            col *= crev[:, None]
            r_v = np.clip(r_base + 0.08 * (bb - 0.5) - 0.12 * wm + 0.16 * (1.0 - ao_m), 0.20, 0.68)
            m_v = np.clip(m_base + 0.12 * wm - 0.20 * (1.0 - ao_m), 0.45, 0.92)
            h_v = 0.28 * bb + 0.16 * ag
        else:  # cavity
            col = b_col[None, :] * (0.75 + 0.25 * ao_m[:, None])
            r_v = np.full_like(ao_m, r_base)
            m_v = np.full_like(ao_m, m_base)
            h_v = 0.06 * bb

        bc[mask] = np.clip(col, 0.0, 1.0)
        rough[mask] = r_v
        metal[mask] = m_v
        bump_h[mask] = h_v

    nrm_tan = height_to_tangent_normal(bump_h, strength=1.55)
    orm = np.stack([np.clip(ao_out, 0.0, 1.0), np.clip(rough, 0.04, 0.96), np.clip(metal, 0.0, 1.0)], axis=-1)

    save_rgb8(bc,      TEX_DIR / "T_HK416_HeavyHydraulic_BC.png")
    save_rgb8(orm,     TEX_DIR / "T_HK416_HeavyHydraulic_ORM.png")
    save_rgb8(nrm_tan, TEX_DIR / "T_HK416_HeavyHydraulic_N.png")


def synthesize_thermal_2k():
    print("=== Synthesizing 2K Rainbow Heat-Blued Titanium Barrel (Concept F Exact Gradient!) ===", flush=True)
    pos_mm  = load_pos16(BAKE_DIR / "HH_Thermal_pos.png")
    nrm_obj = load_rgb8(BAKE_DIR / "HH_Thermal_nrm.png")
    ao_raw  = load_rgb8(BAKE_DIR / "HH_Thermal_ao.png")[:, :, 0]

    H, W = ao_raw.shape
    px, py, pz = pos_mm[:, :, 0], pos_mm[:, :, 1], pos_mm[:, :, 2]

    # Exact Concept F LONG-BARREL heat-blued temper axis (Y=178..374mm = 196mm!):
    #   t=0.0 (rear Y=178mm, near ochre hydraulics) -> DEEP ELECTRIC COBALT-ROYAL BLUE!
    #   t=0.36 (mid-rear Y=248mm)                   -> IRIDESCENT ROYAL VIOLET!
    #   t=0.58 (mid-front Y=292mm)                  -> TEMPERED ROSE-COPPER!
    #   t=0.78..1.0 (front Y=330..374mm, muzzle)    -> BURNISHED BRONZE-GOLD & STRAW TITANIUM!
    t_raw = np.clip((py - 178.0) / (374.0 - 178.0), 0.0, 1.0)
    # Organic thermal waviness along circumference so color bands shimmer like real heat-tempered titanium!
    ang = np.arctan2(pz - 79.55, px)
    wave = 0.042 * np.sin(ang * 3.0 + 0.6) + 0.025 * np.cos(ang * 5.0 - 0.9)
    fine = value_noise_2d(ang * 6.0, py * 0.14, seed=777)
    t = np.clip(t_raw + wave + 0.03 * (fine - 0.5), 0.0, 1.0)

    # Multi-stop thin-film titanium interference palette calibrated 1:1 to Concept F (deep rich iridescence!)
    stops = np.array([0.00, 0.24, 0.42, 0.58, 0.76, 0.91, 1.00], dtype=np.float32)
    cols = np.array([
        [0.07, 0.16, 0.48],  # 0.00: Deep cobalt blue (rear near hydraulics)
        [0.12, 0.28, 0.68],  # 0.24: Electric royal blue
        [0.36, 0.15, 0.50],  # 0.42: Iridescent violet
        [0.58, 0.23, 0.30],  # 0.58: Rose-magenta copper
        [0.68, 0.45, 0.20],  # 0.76: Burnished bronze-gold
        [0.58, 0.46, 0.28],  # 0.91: Warm straw titanium
        [0.44, 0.40, 0.34],  # 1.00: Tempered titanium muzzle ferrule
    ], dtype=np.float32)

    bc = np.zeros((H, W, 3), dtype=np.float32)
    for c in range(3):
        bc[:, :, c] = np.interp(t, stops, cols[:, c])

    ao_clean = np.clip(box_blur_2d(ao_raw, radius=1), 0.15, 1.0)
    rim_wear = compute_normal_edge_wear(nrm_obj, ao_clean)

    # Fine circumferential lathe-turning micro-grain on titanium sleeve!
    lathe = 0.55 * value_noise_2d(ang * 3.5, py * 2.6, seed=888) + 0.45 * value_noise_2d(ang * 8.0, py * 6.5, seed=999)
    bc *= (0.88 + 0.20 * lathe)[:, :, None]

    # Crisp machined bright metallic bevel highlights around all 120 circular cooling holes!
    rim_col = np.array([0.84, 0.80, 0.74], dtype=np.float32)
    bc = bc * (1.0 - rim_wear[:, :, None] * 0.52) + rim_col[None, None, :] * (rim_wear[:, :, None] * 0.52)
    # Rich dark shadow inside bore walls
    bc *= np.clip(0.36 + 0.64 * ao_clean, 0.26, 1.0)[:, :, None]

    rough = np.clip(0.24 + 0.08 * (lathe - 0.5) - 0.09 * rim_wear + 0.18 * (1.0 - ao_clean), 0.12, 0.55)
    metal = np.clip(0.92 + 0.05 * rim_wear - 0.14 * (1.0 - ao_clean), 0.70, 0.98)
    orm = np.stack([ao_clean, rough, metal], axis=-1)
    nrm_tan = height_to_tangent_normal(0.32 * lathe + 0.18 * rim_wear, strength=1.15)

    # Thermal heat-glow mask (R=axial hot zone envelope peaking mid-barrel, G=forging shimmer, B=port bevel)
    heat_env = np.exp(-((t_raw - 0.48) / 0.42) ** 2).astype(np.float32)
    shimmer = np.clip(0.35 + 0.65 * value_noise_2d(ang * 5.0, py * 0.35, seed=1111), 0.0, 1.0)
    mask_rgb = np.stack([heat_env, shimmer, np.clip(1.0 - ao_clean, 0.0, 1.0)], axis=-1)

    save_rgb8(np.clip(bc, 0.0, 1.0), TEX_DIR / "T_HK416_HeavyHydraulic_Thermal_BC.png")
    save_rgb8(orm,                   TEX_DIR / "T_HK416_HeavyHydraulic_Thermal_ORM.png")
    save_rgb8(nrm_tan,               TEX_DIR / "T_HK416_HeavyHydraulic_Thermal_N.png")
    save_rgb8(mask_rgb,              TEX_DIR / "T_HK416_HeavyHydraulic_Thermal_Mask.png")


if __name__ == "__main__":
    synthesize_armor_4k()
    synthesize_thermal_2k()
    print("V4_PASS5_PBR_SYNTHESIS_COMPLETE", flush=True)
