"""Step 2 (Pass 3 - AAA Machined Steel & Glass-Smooth Forged Carbon PBR):
Synthesize 4K AAA PBR textures (BaseColor, ORM, Normal) for Chassis & Barrel
for M16A2 "Astral Orrery · V4" (星陨仪轨 · 方形精切枪管 · 无补偿器).

Pass 3 Material Craft Upgrades:
  - Forged Carbon: Glass-smooth clearcoat resin surface (zero bumpy foil normals!) with crisp
    high-contrast dark-obsidian resin + sharp angular pewter chopped-tow flakes + anisotropic gloss.
  - Bare Cold-Milled Steel (Barrel & Clamps): Fine longitudinal 4K CNC brushing, razor-sharp
    45° chamfer edge specular lift, authentic gunmetal steel roughness modulation (0.18..0.34).
  - Monolithic Machined Brushed Steel Frame (Platinum Trim): Taut aerospace satin billet finish
    with fine directional brush hairlines and crisp edge highlight contrast.
  - Matte Midnight Navy-Slate Anodized Armor: Silky bead-blast aerospace aluminum with subtle
    CNC panel seam hairlines and micro-edge sheen.
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
BAKE_DIR = PROD / "Bake"
TEX_DIR = PROD / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

POS_MIN = np.array([-0.10, -0.82, -0.05], dtype=np.float32)
POS_RNG = np.array([ 0.20,  0.92,  0.30], dtype=np.float32)

# Calibrated AAA Photoreal Steel & Aerospace Material Specs (1:1 Concept_V4_01..04 under AgX / UE5 ACES)
# pid: (base_srgb, rough, edge_srgb, metallic, grain_mode)
PID_SPECS = {
    25:  (( 32,  38,  56), 0.32, (118, 134, 168), 0.76, "navy_anodized"),    # Stealth Matte Midnight Navy-Slate Anodized Aluminum
    55:  (( 26,  29,  35), 0.42, ( 98, 106, 118), 0.82, "dark_gunmetal"),    # Matte Dark Forged Gunmetal (lower receiver, rails, controls)
    80:  (( 15,  17,  21), 0.22, ( 68,  76,  88), 0.18, "forged_carbon"),    # Glass-Smooth Resin Marbled Forged Carbon Fiber
    95:  (( 78,  84,  94), 0.26, (186, 196, 210), 0.93, "barrel_ti"),        # Bare Cold-Milled Brushed Gunmetal-Steel Square Barrel
    110: (( 88,  95, 106), 0.28, (198, 208, 222), 0.94, "clamp_ti"),         # Precision CNC Machined Titanium-Steel Clamps & Stator Hubs
    130: ((188, 196, 208), 0.20, (244, 248, 255), 0.96, "platinum_trim"),    # Brushed Machined Stainless/Platinum Steel Frame & Gimbal Rings
    155: ((162, 138,  98), 0.24, (226, 208, 162), 0.95, "champagne_gold"),   # Muted Satin Champagne-Bronze Seam Inlays & Inner Ring
    180: ((  6,   8,  11), 0.84, ( 22,  26,  32), 0.35, "cavity_dark"),      # Deep Shadow Bore, Rifling & Recessed Intake Pockets
}
PID_KEYS = np.array(sorted(PID_SPECS.keys()), dtype=np.float32)


def load_rgb8(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0


def load_pos16(path: Path) -> np.ndarray:
    import cv2
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if im is None:
        arr = load_rgb8(path)
    elif im.dtype == np.uint16:
        arr = im[:, :, ::-1].astype(np.float32) / 65535.0
    else:
        arr = im[:, :, ::-1].astype(np.float32) / 255.0
    return arr * POS_RNG[None, None, :] + POS_MIN[None, None, :]


def hash_2d(ix: np.ndarray, iy: np.ndarray, seed: int = 1) -> np.ndarray:
    x64 = ix.astype(np.int64)
    y64 = iy.astype(np.int64)
    n = (x64 * 374761393 + y64 * 668265263 + int(seed) * 1442695041) & 0x7FFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0x7FFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def value_noise_2d(u: np.ndarray, v: np.ndarray, seed: int = 1) -> np.ndarray:
    iu = np.floor(u).astype(np.int32)
    iv = np.floor(v).astype(np.int32)
    fu = u - iu
    fv = v - iv
    su = fu * fu * (3.0 - 2.0 * fu)
    sv = fv * fv * (3.0 - 2.0 * fv)
    n00 = hash_2d(iu, iv, seed)
    n10 = hash_2d(iu + 1, iv, seed)
    n01 = hash_2d(iu, iv + 1, seed)
    n11 = hash_2d(iu + 1, iv + 1, seed)
    return (n00 * (1.0 - su) + n10 * su) * (1.0 - sv) + (n01 * (1.0 - su) + n11 * su) * sv


def fbm_3d(wx, wy, wz, freq=48.0, seed=11):
    a = value_noise_2d(wx * freq + wz * 0.39 * freq, wy * freq, seed)
    b = value_noise_2d(wy * freq * 2.15, wz * freq * 2.15 + wx * 0.43 * freq, seed + 17)
    c = value_noise_2d(wx * freq * 4.4, wz * freq * 4.4 + wy * 0.31 * freq, seed + 47)
    return 0.54 * a + 0.30 * b + 0.16 * c


def forged_carbon_3d(wx, wy, wz):
    """Crisp angular chopped-tow Forged Carbon Fiber laminate (strictly flat resin polish —
    high contrast anisotropic specular flakes, ZERO crumpled rock height bumps!).
    """
    u0 = (wy * 170.0 + wx * 74.0)
    v0 = (wz * 170.0 - wx * 88.0)
    # Minimal subtle warp keeps carbon tow shards crisp & angular like real Lamborghini/aerospace forged composite!
    warp_u = (value_noise_2d(u0 * 0.35, v0 * 0.35, 201) - 0.5) * 0.55
    warp_v = (value_noise_2d(u0 * 0.35 + 9.3, v0 * 0.35 - 4.1, 211) - 0.5) * 0.55
    uw = u0 + warp_u
    vw = v0 + warp_v

    iu = np.floor(uw).astype(np.int32)
    iv = np.floor(vw).astype(np.int32)
    best_d = np.full_like(uw, 1e9, dtype=np.float32)
    best_id = np.zeros_like(uw, dtype=np.float32)
    best_ang = np.zeros_like(uw, dtype=np.float32)

    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx = iu + dx
            cy = iv + dy
            px = cx + hash_2d(cx, cy, 301) * 0.85 + 0.075
            py = cy + hash_2d(cx, cy, 313) * 0.85 + 0.075
            d = (uw - px) ** 2 + (vw - py) ** 2
            closer = d < best_d
            best_d = np.where(closer, d, best_d)
            best_id = np.where(closer, hash_2d(cx, cy, 331), best_id)
            best_ang = np.where(closer, hash_2d(cx, cy, 349) * math.pi, best_ang)

    ca = np.cos(best_ang)
    sa = np.sin(best_ang)
    fiber = value_noise_2d((uw * ca - vw * sa) * 2.2, (uw * sa + vw * ca) * 16.0, 367)

    # Crisp bimodal flake reflectance: deep obsidian matrix + selective shimmering pewter tow chips!
    flake_raw = 0.65 * best_id + 0.35 * fiber
    shimmer = np.power(np.clip((flake_raw - 0.18) / 0.82, 0.0, 1.0), 2.15)
    return shimmer, fiber


def sobel_normal_from_height(h_map: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = np.roll(h_map, -1, axis=1) - np.roll(h_map, 1, axis=1)
    gy = np.roll(h_map, -1, axis=0) - np.roll(h_map, 1, axis=0)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(h_map, dtype=np.float32)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    return np.stack([nx * inv_l * 0.5 + 0.5, ny * inv_l * 0.5 + 0.5, nz * inv_l * 0.5 + 0.5], axis=-1)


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
        dmin = np.minimum(dmin, np.sqrt(ey * ey + ez * ez + 1e-12))
    return dmin


# Crisp aerospace CNC panel seam grooves matching Concept_V4_04 & 01
NAVY_PANEL_SEAMS = [
    ((-0.418, 0.118), (-0.388, 0.137)),   # iconic 45° diagonal armor seam behind front aero transition!
    ((-0.578, 0.118), (-0.562, 0.133)),   # subtle mid-blade technical break line
    ((-0.418, 0.064), (-0.392, 0.058)),   # matching diagonal lower-blade transition seam
    ((-0.095, 0.072), (-0.095, 0.122)),   # rear receiver parting line
    ((-0.036, 0.118), (-0.036, 0.169)),   # rear aero tower technical seam
]


def synthesize_atlas(group_name: str):
    print(f"SYNTHESIZING PASS-3 AAA 4K PBR: {group_name}...", flush=True)
    pid_raw = load_rgb8(BAKE_DIR / f"{group_name}_pid.png")[:, :, 0] * 255.0
    ao_map  = np.clip(load_rgb8(BAKE_DIR / f"{group_name}_ao.png")[:, :, 0], 0.0, 1.0)
    nrm_w   = load_rgb8(BAKE_DIR / f"{group_name}_nrm.png") * 2.0 - 1.0
    pos_w   = load_pos16(BAKE_DIR / f"{group_name}_pos.png")

    H, W = pid_raw.shape
    wx, wy, wz = pos_w[:, :, 0], pos_w[:, :, 1], pos_w[:, :, 2]

    diffs = np.abs(pid_raw[:, :, None] - PID_KEYS[None, None, :])
    pid_snapped = PID_KEYS[np.argmin(diffs, axis=-1)].astype(np.int32)

    # Fine 4K world-space CNC surface textures (anisotropic brushed grain + micro-wear)
    n_macro = fbm_3d(wx, wy, wz, freq=28.0, seed=19)
    n_micro = fbm_3d(wx, wy, wz, freq=220.0, seed=43)
    # Ultra-fine directional longitudinal CNC steel brush grain (along Y barrel axis!)
    n_brush_y = 0.65 * value_noise_2d(wy * 38.0, (wx + wz) * 980.0, seed=79) + \
                0.35 * value_noise_2d(wy * 85.0, (wx - wz) * 1450.0, seed=113)
    # Very restrained crisp micro-handling hairlines (subtle AAA realism, never noisy!)
    n_scratch = value_noise_2d(wy * 95.0 + wz * 36.0, wz * 420.0 - wy * 16.0, seed=97)
    scratch_mask = np.clip((n_scratch - 0.89) * 9.0, 0.0, 1.0) * np.clip(n_macro * 1.4 - 0.35, 0.0, 1.0)

    # Razor-sharp geometric chamfer/edge curvature detector (both 1px crisp ridge & 2px soft shoulder!)
    dnx1 = np.abs(np.roll(nrm_w, -1, axis=1) - np.roll(nrm_w, 1, axis=1)).sum(axis=-1)
    dny1 = np.abs(np.roll(nrm_w, -1, axis=0) - np.roll(nrm_w, 1, axis=0)).sum(axis=-1)
    dnx2 = np.abs(np.roll(nrm_w, -2, axis=1) - np.roll(nrm_w, 2, axis=1)).sum(axis=-1)
    dny2 = np.abs(np.roll(nrm_w, -2, axis=0) - np.roll(nrm_w, 2, axis=0)).sum(axis=-1)
    edge_crisp = np.clip((dnx1 + dny1 - 0.10) * 2.4, 0.0, 1.0)
    edge_wide  = np.clip((dnx2 + dny2 - 0.14) * 1.5, 0.0, 1.0)
    edge_mask  = np.maximum(edge_crisp, edge_wide * 0.55)

    # Suppress false edge glow across PID boundaries
    dpid = (np.abs(np.roll(pid_snapped, -2, axis=1) - pid_snapped) +
            np.abs(np.roll(pid_snapped,  2, axis=1) - pid_snapped) +
            np.abs(np.roll(pid_snapped, -2, axis=0) - pid_snapped) +
            np.abs(np.roll(pid_snapped,  2, axis=0) - pid_snapped))
    edge_mask = np.where(dpid > 0, 0.0, edge_mask)

    bc = np.zeros((H, W, 3), dtype=np.float32)
    rough = np.zeros((H, W), dtype=np.float32)
    metal = np.zeros((H, W), dtype=np.float32)
    height = np.full((H, W), 0.50, dtype=np.float32)

    if np.any(pid_snapped == 80):
        fc_shimmer, fc_fiber = forged_carbon_3d(wx, wy, wz)

    for pid_val, (rgb_s, r_val, edge_s, m_val, mode) in PID_SPECS.items():
        mask = (pid_snapped == pid_val)
        if not np.any(mask):
            continue
        base_c = np.array(rgb_s, dtype=np.float32) / 255.0
        edge_c = np.array(edge_s, dtype=np.float32) / 255.0

        if mode == "navy_anodized":
            # Silky bead-blasted midnight navy-slate aerospace aluminum with crisp bevel silver highlight!
            tone = 0.92 + 0.12 * n_macro + 0.04 * (n_micro - 0.5)
            col = base_c[None, None, :] * tone[:, :, None]
            ew = edge_mask * 0.42
            col = col * (1.0 - ew[:, :, None]) + edge_c[None, None, :] * ew[:, :, None]
            col = col + scratch_mask[:, :, None] * 0.045
            r_out = np.clip(r_val + (n_macro - 0.5) * 0.06 - edge_mask * 0.12 - scratch_mask * 0.06, 0.14, 0.54)
            m_out = np.full_like(r_out, m_val)
            h_out = 0.50 + (n_micro - 0.5) * 0.022 - scratch_mask * 0.020

        elif mode == "forged_carbon":
            # Glass-smooth resin-polished Forged Carbon Fiber (ZERO bumpy lumpy normals! Crisp obsidian + pewter flakes!)
            dark_resin = np.array([0.018, 0.021, 0.026], dtype=np.float32)
            silver_tow = np.array([0.215, 0.232, 0.258], dtype=np.float32)
            col = dark_resin[None, None, :] * (1.0 - fc_shimmer[:, :, None]) + silver_tow[None, None, :] * fc_shimmer[:, :, None]
            ew = edge_mask * 0.28
            col = col * (1.0 - ew[:, :, None]) + edge_c[None, None, :] * ew[:, :, None]
            # Glossy dark resin (0.14..0.34) with bright specular tow flakes!
            r_out = np.clip(0.36 - fc_shimmer * 0.22 + (fc_fiber - 0.5) * 0.05, 0.12, 0.48)
            m_out = np.clip(0.08 + fc_shimmer * 0.30, 0.06, 0.42)
            # Ultra-flat clear-resin polish: height micro-variation <= 0.014 (NO crumpled tin-foil bumps!)
            h_out = 0.50 + (fc_shimmer - 0.5) * 0.014 + (fc_fiber - 0.5) * 0.008

        elif mode in ("barrel_ti", "clamp_ti"):
            # Bare cold-milled brushed gunmetal-steel / titanium with razor CNC bevel highlight!
            brush = (n_brush_y - 0.5) * 0.16
            tone = 0.90 + 0.14 * n_macro + brush
            col = base_c[None, None, :] * tone[:, :, None]
            ew = edge_mask * 0.55  # Crisp machined chamfer silver edge catch!
            col = col * (1.0 - ew[:, :, None]) + edge_c[None, None, :] * ew[:, :, None]
            col = col + scratch_mask[:, :, None] * 0.060
            r_out = np.clip(r_val + (n_macro - 0.5) * 0.07 - edge_mask * 0.13 + (n_brush_y - 0.5) * 0.06, 0.12, 0.50)
            m_out = np.full_like(r_out, m_val)
            # Fine crisp directional CNC brush normal micro-detail (clean, taut, zero blotchiness!)
            h_out = 0.50 + (n_brush_y - 0.5) * 0.048 - scratch_mask * 0.025

        elif mode in ("platinum_trim", "champagne_gold"):
            # Fine brushed satin billet stainless/platinum steel & champagne-bronze!
            brush = (n_brush_y - 0.5) * 0.14
            tone = 0.93 + 0.10 * n_macro + brush
            col = base_c[None, None, :] * tone[:, :, None]
            ew = edge_mask * 0.46
            col = col * (1.0 - ew[:, :, None]) + edge_c[None, None, :] * ew[:, :, None]
            r_out = np.clip(r_val + (n_brush_y - 0.5) * 0.07 - edge_mask * 0.08, 0.11, 0.40)
            m_out = np.full_like(r_out, m_val)
            h_out = 0.50 + (n_brush_y - 0.5) * 0.036

        elif mode == "dark_gunmetal":
            tone = 0.89 + 0.14 * n_macro + 0.06 * (n_micro - 0.5)
            col = base_c[None, None, :] * tone[:, :, None]
            ew = edge_mask * 0.36
            col = col * (1.0 - ew[:, :, None]) + edge_c[None, None, :] * ew[:, :, None]
            r_out = np.clip(r_val + (n_macro - 0.5) * 0.09 - edge_mask * 0.11, 0.22, 0.62)
            m_out = np.full_like(r_out, m_val)
            h_out = 0.50 + (n_micro - 0.5) * 0.042

        else:  # cavity_dark
            col = base_c[None, None, :] * (0.90 + 0.14 * n_macro[:, :, None])
            r_out = np.full_like(n_macro, r_val)
            m_out = np.full_like(n_macro, m_val)
            h_out = np.full_like(n_macro, 0.47)

        bc[mask] = col[mask]
        rough[mask] = r_out[mask]
        metal[mask] = m_out[mask]
        height[mask] = h_out[mask]

    # Engrave crisp CNC aerospace panel seam hairlines on Navy Anodized surfaces
    navy_mask = (pid_snapped == 25)
    if np.any(navy_mask):
        d_seam = sd_segments_2d(wy, wz, NAVY_PANEL_SEAMS)
        seam_w = np.clip(1.0 - d_seam / 0.00075, 0.0, 1.0) * navy_mask.astype(np.float32)
        bc = bc * (1.0 - 0.62 * seam_w[:, :, None])
        rough = np.clip(rough + 0.24 * seam_w, 0.12, 0.92)
        height = height - 0.24 * seam_w

    # Rich AAA contact AO crevice depth (deep dark steel pockets & hex sockets, crisp bright outer flats!)
    ao_clean = np.clip(0.26 + 0.74 * ao_map, 0.22, 1.0)
    bc = np.clip(bc * (0.52 + 0.48 * ao_clean[:, :, None]), 0.0, 1.0)
    rough = np.clip(rough + (1.0 - ao_clean) * 0.18, 0.10, 0.95)
    metal = np.clip(metal, 0.0, 1.0)

    nrm_t = sobel_normal_from_height(height, strength=2.0)

    out_bc  = TEX_DIR / f"T_M16Astral_{group_name}_BC.png"
    out_orm = TEX_DIR / f"T_M16Astral_{group_name}_ORM.png"
    out_n   = TEX_DIR / f"T_M16Astral_{group_name}_N.png"

    Image.fromarray((np.clip(bc, 0.0, 1.0) * 255.0).astype(np.uint8), mode="RGB").save(out_bc)
    orm_arr = np.stack([ao_clean, rough, metal], axis=-1)
    Image.fromarray((np.clip(orm_arr, 0.0, 1.0) * 255.0).astype(np.uint8), mode="RGB").save(out_orm)
    Image.fromarray((np.clip(nrm_t, 0.0, 1.0) * 255.0).astype(np.uint8), mode="RGB").save(out_n)
    print(f"  SAVED PASS-3 4K PBR: {out_bc.name}, {out_orm.name}, {out_n.name}", flush=True)


if __name__ == "__main__":
    synthesize_atlas("Chassis")
    synthesize_atlas("Barrel")
    print("STEP2_M16_ASTRAL_PASS3_PBR_COMPLETE", flush=True)
