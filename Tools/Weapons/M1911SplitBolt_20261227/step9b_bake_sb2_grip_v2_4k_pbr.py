r"""Step 9b (M1911SplitBolt_20261227 — SB2 Forged Carbon Grip V2):
4K Embree 4 10-Map PBR Synthesizer @ ~32.34 px/mm:
  - MatID 2 (100% uniform 3.00 mm forged-carbon CNC bezel):
      Multi-scale chopped forged-carbon Voronoi flake matrix (3.2 / 1.7 / 0.85 mm overlapping tow flakes),
      each flake with independent carbon-fiber micro-striation direction theta_k and anisotropic specular
      reflectance contrast (silky graphite sheen flakes next to deep obsidian cross-cut flakes, strong
      roughness modulation 0.16..0.44, crisp chamfer edge highlight).
  - MatID 3 (Deep 0.54 mm CNC isolation shadow trench, screw moat & Torx drive floor):
      Deep obsidian shadow (AO <= 0.16, Roughness = 0.88) creating razor-sharp separation between bezel & core.
  - MatID 1 (Bespoke multi-scale SB2 tactical anti-slip core):
      1. Clean 1.35 mm bead-blasted perimeter micro-picture-frame border inside the trench
      2. Clean R=6.85 mm circular protective islands around all 4 Torx bushings (grooves never chop screws!)
      3. High-relief 55-deg truncated micro-diamond pyramids (1.35 mm pitch = 44x44 px/pyramid at 4K,
         flat micro-pebbled top facets + steep 4-sided pyramid walls + deep V-groove AO valleys!)
      4. 9 precision CNC 45-deg beveled diagonal tactical channels (34-deg tilt, 6.6 mm pitch, 1.70 mm width,
         tapered rounded ends, micro-ribbed matte floors, crisp chamfered catch-light lips!)
      5. Deep ACES-calibrated tactical obsidian-charcoal palette with dramatic matte-valley / satin-crest contrast.
  - MatID 4 & 5 (4 solid 3D blued-titanium bushings + brushed gunmetal-titanium ISO Torx T15 screws):
      Concentric CNC lathe turning rings (0.14 + 0.065 mm harmonics), radial anisotropic sheen, crisp 6-lobe lip!
"""
import json
import math
import sys
import time
from pathlib import Path
import numpy as np
import cv2

sys.dont_write_bytecode = True
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
sys.path.insert(0, r"F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py")

import step3_bake_13sets_4k_pbr as baker
from lmg201_v3_baker import blur, srgb

PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\GripV2_20261228")
TEX_DIR   = PROD_ROOT / "Textures_4K"
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\GripV2_20261228")
TEX_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)
baker.REV_DIR = REV_DIR

cad_stats = json.loads((PROD_ROOT / "sb2_grip_v2_cad_stats.json").read_text(encoding="utf-8"))
px_per_mm = float(cad_stats["px_per_mm"])
uv_scale  = float(cad_stats["uv_scale"])
screws_uv = cad_stats["screws_uv"]

print(f"=== STEP 9B: Baking SB2 Grip V2 4K Embree PBR @ {px_per_mm:.2f} px/mm ===", flush=True)
t0 = time.time()
base = baker.bake_geometry_base(
    "M1911_SB2_GripV2",
    [("SB2_GripV2",
      PROD_ROOT / "SM_M1911_SB2_GripSurface_V2_HighPoly.bin",
      PROD_ROOT / "SM_M1911_SB2_GripSurface_V2_LowPoly.bin",
      px_per_mm)],
    ao_dist=4.8,
    seed=261228,
)

N = 4096
S = base["S"]
M = base["M"]
ij = base["ij"]
ao_geo = base["ao_geo"]
convex = base["convex"]
bed_dist_mm = base["bed_dist_mm"]

# Metric UV coordinates in millimeters (bottom-up image rows match bottom-up UV space!)
yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
u_norm = xx / float(N)
v_norm = yy / float(N)
x_mm = u_norm / uv_scale  # width across grip (parallel to grip v-axis)
y_mm = v_norm / uv_scale  # height along grip (parallel to 20.14-deg grip u-axis)

# Per-pixel nearest screw distance & angle for concentric lathe turning + screw-island masking!
r_screw_mm = np.full((N, N), 99.0, dtype=np.float32)
th_screw   = np.zeros((N, N), dtype=np.float32)
for sc in screws_uv:
    uc_uv, vc_uv = float(sc["uv_center"][0]), float(sc["uv_center"][1])
    du_mm = (u_norm - uc_uv) / uv_scale
    dv_mm = (v_norm - vc_uv) / uv_scale
    rr = np.hypot(du_mm, dv_mm)
    closer = rr < r_screw_mm
    r_screw_mm = np.where(closer, rr, r_screw_mm)
    th_screw   = np.where(closer, np.arctan2(dv_mm, du_mm), th_screw)

lathe_rings = (np.sin(r_screw_mm * (math.tau / 0.14)) * 0.55 + np.sin(r_screw_mm * (math.tau / 0.065)) * 0.45).astype(np.float32)
aniso_glint = (np.cos(2.0 * th_screw + 0.65) * 0.5 + 0.5).astype(np.float32)


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0 + 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# 1. Authentic High-Contrast Overlapping Chopped Forged Carbon Generator (4K!)
# ---------------------------------------------------------------------------
def build_forged_carbon_4k(x_m: np.ndarray, y_m: np.ndarray, seed: int = 919):
    """Synthesize museum-grade aerospace chopped forged carbon:
    Uses crisp OVERLAPPING flake replacement (zero Central-Limit-Theorem gray averaging!),
    so each chopped carbon tow ribbon keeps 100% pure fiber angle theta_k, sharp crisp flake edges,
    strong bright-silver-graphite vs deep-obsidian-black anisotropic contrast, and dramatic 0.14..0.48
    roughness contrast matching the SB2 forged-carbon shroud!
    """
    C = 1024
    cy, cx = np.mgrid[0:C, 0:C].astype(np.float32)
    sx_mm = (cx / float(C)) / uv_scale
    sy_mm = (cy / float(C)) / uv_scale

    # Domain-warp coordinates slightly for authentic resin-pressed organic ribbon contours
    rng_w = np.random.default_rng(seed + 7)
    wx = cv2.resize(rng_w.standard_normal((64, 64), dtype=np.float32), (C, C), interpolation=cv2.INTER_CUBIC) * 0.42
    wy = cv2.resize(rng_w.standard_normal((64, 64), dtype=np.float32), (C, C), interpolation=cv2.INTER_CUBIC) * 0.42
    sx_w = sx_mm + wx
    sy_w = sy_mm + wy

    def eval_voronoi_layer(cell_mm: float, lseed: int, aspect_lo: float, aspect_hi: float):
        lrng = np.random.default_rng(lseed)
        gx = sx_w / cell_mm
        gy = sy_w / cell_mm
        ix0 = np.floor(gx).astype(np.int32)
        iy0 = np.floor(gy).astype(np.int32)
        best_d1 = np.full((C, C), 1e9, dtype=np.float32)
        best_d2 = np.full((C, C), 1e9, dtype=np.float32)
        best_id = np.zeros((C, C), dtype=np.int32)
        H = 128
        jit_x = lrng.uniform(0.10, 0.90, (H, H)).astype(np.float32)
        jit_y = lrng.uniform(0.10, 0.90, (H, H)).astype(np.float32)
        ang_t = lrng.uniform(0.0, math.pi, (H, H)).astype(np.float32)
        asp_t = lrng.uniform(aspect_lo, aspect_hi, (H, H)).astype(np.float32)
        shn_t = lrng.uniform(0.0, 1.0, (H, H)).astype(np.float32)
        elv_t = lrng.uniform(-1.0, 1.0, (H, H)).astype(np.float32)
        sel_t = lrng.uniform(0.0, 1.0, (H, H)).astype(np.float32)

        for oy in (-1, 0, 1):
            for ox in (-1, 0, 1):
                nx = (ix0 + ox) & (H - 1)
                ny = (iy0 + oy) & (H - 1)
                px = (ix0 + ox) + jit_x[ny, nx]
                py = (iy0 + oy) + jit_y[ny, nx]
                dx = gx - px
                dy = gy - py
                th = ang_t[ny, nx]
                ct, st = np.cos(th), np.sin(th)
                u_loc = dx * ct + dy * st
                v_loc = -dx * st + dy * ct
                asp = asp_t[ny, nx]
                d = np.hypot(u_loc / asp, v_loc * 1.25)
                cid = (ny << 8) | nx
                m1 = d < best_d1
                best_d2 = np.where(m1, best_d1, np.minimum(best_d2, d))
                best_d1 = np.where(m1, d, best_d1)
                best_id = np.where(m1, cid, best_id)

        by = (best_id >> 8) & (H - 1)
        bx = best_id & (H - 1)
        th_c = ang_t[by, bx]
        # High-contrast bimodal anisotropic flake reflectance (either catches studio key bright or goes deep obsidian!)
        l_ref = np.cos(th_c - 0.55) ** 2
        # Push contrast into crisp Lamborghini forged-carbon S-curve (deep obsidian flakes + gleaming graphite-silver ribbons!)
        sh_raw = np.clip(l_ref * 0.80 + shn_t[by, bx] * 0.20, 0.0, 1.0)
        sh_c   = smoothstep(0.16, 0.86, sh_raw)
        edge_c = np.clip(1.0 - (best_d2 - best_d1) * 7.0, 0.0, 1.0)
        return th_c, sh_c, edge_c, elv_t[by, bx], sel_t[by, bx]

    # Base hero carbon ribbons (3.6 mm) cleanly OVERLAID (replaced, NOT averaged!) by medium (2.0 mm) & accent chips (1.2 mm)
    th_fin, sh_fin, ed_fin, el_fin, _ = eval_voronoi_layer(3.6, seed + 101, 1.6, 2.8)
    for cell_mm, lseed, cov_prob, asp_lo, asp_hi in [
        (2.0, seed + 202, 0.44, 1.5, 2.6),
        (1.2, seed + 303, 0.22, 1.3, 2.2),
    ]:
        th2, sh2, ed2, el2, sel2 = eval_voronoi_layer(cell_mm, lseed, asp_lo, asp_hi)
        take = sel2 < cov_prob
        th_fin = np.where(take, th2, th_fin)
        sh_fin = np.where(take, sh2, sh_fin)
        ed_fin = np.where(take, np.maximum(ed2, ed_fin * 0.35), ed_fin)
        el_fin = np.where(take, el2, el_fin)

    # Crisp 4K upsampling (minimal softening so flake edges stay sharp like real CNC-milled forged carbon!)
    sheen_4k = cv2.resize(sh_fin, (N, N), interpolation=cv2.INTER_LINEAR)
    edge_4k  = cv2.resize(ed_fin, (N, N), interpolation=cv2.INTER_LINEAR)
    fh_4k    = cv2.resize(el_fin, (N, N), interpolation=cv2.INTER_LINEAR)
    cos_t4   = cv2.resize(np.cos(th_fin), (N, N), interpolation=cv2.INTER_NEAREST)
    sin_t4   = cv2.resize(np.sin(th_fin), (N, N), interpolation=cv2.INTER_NEAREST)

    # Crisp 4K directional carbon-tow fiber striations inside each flake (0.14 + 0.07 mm pitch)
    v_perp = -x_m * sin_t4 + y_m * cos_t4
    u_para =  x_m * cos_t4 + y_m * sin_t4
    fibers = (np.sin(v_perp * (math.tau / 0.14) + 0.30 * np.sin(u_para * 1.5)) * 0.65
              + np.sin(v_perp * (math.tau / 0.072)) * 0.35).astype(np.float32)

    # Dramatic aerospace forged-carbon contrast:
    #   Dark cross-cut flakes: linear 0.0052 (deep obsidian)
    #   Bright aligned silky carbon flakes: linear 0.058 (gleaming dark silver-graphite!)
    fc_alb = (0.0052 + 0.0525 * (sheen_4k ** 1.35) + 0.0075 * fibers * (0.25 + 0.75 * sheen_4k) - 0.0038 * edge_4k).astype(np.float32)
    fc_alb = np.clip(fc_alb, 0.0040, 0.068)
    # Strong flake-to-flake specular roughness swing: 0.14 (glossy aligned resin-carbon) -> 0.47 (matte cross-fiber)!
    fc_rgh = np.clip(0.46 - 0.31 * (sheen_4k ** 1.15) - 0.035 * fibers + 0.09 * edge_4k, 0.14, 0.52).astype(np.float32)
    fc_h   = (fh_4k * 0.022 + fibers * 0.0085 - edge_4k * 0.016).astype(np.float32)
    return fc_alb, fc_rgh, fc_h


# ---------------------------------------------------------------------------
# 2. Bespoke SB2 Multi-Scale Tactical Anti-Slip Inlay Generator (MatID == 1)
# ---------------------------------------------------------------------------
def build_sb2_tactical_inlay_4k(x_m: np.ndarray, y_m: np.ndarray, bed_d: np.ndarray, r_sc: np.ndarray, seed: int = 928):
    """Three-tier CNC aerospace tactical grip relief:
      1. Clean 1.35 mm bead-blasted perimeter micro-picture-frame border
      2. Clean R=6.85 mm chamfered circular protective islands around all 4 Torx bushings
      3. High-relief 55-deg truncated micro-diamond pyramids (1.35 mm pitch = 44 px/diamond)
         with flat micro-pebbled crests and deep V-groove AO valleys
      4. 9 crisp 45-deg beveled diagonal CNC tactical grip channels (34 deg, 6.6 mm pitch, 1.70 mm width)
         with micro-ribbed floors & clean rounded terminations!
    """
    rng = np.random.default_rng(seed)

    # Mirror X symmetry on Right panel (U > 0.5) so diagonal channels slant identically forward-downward on BOTH sides!
    is_right_island = (u_norm > 0.50)
    x_sym = np.where(is_right_island, (1.0 / uv_scale) - x_m, x_m)
    # Center coordinates relative to each panel's UV center (U=0.25/0.75, V=0.50)
    xc_mm = np.where(is_right_island, (u_norm - 0.75) / uv_scale, (u_norm - 0.25) / uv_scale)
    yc_mm = (v_norm - 0.50) / uv_scale

    # Clean field mask: starts 1.35 mm inside bed edge AND 6.55 mm away from screw centers
    in_main_field = smoothstep(1.05, 1.55, bed_d) * smoothstep(6.25, 6.95, r_sc)
    # Slightly narrower mask for diagonal CNC channels so they terminate cleanly inside the diamond field!
    in_slot_field = smoothstep(2.15, 2.85, bed_d) * smoothstep(6.75, 7.65, r_sc)

    # A. 55-degree Truncated Micro-Diamond Pyramids (pitch = 1.35 mm -> crisp 44x44 px cells at 4K!)
    pitch_d = 1.35
    a_d = math.radians(55.0 * 0.5)  # 27.5 deg half-angle => 55 deg classic tactical diamond!
    ca_d, sa_d = math.cos(a_d), math.sin(a_d)
    # Two families of parallel V-grooves at +-27.5 deg to horizontal
    p1 = (xc_mm * sa_d + yc_mm * ca_d) / pitch_d
    p2 = (-xc_mm * sa_d + yc_mm * ca_d) / pitch_d
    t1 = np.abs((p1 - np.floor(p1)) - 0.5) * 2.0  # 0 at groove floor -> 1 at ridge crest
    t2 = np.abs((p2 - np.floor(p2)) - 0.5) * 2.0
    # Pyramid height = min(t1, t2), truncated cleanly at 0.78 -> crisp flat laser-cut diamond top facet!
    pyr_raw = np.minimum(t1, t2)
    # Sharp V-groove valley bottom + 55-deg linear flank + crisp 22% flat truncated diamond top!
    pyr_h = np.clip(pyr_raw / 0.78, 0.0, 1.0)
    # Subtle micro-bevel rounding on top shoulder so normal highlights gleam crisply without aliasing
    pyr_h = np.where(pyr_h > 0.90, 0.90 + 0.10 * np.sin(((pyr_h - 0.90) / 0.10) * (math.pi * 0.5)), pyr_h)
    pyr_top_mask = smoothstep(0.76, 0.96, pyr_h)
    pyr_val_mask = 1.0 - smoothstep(0.05, 0.42, pyr_raw)

    # B. 9 Signature SB2 Sculpted Diagonal CNC Tactical Channels (34-deg ergonomic rake, 6.6 mm pitch!)
    # Mirror slant cleanly on left vs right so both sides angle down-forward toward the muzzle identically!
    tilt = math.radians(34.0)
    s_diag = (np.where(is_right_island, -xc_mm, xc_mm) * math.sin(tilt) + yc_mm * math.cos(tilt))
    slot_pitch = 6.60
    # Keep 9 hero channels centered along grip body (|s_diag| <= 4.35 * slot_pitch = ~28.7 mm)
    slot_idx = np.round(s_diag / slot_pitch)
    slot_in_count = (np.abs(slot_idx) <= 4.0).astype(np.float32)
    dist_slot_mm = np.abs(s_diag - slot_idx * slot_pitch)

    # Channel profile: 0.72 mm flat ribbed floor + 0.42 mm crisp 45-deg beveled flank lip (total ~2.28 mm mouth!)
    slot_half_floor = 0.52
    slot_half_mouth = 0.98
    slot_bevel = 1.0 - smoothstep(slot_half_floor, slot_half_mouth, dist_slot_mm)
    slot_mask = slot_bevel * in_slot_field * slot_in_count
    # Lip highlight ring right along the 45-deg channel mouth edge!
    slot_lip_hi = smoothstep(slot_half_floor + 0.15, slot_half_mouth - 0.04, dist_slot_mm) * (1.0 - smoothstep(slot_half_mouth - 0.02, slot_half_mouth + 0.22, dist_slot_mm)) * in_slot_field * slot_in_count
    # Fine longitudinal micro-ribs along the bottom of each machined channel (0.28 mm pitch)
    slot_ribs = (np.sin(dist_slot_mm * (math.tau / 0.28)) * 0.5 + 0.5) * (1.0 - smoothstep(0.45, 0.65, dist_slot_mm)) * slot_mask

    # C. Fine vulcanized tactile elastomer micro-grain (subtle bead-blasted texture on perimeter collar, screw islands & diamond tops)
    micro_g = blur(rng.standard_normal((N, N), dtype=np.float32), 0.70)
    micro_f = blur(rng.standard_normal((N, N), dtype=np.float32), 0.35)
    pebble  = (micro_g * 0.65 + micro_f * 0.35).astype(np.float32)

    # D. Perimeter recessed micro-frame step (0.00..1.35 mm inside bed edge -> subtle architectural frame!)
    frame_collar = (1.0 - smoothstep(1.05, 1.55, bed_d))
    frame_step_groove = smoothstep(0.85, 1.10, bed_d) * (1.0 - smoothstep(1.25, 1.55, bed_d))

    # Compose final physical height (in mm-equivalent normalized scale matching baker's Sobel scale!)
    # Diamond pyramid relief = 0.145, diagonal CNC channel cut = -0.220, micro-frame recess = -0.045
    h_diamonds = (pyr_h - 0.55) * 0.145 * in_main_field
    # Inside channels, diamonds smoothly mill away down into the deep beveled channel floor!
    h_combined = h_diamonds * (1.0 - slot_mask * 0.92) - slot_mask * 0.215 + slot_ribs * 0.018
    h_combined += -0.032 * frame_collar - 0.042 * frame_step_groove + pebble * 0.012
    # Slightly raised clean chamfered circular pad around each screw collar (r in 5.45..6.85 mm)
    screw_island = (1.0 - smoothstep(6.25, 6.95, r_sc)) * smoothstep(5.30, 5.70, r_sc)
    h_combined += screw_island * 0.030

    # Ambient Occlusion (deep dark valleys & channel floors -> massive 3D readability at any angle!)
    ao_pat = np.ones((N, N), dtype=np.float32)
    ao_pat -= 0.56 * pyr_val_mask * in_main_field * (1.0 - slot_mask)
    ao_pat -= 0.62 * slot_mask
    ao_pat -= 0.32 * frame_step_groove
    ao_pat = np.clip(ao_pat, 0.22, 1.0)

    # Albedo modulation (deep dark valleys, crisp highlight on truncated pyramid tops & channel bevel lips!)
    alb_mul = (0.88
               + 0.26 * pyr_top_mask * in_main_field * (1.0 - slot_mask)
               - 0.32 * pyr_val_mask * in_main_field * (1.0 - slot_mask)
               - 0.34 * slot_mask
               + 0.32 * slot_lip_hi
               + 0.10 * screw_island
               + 0.06 * pebble).astype(np.float32)
    alb_mul = np.clip(alb_mul, 0.48, 1.38)

    # Roughness hierarchy: matte valleys/slots (0.85), satin flanks (0.64), crisp specular pyramid tops & slot lips (0.37)!
    rgh_val = (0.64
               - 0.24 * pyr_top_mask * in_main_field * (1.0 - slot_mask)
               + 0.22 * pyr_val_mask * in_main_field * (1.0 - slot_mask)
               + 0.23 * slot_mask
               - 0.22 * slot_lip_hi
               - 0.10 * screw_island
               + 0.08 * frame_collar
               + 0.03 * pebble).astype(np.float32)
    rgh_val = np.clip(rgh_val, 0.34, 0.90)

    return h_combined.astype(np.float32), ao_pat, alb_mul, rgh_val


# ---------------------------------------------------------------------------
# 3. Synthesize All 10 Physically Calibrated 4K PBR Maps (ACES-Ready!)
# ---------------------------------------------------------------------------
print("  Synthesizing 4K anisotropic chopped forged carbon bezel...", flush=True)
fc_alb, fc_rgh, fc_h = build_forged_carbon_4k(x_mm, y_mm, seed=919)

print("  Synthesizing 4K multi-scale SB2 tactical anti-slip inlay...", flush=True)
pat_h, pat_ao, pat_alb_mul, pat_rgh = build_sb2_tactical_inlay_4k(x_mm, y_mm, bed_dist_mm, r_screw_mm, seed=928)

is_bed    = (M == 1)
is_border = (M == 2)
is_gutter = (M == 3)
is_bush   = (M == 4)
is_screw  = (M == 5)

# Base ACES palette:
#   1: Deep tactical obsidian-slate composite grip core (linear ~0.011 -> ACES rich dark charcoal, zero chalky gray!)
#   2: Uniform 3.00 mm chopped forged-carbon bezel (driven directly by fc_alb / fc_rgh!)
#   3: Deep CNC shadow isolation trench & Torx cavity
#   4: Dark blued-titanium PVD countersunk bushing collar (cool steel-blue metallic)
#   5: Brushed gunmetal-titanium 3D ISO Torx T15 screw head (sophisticated dark-titanium contrast!)
pal = np.array([
    [0.0000, 0.0000, 0.0000, 0.00, 0.90],  # 0
    [0.0108, 0.0116, 0.0132, 0.04, 0.64],  # 1 internal tactical anti-slip bed
    [0.0150, 0.0160, 0.0180, 0.14, 0.30],  # 2 uniform forged-carbon bezel (overridden by fc_alb)
    [0.0015, 0.0017, 0.0021, 0.06, 0.90],  # 3 deep shadow isolation trench / Torx floor
    [0.0380, 0.0450, 0.0580, 0.92, 0.28],  # 4 dark blued-titanium bushing collar
    [0.1420, 0.1540, 0.1720, 0.95, 0.22],  # 5 brushed gunmetal-titanium Torx T15 screw
], dtype=np.float32)

rgb   = pal[M, :3].copy()
metal = pal[M, 3].copy()
rough = pal[M, 4].copy()

rng = np.random.default_rng(261228)
macro = cv2.resize(rng.standard_normal((64, 64), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
macro = np.clip(macro * 0.18, -0.40, 0.40)
fine_n = blur(rng.standard_normal((N, N), dtype=np.float32), 0.55)

# Apply forged carbon to MatID == 2 (slightly cool graphite tint matching SB2 shroud!)
rgb[is_border, 0] = fc_alb[is_border] * 0.95
rgb[is_border, 1] = fc_alb[is_border] * 1.00
rgb[is_border, 2] = fc_alb[is_border] * 1.09
rough[is_border]  = fc_rgh[is_border]
# Slight metallic resin/carbon glint boost on bright carbon flakes
metal[is_border]  = np.clip(0.08 + 0.14 * ((fc_alb[is_border] - 0.0068) / 0.032), 0.06, 0.24)

# Apply multi-scale tactical anti-slip inlay to MatID == 1
ao_comb = ao_geo.copy()
ao_comb[is_bed] = np.clip(ao_geo[is_bed] * pat_ao[is_bed], 0.14, 1.0)
rgb[is_bed]    *= pat_alb_mul[is_bed, None]
rough[is_bed]   = pat_rgh[is_bed]

# Apply concentric CNC lathe turnings on bushings (M==4) & gunmetal Torx screws (M==5)
if np.any(is_bush):
    rgb[is_bush]   *= (1.0 + lathe_rings[is_bush] * 0.08 + aniso_glint[is_bush] * 0.07)[:, None]
    rough[is_bush] += lathe_rings[is_bush] * 0.032 - aniso_glint[is_bush] * 0.030
if np.any(is_screw):
    rgb[is_screw]   *= (1.0 + lathe_rings[is_screw] * 0.09 + aniso_glint[is_screw] * 0.11)[:, None]
    rough[is_screw] += lathe_rings[is_screw] * 0.028 - aniso_glint[is_screw] * 0.035
    sc_edge = np.clip(convex[is_screw], 0.0, 1.0)
    rgb[is_screw]   += sc_edge[:, None] * np.array([0.048, 0.054, 0.062], dtype=np.float32)
    rough[is_screw] -= sc_edge * 0.06

# Deep trench AO + CNC chamfer edge highlights on uniform carbon bezel & bushing rims!
ao_comb[is_gutter] = np.minimum(ao_comb[is_gutter], 0.16)
edge_hi = np.clip(convex * (is_border | is_bush).astype(np.float32), 0.0, 1.0)
rgb *= (1.0 + macro * 0.035 + fine_n * 0.012)[:, :, None]
rgb += edge_hi[:, :, None] * np.array([0.015, 0.017, 0.020], dtype=np.float32)
grime = np.clip((0.52 - ao_comb) / 0.42, 0.0, 1.0)
rgb *= (1.0 - grime * 0.42)[:, :, None]
rough += macro * 0.020 + fine_n * 0.008 - edge_hi * 0.07 + grime * 0.11

# Combine HighPoly Embree tangent normals + crisp 4K micro-normals (diamonds + channels + carbon flakes + lathe rings!)
lathe_h = np.where(is_bush | is_screw, lathe_rings * 0.0085, 0.0).astype(np.float32)
micro_h = np.where(is_bed, pat_h, np.where(is_border, fc_h, np.where(is_bush | is_screw, lathe_h, fine_n * 0.004))).astype(np.float32)

height_pad = (S[:, :, 9] + micro_h)[ij]
ao_pad     = np.clip(ao_comb[ij], 0.14, 1.0)
rough_pad  = np.clip(blur(rough[ij], 0.25), 0.14, 0.94)
metal_pad  = np.clip(blur(metal[ij], 0.25), 0.00, 0.98)
bc_pad     = srgb(blur(np.clip(rgb[ij], 0.0, 1.0), 0.25))
curv_pad   = np.clip(0.50 + 0.45 * convex[ij] - 0.45 * grime[ij], 0.0, 1.0)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],
    [0.20, 0.24, 0.30],
    [0.42, 0.48, 0.56],
    [0.06, 0.08, 0.10],
    [0.30, 0.38, 0.50],
    [0.72, 0.78, 0.86],
], dtype=np.float32)
id_pad = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

# Sharp Sobel micro-normal fusion (high crispness on diamonds & 45-deg channels, gentle on carbon flakes)
nrm_pad = S[:, :, 6:9][ij].copy()
gh_bed  = blur(np.where(is_bed, pat_h, 0.0).astype(np.float32)[ij], 0.30)
gh_oth  = blur(np.where(is_bed, 0.0, micro_h).astype(np.float32)[ij], 0.35)
gx = cv2.Sobel(gh_bed, cv2.CV_32F, 1, 0, ksize=3, scale=5.6) + cv2.Sobel(gh_oth, cv2.CV_32F, 1, 0, ksize=3, scale=3.2)
gy = cv2.Sobel(gh_bed, cv2.CV_32F, 0, 1, ksize=3, scale=5.6) + cv2.Sobel(gh_oth, cv2.CV_32F, 0, 1, ksize=3, scale=3.2)
nrm_pad[:, :, 0] -= gx
nrm_pad[:, :, 1] -= gy
nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

n_gl = np.stack([nrm_pad[:, :, 0] * 0.5 + 0.5,  nrm_pad[:, :, 1] * 0.5 + 0.5, nrm_pad[:, :, 2] * 0.5 + 0.5], axis=2)
n_dx = np.stack([nrm_pad[:, :, 0] * 0.5 + 0.5, -nrm_pad[:, :, 1] * 0.5 + 0.5, nrm_pad[:, :, 2] * 0.5 + 0.5], axis=2)
orm  = np.stack([ao_pad, rough_pad, metal_pad], axis=2)
h_lo, h_hi = float(np.percentile(height_pad, 1)), float(np.percentile(height_pad, 99))
h_norm = np.clip((height_pad - h_lo) / max(h_hi - h_lo, 1e-4), 0.0, 1.0)

prefix = "M1911_SB2_GripV2"
baker.write_png(TEX_DIR, prefix, "BaseColor",  bc_pad,    bits=8)
baker.write_png(TEX_DIR, prefix, "NormalDX",   n_dx,      bits=8)
baker.write_png(TEX_DIR, prefix, "NormalGL",   n_gl,      bits=8)
baker.write_png(TEX_DIR, prefix, "Roughness",  rough_pad, bits=8)
baker.write_png(TEX_DIR, prefix, "Metallic",   metal_pad, bits=8)
baker.write_png(TEX_DIR, prefix, "AO",         ao_pad,    bits=8)
baker.write_png(TEX_DIR, prefix, "Height16",   h_norm,    bits=16)
baker.write_png(TEX_DIR, prefix, "Curvature",  curv_pad,  bits=8)
baker.write_png(TEX_DIR, prefix, "MaterialID", id_pad,    bits=8)
baker.write_png(TEX_DIR, prefix, "ORM",        orm,       bits=8)

vm = base["valid"]
report = {
    "prefix": prefix,
    "fill_pct": round(float(base["fill_pct"]), 2),
    "px_per_mm": round(px_per_mm, 3),
    "srgb_mean": round(float(bc_pad[vm].mean() * 255.0), 1),
    "bezel_srgb_mean": round(float(bc_pad[is_border].mean() * 255.0), 1),
    "bed_srgb_mean": round(float(bc_pad[is_bed].mean() * 255.0), 1),
    "ao_mean": round(float(ao_pad[vm].mean()), 3),
    "bezel_rough_range": [round(float(np.percentile(rough_pad[is_border], 5)), 3), round(float(np.percentile(rough_pad[is_border], 95)), 3)],
    "bed_rough_range":   [round(float(np.percentile(rough_pad[is_bed], 5)), 3),    round(float(np.percentile(rough_pad[is_bed], 95)), 3)],
    "sec": round(time.time() - t0, 1),
}
(PROD_ROOT / "sb2_grip_v2_bake_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(f"STEP9B_SB2_GRIP_V2_4K_PBR_OK {report}", flush=True)
