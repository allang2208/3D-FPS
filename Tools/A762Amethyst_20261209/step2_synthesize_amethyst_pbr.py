"""Step 2: Synthesize 4K/2K AAA PBR + v3.2 Linear Relief Height Maps (H) + Internal Crystal Fracture Map
for A762 Legendary "Arcane Amethyst Energy System" (A762Amethyst_20261209).

Outputs to F:/FPSGAMEData/ArtProduction/A762Amethyst_20261209/Textures/:
  - T_A762Amethyst_{Body,Handguard,FactoryRearGrip,FactoryStock_Metal,FactoryStock_Rubber,Magazine,Flash_Hider}_{BC,R,N,Mask}.png
  - T_A762Amethyst_{Body,Handguard,FactoryRearGrip}_H.png  (v3.2 Linear Relief Height for SM6 Micro-POM!)
  - T_A762Amethyst_Crystal_Fracture.png  (1024px internal facet fracture / refraction map for v3.2 Crystal Parallax!)
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762Amethyst_20261209")
BAKE_DIR = PROD / "Bake"
TEX_DIR = PROD / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

# V3.0 Monolithic Satin Porcelain Ceramic + Clean Cycles Physical AO (ZERO fake blurry texture panel lines!)
PID_SPECS = {
    # pid: (base_rgb,       rough, edge_rgb,        mode,          metallic_hint)
    20:  ((160, 162, 170),  0.34, (206, 208, 216), "ceramic",     0.00),  # Silky satin tactical porcelain-white armor
    30:  ((154, 156, 164),  0.39, (198, 200, 210), "hex_ceramic", 0.00),  # v3.2 micro-POM hex honeycomb ceramic grip!
    40:  ((164, 166, 174),  0.33, (210, 212, 220), "ceramic",     0.00),  # Ceramic cheek-rest / mag exo-cage ribs
    60:  ((52,  32,  84),   0.27, (144, 114, 198), "violet_met",  0.82),  # Luminous satin royal-violet anodized aerospace metal (legible 6P68 FSB & compensator!)
    75:  ((28,  17,  44),   0.62, (64,   48,  92), "violet_poly", 0.00),  # Deep rich matte royal-violet polymer/rubber
    90:  ((6,    4,  11),   0.92, (14,   10,  22), "cavity",      0.00),  # Deep jet-indigo recessed vents & port
    105: ((122, 116, 136),  0.24, (192, 186, 206), "violet_met",  0.88),  # Satin machined titanium-lavender bolt
    140: ((228, 174,  84),  0.25, (254, 224, 152), "gold_brush",  0.96),  # Warm satin CNC brushed 18K champagne-gold (unified with SLOT_GOLD!)
    155: ((230, 176,  86),  0.25, (254, 226, 154), "gold_brush",  0.96),  # Magwell champagne-gold conduction rim
    185: ((24,   9,  44),   0.14, (84,   42, 138), "mag_crystal", 0.08),  # Deep smoked translucent royal-amethyst mag!
    195: ((52,  26,  86),   0.18, (112,  72, 156), "mag_crystal", 0.14),  # Internal cartridge shadow shimmer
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


def hex_honeycomb_relief(u, v):
    """Exact procedural tactical hexagonal honeycomb relief height in [0..1] (for v3.2 Micro-POM!)."""
    # Scale to crisp ~2.4mm tactical hexagons
    r3 = 1.7320508
    # Axial hex grid coordinates
    px = u
    py = v
    q = (2.0 / 3.0) * px
    r = (-1.0 / 3.0) * px + (r3 / 3.0) * py
    s = -q - r
    rq, rr, rs = np.rint(q), np.rint(r), np.rint(s)
    dq, dr, ds = np.abs(rq - q), np.abs(rr - r), np.abs(rs - s)
    m1 = (dq > dr) & (dq > ds)
    m2 = (~m1) & (dr > ds)
    rq = np.where(m1, -rr - rs, rq)
    rr = np.where(m2, -rq - rs, rr)
    # Center of nearest hex in (u, v)
    cx = 1.5 * rq
    cy = r3 * (rr + 0.5 * rq)
    dx = np.abs(px - cx)
    dy = np.abs(py - cy)
    # Hex Chebyshev-like distance to flat-top hex boundary (radius ~ 0.866)
    hex_d = np.maximum(dy, dx * 0.8660254 + dy * 0.5)
    # Raised crisp chamfered hex land in center (0.0..0.68 -> height 1.0), sharp recessed groove wall (0.68..0.86 -> 0.15)
    h = np.clip((0.83 - hex_d) / 0.16, 0.0, 1.0)
    # Slight domed micro-crown on each hex pad
    h = 0.14 + 0.86 * (h * h * (3.0 - 2.0 * h))
    return h.astype(np.float32)


def compute_tangent_normal_from_height(h_map, strength=0.85):
    gx = (np.roll(h_map, -1, axis=1) - np.roll(h_map, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h_map, -1, axis=0) - np.roll(h_map, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = gy  # DirectX -Y green convention
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)


def synthesize_slot(slot_name, res, export_height=False):
    print(f"SYNTHESIZING AMETHYST PBR (+v3.2 H={export_height}): {slot_name} ({res}x{res})...", flush=True)
    pos = np.load(BAKE_DIR / f"{slot_name}_pos.npy")
    nrm = load_rgb8(BAKE_DIR / f"{slot_name}_nrm.png") * 2.0 - 1.0
    pid_raw = load_rgb8(BAKE_DIR / f"{slot_name}_pid.png")[..., 0]
    aoe = load_rgb8(BAKE_DIR / f"{slot_name}_aoedge.png")

    wx, wy, wz = pos[..., 0], pos[..., 1], pos[..., 2]
    ao = np.clip(aoe[..., 0], 0.14, 1.0)
    edge = np.clip(aoe[..., 1], 0.0, 1.0)
    cavity = np.clip(1.0 - ao, 0.0, 1.0)

    pid_i = np.rint(pid_raw * 255.0).astype(np.int32)
    known = np.array(sorted(PID_SPECS.keys()), dtype=np.int32)
    pid = known[np.argmin(np.abs(pid_i[..., None] - known[None, None, :]), axis=-1)]

    bc = np.zeros((res, res, 3), dtype=np.float32)
    rough = np.full((res, res), 0.42, dtype=np.float32)
    metal = np.zeros((res, res), dtype=np.float32)
    height = np.full((res, res), 0.65, dtype=np.float32)
    mag_crystal_mask = np.zeros((res, res), dtype=np.float32)

    n_macro = fbm_3d(wx, wy, wz, 22.0, seed=17) - 0.5
    n_fine = fbm_3d(wx, wy, wz, 180.0, seed=43) - 0.5
    # Pure wz satin brushing (NEVER wx+wz -> zero diagonal streaks on tapered flanks!)
    brush_z = value_noise_2d(wy * 46.0, wz * 480.0, seed=91) - 0.5
    # Crisp 2.4mm tactical hex honeycomb micro-relief for v3.2 POM!
    hex_h = hex_honeycomb_relief(wy * 520.0, wz * 520.0)
    # V3.0 Clean Surface Synthesis: ZERO fake blurry texture-painted panel lines or grey dots!
    # All armor bevels, recesses, vents & detent dots are TRUE 3D CNC geometry baked cleanly via Cycles AO & Edge!

    # Translucent Amethyst Magazine internal stacked 7.62x39 cartridge ribs & crystalline facets!
    # Curvature along magazine (radial angle around curve center y=-0.38, z=-0.03)
    mag_angle = np.arctan2(wz + 0.02, wy + 0.36)
    cart_stack = 0.5 + 0.5 * np.sin(mag_angle * 88.0)
    cart_rib = (cart_stack ** 1.6) * np.clip(1.0 - np.abs(wx) * 55.0, 0.25, 1.0)
    crys_vein = fbm_3d(wx * 1.4, wy * 2.2, wz * 2.2, 65.0, seed=107)

    for k, (rgb, r_base, edge_rgb, mode, met_v) in PID_SPECS.items():
        m = (pid == k)
        if not np.any(m):
            continue
        col = np.array(rgb, dtype=np.float32) / 255.0
        ecol = np.array(edge_rgb, dtype=np.float32) / 255.0

        if mode == "ceramic":
            # V3.0 Silky satin tactical porcelain ceramic: ultra-clean surface + physical Cycles bevel AO!
            c_loc = col[None, None, :] * (1.0 + n_fine[..., None] * 0.024 + n_macro[..., None] * 0.030)
            c_loc *= (0.50 + 0.50 * ao[..., None])
            r_loc = r_base + n_fine * 0.038 + n_macro * 0.025 + cavity * 0.22
            h_loc = 0.78 + n_fine * 0.025 - cavity * 0.42
        elif mode == "hex_ceramic":
            # STAR v3.2 MICRO-POM: deep crisp sculptural hexagonal honeycomb recesses on satin ceramic!
            c_loc = col[None, None, :] * (0.60 + 0.42 * hex_h[..., None] + n_fine[..., None] * 0.022)
            c_loc *= (0.54 + 0.46 * ao[..., None])
            r_loc = r_base + (1.0 - hex_h) * 0.32 + n_fine * 0.028
            h_loc = 0.06 + 0.90 * hex_h  # Deep crisp 0.06..0.96 range for v3.2 Micro-POM!
        elif mode == "violet_met":
            # Silky CNC-anodized royal-violet aerospace aluminum (fine micro-bead satin, zero coarse wavy streaking!)
            c_loc = col[None, None, :] * (1.0 + brush_z[..., None] * 0.018 + n_fine[..., None] * 0.025 + n_macro[..., None] * 0.032)
            c_loc *= (0.60 + 0.40 * ao[..., None])
            r_loc = r_base + brush_z * 0.014 + n_fine * 0.018 + cavity * 0.14
            h_loc = 0.68 + brush_z * 0.014 + n_fine * 0.020 - cavity * 0.24
        elif mode == "violet_poly":
            # Silky fine micro-bead tactile matte royal-violet polymer (ZERO chunky pixel-block squares!)
            stip = fbm_3d(wx, wy, wz, 520.0, seed=131)
            c_loc = col[None, None, :] * (0.92 + 0.14 * stip[..., None] + n_macro[..., None] * 0.04)
            c_loc *= (0.60 + 0.40 * ao[..., None])
            r_loc = r_base + (1.0 - stip) * 0.10
            h_loc = 0.44 + 0.24 * stip
        elif mode == "gold_brush":
            # Rich brushed antique champagne gold (Metallic=0.94)
            c_loc = col[None, None, :] * (1.0 + brush_z[..., None] * 0.055 + n_macro[..., None] * 0.05)
            c_loc *= (0.72 + 0.28 * ao[..., None])
            r_loc = r_base + brush_z * 0.035 + cavity * 0.12
            h_loc = 0.78 + brush_z * 0.05
        elif mode == "mag_crystal":
            # Concept Dark Smoked Translucent Royal-Amethyst Curved Magazine with subtle recessed 7.62x39 brass cartridge ribs!
            brass_tint = np.array([0.36, 0.18, 0.28], dtype=np.float32)[None, None, :]
            c_loc = col[None, None, :] * (0.58 + 0.56 * crys_vein[..., None]) + brass_tint * (cart_rib[..., None] * 0.30)
            c_loc *= (0.52 + 0.48 * ao[..., None])
            r_loc = r_base + (1.0 - crys_vein) * 0.08 + (1.0 - cart_rib) * 0.04
            h_loc = 0.34 + 0.26 * crys_vein + 0.28 * cart_rib
            mag_crystal_mask[m] = 1.0
        else:  # cavity
            c_loc = np.broadcast_to(col[None, None, :], (res, res, 3)).copy()
            r_loc = np.full((res, res), 0.92, dtype=np.float32)
            h_loc = np.full((res, res), 0.08, dtype=np.float32)

        # Restrained realistic bevel specular edge highlight (extra crisp violet metallic edge readability on FSB/muzzle!)
        ew_scale = 0.18 if mode in ("ceramic", "hex_ceramic") else (0.36 if mode == "violet_met" else 0.24)
        ew = np.clip(edge * ew_scale, 0.0, 0.40)[..., None]
        c_loc = c_loc * (1.0 - ew) + ecol[None, None, :] * ew
        r_loc = np.clip(r_loc - edge * 0.06, 0.12, 0.94)

        bc[m] = c_loc[m]
        rough[m] = r_loc[m]
        metal[m] = met_v
        height[m] = h_loc[m]

    nrm_out = compute_tangent_normal_from_height(height, strength=1.15 if export_height else 0.78)
    # Mask channels: R = Edge, G = Metallic (used directly by multi-material slots!), B = AO, A = MagCrystalGlowMask!
    mask_rgba = np.stack([
        np.clip(edge, 0.0, 1.0),
        np.clip(metal, 0.0, 1.0),
        np.clip(ao, 0.0, 1.0),
        np.clip(mag_crystal_mask, 0.0, 1.0),
    ], axis=-1)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"T_A762Amethyst_{slot_name}_BC.png")
    Image.fromarray(np.clip(rough * 255.0, 12, 250).astype(np.uint8), "L").save(TEX_DIR / f"T_A762Amethyst_{slot_name}_R.png")
    Image.fromarray(np.clip(nrm_out * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"T_A762Amethyst_{slot_name}_N.png")
    Image.fromarray(np.clip(mask_rgba * 255.0, 0, 255).astype(np.uint8), "RGBA").save(TEX_DIR / f"T_A762Amethyst_{slot_name}_Mask.png")
    if export_height:
        # Save v3.2 linear height map (1024px max for lean streaming + crisp hex POM!)
        h_im = Image.fromarray(np.clip(height * 255.0, 0, 255).astype(np.uint8), "L")
        if res > 1024:
            h_im = h_im.resize((1024, 1024), Image.Resampling.LANCZOS)
        h_im.save(TEX_DIR / f"T_A762Amethyst_{slot_name}_H.png")
    print(f"SAVED_AMETHYST_TEX: T_A762Amethyst_{slot_name} ({res}px)", flush=True)


def synthesize_crystal_fracture_map():
    """Synthesize V4.4 seamless 1024x1024 Multi-Scale Gemstone Refraction & Lightning-Vein Texture (RGBA):
       R = smooth multi-scale internal gemstone depth caustics (ZERO chunky low-poly Voronoi blockiness!)
       G = razor-thin internal crystal cleavage lightning fissures (flashes violet-white at high OverloadAlpha!)
       B = deep volumetric gem heart gradient for v3.2 parallax refraction offset
       A = pinpoint micro diamond-dust specular glint mask
    """
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / float(S)
    rng = np.random.default_rng(20261213)

    def periodic_voronoi(n_pts, seed_offset):
        r_loc = np.random.default_rng(20261213 + seed_offset)
        px = r_loc.uniform(0.0, 1.0, n_pts).astype(np.float32)
        py = r_loc.uniform(0.0, 1.0, n_pts).astype(np.float32)
        pv = r_loc.uniform(0.35, 0.92, n_pts).astype(np.float32)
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

    d1_lo, ed_lo, cv_lo = periodic_voronoi(24, 1)
    d1_hi, ed_hi, cv_hi = periodic_voronoi(72, 97)

    # Smooth translucent crystalline caustic shading (blends fine & medium internal cleavage softly!)
    caustic_n = value_noise_2d(xx * 14.0, yy * 14.0, seed=31) * 0.55 + value_noise_2d(xx * 29.0, yy * 29.0, seed=73) * 0.45
    facet_smooth = np.clip(0.34 * cv_lo + 0.36 * cv_hi + 0.30 * caustic_n, 0.0, 1.0)
    # Razor-thin crackling crystal fracture veins (crisp electric arcs at high overload, zero thick white bands!)
    veins = np.clip(np.exp(-ed_lo * 58.0) * 0.85 + np.exp(-ed_hi * 78.0) * 0.55, 0.0, 1.0)
    # Volumetric internal crystal depth gradient
    depth = np.clip(1.0 - (d1_lo * 2.8 + d1_hi * 4.2), 0.0, 1.0)
    # Pinpoint high-frequency diamond-dust sparkles
    sp_n = value_noise_2d(xx * 56.0, yy * 56.0, seed=55) * value_noise_2d(xx * 92.0 + 0.3, yy * 92.0 + 0.7, seed=88)
    sparkle = np.clip((sp_n - 0.58) / 0.42, 0.0, 1.0) ** 3.2

    rgba = np.stack([
        np.clip(facet_smooth, 0.0, 1.0),
        np.clip(veins, 0.0, 1.0),
        np.clip(depth, 0.0, 1.0),
        np.clip(sparkle, 0.0, 1.0),
    ], axis=-1)
    out_p = TEX_DIR / "T_A762Amethyst_Crystal_Fracture.png"
    Image.fromarray(np.clip(rgba * 255.0, 0, 255).astype(np.uint8), "RGBA").save(out_p)
    print(f"SAVED_CRYSTAL_FRACTURE_MAP: {out_p}", flush=True)


def main():
    # V4.3 Focused Body (4K) + Handguard (2K) + Factory-Style Amethyst Compensator (1K) + Crystal Fracture!
    for short_nm, res, exp_h in [
        ("Body", 4096, True),
        ("Handguard", 2048, True),
        ("Flash_Hider", 1024, False),
    ]:
        synthesize_slot(short_nm, res, export_height=exp_h)
    synthesize_crystal_fracture_map()
    print("A762_AMETHYST_TEXTURES_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
