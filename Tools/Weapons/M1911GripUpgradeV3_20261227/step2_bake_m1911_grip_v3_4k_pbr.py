r"""Step 2 — 4K Embree 4 10-Map PBR Baker for M1911 Grip Surface V3 (Granular / Diamond / QuickDot)!

Bakes HighPoly (96-seg 3D Torx T15 screws + sculpted palm-swell + thumb scoop) -> LowPoly at 4K
(~32.34 px/mm!), then synthesizes 3 ACES-calibrated 4K PBR material sets featuring:
  - MatID 1: Upgraded tactile anti-slip relief (Granular silicon-carbide / VZ 55-deg Diamond / Hex QuickDot)
  - MatID 2: Layered CNC-milled G10 contour micro-strata along outer 45-deg bevels & thumb-release scoop
  - MatID 3: Deep recessed CNC shadow gutter, screw clearance trough & Torx star pocket floor
  - MatID 4: Dark blued-gunmetal CNC countersunk screw bushing collar (radial lathe turning grain!)
  - MatID 5: Bright brushed titanium-stainless 3D Torx T15 screw head (concentric lathe turnings + bright lobe edges!)
"""
import json, math, sys, time
from pathlib import Path
import numpy as np
import cv2

sys.dont_write_bytecode = True
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
sys.path.insert(0, r"F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py")

import step3_bake_13sets_4k_pbr as baker
from lmg201_v3_baker import blur, srgb

ROOT_PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911GripUpgradeV3_20261227")
MODEL_DIR = ROOT_PROD / "Model_V3"
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911GripUpgradeV3_20261227")
REV_DIR.mkdir(parents=True, exist_ok=True)

baker.REV_DIR = REV_DIR

cad_stats = json.loads((MODEL_DIR / "m1911_grip_v3_cad_stats.json").read_text(encoding="utf-8"))
px_per_mm = float(cad_stats["px_per_mm"])
screws_uv = cad_stats["screws_uv"]

print(f"=== STEP 2: Baking M1911 Grip V3 4K Embree PBR @ {px_per_mm:.2f} px/mm ===", flush=True)
base = baker.bake_geometry_base(
    "M1911_Grip_V3",
    [("M1911_V3", MODEL_DIR / "M1911_GripSurface_V3_HighPoly.bin", MODEL_DIR / "M1911_GripSurface_V3_LowPoly.bin", px_per_mm)],
    ao_dist=4.5,
    seed=261227,
)

# Precompute exact radial distance (in mm) to the nearest of the 4 screws for authentic concentric CNC lathe turnings!
N = 4096
yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
u_norm = xx / float(N)
v_norm = yy / float(N)  # bottom-up image row matches bottom-up UV!
r_screw_mm = np.full((N, N), 99.0, dtype=np.float32)
th_screw   = np.zeros((N, N), dtype=np.float32)
uv_scale   = float(cad_stats["uv_scale"])
for sc in screws_uv:
    uc_uv, vc_uv = float(sc["uv_center"][0]), float(sc["uv_center"][1])
    du_mm = (u_norm - uc_uv) / uv_scale
    dv_mm = (v_norm - vc_uv) / uv_scale
    rr = np.hypot(du_mm, dv_mm)
    closer = rr < r_screw_mm
    r_screw_mm = np.where(closer, rr, r_screw_mm)
    th_screw   = np.where(closer, np.arctan2(dv_mm, du_mm), th_screw)

# Concentric CNC lathe rings (0.14 mm + 0.06 mm harmonic) + subtle radial specular anisotropy!
lathe_rings = (np.sin(r_screw_mm * (math.tau / 0.14)) * 0.55 + np.sin(r_screw_mm * (math.tau / 0.065)) * 0.45).astype(np.float32)
aniso_glint = (np.cos(2.0 * th_screw + 0.65) * 0.5 + 0.5).astype(np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 0 unused
    [0.24, 0.28, 0.34],  # 1 Stipple bed
    [0.44, 0.50, 0.58],  # 2 CNC G10 bevel border
    [0.08, 0.10, 0.12],  # 3 Recessed gutter / Torx pocket
    [0.36, 0.42, 0.52],  # 4 Dark blued-gunmetal bushing collar
    [0.84, 0.88, 0.94],  # 5 Bright brushed titanium-stainless Torx T15 screw head
], dtype=np.float32)


def synthesize_v3_set(pattern_kind: str, prefix: str, out_tex_dir: Path, pitch_mm: float, seed: int):
    t0 = time.time()
    S = base["S"]
    M = base["M"]
    ij = base["ij"]
    ao_geo = base["ao_geo"]
    convex = base["convex"]
    bed_dist_mm = base["bed_dist_mm"]
    px_map = base["px_per_mm"]

    # Physically calibrated UE 5.8 ACES Filmic palette (MatID 1..5):
    #   1: Deep charcoal-obsidian tactical grip elastomer/G10 bed
    #   2: Satin-matte G10/composite CNC outer bevel frame (with subtle layered G10 strata!)
    #   3: Deep shadow gutter / screw clearance ring / Torx star floor
    #   4: Dark blued-gunmetal CNC countersunk bushing collar (strong metallic contrast vs G10!)
    #   5: Bright brushed titanium-stainless Torx T15 screw head (high contrast jewelry-grade hardware!)
    pal = np.array([
        [0.0000, 0.0000, 0.0000, 0.00, 0.90],  # 0
        [0.0072, 0.0076, 0.0085, 0.00, 0.80],  # 1 stipple bed
        [0.0122, 0.0132, 0.0154, 0.12, 0.48],  # 2 CNC G10 beveled border frame
        [0.0018, 0.0020, 0.0024, 0.06, 0.90],  # 3 shadow gutter / Torx pocket
        [0.0520, 0.0580, 0.0680, 0.91, 0.30],  # 4 dark blued-gunmetal bushing collar
        [0.2450, 0.2580, 0.2750, 0.96, 0.22],  # 5 bright brushed titanium-stainless Torx screw head!
    ], dtype=np.float32)

    if pattern_kind == "granular":
        pal[1, :3] *= 0.88
        pal[1, 4]   = 0.87
    elif pattern_kind == "diamond":
        pal[1, :3] *= 1.12
        pal[1, 4]   = 0.74
    elif pattern_kind == "quickdot":
        pal[1, :3] *= 1.18
        pal[1, 4]   = 0.70

    rgb   = pal[M, :3].copy()
    metal = pal[M, 3].copy()
    rough = pal[M, 4].copy()

    rng = np.random.default_rng(seed)
    macro = cv2.resize(rng.standard_normal((64, 64), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro = np.clip(macro * 0.22, -0.50, 0.50)
    fine_n = blur(rng.standard_normal((N, N), dtype=np.float32), 0.55)

    # 1. Enhanced Grip-Rake-Parallel 4K Pattern Relief strictly inside MatID == 1!
    pat_h, pat_ao, pat_rgh_d, pat_alb = baker.build_pattern_relief(
        pattern_kind, N, px_map, bed_dist_mm, pitch_mm=pitch_mm, rng_seed=seed + 17
    )
    is_bed    = (M == 1)
    is_border = (M == 2)
    is_gutter = (M == 3)
    is_bush   = (M == 4)
    is_screw  = (M == 5)

    ao_comb = ao_geo.copy()
    ao_comb[is_bed] = np.clip(ao_geo[is_bed] * pat_ao[is_bed], 0.14, 1.0)
    rgb[is_bed]    *= pat_alb[is_bed, None]
    rough[is_bed]  += pat_rgh_d[is_bed]

    # 2. Authentic CNC Layered G10 Micro-Strata along MatID == 2 (beveled edges & Left thumb scoop!)
    #    Uses true HighPoly elevation S[:,:,9] + smooth normal tilt so G10 laminate contour bands follow the 3D bevels!
    if np.any(is_border):
        # Compute distance from outer border via local height / world Z-like relief
        h_border = S[:, :, 9]
        # Subtle layered G10 resin-cloth weave bands (0.28 mm layer pitch)
        strata = np.sin(h_border * (math.tau / 0.28) + (xx * 0.012 + yy * 0.008)) * 0.5 + 0.5
        weave  = (np.sin(xx * 0.65) * np.sin(yy * 0.65)).astype(np.float32) * 0.5 + 0.5
        g10_mod = (strata * 0.72 + weave * 0.28)
        rgb[is_border]   *= (0.86 + 0.28 * g10_mod[is_border])[:, None]
        rough[is_border] += (0.06 - 0.10 * g10_mod[is_border])

    # 3. Radial Concentric CNC Lathe Turnings on BOTH Dark-Gunmetal Bushings (M==4) & Bright Titanium Torx Screws (M==5)!
    if np.any(is_bush):
        rgb[is_bush]   *= (1.0 + lathe_rings[is_bush] * 0.08 + aniso_glint[is_bush] * 0.06)[:, None]
        rough[is_bush] += lathe_rings[is_bush] * 0.035 - aniso_glint[is_bush] * 0.03
    if np.any(is_screw):
        rgb[is_screw]   *= (1.0 + lathe_rings[is_screw] * 0.09 + aniso_glint[is_screw] * 0.10)[:, None]
        rough[is_screw] += lathe_rings[is_screw] * 0.030 - aniso_glint[is_screw] * 0.04
        # Crisp edge wear highlight along the 45-deg screw chamfer & 6-lobe Torx star lip!
        sc_edge = np.clip(convex[is_screw], 0.0, 1.0)
        rgb[is_screw]   += sc_edge[:, None] * np.array([0.065, 0.070, 0.078], dtype=np.float32)
        rough[is_screw] -= sc_edge * 0.06

    # 4. Recessed Gutter Darkening + CNC Chamfer Edge Highlight + Micro Handling Patina
    ao_comb[is_gutter] = np.minimum(ao_comb[is_gutter], 0.18)
    edge_hi = np.clip(convex * (is_border | is_bush).astype(np.float32), 0.0, 1.0)
    rgb *= (1.0 + macro * 0.04 + fine_n * 0.014)[:, :, None]
    rgb += edge_hi[:, :, None] * np.array([0.011, 0.012, 0.014], dtype=np.float32)
    grime = np.clip((0.55 - ao_comb) / 0.44, 0.0, 1.0)
    rgb *= (1.0 - grime * 0.42)[:, :, None]
    rough += macro * 0.025 + fine_n * 0.010 - edge_hi * 0.07 + grime * 0.12

    # 5. Combine HighPoly Embree Tangent Normals + Upgraded Crisp 4K Pattern & Lathe Micro-Normals!
    lathe_h = np.where(is_bush | is_screw, lathe_rings * 0.0085, 0.0).astype(np.float32)
    micro_h = np.where(is_bed, pat_h, np.where(is_bush | is_screw, lathe_h, fine_n * 0.005)).astype(np.float32)

    height_pad = (S[:, :, 9] + micro_h)[ij]
    ao_pad     = np.clip(ao_comb[ij], 0.14, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.25), 0.14, 0.94)
    metal_pad  = np.clip(blur(metal[ij], 0.25), 0.00, 0.98)
    bc_pad     = srgb(blur(np.clip(rgb[ij], 0.0, 1.0), 0.25))
    curv_pad   = np.clip(0.50 + 0.45 * convex[ij] - 0.45 * grime[ij], 0.0, 1.0)
    id_pad     = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    # Enhanced tactile micro-normal crispness so anti-slip patterns pop sharply in UE 5.8 ACES!
    nrm_pad = S[:, :, 6:9][ij].copy()
    gh = blur(micro_h[ij], 0.32)
    n_scale = {"granular": 4.2, "diamond": 5.2, "quickdot": 4.6}[pattern_kind]
    gx = cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=n_scale)
    gy = cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=n_scale)
    nrm_pad[:, :, 0] -= gx
    nrm_pad[:, :, 1] -= gy
    nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

    n_gl = np.stack([nrm_pad[:, :, 0] * 0.5 + 0.5,  nrm_pad[:, :, 1] * 0.5 + 0.5, nrm_pad[:, :, 2] * 0.5 + 0.5], axis=2)
    n_dx = np.stack([nrm_pad[:, :, 0] * 0.5 + 0.5, -nrm_pad[:, :, 1] * 0.5 + 0.5, nrm_pad[:, :, 2] * 0.5 + 0.5], axis=2)
    orm  = np.stack([ao_pad, rough_pad, metal_pad], axis=2)
    h_lo, h_hi = float(np.percentile(height_pad, 1)), float(np.percentile(height_pad, 99))
    h_norm = np.clip((height_pad - h_lo) / max(h_hi - h_lo, 1e-4), 0.0, 1.0)

    out_tex_dir.mkdir(parents=True, exist_ok=True)
    baker.write_png(out_tex_dir, prefix, "BaseColor",  bc_pad,    bits=8)
    baker.write_png(out_tex_dir, prefix, "NormalDX",   n_dx,      bits=8)
    baker.write_png(out_tex_dir, prefix, "NormalGL",   n_gl,      bits=8)
    baker.write_png(out_tex_dir, prefix, "Roughness",  rough_pad, bits=8)
    baker.write_png(out_tex_dir, prefix, "Metallic",   metal_pad, bits=8)
    baker.write_png(out_tex_dir, prefix, "AO",         ao_pad,    bits=8)
    baker.write_png(out_tex_dir, prefix, "Height16",   h_norm,    bits=16)
    baker.write_png(out_tex_dir, prefix, "Curvature",  curv_pad,  bits=8)
    baker.write_png(out_tex_dir, prefix, "MaterialID", id_pad,    bits=8)
    baker.write_png(out_tex_dir, prefix, "ORM",        orm,       bits=8)

    vm = base["valid"]
    st = {
        "prefix": prefix,
        "srgb_mean": round(float(bc_pad[vm].mean() * 255.0), 1),
        "ao_mean": round(float(ao_pad[vm].mean()), 3),
        "rough_mean": round(float(rough_pad[vm].mean()), 3),
        "metal_mean": round(float(metal_pad[vm].mean()), 3),
        "sec": round(time.time() - t0, 1),
    }
    print(f"  -> {prefix:28s} | sRGB={st['srgb_mean']:5.1f} AO={st['ao_mean']:.3f} Rgh={st['rough_mean']:.3f} Met={st['metal_mean']:.3f} ({st['sec']}s)", flush=True)
    return st


report = {"fill_pct": base["fill_pct"], "px_per_mm": px_per_mm, "sets": {}}
for pat, pitch_mm, suf, sd in [
    ("granular", 0.28, "Granular", 701),
    ("diamond",  1.45, "Diamond",  702),
    ("quickdot", 1.18, "QuickDot", 703),
]:
    pref = f"M1911_Grip_{suf}_V3"
    report["sets"][pref] = synthesize_v3_set(pat, pref, MODEL_DIR / "Textures" / suf, pitch_mm, sd)

(MODEL_DIR / "m1911_grip_v3_bake_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("STEP2_M1911_GRIP_V3_4K_PBR_OK", flush=True)
