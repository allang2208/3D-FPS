"""Composite AAA 4K PBR Texture Set for EOTech 552 (EOTech552_20261223) + 2K Anodized Mount Hardware Set.

Inputs:
  - Authentic 4K markings/normals from HK416Reworked20260930/Original/textures/Accs_1002_*
  - Fresh OptiX 4K Cycles AO & Pointiness masks from Model_R1/Bakes/
Outputs (16-bit/8-bit lossless PNGs -> UE 5.8 TC_BC7 / TC_NORMALMAP):
  - T_EOTH_Body_BaseColor_4K.png  (sRGB -> TC_BC7)
  - T_EOTH_Body_ORM_4K.png        (Linear -> TC_BC7, R=AO, G=Roughness, B=Metallic)
  - T_EOTH_Body_NormalDX_4K.png   (Linear DX -Y -> TC_NORMALMAP)
  - T_EOTH_Mount_BaseColor_2K.png (sRGB -> TC_BC7)
  - T_EOTH_Mount_ORM_2K.png       (Linear -> TC_BC7)
  - T_EOTH_Mount_NormalDX_2K.png  (Linear DX -Y -> TC_NORMALMAP)
"""
import numpy as np
from pathlib import Path
from PIL import Image, ImageFilter

ORIG_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\HK416Reworked20260930\Original\textures")
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\EOTech552_20261223\Model_R1")
BAKE_DIR = OUT_ROOT / "Bakes"
TEX_DIR  = OUT_ROOT / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

def load_rgb_f32(path, size=4096):
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0

def load_gray_f32(path, size=4096):
    im = Image.open(path).convert("L")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0

def srgb_to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, np.power(np.clip((c + 0.055) / 1.055, 0.0, 1.0), 2.4))

def linear_to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)

def tileable_fbm(size, seed=42, octaves=((16, 0.45), (64, 0.30), (256, 0.17), (1024, 0.08))):
    """Fast FFT/bilinear tileable multi-octave float32 noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    for freq, amp in octaves:
        grid = rng.uniform(0.0, 1.0, (freq, freq)).astype(np.float32)
        im = Image.fromarray((grid * 65535.0).astype(np.uint16), mode="I;16")
        up = np.asarray(im.resize((size, size), Image.Resampling.BILINEAR), dtype=np.float32) / 65535.0
        acc += up * amp
    acc = (acc - acc.min()) / max(acc.max() - acc.min(), 1e-6)
    return acc

def height_to_normal_dx(h, strength=1.0):
    """Float32 heightfield -> DirectX (-Y green) tangent normal in [-1, 1]."""
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny =  gy   # DirectX convention: +Y down in image space -> green flips sign vs OpenGL
    nz = np.ones_like(h, dtype=np.float32)
    inv_l = 1.0 / np.sqrt(nx*nx + ny*ny + nz*nz + 1e-12)
    return np.stack([nx * inv_l, ny * inv_l, nz * inv_l], axis=-1)

def rnm_blend(n1, n2):
    """Reoriented Normal Mapping blend (both in [-1, 1], tangent space)."""
    t = n1.copy()
    t[..., 2] += 1.0
    u = n2.copy()
    u[..., 0] = -u[..., 0]
    u[..., 1] = -u[..., 1]
    dot = np.sum(t * u, axis=-1, keepdims=True)
    tz  = np.maximum(t[..., 2:3], 1e-4)
    r = t * (dot / tz) - u
    l = np.sqrt(np.sum(r * r, axis=-1, keepdims=True) + 1e-12)
    return r / l

def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

print("=== [1/2] COMPOSITING 4K EOTH BODY PBR (TC_BC7) ===", flush=True)
S = 4096
albedo_srgb = load_rgb_f32(ORIG_DIR / "Accs_1002_albedo.jpg", S)
ao_orig     = load_gray_f32(ORIG_DIR / "Accs_1002_AO.jpg", S)
metal_orig  = load_gray_f32(ORIG_DIR / "Accs_1002_metallic.jpg", S)
rough_orig  = load_gray_f32(ORIG_DIR / "Accs_1002_roughness.jpg", S)
norm_orig   = load_rgb_f32(ORIG_DIR / "Accs_1002_normal.png", S) * 2.0 - 1.0

ao_cycles   = load_gray_f32(BAKE_DIR / "EOTH_Bake_AO_4K.png", S)
edge_cycles = load_gray_f32(BAKE_DIR / "EOTH_Bake_Pointiness_4K.png", S)

# Slight unsharp on original albedo luminance to restore crisp laser markings from JPEG
albedo_im = Image.open(ORIG_DIR / "Accs_1002_albedo.jpg").convert("RGB").resize((S, S), Image.Resampling.LANCZOS)
albedo_sharp = np.asarray(albedo_im.filter(ImageFilter.UnsharpMask(radius=1.4, percent=135, threshold=3)), dtype=np.float32) / 255.0

R, G, B = albedo_sharp[..., 0], albedo_sharp[..., 1], albedo_sharp[..., 2]
luma = 0.299 * R + 0.587 * G + 0.114 * B
chroma = np.maximum(np.maximum(R, G), B) - np.minimum(np.minimum(R, G), B)

# Detect authentic markings cleanly:
# 1) White/bright engraved text & logos (EOTech, L3 EOTech, RIGHT/DOWN, NV, arrows)
white_mark = smoothstep(0.54, 0.72, luma) * (1.0 - smoothstep(0.10, 0.24, chroma))
# Restrict out-of-UV bright orange/red padding bleed
red_pad = smoothstep(0.45, 0.65, R - G) * smoothstep(0.45, 0.65, R - B)
white_mark = np.clip(white_mark * (1.0 - red_pad), 0.0, 1.0)

# 2) Yellow Class-I laser hazard warning plate (high R & G, low B)
yellow_decal = smoothstep(0.38, 0.52, np.minimum(R, G)) * smoothstep(0.14, 0.28, np.minimum(R, G) - B) * (1.0 - red_pad)

# 3) Dark metallic vs anodized aluminum vs polymer zones from original metallic + roughness
is_metal = smoothstep(0.25, 0.70, metal_orig)
# Fine tileable micro-grain & subtle anodized mottling (in 4K)
grain_fine = tileable_fbm(S, seed=552, octaves=((128, 0.30), (512, 0.40), (1024, 0.30)))
mottle     = tileable_fbm(S, seed=713, octaves=((8, 0.45), (24, 0.35), (64, 0.20)))
wear_noise = tileable_fbm(S, seed=911, octaves=((32, 0.50), (128, 0.35), (512, 0.15)))

# BaseColor in linear space:
# - Polymer battery housing & rear pad: deep matte tactical graphite-black (#16181D)
# - Hard-anodized 6061-T6 aluminum outer roll-cage hood & base: MIL-SPEC Type-III dark slate (#1E232A)
# - Exposed CNC screws / clamp steel: cool dark gunmetal (#2C323B)
# Retain subtle local tonal variation from original AO/albedo (neutralized desat)
orig_tonal = np.clip((luma - 0.35) * 0.28, -0.06, 0.06)

# Hood/anodized vs polymer mix driven strictly by original metallic (keeps battery hood matte polymer!)
# Calibrated for UE 5.8 ACES Filmic (linear 0.032..0.055 reads as rich dark tactical charcoal-gunmetal, never crushed black!)
hood_mix = np.clip(is_metal * 0.92 + smoothstep(0.18, 0.34, 1.0 - rough_orig) * 0.12, 0.0, 1.0)
poly_col  = np.array([0.030, 0.033, 0.038], dtype=np.float32)  # rich matte tactical black polymer (#30343A sRGB)
anod_col  = np.array([0.048, 0.055, 0.065], dtype=np.float32)  # MIL-SPEC Type-III dark anodized aluminum (#3E444D sRGB)
steel_col = np.array([0.095, 0.105, 0.120], dtype=np.float32)  # dark phosphated gunmetal hardware (#575E68 sRGB)
wear_col  = np.array([0.165, 0.180, 0.200], dtype=np.float32)  # restrained bare-aluminum chamfer highlight
base_lin = (
    poly_col  * (1.0 - hood_mix)[..., None] +
    anod_col  * hood_mix[..., None]
)
# Bright steel screws / bright metallic accents (where original metallic > 0.78)
bright_hw = smoothstep(0.76, 0.92, metal_orig)
base_lin = base_lin * (1.0 - bright_hw * 0.65)[..., None] + steel_col * (bright_hw * 0.65)[..., None]

# Subtle surface patina + micro-bead tonal variation (keep crisp, never noisy!)
patina = 1.0 + (mottle - 0.5) * 0.16 + (grain_fine - 0.5) * 0.06 + orig_tonal
base_lin *= np.clip(patina, 0.82, 1.18)[..., None]

# Subtle CNC chamfer edge wear driven by Cycles Pointiness (modulated by noise & metal hood)
edge_wear = smoothstep(0.18, 0.72, edge_cycles) * (0.35 + 0.65 * wear_noise) * (0.35 + 0.65 * hood_mix) * 0.38
base_lin = base_lin * (1.0 - edge_wear)[..., None] + wear_col * edge_wear[..., None]

# Re-apply authentic crisp white laser engravings & clean amber laser hazard decal
mark_col_lin = np.array([0.78, 0.81, 0.84], dtype=np.float32)
base_lin = base_lin * (1.0 - white_mark)[..., None] + mark_col_lin * white_mark[..., None]

# Clean yellow warning decal preserving inner black text from sharp original albedo!
decal_text_dark = smoothstep(0.18, 0.42, luma)  # dark text inside yellow sticker stays dark!
decal_lin = np.array([0.52, 0.36, 0.035], dtype=np.float32) * (0.14 + 0.86 * decal_text_dark)[..., None]
base_lin = base_lin * (1.0 - yellow_decal)[..., None] + decal_lin * yellow_decal[..., None]

# Combined AO (75% fresh Cycles 4K AO + 25% original AO, never crushed to pure black)
ao_comb = np.clip(ao_cycles * 0.75 + ao_orig * 0.25, 0.22, 1.0)
# Slightly bake subtle contact darkening into BaseColor (18%) so crevices feel deeply machined
base_lin *= (0.82 + 0.18 * ao_comb)[..., None]

# Roughness (ORM.G): realistic MIL-SPEC spread (matte polymer battery hood, satin anodized aluminum roll cage)
rough = (
    (0.58 + (rough_orig - 0.5) * 0.18) * (1.0 - hood_mix) +
    (0.42 + (rough_orig - 0.5) * 0.16) * hood_mix
)
rough += (mottle - 0.5) * 0.07 + (grain_fine - 0.5) * 0.04
rough = rough * (1.0 - bright_hw * 0.24) * (1.0 - edge_wear * 0.28)
# Crevices slightly rougher (dust/oil-free recess)
rough = np.clip(rough + (1.0 - ao_comb) * 0.14, 0.26, 0.80)
# Laser etched white markings are matte ceramic-like; warning sticker is semi-matte
rough = rough * (1.0 - white_mark) + 0.58 * white_mark
rough = rough * (1.0 - yellow_decal) + 0.42 * yellow_decal

# Metallic (ORM.B): Type-III hard-anodized aluminum ~0.62, polymer ~0.03, steel hardware ~0.85, markings ~0.04
metal = 0.03 * (1.0 - hood_mix) + 0.62 * hood_mix
metal = np.maximum(metal, bright_hw * 0.85)
metal = np.maximum(metal, edge_wear * 0.82)
metal = metal * (1.0 - white_mark * 0.94) * (1.0 - yellow_decal * 0.96)
metal = np.clip(metal, 0.0, 0.88)

# NormalDX (4K): keep crisp Accs_1002_normal.png details + RNM micro-bead-blast grain
# Note: verify/convert original normal length cleanly; Accs_1002_normal.png is UE-compatible DX normal from HK416Reworked
n_len = np.sqrt(np.sum(norm_orig * norm_orig, axis=-1, keepdims=True) + 1e-12)
n_base = norm_orig / n_len
# Micro bead-blast anodized grain (stronger on anodized metal/polymer, suppressed on flat sticker)
micro_h = tileable_fbm(S, seed=1337, octaves=((512, 0.35), (1024, 0.45), (2048, 0.20)))
n_micro = height_to_normal_dx(micro_h, strength=0.32)
micro_mask = (1.0 - yellow_decal * 0.8) * (0.65 + 0.35 * (1.0 - hood_mix))
n_micro_scaled = np.stack([
    n_micro[..., 0] * micro_mask,
    n_micro[..., 1] * micro_mask,
    np.sqrt(np.clip(1.0 - (n_micro[..., 0]*micro_mask)**2 - (n_micro[..., 1]*micro_mask)**2, 0.01, 1.0))
], axis=-1)
n_final = rnm_blend(n_base, n_micro_scaled)
n_u8 = np.clip((n_final * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8)

bc_u8  = np.clip(linear_to_srgb(base_lin) * 255.0 + 0.5, 0, 255).astype(np.uint8)
orm_u8 = np.clip(np.stack([ao_comb, rough, metal], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8)

Image.fromarray(bc_u8,  mode="RGB").save(TEX_DIR / "T_EOTH_Body_BaseColor_4K.png")
Image.fromarray(orm_u8, mode="RGB").save(TEX_DIR / "T_EOTH_Body_ORM_4K.png")
Image.fromarray(n_u8,   mode="RGB").save(TEX_DIR / "T_EOTH_Body_NormalDX_4K.png")
print("SAVED 4K BODY PBR:", TEX_DIR / "T_EOTH_Body_*_4K.png", flush=True)

print("=== [2/2] COMPOSITING 2K ANODIZED MOUNT/CLAMP PBR (TC_BC7) ===", flush=True)
M = 2048
m_mottle = tileable_fbm(M, seed=2026, octaves=((8, 0.40), (32, 0.35), (128, 0.25)))
m_grain  = tileable_fbm(M, seed=4099, octaves=((256, 0.45), (512, 0.35), (1024, 0.20)))
# Subtle directional CNC mill brushing along X
rng = np.random.default_rng(8821)
row_lines = rng.uniform(0.0, 1.0, (M, 64)).astype(np.float32)
brush = np.asarray(Image.fromarray((row_lines * 65535).astype(np.uint16), mode="I;16").resize((M, M), Image.Resampling.BILINEAR), dtype=np.float32) / 65535.0

m_bc_lin = np.array([0.044, 0.050, 0.060], dtype=np.float32)[None, None, :] * np.clip(0.90 + 0.16 * m_mottle + 0.05 * brush, 0.80, 1.15)[..., None]
m_ao     = np.clip(0.92 + 0.08 * m_mottle, 0.88, 1.0)
m_rough  = np.clip(0.40 + (m_mottle - 0.5) * 0.08 + (brush - 0.5) * 0.05 + (m_grain - 0.5) * 0.04, 0.30, 0.52)
m_metal  = np.clip(0.66 + (m_mottle - 0.5) * 0.06, 0.58, 0.74)
m_norm   = height_to_normal_dx(m_grain * 0.70 + brush * 0.30, strength=0.45)

Image.fromarray(np.clip(linear_to_srgb(m_bc_lin) * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_EOTH_Mount_BaseColor_2K.png")
Image.fromarray(np.clip(np.stack([m_ao, m_rough, m_metal], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_EOTH_Mount_ORM_2K.png")
Image.fromarray(np.clip((m_norm * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_EOTH_Mount_NormalDX_2K.png")
print("SAVED 2K MOUNT PBR:", TEX_DIR / "T_EOTH_Mount_*_2K.png", flush=True)
print("PBR_ALL_DONE")
