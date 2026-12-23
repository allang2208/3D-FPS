"""Export 3D-space semantic UV masks from Meshy_EmberRailgun_Chassis and generate
refined AAA 4096x4096 PBR maps (BaseColor, NormalGL, Roughness, Metallic, Emissive):
  1. Erases garbled AI gibberish logo on left & right rear receiver cheeks (Y in [-8.0,-5.3], Z in [1.0,3.2]).
  2. Denoises faint diagonal AI triangulation streaks on flat receiver panels while preserving crisp seams & rivets.
  3. Injects directional CNC brushed gunmetal micro-grain & subtle crevice AO darkening.
  4. Enhances Metallic/Roughness material contrast (steel flats vs chamfer edges vs dark crevices vs copper coils).
  5. Extracts pixel-clean 4K Emissive strictly from glowing ember thermal slots & furnace core.
"""
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RAW_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\Textures_Raw4K")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\Textures_Refined4K")
MASK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\AKMFireLanceR25_20261223\Meshy_UVMasks")
BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\Meshy_EmberRailgun_AKMFit_Preview.blend")
BLENDER = r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"

OUT_DIR.mkdir(parents=True, exist_ok=True)
MASK_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Stage 1: Dump exact triangle UV + 3D UE-cm centroids from Blender (2s)
# ---------------------------------------------------------------------------
dump_npz = MASK_DIR / "meshy_tri_uv_3d.npz"
bl_code = f"""
import bpy, numpy as np
bpy.ops.wm.open_mainfile(filepath=r'{BLEND}')
o = bpy.data.objects['Meshy_EmberRailgun_Chassis']
me = o.data; mw = o.matrix_world; uv = me.uv_layers[0].data
n_p = len(me.polygons)
tri_uv = np.zeros((n_p, 4, 2), dtype=np.float32)
tri_n  = np.zeros((n_p,), dtype=np.int32)
tri_3d = np.zeros((n_p, 3), dtype=np.float32)
tri_nm = np.zeros((n_p, 3), dtype=np.float32)
rmat = mw.to_3x3().normalized()
for i, p in enumerate(me.polygons):
    c = mw @ p.center
    tri_3d[i] = (c.x*100.0, -c.y*100.0, c.z*100.0)
    wn = rmat @ p.normal
    tri_nm[i] = (wn.x, -wn.y, wn.z)
    k = min(4, len(p.loop_indices))
    tri_n[i] = k
    for j in range(k):
        u, v = uv[p.loop_indices[j]].uv
        tri_uv[i, j] = (u, 1.0 - v)
np.savez_compressed(r'{dump_npz}', tri_uv=tri_uv, tri_n=tri_n, tri_3d=tri_3d, tri_nm=tri_nm)
print('DUMPED_TRIS:', n_p)
"""
res = subprocess.run([BLENDER, "--background", "--python-expr", bl_code], capture_output=True, text=True, check=True)
print([ln for ln in res.stdout.splitlines() if "DUMPED_TRIS" in ln][-1])

data = np.load(dump_npz)
tri_uv = data["tri_uv"]  # (N, 4, 2) in [0..1] top-down image coords
tri_n  = data["tri_n"]
tri_3d = data["tri_3d"]  # UE cm (X, Y, Z)
tri_nm = data["tri_nm"]  # UE world normal

def rasterize_mask(sel_bool, size=1024, dilate_px=3):
    im = Image.new("L", (size, size), 0)
    dr = ImageDraw.Draw(im)
    idxs = np.where(sel_bool)[0]
    for i in idxs:
        k = int(tri_n[i])
        pts = [(float(tri_uv[i, j, 0] * size), float(tri_uv[i, j, 1] * size)) for j in range(k)]
        dr.polygon(pts, fill=255)
    if dilate_px > 0:
        im = im.filter(ImageFilter.MaxFilter(dilate_px * 2 + 1))
    im4k = im.resize((4096, 4096), Image.Resampling.BILINEAR)
    return np.array(im4k, dtype=np.float32) / 255.0

x3, y3, z3 = tri_3d[:, 0], tri_3d[:, 1], tri_3d[:, 2]
nx, ny, nz = np.abs(tri_nm[:, 0]), np.abs(tri_nm[:, 1]), np.abs(tri_nm[:, 2])

# Mask 1: Rear receiver cheek area containing the garbled AI squiggle logo
# (left & right outer flat cheeks: |X| > 1.85, Y in [-8.05, -5.80], Z in [0.95, 2.95])
m_logo = rasterize_mask((np.abs(x3 - 0.08) > 1.85) & (y3 >= -8.05) & (y3 <= -5.80) & (z3 >= 0.95) & (z3 <= 2.95) & (nx > 0.72), size=1024, dilate_px=2)

# Mask 2: Flat receiver lower side panels (to smooth diagonal triangulation noise on flat metal)
m_flat_rec = rasterize_mask((np.abs(x3 - 0.08) > 1.85) & (y3 >= -8.2) & (y3 <= 16.0) & (z3 >= 0.9) & (z3 <= 5.8) & (nx > 0.85), size=1024, dilate_px=1)

# Mask 3: Spearhead & mid-barrel thermal ember-slit zones (for strong molten emissive!)
m_ember_zone = rasterize_mask((y3 >= 14.0) & (y3 <= 57.5), size=1024, dilate_px=3)

# Mask 4: Receiver copper furnace window interior (Y in [-4.5, +4.2], Z in [3.2, 6.6])
m_furnace_zone = rasterize_mask((y3 >= -4.8) & (y3 <= 4.6) & (z3 >= 3.1) & (z3 <= 6.7), size=1024, dilate_px=3)

# ---------------------------------------------------------------------------
# Stage 2: Load 4K Raw Meshy Maps
# ---------------------------------------------------------------------------
bc_raw  = np.array(Image.open(RAW_DIR / "texture_0.png").convert("RGB"), dtype=np.float32) / 255.0
mr_raw  = np.array(Image.open(RAW_DIR / "texture_0_metallic_roughness.png").convert("RGB"), dtype=np.float32) / 255.0
nrm_raw = np.array(Image.open(RAW_DIR / "normal.png").convert("RGB"), dtype=np.float32) / 255.0

rgh_raw = mr_raw[:, :, 1]  # GLTF Green = Roughness
met_raw = mr_raw[:, :, 2]  # GLTF Blue  = Metallic

# Chromatic classification of Meshy 4K pixels:
# 1) Warm ember-orange / copper tones: R > G > B and (R - B) > 0.14
r, g, b = bc_raw[:, :, 0], bc_raw[:, :, 1], bc_raw[:, :, 2]
warmth = np.clip((r - b) * 1.4, 0.0, 1.0)
lum = 0.299 * r + 0.587 * g + 0.114 * b

# Pure glowing ember slots (bright warm orange-peach in spearhead/mid-barrel, non-metallic!)
is_ember_slot = np.clip((r - b - 0.18) / 0.22, 0.0, 1.0) * np.clip((r - 0.42) / 0.25, 0.0, 1.0) * np.clip((0.55 - met_raw) / 0.35, 0.0, 1.0) * m_ember_zone
# Furnace copper core coils (metallic copper in receiver window)
is_copper_coil = np.clip((r - b - 0.12) / 0.20, 0.0, 1.0) * np.clip((r - 0.28) / 0.25, 0.0, 1.0) * m_furnace_zone
# Furnace deep hot embers (brightest warm crevices inside furnace window)
is_furnace_glow = np.clip((r - b - 0.24) / 0.22, 0.0, 1.0) * np.clip((r - 0.58) / 0.25, 0.0, 1.0) * m_furnace_zone

# ---------------------------------------------------------------------------
# Stage 3: Clean Garbled AI Squiggle Logo on Rear Receiver Cheeks!
# ---------------------------------------------------------------------------
# Inside m_logo, bright chalky pixels (lum > 0.24) are the garbled AI markings;
# replace them smoothly with median-like low-pass local steel color + fine brushed grain.
bc_blur_med = np.array(Image.fromarray((bc_raw * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=14)), dtype=np.float32) / 255.0
# Compute target clean steel color per cheek pixel (dark gunmetal ~ [0.16, 0.18, 0.21])
logo_bright = np.clip((lum - 0.22) / 0.10, 0.0, 1.0) * m_logo
# Expand logo_bright slightly with soft feathered blend so ZERO sharp patch edge or halo remains!
logo_mask_pil = Image.fromarray((np.clip(logo_bright, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(radius=6))
logo_clean_w = (np.array(logo_mask_pil, dtype=np.float32) / 255.0) * m_logo

# Also clean the normal map over the erased logo so the embossed squiggle vanishes too!
nrm_flat = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
nrm_clean = nrm_raw * (1.0 - logo_clean_w[:, :, None]) + nrm_flat * logo_clean_w[:, :, None]

# Sample realistic weathered local steel tone (median of surrounding dark cheek + subtle micro-mottling)
rng_patch = np.random.default_rng(77123)
patch_mottle = np.array(
    Image.fromarray(np.clip(rng_patch.normal(128, 36, (512, 512)), 0, 255).astype(np.uint8))
    .resize((4096, 4096), Image.Resampling.BILINEAR), dtype=np.float32
)
patch_mottle = (patch_mottle - 128.0) / 128.0 * 0.025
cheek_base = np.minimum(bc_blur_med * 0.96, np.array([0.195, 0.212, 0.236], dtype=np.float32)[None, None, :])
cheek_fill = np.clip(cheek_base + patch_mottle[:, :, None], 0.08, 0.26)
bc = bc_raw * (1.0 - logo_clean_w[:, :, None]) + cheek_fill * logo_clean_w[:, :, None]

# ---------------------------------------------------------------------------
# Stage 4: Normal Map Refinement (Denoise Diagonal AI Triangulation + Brushed Micro-Grain)
# ---------------------------------------------------------------------------
# Compute slope magnitude of raw normal map (high slope = real panel seam/rivet/bevel; low slope = flat steel!)
nx_t = nrm_clean[:, :, 0] * 2.0 - 1.0
ny_t = nrm_clean[:, :, 1] * 2.0 - 1.0
slope = np.sqrt(nx_t * nx_t + ny_t * ny_t)

# Gentle edge-preserving smoothing ONLY on low-slope flat receiver panels (removes diagonal facet streaks!)
nrm_sm = np.array(Image.fromarray((nrm_clean * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=3.5)), dtype=np.float32) / 255.0
flat_smooth_w = m_flat_rec * np.clip((0.18 - slope) / 0.12, 0.0, 1.0) * 0.72
nrm = nrm_clean * (1.0 - flat_smooth_w[:, :, None]) + nrm_sm * flat_smooth_w[:, :, None]

# Synthesize subtle deterministic 4K brushed-metal micro-grain (anisotropic fine streaks)
rng = np.random.default_rng(20261223)
g_noise = rng.normal(0.0, 1.0, (4096, 4096)).astype(np.float32)
# Anisotropic stretch via separable blur (horizontal fine brushing along gun barrel axis)
gn_u8 = np.clip((g_noise * 40.0 + 128.0), 0, 255).astype(np.uint8)
gn_h = np.array(Image.fromarray(gn_u8).resize((1024, 4096), Image.Resampling.BILINEAR).resize((4096, 4096), Image.Resampling.BILINEAR), dtype=np.float32)
gn_h = (gn_h - 128.0) / 40.0  # ~N(0, 0.5) fine directional streaks

# Subtle micro-normal perturbation on metallic areas only (never on glowing ember slots!)
metal_area = np.clip((met_raw - 0.35) / 0.40, 0.0, 1.0) * (1.0 - is_ember_slot)
dg_x = np.roll(gn_h, -1, axis=1) - np.roll(gn_h, 1, axis=1)
dg_y = np.roll(gn_h, -1, axis=0) - np.roll(gn_h, 1, axis=0)
nx_f = (nrm[:, :, 0] * 2.0 - 1.0) + dg_x * 0.022 * metal_area
ny_f = (nrm[:, :, 1] * 2.0 - 1.0) + dg_y * 0.030 * metal_area
nz_f = np.sqrt(np.clip(1.0 - nx_f * nx_f - ny_f * ny_f, 0.04, 1.0))
nrm_out = np.stack([nx_f * 0.5 + 0.5, ny_f * 0.5 + 0.5, nz_f * 0.5 + 0.5], axis=-1)
nrm_out = np.clip(nrm_out, 0.0, 1.0)

# ---------------------------------------------------------------------------
# Stage 5: BaseColor, Crevice AO, Metallic & Roughness AAA Refinement + 4K Emissive!
# ---------------------------------------------------------------------------
# Crevice / seam mask from high-pass luminance & normal slope
bc_lp = np.array(Image.fromarray((np.clip(bc, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=6)), dtype=np.float32) / 255.0
lum_now = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
lum_lp  = 0.299 * bc_lp[:, :, 0] + 0.587 * bc_lp[:, :, 1] + 0.114 * bc_lp[:, :, 2]
crevice = np.clip((lum_lp - lum_now) * 4.2, 0.0, 1.0)
edge_hi = np.clip((lum_now - lum_lp) * 4.5, 0.0, 1.0) * np.clip(slope * 2.2, 0.0, 1.0)

# 1) Deepen steel gunmetal slightly + enrich dark crevices + subtle directional brushed value variation
steel_w = (1.0 - is_ember_slot) * (1.0 - is_copper_coil * 0.85)
bc_ref = bc.copy()
# Darken overly washed steel midtones by ~12% for rich military-grade DLC titanium-gunmetal
bc_ref *= (1.0 - 0.13 * steel_w[:, :, None])
# Add crisp brushed micro-texture & crevice AO darkening
bc_ref *= (1.0 + 0.045 * gn_h[:, :, None] * metal_area[:, :, None])
bc_ref *= (1.0 - 0.30 * crevice[:, :, None] * (1.0 - is_ember_slot[:, :, None]))
# Crisp micro-wear specular highlight on bevel edges
bc_ref += 0.06 * edge_hi[:, :, None] * metal_area[:, :, None]

# 2) Enrich copper furnace coils to realistic brushed burnt rose-copper (not flat salmon!)
copper_rich = np.stack([
    np.clip(bc[:, :, 0] * 1.08 + 0.03, 0.0, 1.0),
    np.clip(bc[:, :, 1] * 0.78,        0.0, 1.0),
    np.clip(bc[:, :, 2] * 0.62,        0.0, 1.0),
], axis=-1)
bc_ref = bc_ref * (1.0 - is_copper_coil[:, :, None] * 0.75) + copper_rich * (is_copper_coil[:, :, None] * 0.75)

# 3) Deepen molten ember slits to vivid fiery orange-amber core (never pastel pink!)
ember_core = np.stack([
    np.clip(0.95 + 0.05 * r, 0.0, 1.0),
    np.clip(0.32 + 0.28 * np.clip((r - 0.65) / 0.30, 0.0, 1.0), 0.0, 1.0),
    np.clip(0.05 + 0.06 * np.clip((r - 0.75) / 0.25, 0.0, 1.0), 0.0, 1.0),
], axis=-1)
bc_ref = bc_ref * (1.0 - is_ember_slot[:, :, None] * 0.85) + ember_core * (is_ember_slot[:, :, None] * 0.85)
bc_ref = np.clip(bc_ref, 0.0, 1.0)

# 4) Refined Roughness (crisp separation: bevels 0.22, brushed steel 0.36-0.44, crevices 0.68, copper 0.26, ember 0.18)
rgh_ref = np.clip(rgh_raw * 0.92 + 0.06, 0.24, 0.68)
rgh_ref = rgh_ref + 0.035 * gn_h * metal_area
rgh_ref = rgh_ref * (1.0 - 0.35 * edge_hi * metal_area) + 0.22 * (0.35 * edge_hi * metal_area)
rgh_ref = rgh_ref * (1.0 - 0.55 * crevice) + 0.72 * (0.55 * crevice)
rgh_ref = rgh_ref * (1.0 - 0.70 * is_copper_coil) + 0.26 * (0.70 * is_copper_coil)
rgh_ref = rgh_ref * (1.0 - 0.85 * is_ember_slot) + 0.18 * (0.85 * is_ember_slot)
rgh_ref = np.clip(rgh_ref, 0.14, 0.85)

# 5) Refined Metallic (crisp CNC gunmetal 0.88-0.96, matte crevices 0.32, gleaming copper 0.96, non-metallic ember 0.0)
met_ref = np.clip(met_raw * 1.15, 0.0, 0.94)
met_ref = met_ref * (1.0 - 0.45 * crevice) + 0.30 * (0.45 * crevice)
met_ref = np.maximum(met_ref, 0.95 * is_copper_coil)
met_ref = met_ref * (1.0 - is_ember_slot)
met_ref = np.clip(met_ref, 0.0, 0.98)

# 6) Brand-new 4K Emissive Map (molten amber-orange glow strictly inside thermal ember slits + hot furnace core!)
emi_strength = np.clip(is_ember_slot * 1.0 + is_furnace_glow * 0.45, 0.0, 1.0)
# Smooth anti-aliased edge on emissive mask
emi_s_pil = Image.fromarray((emi_strength * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=1.5))
emi_s = np.array(emi_s_pil, dtype=np.float32) / 255.0
emi_rgb = np.stack([
    emi_s * 1.00,
    emi_s * (0.28 + 0.22 * np.clip(emi_s, 0.0, 1.0)),
    emi_s * 0.04,
], axis=-1)
emi_rgb = np.clip(emi_rgb, 0.0, 1.0)

# Save all 5 refined 4K PNGs!
def save_rgb(arr, name):
    p = OUT_DIR / name
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(p)
    print("SAVED_4K:", p, f"mean={arr.mean():.3f}")

def save_gray(arr, name):
    p = OUT_DIR / name
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8), "L").save(p)
    print("SAVED_4K:", p, f"mean={arr.mean():.3f}")

save_rgb(bc_ref,   "T_Ember_Body_BaseColor.png")
save_rgb(nrm_out,  "T_Ember_Body_NormalGL.png")
save_gray(rgh_ref, "T_Ember_Body_Roughness.png")
save_gray(met_ref, "T_Ember_Body_Metallic.png")
save_rgb(emi_rgb,  "T_Ember_Body_Emissive.png")
print("REFINE_4K_PBR_DONE")
