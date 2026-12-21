r"""Pass B — 4K Grounded Military AAA PBR Compositor for QJB-201 (Sets A, B, C, E):
Generates 4 complete 4K (4096x4096) UE 5.8 SM6 PBR texture sets into
F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221\Textures\:
  1. T_LMG201_26_Body_{BaseColor,NormalDX,ORM}_4K.png      (CNC Receiver + Rail + Cover + Barrel + Two-Tone Handguard + Muzzle + Vector QJB-201/5.8x42MM/0-2 laser markings!)
  2. T_LMG201_26_Furniture_{BaseColor,NormalDX,ORM}_4K.png (Type-20 Folding Telescoping Stock + Diamond-Stippled Grip + 40-rd Mag w/ Brass Witness Slots!)
  3. T_LMG201_26_ClothBox_{BaseColor,NormalDX,ORM}_4K.png  (150-rd 1000D Ranger-Green Cordura Ripstop + 79K HP Creases + Stitched Webbing + Metal Zipper + Polymer Collar!)
  4. T_LMG201_26_Aux_{BaseColor,NormalDX,ORM}_4K.png       (Hooded FrontSight + Ghost-Ring RearSight + Notched Bipod + 75-rd Matte Drum!)
"""
import json, math, sys, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# Import shared project faceted industrial stencil font!
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\Flashlight_20261220")
from industrial_font import ALPHABET, CAP_HEIGHT, glyph_width

# Extend industrial_font ALPHABET on identical H=1.45 / sw=0.295 / bh=0.258 / c=0.197 grid for Q, J, 4, ., N!
EXTRA_GLYPHS = {
    'Q': [
        [(.197, 0), (.853, 0), (1.05, .204), (1.05, 1.246), (.853, 1.45), (.197, 1.45), (0, 1.246), (0, .204)],
        [(.287, .319), (.349, .255), (.701, .255), (.763, .319), (.763, 1.13), (.701, 1.195), (.349, 1.195), (.287, 1.13)],
        # Diagonal tail cutting cleanly across bottom-right corner
        [(.60, .42), (.79, .42), (1.14, -.08), (.92, -.08)],
    ],
    'J': [
        [(.197, 0), (.780, 0), (.977, .197), (.977, 1.45), (.682, 1.45), (.682, .334), (.604, .256), (.360, .256), (.287, .334), (.287, .480), (0, .480), (0, .197)],
    ],
    '4': [
        [(.640, 0), (.935, 0), (.935, .375), (1.085, .375), (1.085, .633), (.935, .633), (.935, 1.45), (.635, 1.45), (0, .615), (0, .375), (.640, .375)],
        [(.305, .633), (.640, 1.075), (.640, .633)],
    ],
    'N': [
        [(0, 0), (.285, 0), (.285, .965), (.755, 0), (1.045, 0), (1.045, 1.45), (.760, 1.45), (.760, .485), (.290, 1.45), (0, 1.45)],
    ],
    '.': [
        [(0, 0), (.285, 0), (.285, .285), (0, .285)],
    ],
}
for k, v in EXTRA_GLYPHS.items():
    if k not in ALPHABET:
        ALPHABET[k] = v

t0 = time.time()
BAKE_DIR = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\BakeMasks")
RECEIPT  = json.loads(Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\MeshQA\lmg201_master_build_receipt.json").read_text(encoding="utf-8"))
OUT_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221\Textures")
OUT_DIR.mkdir(parents=True, exist_ok=True)

N = 4096


def load_f32(path):
    im = Image.open(path).convert("RGB")
    if im.size != (N, N):
        im = im.resize((N, N), Image.BILINEAR)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_wpn_f32(path):
    npy = path.with_suffix(".npy")
    if npy.exists():
        return np.load(npy).astype(np.float32)
    return load_f32(path)


def lin_to_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-8), 1.0 / 2.4) - 0.055)


def smoothstep(e0, e1, x):
    denom = e1 - e0
    if abs(denom) < 1e-8:
        return np.zeros_like(x, dtype=np.float32)
    t = np.clip((x - e0) / denom, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def lerp3(a, b, t):
    return a * (1.0 - t[:, :, None]) + b * t[:, :, None]


def make_fbm(seed, base_res, octaves=4, aniso=(1.0, 1.0)):
    rng = np.random.default_rng(seed)
    acc = np.zeros((N, N), dtype=np.float32)
    amp, norm = 1.0, 0.0
    for oc in range(octaves):
        rw = max(4, min(N, int(base_res * (2 ** oc) * aniso[0])))
        rh = max(4, min(N, int(base_res * (2 ** oc) * aniso[1])))
        g = rng.random((rh, rw), dtype=np.float32)
        im = Image.fromarray((g * 255.0).astype(np.uint8), mode="L").resize((N, N), Image.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        norm += amp
        amp *= 0.52
    return np.clip(acc / norm, 0.0, 1.0)


def height_to_normal_dx(h, strength=0.35, base_nrm_dx=None):
    gx = np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)
    gy = np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)
    if base_nrm_dx is not None:
        nx = base_nrm_dx[:, :, 0] * 2.0 - 1.0
        ny = base_nrm_dx[:, :, 1] * 2.0 - 1.0
        nz = np.maximum(base_nrm_dx[:, :, 2] * 2.0 - 1.0, 0.05)
    else:
        nx = np.zeros_like(h)
        ny = np.zeros_like(h)
        nz = np.ones_like(h)
    nx = nx - gx * strength
    ny = ny - gy * strength  # DirectX -Y sign (image row grows downward -> matches -Y!)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([
        np.clip(nx * inv_l * 0.5 + 0.5, 0.0, 1.0),
        np.clip(ny * inv_l * 0.5 + 0.5, 0.0, 1.0),
        np.clip(nz * inv_l * 0.5 + 0.5, 0.0, 1.0),
    ], axis=-1)


def save_u8(arr, path):
    Image.fromarray((np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), mode="RGB").save(path, compress_level=4)


def draw_industrial_text(draw, text, cx_px, cy_px, h_px, tracking=0.22, fill_val=255):
    """Draw crisp faceted industrial vector text centered at (cx_px, cy_px) in top-down PIL pixel coords."""
    scale = h_px / CAP_HEIGHT
    widths = [glyph_width(ch) * scale for ch in text]
    gap = tracking * scale
    full_w = sum(widths) + gap * max(0, len(text) - 1)
    x = cx_px - full_w * 0.5
    for ch, w in zip(text, widths):
        if ch != ' ':
            polys = ALPHABET[ch]
            for idx, poly in enumerate(polys):
                pts = [(x + xx * scale, cy_px - (zz - CAP_HEIGHT * 0.5) * scale) for xx, zz in poly]
                # '0' has 2 solid halves; 'Q' has loop 0 outer, loop 1 hole, loop 2 solid tail!
                is_hole = (idx == 1 and ch not in ('0',)) or (idx > 1 and ch not in ('0', 'Q'))
                draw.polygon(pts, fill=0 if is_hole else fill_val)
        x += w + gap


def decode_id_masks(id_f32, n_codes):
    """Convert baked linear ID/n_codes image into exact crisp masks [1..n_codes]."""
    code = np.rint(id_f32 * float(n_codes)).astype(np.int32)
    return {k: (code == k).astype(np.float32) for k in range(1, n_codes + 1)}


def stat(prefix, name, mask, bc_srgb, orm_r, orm_g, orm_b):
    m = mask > 0.5
    if not m.any():
        return
    print(f"  [{prefix}:{name:11s}] px={m.sum():8d}  sRGB=({bc_srgb[m,0].mean()*255:5.1f},{bc_srgb[m,1].mean()*255:5.1f},{bc_srgb[m,2].mean()*255:5.1f})  "
          f"Rgh={orm_g[m].mean():.3f}  Met={orm_b[m].mean():.3f}  AO={orm_r[m].mean():.3f}", flush=True)


# Shared 4K procedural micro-layers (generated once, reused cleanly with different blends/scales!)
print("Synthesizing shared 4K micro-noise layers...", flush=True)
n_macro   = make_fbm(101, 16, octaves=4)
n_breakup = make_fbm(202, 48, octaves=4)
n_grain   = make_fbm(303, 512, octaves=3)
n_stipple = make_fbm(404, 384, octaves=3)
n_scr1    = make_fbm(505, 64, octaves=4, aniso=(3.2, 0.22))
n_scr2    = make_fbm(606, 80, octaves=3, aniso=(0.25, 3.0))
n_dust    = make_fbm(707, 32, octaves=4)
scr_mask  = np.maximum(smoothstep(0.74, 0.81, n_scr1) * 0.52, smoothstep(0.76, 0.83, n_scr2) * 0.38)


# ===========================================================================
# 1. SET A — BODY 4K (CNC Receiver + Rail + Cover + Barrel + Two-Tone Handguard + Muzzle + Vector Laser Markings!)
# ===========================================================================
print(f"\n=== Compositing Set A: Body 4K ({time.time()-t0:.1f}s) ===", flush=True)
ao_a   = load_f32(BAKE_DIR / "bake_body_ao_4k.png")[:, :, 0]
edge_a = load_f32(BAKE_DIR / "bake_body_edge_4k.png")[:, :, 0]
id_a   = load_f32(BAKE_DIR / "bake_body_id_4k.png")[:, :, 0]
wpn_a  = load_f32(BAKE_DIR / "bake_body_wpn_4k.png")  # R=X, G=Y(-0.78..+0.10), B=Z

M = decode_id_masks(id_a, 5)
w_rec, w_bar, w_pol, w_ctl, w_int = M[1], M[2], M[3], M[4], M[5]
# Fill any unbaked margin pixels smoothly as receiver
w_sum = w_rec + w_bar + w_pol + w_ctl + w_int
w_rec = np.where(w_sum < 0.5, 1.0, w_rec)

wear_a   = np.clip(np.maximum(smoothstep(0.24, 0.62, edge_a * 1.25 * (0.48 + 0.82 * n_breakup)) * 0.80, scr_mask * 0.28), 0.0, 1.0)
ao_mul_a = 0.44 + 0.56 * smoothstep(0.10, 0.90, ao_a)
cav_a    = smoothstep(0.68, 0.20, ao_a)

# Barrel longitudinal Y: wpn_a.G maps Y[-0.78, +0.10] -> [0, 1]; muzzle is G in (0.005..0.105), mid-barrel heat is G in [0.12..0.28]!
# Exclude unbaked black background pixels (wy_g <= 0.003) so soot NEVER leaks outside muzzle tips!
wy_g = wpn_a[:, :, 1]
valid_wy = (wy_g > 0.003).astype(np.float32)
soot_a = w_bar * valid_wy * smoothstep(0.105, 0.025, wy_g) * (0.50 + 0.50 * n_macro)
heat_a = w_bar * valid_wy * smoothstep(0.26, 0.17, wy_g) * smoothstep(0.08, 0.15, wy_g) * 0.34

# Base Colors — R2 AAA military realism: deep rich material separation (parkerized steel vs blued barrel vs matte pebbled nylon vs steel hardware!)
n_brush = make_fbm(808, 128, octaves=3, aniso=(4.0, 0.35))  # directional fine CNC milling / brushing grain
col_rec = lerp3(np.array([0.016, 0.018, 0.021], np.float32), np.array([0.031, 0.034, 0.039], np.float32), 0.45 * n_macro + 0.30 * n_grain + 0.25 * n_brush)
col_rec = lerp3(col_rec, np.array([0.195, 0.202, 0.212], np.float32), wear_a * 0.56)

col_bar = lerp3(np.array([0.011, 0.012, 0.015], np.float32), np.array([0.023, 0.025, 0.029], np.float32), 0.50 * n_macro + 0.50 * n_grain)
col_bar = lerp3(col_bar, np.array([0.038, 0.030, 0.024], np.float32), heat_a)
col_bar = lerp3(col_bar, np.array([0.165, 0.172, 0.180], np.float32), wear_a * 0.44)
col_bar = lerp3(col_bar, np.array([0.006, 0.006, 0.006], np.float32), soot_a * 0.85)

col_pol = lerp3(np.array([0.009, 0.010, 0.011], np.float32), np.array([0.017, 0.018, 0.019], np.float32), 0.60 * n_stipple + 0.40 * n_macro)
col_pol = lerp3(col_pol, np.array([0.038, 0.039, 0.038], np.float32), wear_a * 0.30)

col_ctl = lerp3(np.array([0.036, 0.039, 0.044], np.float32), np.array([0.060, 0.064, 0.070], np.float32), 0.45 * n_macro + 0.55 * n_grain)
col_ctl = lerp3(col_ctl, np.array([0.220, 0.226, 0.236], np.float32), wear_a * 0.52)

col_int = np.full((N, N, 3), [0.006, 0.007, 0.008], dtype=np.float32)

bc_a = (
    col_rec * w_rec[:, :, None] +
    col_bar * w_bar[:, :, None] +
    col_pol * w_pol[:, :, None] +
    col_ctl * w_ctl[:, :, None] +
    col_int * w_int[:, :, None]
)
bc_a = lerp3(bc_a, np.array([0.036, 0.033, 0.028], np.float32), cav_a * n_dust * 0.20)
bc_a = bc_a * (0.34 + 0.66 * smoothstep(0.08, 0.90, ao_a))[:, :, None]

# --- Render Crisp Laser-Etched Industrial Vector Markings STRICTLY INSIDE VERIFIED ZERO-BEVEL FLAT WALL ZONES! ---
y0_w, y1_w = RECEIPT["left_wall_y"]   # (-0.095, 0.064)
z0_w, z1_w = RECEIPT["left_wall_z"]   # (0.002, 0.058)
lu0, lu1, lv0, lv1 = RECEIPT["left_uv_box"]   # (0.02, 0.48, 0.78, 0.98)
ru0, ru1, rv0, rv1 = RECEIPT["right_uv_box"]  # (0.52, 0.98, 0.78, 0.98)

mark_im = Image.new("L", (N, N), 0)
red_im  = Image.new("L", (N, N), 0)
md = ImageDraw.Draw(mark_im)
rd = ImageDraw.Draw(red_im)

def wpn_to_px_left(wy, wz):
    u = lu0 + ((wy - y0_w) / (y1_w - y0_w)) * (lu1 - lu0)
    v = lv0 + ((wz - z0_w) / (z1_w - z0_w)) * (lv1 - lv0)
    return u * N, (1.0 - v) * N  # PIL top-down!

def wpn_to_px_right(wy, wz):
    u = ru0 + ((y1_w - wy) / (y1_w - y0_w)) * (ru1 - ru0)
    v = rv0 + ((wz - z0_w) / (z1_w - z0_w)) * (rv1 - rv0)
    return u * N, (1.0 - v) * N

px_per_m_z = ((lv1 - lv0) * N) / (z1_w - z0_w)

# Left Receiver (+X) — 100% verified via left_ao_ruler.png with >= 3mm clearance from EVERY bevel/pocket/lever!
# 1) Upper dead-flat horizontal band Z=[39.5..50.5mm]: 'QJB-201' centered at Y=0.000, Z=0.0456 (h=4.6mm!)
cx, cy = wpn_to_px_left(0.000, 0.0456)
draw_industrial_text(md, "QJB-201", cx, cy, h_px=0.0046 * px_per_m_z, tracking=0.22, fill_val=255)
# 2) Upper front flat band Y=[-82..-46mm], Z=[43..46.2mm]: 'SN 201-0482' cleanly clearing front diagonal rib & screw!
cx3, cy3 = wpn_to_px_left(-0.064, 0.0448)
draw_industrial_text(md, "SN 201-0482", cx3, cy3, h_px=0.0031 * px_per_m_z, tracking=0.20, fill_val=200)
# 3) Clean flat interior of recessed central trapezoid Y=[-36..-4mm], Z=[27.5..31mm]: '5.8X42MM' zero-bevel overlap!
cx2, cy2 = wpn_to_px_left(-0.020, 0.0294)
draw_industrial_text(md, "5.8X42MM", cx2, cy2, h_px=0.0034 * px_per_m_z, tracking=0.22, fill_val=225)
# 4) Fire selector markings cleanly inside flat left trapezoid around axle (sel_y=+0.008, sel_z=+0.0165), 6mm clear of lever tip!
sx0, sy0 = wpn_to_px_left(0.008, 0.0252)
draw_industrial_text(md, "0", sx0, sy0, h_px=0.0030 * px_per_m_z, tracking=0.18, fill_val=245)
sx2, sy2 = wpn_to_px_left(-0.014, 0.0165)
draw_industrial_text(md, "2", sx2, sy2, h_px=0.0030 * px_per_m_z, tracking=0.18, fill_val=245)
dx, dy = wpn_to_px_left(-0.0088, 0.0208)
r_dot = 0.00095 * px_per_m_z
rd.ellipse([dx - r_dot, dy - r_dot, dx + r_dot, dy + r_dot], fill=255)

# Right Receiver (-X) — 100% verified via right_ao_ruler.png dead-flat band Z=[41..51mm] ABOVE top horizontal rail!
rx1, ry1 = wpn_to_px_right(0.008, 0.0458)
draw_industrial_text(md, "QJB-201", rx1, ry1, h_px=0.0046 * px_per_m_z, tracking=0.22, fill_val=240)
rx2, ry2 = wpn_to_px_right(-0.055, 0.0458)
draw_industrial_text(md, "5.8X42MM", rx2, ry2, h_px=0.0031 * px_per_m_z, tracking=0.22, fill_val=205)

mark_f = (np.asarray(mark_im.filter(ImageFilter.GaussianBlur(radius=0.55)), dtype=np.float32) / 255.0) * w_rec
mark_f = np.clip(mark_f * (0.78 + 0.22 * n_breakup), 0.0, 1.0)
red_f  = (np.asarray(red_im.filter(ImageFilter.GaussianBlur(radius=0.45)), dtype=np.float32) / 255.0) * w_rec

# Subtle crisp silver-oxide laser ablation (sharp & tactile, NEVER chalky white!)
bc_a = lerp3(bc_a, np.array([0.19, 0.20, 0.21], np.float32), mark_f * 0.78)
bc_a = lerp3(bc_a, np.array([0.20, 0.022, 0.018], np.float32), red_f * 0.90)

# Gentle saturation discipline
lum_a = (0.2126 * bc_a[:, :, 0] + 0.7152 * bc_a[:, :, 1] + 0.0722 * bc_a[:, :, 2])[:, :, None]
bc_a = lum_a + (bc_a - lum_a) * 0.92
bc_a_srgb = lin_to_srgb(bc_a)

# ORM Set A — Strong crisp steel-vs-polymer specular separation & subtle oil-smudge roughness breakup!
met_a = np.clip(
    w_rec * np.clip(0.85 - 0.04 * n_grain + 0.07 * wear_a - 0.14 * cav_a * n_dust - 0.22 * mark_f, 0.50, 0.92) +
    w_bar * np.clip(0.88 - 0.04 * n_grain + 0.05 * wear_a - 0.56 * soot_a, 0.28, 0.93) +
    w_ctl * np.clip(0.90 - 0.03 * n_grain + 0.05 * wear_a, 0.72, 0.94) +
    w_int * 0.35,
    0.0, 0.94
)
rgh_a = np.clip(
    w_rec * np.clip(0.44 + 0.11 * n_macro + 0.06 * (n_breakup - 0.5) - 0.16 * wear_a + 0.16 * cav_a + 0.12 * mark_f, 0.26, 0.74) +
    w_bar * np.clip(0.41 + 0.10 * n_macro + 0.05 * (n_grain - 0.5) - 0.13 * wear_a + 0.36 * soot_a + 0.14 * cav_a, 0.26, 0.86) +
    w_pol * np.clip(0.70 + 0.09 * n_stipple + 0.05 * (n_macro - 0.5) - 0.07 * wear_a + 0.08 * cav_a, 0.58, 0.86) +
    w_ctl * np.clip(0.35 + 0.08 * n_macro - 0.10 * wear_a + 0.12 * cav_a, 0.24, 0.62) +
    w_int * 0.80,
    0.24, 0.88
)
ao_out_a = np.clip(0.22 + 0.78 * ao_a, 0.20, 1.0)
h_a = (w_rec + w_bar + w_ctl) * (n_grain * 0.58 + n_brush * 0.42 - scr_mask * 0.50) + w_pol * (n_stipple * 1.15) - mark_f * 0.65
nrm_a = height_to_normal_dx(h_a, strength=0.38)

save_u8(bc_a_srgb, OUT_DIR / "T_LMG201_26_Body_BaseColor_4K.png")
save_u8(nrm_a,     OUT_DIR / "T_LMG201_26_Body_NormalDX_4K.png")
save_u8(np.stack([ao_out_a, rgh_a, met_a], axis=-1), OUT_DIR / "T_LMG201_26_Body_ORM_4K.png")
stat("Body", "Receiver", w_rec, bc_a_srgb, ao_out_a, rgh_a, met_a)
stat("Body", "BarrelHG", w_bar, bc_a_srgb, ao_out_a, rgh_a, met_a)
stat("Body", "PolyHG",   w_pol, bc_a_srgb, ao_out_a, rgh_a, met_a)
stat("Body", "Controls", w_ctl, bc_a_srgb, ao_out_a, rgh_a, met_a)


# ===========================================================================
# 2. SET B — FURNITURE 4K (R2 Sculpted Type-20 Stock + Recessed Diamond-Stippled Grip + 40-rd Mag!)
# ===========================================================================
print(f"\n=== Compositing Set B: Furniture 4K ({time.time()-t0:.1f}s) ===", flush=True)
ao_b   = load_f32(BAKE_DIR / "bake_furn_ao_4k.png")[:, :, 0]
edge_b = load_f32(BAKE_DIR / "bake_furn_edge_4k.png")[:, :, 0]
id_b   = load_f32(BAKE_DIR / "bake_furn_id_4k.png")[:, :, 0]
wpn_b  = load_wpn_f32(BAKE_DIR / "bake_furn_wpn_4k.png")  # Float16 sub-micron precision for razor-sharp 4K grip diamond checkering!

Mb = decode_id_masks(id_b, 4)
wb_pol, wb_stl, wb_rub, wb_wit = Mb[1], Mb[2], Mb[3], Mb[4]
wb_pol = np.where((wb_pol + wb_stl + wb_rub + wb_wit) < 0.5, 1.0, wb_pol)

wear_b   = np.clip(np.maximum(smoothstep(0.24, 0.60, edge_b * 1.30 * (0.48 + 0.82 * n_breakup)) * 0.84, scr_mask * 0.42), 0.0, 1.0)
ao_mul_b = 0.34 + 0.66 * smoothstep(0.08, 0.90, ao_b)
cav_b    = smoothstep(0.68, 0.20, ao_b)

# Reconstruct exact WPN_root meters for world-aligned micro-diamond laser stipple & mag witness cartridges!
by_m = -0.17 + wpn_b[:, :, 1] * 0.51
bz_m = -0.19 + wpn_b[:, :, 2] * 0.25

# Aggressive 45-degree Type-20 micro-diamond laser stipple strictly inside 3D recessed grip panels (Y < 0.09 & wb_rub!)
is_grip_stipple = wb_rub * (by_m < 0.09).astype(np.float32)
is_buttpad_rub  = wb_rub * (by_m >= 0.09).astype(np.float32)
u_dia = (by_m + bz_m) * (2.0 * math.pi / 0.0018)  # crisp 1.8 mm laser-checkered diamond pitch!
v_dia = (by_m - bz_m) * (2.0 * math.pi / 0.0018)
diamond_pyr = np.minimum(np.abs(np.sin(u_dia)), np.abs(np.sin(v_dia)))
diamond_h = np.power(np.clip(diamond_pyr, 0.0, 1.0), 0.75) * is_grip_stipple

# Realistic 5.8x42mm stacked metallic brass cartridges inside 4 beveled smoked witness slots (8.6 mm pitch along slant!)
cart_coord = bz_m * 0.90 - by_m * 0.44
cart_wave  = np.sin(cart_coord * (2.0 * math.pi / 0.0086))
brass_band = smoothstep(0.08, 0.58, cart_wave) * wb_wit
brass_hi   = smoothstep(0.55, 0.95, cart_wave) * wb_wit
slot_dark  = (1.0 - brass_band) * wb_wit

# Rich dark tactical charcoal reinforced nylon polymer (deeper matte finish contrasting sharply with brushed steel hardware!)
col_b_pol = lerp3(np.array([0.0085, 0.0092, 0.0102], np.float32), np.array([0.0165, 0.0175, 0.0190], np.float32), 0.60 * n_stipple + 0.40 * n_macro)
col_b_pol = lerp3(col_b_pol, np.array([0.042, 0.043, 0.042], np.float32), wear_b * 0.36)

# Crisp brushed parkerized steel hardware (folding hinge, guide rods, QD cups, Torx bolts, LOP latch, grip latch!)
col_b_stl = lerp3(np.array([0.036, 0.039, 0.044], np.float32), np.array([0.062, 0.066, 0.072], np.float32), 0.45 * n_macro + 0.35 * n_grain + 0.20 * n_brush)
col_b_stl = lerp3(col_b_stl, np.array([0.215, 0.222, 0.232], np.float32), wear_b * 0.54)

# Deep ultra-matte vulcanized black rubber buttpad & crisp shadowed micro-diamond grip stipple!
col_b_rub = lerp3(np.array([0.006, 0.0065, 0.007], np.float32), np.array([0.015, 0.016, 0.017], np.float32), 0.45 * n_stipple + 0.55 * diamond_h)
col_b_wit = (
    (np.array([0.155, 0.112, 0.048], np.float32) * brass_band[:, :, None] +
     np.array([0.105, 0.080, 0.038], np.float32) * brass_hi[:, :, None]) +
    np.array([0.005, 0.0055, 0.006], np.float32) * slot_dark[:, :, None]
)

bc_b = (
    col_b_pol * wb_pol[:, :, None] +
    col_b_stl * wb_stl[:, :, None] +
    col_b_rub * wb_rub[:, :, None] +
    col_b_wit
)
bc_b = lerp3(bc_b, np.array([0.036, 0.033, 0.028], np.float32), cav_b * n_dust * 0.20)
bc_b = bc_b * ao_mul_b[:, :, None]
bc_b_srgb = lin_to_srgb(bc_b)

met_b = np.clip(
    wb_stl * np.clip(0.88 - 0.04 * n_grain + 0.06 * wear_b, 0.68, 0.94) +
    brass_band * 0.86,
    0.0, 0.94
)
rgh_b = np.clip(
    wb_pol * np.clip(0.67 + 0.10 * n_stipple + 0.05 * (n_macro - 0.5) - 0.10 * wear_b + 0.08 * cav_b, 0.50, 0.86) +
    wb_stl * np.clip(0.36 + 0.08 * n_macro - 0.12 * wear_b + 0.12 * cav_b, 0.24, 0.62) +
    is_buttpad_rub * np.clip(0.84 + 0.06 * n_stipple + 0.04 * cav_b, 0.74, 0.94) +
    is_grip_stipple * np.clip(0.80 - 0.14 * diamond_h + 0.08 * cav_b, 0.58, 0.92) +
    brass_band * 0.34 + slot_dark * 0.44,
    0.24, 0.94
)
ao_out_b = np.clip(0.22 + 0.78 * ao_b, 0.20, 1.0)
h_b = (
    wb_pol * (n_stipple * 1.15) +
    wb_stl * (n_grain * 0.55 + n_brush * 0.35 - scr_mask * 0.45) +
    is_grip_stipple * (diamond_h * 3.10) +
    is_buttpad_rub * (n_stipple * 1.45) +
    brass_band * 0.85
)
nrm_b = height_to_normal_dx(h_b, strength=0.46)

save_u8(bc_b_srgb, OUT_DIR / "T_LMG201_26_Furniture_BaseColor_4K.png")
save_u8(nrm_b,     OUT_DIR / "T_LMG201_26_Furniture_NormalDX_4K.png")
save_u8(np.stack([ao_out_b, rgh_b, met_b], axis=-1), OUT_DIR / "T_LMG201_26_Furniture_ORM_4K.png")
stat("Furn", "Polymer",   wb_pol, bc_b_srgb, ao_out_b, rgh_b, met_b)
stat("Furn", "SteelHrdw", wb_stl, bc_b_srgb, ao_out_b, rgh_b, met_b)
stat("Furn", "RubStipl",  wb_rub, bc_b_srgb, ao_out_b, rgh_b, met_b)
stat("Furn", "MagWitnes", wb_wit, bc_b_srgb, ao_out_b, rgh_b, met_b)


# ===========================================================================
# 3. SET C — 150-RD CORDURA CLOTH POUCH 4K (R2 Authentic Dark Tactical Olive-Drab 1000D Cordura!)
# ===========================================================================
print(f"\n=== Compositing Set C: 150-rd Cordura Cloth Pouch 4K ({time.time()-t0:.1f}s) ===", flush=True)
ao_c    = load_f32(BAKE_DIR / "bake_cloth_ao_4k.png")[:, :, 0]
edge_c  = load_f32(BAKE_DIR / "bake_cloth_edge_4k.png")[:, :, 0]
id_c    = load_f32(BAKE_DIR / "bake_cloth_id_4k.png")[:, :, 0]
wpn_c   = load_wpn_f32(BAKE_DIR / "bake_cloth_wpn_4k.png")      # Float16 sub-micron precision for razor-straight Cordura weave & stitching!
hp_nrm  = load_f32(BAKE_DIR / "bake_cloth_hp_nrm_4k.png")   # DirectX -Y baked from 79K high-poly pouch!

Mc = decode_id_masks(id_c, 4)
wc_col = Mc[4]
cx_m = -0.08 + wpn_c[:, :, 0] * 0.17
cy_m = -0.18 + wpn_c[:, :, 1] * 0.10
cz_m = -0.13 + wpn_c[:, :, 2] * 0.13

is_pouch_body = (1.0 - wc_col)
is_col_stud = Mc[3] * (cz_m > -0.025).astype(np.float32)

zip_dist = np.abs(cy_m - (-0.132))
wc_zip_track = is_pouch_body * smoothstep(0.065, 0.070, cx_m) * (1.0 - smoothstep(0.0022, 0.0032, zip_dist)) * smoothstep(-0.036, -0.044, cz_m) * smoothstep(-0.114, -0.108, cz_m)
wc_zip = np.clip(np.maximum(wc_zip_track, is_col_stud), 0.0, 1.0)

d_v1 = np.abs(cy_m - (-0.157))
d_v2 = np.abs(cy_m - (-0.107))
d_hz = np.abs(cz_m - (-0.043))
strap_v = np.maximum(1.0 - smoothstep(0.0068, 0.0076, d_v1), 1.0 - smoothstep(0.0068, 0.0076, d_v2)) * smoothstep(-0.026, -0.032, cz_m)
strap_h = (1.0 - smoothstep(0.0062, 0.0070, d_hz)) * smoothstep(-0.024, -0.030, cz_m)
wc_web  = is_pouch_body * np.clip(np.maximum(strap_v, strap_h), 0.0, 1.0) * (1.0 - wc_zip)
wc_fab  = np.clip(is_pouch_body * (1.0 - wc_web) * (1.0 - wc_zip), 0.0, 1.0)

wear_c   = np.clip(smoothstep(0.24, 0.62, edge_c * 1.25 * (0.45 + 0.85 * n_breakup)) * 0.78, 0.0, 1.0)
ao_mul_c = 0.34 + 0.66 * smoothstep(0.08, 0.90, ao_c)
cav_c    = smoothstep(0.68, 0.20, ao_c)

u_fab = (cx_m + cy_m) * (2.0 * math.pi / 0.00068)
v_fab = cz_m * (2.0 * math.pi / 0.00068)
weave_1000d = 0.5 + 0.25 * np.sin(u_fab) * np.cos(v_fab) + 0.25 * np.cos(u_fab) * np.sin(v_fab)
rip_x = smoothstep(0.86, 0.98, np.abs(np.cos((cx_m + cy_m) * (math.pi / 0.0045))))
rip_z = smoothstep(0.86, 0.98, np.abs(np.cos(cz_m * (math.pi / 0.0045))))
ripstop = np.maximum(rip_x, rip_z)

web_rib = 0.5 + 0.5 * np.sin(cz_m * (2.0 * math.pi / 0.00095))
st_v = np.maximum(1.0 - smoothstep(0.00045, 0.00085, np.abs(d_v1 - 0.0056)), 1.0 - smoothstep(0.00045, 0.00085, np.abs(d_v2 - 0.0056))) * smoothstep(0.15, 0.65, np.sin(cz_m * (2.0 * math.pi / 0.0030)))
st_h = (1.0 - smoothstep(0.00045, 0.00085, np.abs(d_hz - 0.0048))) * smoothstep(0.15, 0.65, np.sin((cx_m + cy_m) * (2.0 * math.pi / 0.0030)))
stitch_mask = np.clip(np.maximum(st_v, st_h), 0.0, 1.0) * wc_web

zip_teeth = smoothstep(0.05, 0.55, np.sin(cz_m * (2.0 * math.pi / 0.0016))) * wc_zip_track

# Deeper authentic Dark Ranger-Olive 1000D Cordura (eliminates pale sage look!) + darker webbing contrast!
col_c_fab = lerp3(np.array([0.018, 0.025, 0.014], np.float32), np.array([0.034, 0.042, 0.024], np.float32), 0.50 * n_macro + 0.30 * weave_1000d + 0.20 * ripstop)
col_c_fab = lerp3(col_c_fab, np.array([0.056, 0.062, 0.042], np.float32), wear_c * 0.40)

col_c_web = lerp3(np.array([0.014, 0.019, 0.011], np.float32), np.array([0.026, 0.032, 0.019], np.float32), 0.50 * n_macro + 0.50 * web_rib)
col_c_web = lerp3(col_c_web, np.array([0.048, 0.052, 0.036], np.float32), wear_c * 0.36)

col_c_zip = lerp3(np.array([0.012, 0.013, 0.014], np.float32), np.array([0.052, 0.055, 0.060], np.float32), 0.65 * zip_teeth + 0.35 * wear_c)

col_c_col = lerp3(np.array([0.010, 0.011, 0.012], np.float32), np.array([0.019, 0.020, 0.022], np.float32), 0.55 * n_stipple + 0.45 * n_macro)
col_c_col = lerp3(col_c_col, np.array([0.042, 0.043, 0.042], np.float32), wear_c * 0.36)

bc_c = (
    col_c_fab * wc_fab[:, :, None] +
    col_c_web * wc_web[:, :, None] +
    col_c_zip * wc_zip[:, :, None] +
    col_c_col * wc_col[:, :, None]
)
bc_c = lerp3(bc_c, np.array([0.088, 0.090, 0.062], np.float32), stitch_mask * 0.78)
bc_c = lerp3(bc_c, np.array([0.036, 0.033, 0.027], np.float32), cav_c * n_dust * 0.25)
bc_c = bc_c * ao_mul_c[:, :, None]
lum_c = (0.2126 * bc_c[:, :, 0] + 0.7152 * bc_c[:, :, 1] + 0.0722 * bc_c[:, :, 2])[:, :, None]
bc_c = lum_c + (bc_c - lum_c) * 0.88
bc_c_srgb = lin_to_srgb(bc_c)

met_c = np.clip(wc_zip * (0.80 + 0.12 * zip_teeth), 0.0, 0.92)
rgh_c = np.clip(
    wc_fab * np.clip(0.86 + 0.06 * n_macro - 0.05 * wear_c + 0.04 * cav_c, 0.76, 0.95) +
    wc_web * np.clip(0.82 + 0.06 * web_rib - 0.04 * wear_c + 0.04 * cav_c, 0.72, 0.93) +
    wc_zip * np.clip(0.40 - 0.08 * zip_teeth + 0.10 * cav_c, 0.30, 0.62) +
    wc_col * np.clip(0.66 + 0.10 * n_stipple - 0.08 * wear_c + 0.08 * cav_c, 0.54, 0.84),
    0.30, 0.95
)
ao_out_c = np.clip(0.22 + 0.78 * ao_c, 0.20, 1.0)
h_c = wc_fab * (weave_1000d * 1.25 + ripstop * 0.65) + wc_web * (web_rib * 1.40 + 0.65) + wc_zip * (zip_teeth * 1.85) + wc_col * (n_stipple * 1.05) + stitch_mask * 1.50
nrm_c = height_to_normal_dx(h_c, strength=0.46, base_nrm_dx=hp_nrm)

save_u8(bc_c_srgb, OUT_DIR / "T_LMG201_26_ClothBox_BaseColor_4K.png")
save_u8(nrm_c,     OUT_DIR / "T_LMG201_26_ClothBox_NormalDX_4K.png")
save_u8(np.stack([ao_out_c, rgh_c, met_c], axis=-1), OUT_DIR / "T_LMG201_26_ClothBox_ORM_4K.png")
stat("Cloth", "Cordura1K", wc_fab, bc_c_srgb, ao_out_c, rgh_c, met_c)
stat("Cloth", "Webbing",   wc_web, bc_c_srgb, ao_out_c, rgh_c, met_c)
stat("Cloth", "Zipper",    wc_zip, bc_c_srgb, ao_out_c, rgh_c, met_c)
stat("Cloth", "PolyCollar",wc_col, bc_c_srgb, ao_out_c, rgh_c, met_c)


# ===========================================================================
# 4. SET E — 6 AUXILIARY STATICMESHES SHARED 4K ATLAS (R2 Matched Deep Blued Steel & Pebbled Polymer!)
# ===========================================================================
print(f"\n=== Compositing Set E: 6 Aux Parts Shared 4K Atlas ({time.time()-t0:.1f}s) ===", flush=True)
ao_e   = load_f32(BAKE_DIR / "bake_aux_ao_4k.png")[:, :, 0]
edge_e = load_f32(BAKE_DIR / "bake_aux_edge_4k.png")[:, :, 0]
id_e   = load_f32(BAKE_DIR / "bake_aux_id_4k.png")[:, :, 0]

Me = decode_id_masks(id_e, 4)
we_stl, we_mch, we_pol, we_int = Me[1], Me[2], Me[3], Me[4]
we_stl = np.where((we_stl + we_mch + we_pol + we_int) < 0.5, 1.0, we_stl)

wear_e   = np.clip(np.maximum(smoothstep(0.24, 0.60, edge_e * 1.30 * (0.48 + 0.82 * n_breakup)) * 0.85, scr_mask * 0.45), 0.0, 1.0)
ao_mul_e = 0.34 + 0.66 * smoothstep(0.08, 0.90, ao_e)
cav_e    = smoothstep(0.68, 0.20, ao_e)

col_e_stl = lerp3(np.array([0.014, 0.016, 0.019], np.float32), np.array([0.028, 0.030, 0.035], np.float32), 0.50 * n_macro + 0.30 * n_grain + 0.20 * n_brush)
col_e_stl = lerp3(col_e_stl, np.array([0.185, 0.192, 0.202], np.float32), wear_e * 0.52)

col_e_mch = lerp3(np.array([0.036, 0.039, 0.044], np.float32), np.array([0.060, 0.064, 0.070], np.float32), 0.45 * n_macro + 0.55 * n_grain)
col_e_mch = lerp3(col_e_mch, np.array([0.220, 0.226, 0.236], np.float32), wear_e * 0.52)

col_e_pol = lerp3(np.array([0.010, 0.011, 0.012], np.float32), np.array([0.019, 0.020, 0.022], np.float32), 0.60 * n_stipple + 0.40 * n_macro)
col_e_pol = lerp3(col_e_pol, np.array([0.044, 0.045, 0.044], np.float32), wear_e * 0.34)

col_e_int = np.full((N, N, 3), [0.006, 0.007, 0.008], dtype=np.float32)

bc_e = (
    col_e_stl * we_stl[:, :, None] +
    col_e_mch * we_mch[:, :, None] +
    col_e_pol * we_pol[:, :, None] +
    col_e_int * we_int[:, :, None]
)
bc_e = lerp3(bc_e, np.array([0.036, 0.033, 0.028], np.float32), cav_e * n_dust * 0.20)
bc_e = bc_e * ao_mul_e[:, :, None]
bc_e_srgb = lin_to_srgb(bc_e)

met_e = np.clip(
    we_stl * np.clip(0.86 - 0.04 * n_grain + 0.06 * wear_e - 0.12 * cav_e * n_dust, 0.60, 0.92) +
    we_mch * np.clip(0.90 - 0.03 * n_grain + 0.05 * wear_e, 0.72, 0.94) +
    we_int * 0.35,
    0.0, 0.94
)
rgh_e = np.clip(
    we_stl * np.clip(0.43 + 0.10 * n_macro + 0.05 * (n_grain - 0.5) - 0.14 * wear_e + 0.14 * cav_e, 0.28, 0.74) +
    we_mch * np.clip(0.35 + 0.08 * n_macro - 0.10 * wear_e + 0.10 * cav_e, 0.24, 0.62) +
    we_pol * np.clip(0.68 + 0.10 * n_stipple + 0.05 * (n_macro - 0.5) - 0.08 * wear_e + 0.08 * cav_e, 0.54, 0.85) +
    we_int * 0.80,
    0.24, 0.86
)
ao_out_e = np.clip(0.22 + 0.78 * ao_e, 0.20, 1.0)
h_e = (we_stl + we_mch) * (n_grain * 0.58 + n_brush * 0.38 - scr_mask * 0.45) + we_pol * (n_stipple * 1.15)
nrm_e = height_to_normal_dx(h_e, strength=0.38)

save_u8(bc_e_srgb, OUT_DIR / "T_LMG201_26_Aux_BaseColor_4K.png")
save_u8(nrm_e,     OUT_DIR / "T_LMG201_26_Aux_NormalDX_4K.png")
save_u8(np.stack([ao_out_e, rgh_e, met_e], axis=-1), OUT_DIR / "T_LMG201_26_Aux_ORM_4K.png")
stat("Aux", "SightBipod", we_stl, bc_e_srgb, ao_out_e, rgh_e, met_e)
stat("Aux", "KnurlHardw", we_mch, bc_e_srgb, ao_out_e, rgh_e, met_e)
stat("Aux", "DrumPoly",   we_pol, bc_e_srgb, ao_out_e, rgh_e, met_e)

print(f"\nALL_4X_4K_PBR_SETS_SAVED_OK ({time.time()-t0:.1f}s): {OUT_DIR}")
