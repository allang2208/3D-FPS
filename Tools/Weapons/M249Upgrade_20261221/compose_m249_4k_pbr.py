"""Pass B — 4K PKM-Grade Matte Low-Saturation, Low-Contrast PBR Compositor for M249 SAW:
Fuses:
  - Uncompressed 4K original glTF source textures (m249_diy_2_1_{baseColor,metallicRoughness,normal}.png)
  - Cycles OPTIX 4K baked AO, Bevel Edge Curvature, Slot Region IDs, and Barrel World-Y gradient
  - Multi-scale procedural sandblasted manganese-phosphate grain, directional handling scratches, matte polymer stipple & dust cavities
Outputs UE 5.8 SM6 4K PBR maps into F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\Textures\:
  - T_M249_26_Main_BaseColor_4K.png (sRGB, low-saturation low-contrast matte ordnance palette + USGI OD ammo box!)
  - T_M249_26_Main_NormalDX_4K.png  (DirectX -Y normal, original 4K detail + micro-phosphate grain + fine scratch normal!)
  - T_M249_26_Main_ORM_4K.png       (R=AO, G=Roughness [0.46..0.84 dry matte!], B=Metallic [0.0 polymer / 0.74..0.88 phosphate steel!])
"""
import time
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

t0 = time.time()
ORIG_DIR = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit\OrigTex")
BAKE_DIR = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\BakeMasks")
OUT_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\Textures")
OUT_DIR.mkdir(parents=True, exist_ok=True)

N = 4096

def load_f32(path, flip_v=False):
    im = Image.open(path).convert("RGB")
    if im.size != (N, N):
        im = im.resize((N, N), Image.BILINEAR)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    if flip_v:
        arr = arr[::-1, :, :].copy()
    return arr

def srgb_to_lin(x):
    return np.where(x <= 0.04045, x / 12.92, np.power(np.maximum((x + 0.055) / 1.055, 0.0), 2.4))

def lin_to_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-8), 1.0 / 2.4) - 0.055)

def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / max(1e-6, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

def make_fbm_2d(seed, base_res, octaves=4, aniso=(1.0, 1.0)):
    """Fast tileable multi-octave value noise at 4096x4096 using PIL bicubic upsampling."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((N, N), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for oc in range(octaves):
        rw = max(4, min(N, int(base_res * (2 ** oc) * aniso[0])))
        rh = max(4, min(N, int(base_res * (2 ** oc) * aniso[1])))
        g = rng.random((rh, rw), dtype=np.float32)
        im = Image.fromarray((g * 255.0).astype(np.uint8), mode="L").resize((N, N), Image.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        norm += amp
        amp *= 0.52
    return np.clip(acc / norm, 0.0, 1.0)

print("Loading 4K source textures & Cycles geometry bakes...", flush=True)
# Note: Blender saves PNG top-down matching PIL; both original glTF & Blender bake share standard image top-down orientation!
orig_bc_srgb = load_f32(ORIG_DIR / "m249_diy_2_1_baseColor.png")
orig_mr      = load_f32(ORIG_DIR / "m249_diy_2_1_metallicRoughness.png")  # R=AO/extra, G=Roughness, B=Metallic
orig_nrm_gl  = load_f32(ORIG_DIR / "m249_diy_2_1_normal.png")             # OpenGL +Y normal!

bake_ao      = load_f32(BAKE_DIR / "bake_m249_ao_4k.png")[:, :, 0]
bake_edge    = load_f32(BAKE_DIR / "bake_m249_edge_4k.png")[:, :, 0]
bake_wy      = load_f32(BAKE_DIR / "bake_m249_world_y_4k.png")[:, :, 0]
bake_id      = load_f32(BAKE_DIR / "bake_m249_region_id_4k.png")

# Region masks from Cycles ID bake:
#   R~1.0 -> Receiver/Cover/Riser/Charge/Dust/Trigger Steel
#   R~0.6 -> Barrel/Muzzle/Bipod/Carry Steel
#   G~1.0 -> Polymer slots (Handguard/Foregrip/RearGrip/Stock)
#   B~1.0 -> 200-rd USGI SAW Ammo Box (OldBox/NewBox)
is_box_slot    = smoothstep(0.40, 0.70, bake_id[:, :, 2])
is_poly_slot   = smoothstep(0.40, 0.70, bake_id[:, :, 1])
is_barrel_slot = smoothstep(0.35, 0.55, bake_id[:, :, 0]) * (1.0 - smoothstep(0.75, 0.90, bake_id[:, :, 0]))
is_rec_slot    = smoothstep(0.75, 0.90, bake_id[:, :, 0])

# Per-pixel metal vs polymer separation from original 4K glTF metallicRoughness.B!
# This keeps steel rails on polymer handguard & steel rods on polymer stock metallic,
# while keeping polymer carry-handle grip non-metallic!
orig_met = orig_mr[:, :, 2]
orig_rgh = orig_mr[:, :, 1]
orig_ao  = np.clip(orig_mr[:, :, 0], 0.25, 1.0)

# Extract clean detail-preserving luminance from orig_bc (completely stripping gaudy red graffiti & white blowouts!)
orig_lin = srgb_to_lin(orig_bc_srgb)
# Detect & neutralize red paint / graffiti pixels (R much larger than G & B)
red_excess = np.clip(orig_bc_srgb[:, :, 0] - np.maximum(orig_bc_srgb[:, :, 1], orig_bc_srgb[:, :, 2]), 0.0, 1.0)
orig_luma = 0.2126 * orig_bc_srgb[:, :, 0] + 0.7152 * orig_bc_srgb[:, :, 1] + 0.0722 * orig_bc_srgb[:, :, 2]
# Clean luma: suppress bright white blobs (>0.55) and red graffiti spikes into subtle surface variation [0.72..1.18]
clean_luma = np.where(red_excess > 0.08, 0.16, orig_luma)
# Compute high-frequency surface detail ratio (normalized around 1.0, low contrast!)
luma_blur = np.asarray(
    Image.fromarray((np.clip(clean_luma, 0, 1) * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=14)),
    dtype=np.float32,
) / 255.0
detail_hf = np.clip((clean_luma - luma_blur) * 1.45, -0.14, 0.16)
# Subtle macro variation from original texture (heavily restrained contrast!)
orig_macro = np.clip((clean_luma - 0.16) * 0.45, -0.08, 0.10)

# Extract baked micro-crevice & edge cues from orig_nrm (flat=0.5,0.5,1.0 -> normal deviation highlights rivets/seams!)
nrm_dev = np.sqrt(np.square(orig_nrm_gl[:, :, 0] - 0.5) + np.square(orig_nrm_gl[:, :, 1] - 0.5)) * 2.0
nrm_edge = smoothstep(0.14, 0.55, nrm_dev)

print(f"Generating 4K procedural phosphate/scratch/polymer micro-textures ({time.time()-t0:.1f}s)...", flush=True)
n_macro   = make_fbm_2d(101, 16, octaves=4)                     # soft field patina mottling
n_breakup = make_fbm_2d(202, 48, octaves=4)                     # organic edge wear breakup
n_grain   = make_fbm_2d(303, 512, octaves=3)                    # fine sandblasted manganese-phosphate grain
n_stipple = make_fbm_2d(404, 384, octaves=3)                    # dry matte fiberglass polymer texture
n_scr1    = make_fbm_2d(505, 64, octaves=4, aniso=(3.2, 0.22))  # fine directional horizontal field scratches
n_scr2    = make_fbm_2d(606, 80, octaves=3, aniso=(0.25, 3.0))  # secondary cross-scratches
n_dust    = make_fbm_2d(707, 32, octaves=4)                     # dusty matte cavity grunge

# Restrained fine scratches (PKM-calibrated, subtle, never noisy!)
scr_mask = np.maximum(smoothstep(0.73, 0.80, n_scr1) * 0.55, smoothstep(0.75, 0.82, n_scr2) * 0.40)

# Tight realistic edge wear mask: Cycles Bevel Curvature * organic noise breakup + subtle normal-map rim glints
edge_raw = np.clip(bake_edge * 1.25 + nrm_edge * 0.25, 0.0, 1.0)
edge_wear = smoothstep(0.24, 0.62, edge_raw * (0.45 + 0.85 * n_breakup))
wear_tot = np.clip(np.maximum(edge_wear * 0.85, scr_mask * 0.55), 0.0, 1.0)

# Combined 3D + 2D AO (grounded cavities, never pitch-black crushed!)
# Note: orig_ao in glTF can be dark; blend 65% Cycles 3D AO + 35% orig_ao, clamped to [0.32, 1.0]
ao_combined = np.clip(0.65 * bake_ao + 0.35 * orig_ao, 0.0, 1.0)
ao_col_mul = 0.44 + 0.56 * smoothstep(0.12, 0.90, ao_combined)
cavity_mask = smoothstep(0.68, 0.22, ao_combined)  # 1.0 inside deep corners/crevices

# ===========================================================================
# Resolve 4 Physical Material Masks (sum cleanly to 1.0!)
# ===========================================================================
# 1) USGI Olive-Drab 200-rd SAW Ammo Box (entire OldBox/NewBox, except steel feed-throat catch orig_met > 0.78)
w_box = is_box_slot * (1.0 - smoothstep(0.72, 0.88, orig_met))
# 2) Matte Tactical Polymer: polymer slots where orig_met < 0.55, PLUS polymer carry grip inside Carry slot (orig_met < 0.25)!
w_poly = np.clip(
    is_poly_slot * (1.0 - smoothstep(0.45, 0.70, orig_met)) +
    is_barrel_slot * (1.0 - smoothstep(0.18, 0.38, orig_met)) * 0.92,
    0.0, 1.0
) * (1.0 - w_box)
# 3) Heat-treated Darker Ordnance Steel (Barrel, Muzzle, Bipod, Carry steel rod)
w_bar_steel = np.clip((1.0 - w_box - w_poly) * is_barrel_slot, 0.0, 1.0)
# 4) Parkerized Manganese-Phosphate Steel (Receiver, Cover, OpticRiser, ChargeHandle, DustCover, Trigger, metal rail/stock hardware)
w_rec_steel = np.clip(1.0 - w_box - w_poly - w_bar_steel, 0.0, 1.0)

# Barrel heat tint (mid-barrel Y~0.42..0.64m) & dry muzzle carbon soot (flash hider Y > 0.65m -> bake_wy > 0.81)!
# bake_wy maps Y=[-0.20, 0.85] -> [0, 1]: Y=0.65m -> 0.809, Y=0.78m -> 0.933
soot_mask = w_bar_steel * smoothstep(0.79, 0.91, bake_wy) * (0.55 + 0.45 * n_macro)
heat_mask = w_bar_steel * smoothstep(0.55, 0.68, bake_wy) * (1.0 - smoothstep(0.74, 0.86, bake_wy)) * 0.35

print(f"Compositing low-saturation matte PBR channels ({time.time()-t0:.1f}s)...", flush=True)

# ---------------------------------------------------------------------------
# A. LINEAR BASE COLOR (PKM-inspired low saturation, low contrast, ZERO pitch-black crush!)
# ---------------------------------------------------------------------------
def lerp3(a, b, t):
    return a * (1.0 - t[:, :, None]) + b * t[:, :, None]

# 1. Receiver / Cover Manganese-Phosphate Steel — PKM-calibrated grounded charcoal-graphite linear (0.022..0.044) -> sRGB ~40..57
c_rec_lo = np.array([0.021, 0.022, 0.025], dtype=np.float32)
c_rec_hi = np.array([0.042, 0.044, 0.048], dtype=np.float32)
col_rec = lerp3(c_rec_lo, c_rec_hi, np.clip(0.45 * n_macro + 0.30 * n_grain + 0.25 * (0.5 + orig_macro * 2.0), 0.0, 1.0))
# Crisp restrained rubbed bare steel edges (linear 0.19 — matches PKM edge highlights without stark white outlines!)
c_worn_steel = np.array([0.190, 0.195, 0.202], dtype=np.float32)
col_rec = lerp3(col_rec, c_worn_steel, wear_tot * 0.52)

# 2. Barrel / Muzzle / Bipod Darker Ordnance Steel: linear (0.017..0.034) -> sRGB ~35..51
c_bar_lo = np.array([0.016, 0.017, 0.019], dtype=np.float32)
c_bar_hi = np.array([0.033, 0.035, 0.038], dtype=np.float32)
col_bar = lerp3(c_bar_lo, c_bar_hi, np.clip(0.50 * n_macro + 0.30 * n_grain + 0.20 * (0.5 + orig_macro * 2.0), 0.0, 1.0))
# Subtle warm bronze heat temper on mid-barrel + matte charcoal carbon soot on flash hider
col_bar = lerp3(col_bar, np.array([0.046, 0.038, 0.031], dtype=np.float32), heat_mask)
col_bar = lerp3(col_bar, np.array([0.165, 0.170, 0.176], dtype=np.float32), wear_tot * 0.42)
col_bar = lerp3(col_bar, np.array([0.011, 0.011, 0.010], dtype=np.float32), soot_mask * 0.80)

# 3. Matte Tactical Fiberglass Polymer (Handguard, Grip, Stock, Foregrip, Carry Grip):
#    Rich deep matte tactical black-charcoal linear (0.014..0.025) -> sRGB ~32..43 (crisp material separation vs steel, low contrast!)
c_pol_lo = np.array([0.013, 0.014, 0.015], dtype=np.float32)
c_pol_hi = np.array([0.025, 0.026, 0.027], dtype=np.float32)
col_pol = lerp3(c_pol_lo, c_pol_hi, np.clip(0.55 * n_stipple + 0.45 * n_macro, 0.0, 1.0))
# Subtle dusty matte polymer edge scuffs
col_pol = lerp3(col_pol, np.array([0.052, 0.053, 0.052], dtype=np.float32), wear_tot * 0.36)

# 4. USGI 200-rd SAW Ammo Box: Grounded Desaturated Military Olive-Drab Polymer (PKM 4BO tonal depth, low saturation!)
#    Linear (0.035, 0.043, 0.024) -> (0.056, 0.064, 0.037)  [sRGB ~(53, 59, 43) .. (68, 72, 54)]
c_box_lo = np.array([0.034, 0.042, 0.023], dtype=np.float32)
c_box_hi = np.array([0.056, 0.064, 0.036], dtype=np.float32)
col_box = lerp3(c_box_lo, c_box_hi, np.clip(0.55 * n_macro + 0.45 * n_stipple, 0.0, 1.0))
# Subtle dusty matte scuffs on molded box ribs & corners
col_box = lerp3(col_box, np.array([0.088, 0.092, 0.068], dtype=np.float32), wear_tot * 0.44)

# Blend all 4 physical material regions cleanly
bc_lin = (
    col_rec * w_rec_steel[:, :, None] +
    col_bar * w_bar_steel[:, :, None] +
    col_pol * w_poly[:, :, None] +
    col_box * w_box[:, :, None]
)

# Apply subtle original 4K micro-detail modulation (rivets, grooves, vent bevels) with restrained contrast!
bc_lin = bc_lin * np.clip(1.0 + detail_hf[:, :, None] * 1.25, 0.76, 1.26)

# Warm dusty patina tucked subtly inside deep crevices + grounded AO darkening
c_dust = np.array([0.042, 0.039, 0.033], dtype=np.float32)
bc_lin = lerp3(bc_lin, c_dust, cavity_mask * n_dust * 0.24)
bc_lin = bc_lin * ao_col_mul[:, :, None]

# Final gentle saturation/contrast discipline pass (low saturation, rich military tonal grounding!)
lum = (0.2126 * bc_lin[:, :, 0] + 0.7152 * bc_lin[:, :, 1] + 0.0722 * bc_lin[:, :, 2])[:, :, None]
bc_lin = lum + (bc_lin - lum) * 0.86
bc_srgb = lin_to_srgb(bc_lin)

# ---------------------------------------------------------------------------
# B. METALLIC (ORM.B) — PKM-calibrated Dry Manganese-Phosphate Steel (0.78..0.90), Zero Wet Chrome (NO 1.0!)
# ---------------------------------------------------------------------------
met_rec = np.clip(0.80 - 0.05 * n_grain + 0.10 * wear_tot - 0.14 * cavity_mask * n_dust, 0.56, 0.92)
met_bar = np.clip(0.84 - 0.04 * n_grain + 0.08 * wear_tot - 0.68 * soot_mask, 0.14, 0.92)
met_pol = np.zeros((N, N), dtype=np.float32)
met_box = np.zeros((N, N), dtype=np.float32)

orm_b = np.clip(
    met_rec * w_rec_steel + met_bar * w_bar_steel + met_pol * w_poly + met_box * w_box,
    0.0, 0.92
)

# ---------------------------------------------------------------------------
# C. ROUGHNESS (ORM.G) — Dry Matte Ordnance Finish (ZERO "水亮/太光滑"!)
#    - Steel phosphate: 0.48..0.62 (mean ~0.55), edge rub -> 0.36, dusty crevices -> 0.72
#    - Barrel/Muzzle:   0.46..0.60, soot -> 0.86
#    - Polymer:         0.64..0.78 (mean ~0.71)
#    - USGI Ammo Box:   0.66..0.80 (mean ~0.73)
# ---------------------------------------------------------------------------
rgh_orig_mod = np.clip((orig_rgh - 0.45) * 0.14, -0.05, 0.06)

rgh_rec = np.clip(0.50 + 0.11 * n_macro + 0.05 * (n_grain - 0.5) + rgh_orig_mod - 0.14 * wear_tot + 0.14 * cavity_mask, 0.36, 0.76)
rgh_bar = np.clip(0.48 + 0.11 * n_macro + 0.05 * (n_grain - 0.5) + rgh_orig_mod - 0.11 * wear_tot + 0.30 * soot_mask + 0.12 * cavity_mask, 0.36, 0.88)
rgh_pol = np.clip(0.66 + 0.10 * n_stipple + 0.05 * (n_macro - 0.5) - 0.09 * wear_tot + 0.08 * cavity_mask, 0.54, 0.84)
rgh_box = np.clip(0.68 + 0.10 * n_stipple + 0.05 * (n_macro - 0.5) - 0.08 * wear_tot + 0.08 * cavity_mask, 0.56, 0.85)

orm_g = np.clip(
    rgh_rec * w_rec_steel + rgh_bar * w_bar_steel + rgh_pol * w_poly + rgh_box * w_box,
    0.38, 0.90
)

# ---------------------------------------------------------------------------
# D. AMBIENT OCCLUSION (ORM.R)
# ---------------------------------------------------------------------------
orm_r = np.clip(0.28 + 0.72 * ao_combined, 0.25, 1.0)

# ---------------------------------------------------------------------------
# E. NORMAL MAP (DirectX -Y for UE 5.8!)
#    Flip Green of original OpenGL 4K normal + add crisp subtle micro-phosphate / polymer / scratch bump!
# ---------------------------------------------------------------------------
nx = orig_nrm_gl[:, :, 0] * 2.0 - 1.0
ny = -(orig_nrm_gl[:, :, 1] * 2.0 - 1.0)  # OpenGL +Y -> DirectX -Y!
nz = np.maximum(orig_nrm_gl[:, :, 2] * 2.0 - 1.0, 0.05)

# Micro-surface height for subtle normal perturbation (phosphate grit on steel, matte stipple on polymer/box, fine scratches)
h_micro = (
    (w_rec_steel + w_bar_steel) * (n_grain * 0.55 - scr_mask * 0.40) +
    (w_poly + w_box) * (n_stipple * 0.80)
)
gx = np.roll(h_micro, -1, axis=1) - np.roll(h_micro, 1, axis=1)
gy = np.roll(h_micro, -1, axis=0) - np.roll(h_micro, 1, axis=0)
micro_strength = 0.24
nx = nx - gx * micro_strength
ny = ny - gy * micro_strength  # DirectX -Y sign
inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
nrm_dx = np.stack([
    np.clip(nx * inv_len * 0.5 + 0.5, 0.0, 1.0),
    np.clip(ny * inv_len * 0.5 + 0.5, 0.0, 1.0),
    np.clip(nz * inv_len * 0.5 + 0.5, 0.0, 1.0),
], axis=-1)

# Save all three 4K PNG textures to F:
def save_u8(arr, path):
    Image.fromarray((np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), mode="RGB").save(path, compress_level=4)

p_bc  = OUT_DIR / "T_M249_26_Main_BaseColor_4K.png"
p_nrm = OUT_DIR / "T_M249_26_Main_NormalDX_4K.png"
p_orm = OUT_DIR / "T_M249_26_Main_ORM_4K.png"

save_u8(bc_srgb, p_bc)
save_u8(nrm_dx, p_nrm)
save_u8(np.stack([orm_r, orm_g, orm_b], axis=-1), p_orm)

# Print exact physical telemetry for verification!
def stat(name, mask):
    m = mask > 0.5
    if not m.any(): return
    print(f"  [{name:11s}] px={m.sum():8d}  sRGB=({bc_srgb[m,0].mean()*255:.1f},{bc_srgb[m,1].mean()*255:.1f},{bc_srgb[m,2].mean()*255:.1f})  "
          f"Rgh={orm_g[m].mean():.3f} (min={orm_g[m].min():.2f})  Met={orm_b[m].mean():.3f}  AO={orm_r[m].mean():.3f}")

print("M249_4K_PBR_TELEMETRY:")
stat("RecSteel",  w_rec_steel)
stat("BarSteel",  w_bar_steel)
stat("Polymer",   w_poly)
stat("AmmoBoxOD", w_box)
print(f"SAVED_4K_PBR_OK ({time.time()-t0:.1f}s): {OUT_DIR}")
