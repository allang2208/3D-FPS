"""Synthesize Museum-Grade 4K PBR Textures (BaseColor, NormalDX, ORM) for Legacy PSO-1 Meshes
(SM_PSO1_AKM / A762 / PKM / RedRidge / RSH12 + SK_SVD_Modular Factory PSO-1) with ZERO mesh changes!

Combines:
  - Baked 4K 3D spatial coordinates (XYZ mm), smooth normals, convex/concave curvature, PartID & Cycles AO
  - Native structural normal T_SVD_pso_normal.png (preserving every raised rivet, ВКЛ/ВЫКЛ boss & seam via RNM!)
  - Native rubber/lettering/diode UV identity from T_SVD_Surface_pso_{BaseColor,ORM}.png
  - New procedural 4K Soviet NPZ hammertone cast-magnesium enamel, blued ordnance steel turrets & lever,
    48-tooth precision turret knurling + 1..10 ballistic ticks + twin slotted calibration screw heads,
    48-tooth sunshade grip serrations, 24-tooth machined brass diode collar + glossy amber bakelite cap,
    exposed brass battery thread ring, crisp ПСО-1М2 / 4Х24 Cyrillic barrel stamping & vulcanized EPDM rubber grain!
"""
import sys, math, time
import numpy as np
import cv2
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pso_font import layout_word

t0 = time.time()
dst, work = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
tex_out = dst / 'Textures'
tex_out.mkdir(parents=True, exist_ok=True)

RES = 4096
SRC_BC  = Path(r'D:\FPS3D\FPSGAME\SourceAssets\PSOSeamRepair20260923\Textures\T_SVD_Surface_pso_BaseColor.png')
SRC_ORM = Path(r'D:\FPS3D\FPSGAME\SourceAssets\SVDSurface20260923\Textures\T_SVD_Surface_pso_ORM.png')
SRC_NRM = Path(r'D:\FPS3D\FPSGAME\SourceAssets\SVDDragunov20260922\Textures\T_SVD_pso_normal.png')

def load_rgb(p):
    im = cv2.imread(str(p), cv2.IMREAD_COLOR)
    if im is None:
        raise RuntimeError(f'Missing source texture {p}')
    if im.shape[0] != RES or im.shape[1] != RES:
        im = cv2.resize(im, (RES, RES), interpolation=cv2.INTER_CUBIC)
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0

def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((np.clip(c, 0.0, 1.0) + 0.055) / 1.055) ** 2.4)

def lin_to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * (c ** (1.0 / 2.4)) - 0.055)

def dilate_mask(arr, mask, iters=12):
    """Edge-extend valid UV islands cleanly into gutter padding so mipmaps never bleed black seams."""
    out = arr.copy()
    valid = mask.copy()
    kernel = np.ones((3, 3), np.uint8)
    for _ in range(iters):
        if valid.all():
            break
        grown = cv2.dilate(valid.astype(np.uint8), kernel) > 0
        ring = grown & (~valid)
        if not ring.any():
            break
        if out.ndim == 2:
            num = cv2.boxFilter(out * valid, -1, (3, 3), normalize=False)
            den = np.maximum(1e-6, cv2.boxFilter(valid.astype(np.float32), -1, (3, 3), normalize=False))
            out[ring] = (num / den)[ring]
        else:
            den = np.maximum(1e-6, cv2.boxFilter(valid.astype(np.float32), -1, (3, 3), normalize=False))
            for ch in range(out.shape[2]):
                num = cv2.boxFilter(out[:, :, ch] * valid, -1, (3, 3), normalize=False)
                out[:, :, ch][ring] = (num / den)[ring]
        valid = grown
    return out

# 1) Rasterize 3D Pos (mm), Normal, Curvature, PartID into 4096x4096 SourceUV!
g = np.load(work / 'pso_uv_geom.npz')
tri_uv, tri_pos, tri_nrm, tri_curv = g['uv'], g['pos'], g['nrm'], g['curv']

# Fast vectorized scanline rasterizer (in 512->4096? No, exact 4096 per-triangle bbox rasterizer takes ~4s for 11k tris!)
pos_map  = np.zeros((RES, RES, 3), dtype=np.float32)
nrm_map  = np.zeros((RES, RES, 3), dtype=np.float32)
curv_map = np.zeros((RES, RES, 3), dtype=np.float32)
valid_m  = np.zeros((RES, RES), dtype=bool)

# UV origin in PNG: u=0 left, v=1 top -> px = u*(RES-1), py = (1-v)*(RES-1)
px_all = tri_uv[:, :, 0] * (RES - 1)
py_all = (1.0 - tri_uv[:, :, 1]) * (RES - 1)

for i in range(len(tri_uv)):
    x0, x1, x2 = px_all[i]
    y0, y1, y2 = py_all[i]
    ix0 = max(0, int(math.floor(min(x0, x1, x2))))
    ix1 = min(RES - 1, int(math.ceil(max(x0, x1, x2))))
    iy0 = max(0, int(math.floor(min(y0, y1, y2))))
    iy1 = min(RES - 1, int(math.ceil(max(y0, y1, y2))))
    if ix1 < ix0 or iy1 < iy0:
        continue
    det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
    if abs(det) < 1e-6:
        continue
    inv_d = 1.0 / det
    xs = np.arange(ix0, ix1 + 1, dtype=np.float32)[None, :]
    ys = np.arange(iy0, iy1 + 1, dtype=np.float32)[:, None]
    w0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) * inv_d
    w1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) * inv_d
    w2 = 1.0 - w0 - w1
    m = (w0 >= -0.002) & (w1 >= -0.002) & (w2 >= -0.002)
    if not m.any():
        continue
    sub_v = valid_m[iy0:iy1 + 1, ix0:ix1 + 1]
    w0m, w1m, w2m = w0[m][:, None], w1[m][:, None], w2[m][:, None]
    pos_map[iy0:iy1 + 1, ix0:ix1 + 1][m]  = w0m * tri_pos[i, 0]  + w1m * tri_pos[i, 1]  + w2m * tri_pos[i, 2]
    nrm_map[iy0:iy1 + 1, ix0:ix1 + 1][m]  = w0m * tri_nrm[i, 0]  + w1m * tri_nrm[i, 1]  + w2m * tri_nrm[i, 2]
    curv_map[iy0:iy1 + 1, ix0:ix1 + 1][m] = w0m * tri_curv[i, 0] + w1m * tri_curv[i, 1] + w2m * tri_curv[i, 2]
    sub_v[m] = True

# Normalize 3D normals
nl = np.maximum(1e-6, np.linalg.norm(nrm_map, axis=2, keepdims=True))
nrm_map = np.where(valid_m[:, :, None], nrm_map / nl, np.array([0.0, 0.0, 1.0], dtype=np.float32))
print(f'RASTERIZED 4K 3D maps cov={valid_m.mean()*100:.1f}% ({time.time()-t0:.1f}s)', flush=True)

# Load native 4K textures & baked Cycles AO
src_bc_srgb = load_rgb(SRC_BC)
src_bc_lin  = srgb_to_lin(src_bc_srgb)
src_orm     = load_rgb(SRC_ORM)
src_nrm_gl  = load_rgb(SRC_NRM) * 2.0 - 1.0  # OpenGL +Y tangent normal
cyc_ao      = load_rgb(work / 'pso_cycles_ao_4k.png')[:, :, 0]

# Exact optical axis center in legacy AKM coordinates (mm):
CX, CZ = 10.02, 137.37
PX, PY, PZ = pos_map[:, :, 0], pos_map[:, :, 1], pos_map[:, :, 2]
NX, NY, NZ = nrm_map[:, :, 0], nrm_map[:, :, 1], nrm_map[:, :, 2]
DX = PX - CX
DZ = PZ - CZ
RAD_OPT = np.hypot(DX, DZ)
CONV = curv_map[:, :, 0]
CONC = curv_map[:, :, 1]
IS_MOUNT = curv_map[:, :, 2] > 0.5

# 2) Semantic Material Masks (combining exact legacy identity + 3D spatial regions!)
# Legacy bright white lettering (ВКЛ/ВЫКЛ) & bright bare metal pins vs dark rubber vs amber diode:
luma_src = 0.2126 * src_bc_srgb[:, :, 0] + 0.7152 * src_bc_srgb[:, :, 1] + 0.0722 * src_bc_srgb[:, :, 2]
sat_src  = np.max(src_bc_srgb, axis=2) - np.min(src_bc_srgb, axis=2)

# Amber/orange underside diode cap (exact measured 3D center: X=10.0, Y=-106.4, Z=[102.5, 105.3]!)
is_amber_diode = (src_bc_srgb[:, :, 0] > 0.50) & (src_bc_srgb[:, :, 1] > 0.22) & (src_bc_srgb[:, :, 2] < 0.14)
r_diode = np.hypot(PX - 10.0, PY + 106.4)
is_diode_collar = valid_m & (~is_amber_diode) & (r_diode < 8.2) & (PZ > 105.0) & (PZ < 110.2)
is_diode_stem   = valid_m & (~is_amber_diode) & (~is_diode_collar) & (r_diode < 8.2) & (PZ >= 110.2) & (PZ < 118.5)

# Original rubber eyecup, rubber toggle boot, scalloped battery cap (exact measured battery cap Y=[-25.0,-6.5]!)
is_rubber_eyecup = valid_m & (PY > 12.0) & (src_orm[:, :, 2] < 0.25) & (luma_src < 0.22)
is_batt_cap      = valid_m & IS_MOUNT & (PY > -25.2) & (PY < -5.0) & (PZ > 82.0) & (PZ < 114.0) & (src_orm[:, :, 2] < 0.35)
is_batt_brass    = valid_m & IS_MOUNT & (~is_batt_cap) & (PY > -27.4) & (PY <= -24.5) & (np.hypot(PX - 34.3, PZ - 98.4) < 12.2)
is_switch_boot   = valid_m & (PY > -135.0) & (PY < -108.0) & (PX > 22.0) & (PZ > 72.0) & (PZ < 102.0) & (src_orm[:, :, 2] < 0.30) & (luma_src < 0.24)
is_rubber        = is_rubber_eyecup | is_batt_cap | is_switch_boot

# Crisp Cyrillic ВКЛ / ВЫКЛ switch panel lettering + smooth dark satin plaque (exact X=39.7, NX>0.85!)
is_vkl_text  = valid_m & (src_orm[:, :, 2] < 0.35) & (luma_src > 0.42) & (PX > 24.0) & (PY > -165.0) & (PY < -120.0) & (PZ > 55.0) & (PZ < 112.0)
is_vkl_plate = valid_m & IS_MOUNT & (PX > 38.2) & (PY > -162.0) & (PY < -128.0) & (PZ > 66.0) & (PZ < 106.0) & (NX > 0.85)

# Top Elevation BDC Turret (c = (10.0, -97.8), Z in [157.5, 175.0]) & Starboard Windage Turret (c = (-96.5, 139.4), X in [-26, -12])
r_top_tur = np.hypot(PX - 10.0, PY + 97.8)
ang_top   = np.arctan2(PY + 97.8, PX - 10.0)
is_top_turret = valid_m & (~IS_MOUNT) & (DZ > 20.5) & (r_top_tur < 14.5)
is_top_knurl  = is_top_turret & (PZ > 167.2) & (PZ < 173.4) & (np.abs(NZ) < 0.55)
is_top_skirt  = is_top_turret & (PZ > 159.8) & (PZ <= 167.2) & (np.abs(NZ) < 0.55)
is_top_cap    = is_top_turret & (PZ > 173.2) & (NZ > 0.65)

r_stbd_tur = np.hypot(PY + 96.5, PZ - 139.4)
ang_stbd   = np.arctan2(PZ - 139.4, PY + 96.5)
is_stbd_turret = valid_m & (~IS_MOUNT) & (DX < -21.5) & (r_stbd_tur < 14.5)
is_stbd_knurl  = is_stbd_turret & (PX < -19.2) & (PX > -24.4) & (np.abs(NX) < 0.55)
is_stbd_skirt  = is_stbd_turret & (PX >= -19.2) & (PX < -13.5) & (np.abs(NX) < 0.55)
is_stbd_cap    = is_stbd_turret & (PX < -24.0) & (NX < -0.65)

is_turret = is_top_turret | is_stbd_turret

# Front Extendable Sunshade Grip Band (Y in [-210.6, -200.5]) & Matte Black Interior Tube!
ang_opt = np.arctan2(DZ, DX)
is_sunshade_knurl = valid_m & (~IS_MOUNT) & (PY < -200.5) & (PY > -209.2) & (RAD_OPT > 12.2) & ((DX * NX + DZ * NZ) > 0.0)
is_inner_baffle   = valid_m & (~IS_MOUNT) & (PY < -165.0) & (RAD_OPT < 13.0) & ((DX * NX + DZ * NZ) < -0.1)

# Bright Machined Steel Hardware: legacy bright rivets/bolts + clamp pins (high metallic & bright albedo in source OR domes on clamp)
is_bright_steel = valid_m & (~is_rubber) & (~is_amber_diode) & (
    ((luma_src > 0.60) & (sat_src < 0.12) & (~is_vkl_text)) |
    # Turret top central nut & twin slotted zero-stop calibration screws!
    (is_top_cap & ((r_top_tur < 3.2) | (np.hypot(PX - 10.0, PY + 97.8 - 6.8) < 1.9) | (np.hypot(PX - 10.0, PY + 97.8 + 6.8) < 1.9))) |
    (is_stbd_cap & ((r_stbd_tur < 3.0) | (np.hypot(PY + 96.5, PZ - 139.4 - 6.4) < 1.8) | (np.hypot(PY + 96.5, PZ - 139.4 + 6.4) < 1.8)))
)
# Blued Ordnance Steel Hardware: turrets + throw lever + diode stem (keep IR boss matching cast hammertone gray!)
is_blued_steel = is_turret | is_diode_stem | (valid_m & IS_MOUNT & (PZ < 65.0) & (PY > -135.0) & (PY < -70.0) & (PX > 36.5))

# 3) Multi-Scale Procedural 4K 3D-Space & UV-Space Noise (Refined Fine Soviet NPZ Hammertone Enamel + EPDM Rubber!)
rng = np.random.default_rng(20261223)
def fbm_2d(res, octaves=((64, 0.45), (192, 0.30), (512, 0.17), (1280, 0.08))):
    acc = np.zeros((res, res), dtype=np.float32)
    for freq, w in octaves:
        n = rng.random((freq, freq), dtype=np.float32)
        up = cv2.resize(n, (res, res), interpolation=cv2.INTER_CUBIC)
        acc += up * w
    return np.clip(acc, 0.0, 1.0)

# Authentic fine Soviet NPZ Hammertone Magnesium-Gray Baked Enamel (subtle fine satin micro-pebble, never coarse stucco!)
hammer_n  = fbm_2d(RES, ((256, 0.22), (640, 0.46), (1536, 0.32)))
hammer_dimple = np.sin(hammer_n * 14.0) * 0.5 + 0.5
# Micro cast/forged grain & rubber vulcanization micro-pebble
fine_grain = fbm_2d(RES, ((320, 0.30), (896, 0.45), (2048, 0.25)))
macro_patina = fbm_2d(RES, ((24, 0.55), (64, 0.45)))

# 4) Compose Authentic 4K BaseColor (Linear), Roughness, Metallic & Micro-Height Field!
bc = np.zeros((RES, RES, 3), dtype=np.float32)
rough = np.full((RES, RES), 0.42, dtype=np.float32)
metal = np.full((RES, RES), 0.42, dtype=np.float32)
height_micro = np.zeros((RES, RES), dtype=np.float32)

# (a) Base Coat: NPZ Satin Hammertone Magnesium-Gray Baked Enamel on Body vs Deeper Cast Charcoal Enamel on Mount!
body_col  = np.array([0.096, 0.107, 0.118], dtype=np.float32)
mount_col = np.array([0.056, 0.063, 0.072], dtype=np.float32)
tone_mod  = 0.90 + 0.18 * macro_patina + 0.05 * (hammer_dimple - 0.5)
bc = np.where(IS_MOUNT[:, :, None], mount_col[None, None, :], body_col[None, None, :]) * tone_mod[:, :, None]
rough = np.where(IS_MOUNT, 0.46, 0.41) + (hammer_dimple - 0.5) * 0.07 + (macro_patina - 0.5) * 0.04
metal = np.where(IS_MOUNT, 0.46, 0.42)
height_micro = (hammer_dimple - 0.5) * np.where(IS_MOUNT, 0.11, 0.13)

# (b) Subtle Realistic Metallic Edge Burnish on True 3D Convex Ridges (ONLY metal surfaces!)
edge_wear = np.clip((CONV - 0.26) * 1.55, 0.0, 1.0) * (0.45 + 0.55 * fine_grain) * (~is_rubber) * (~is_amber_diode) * (~is_vkl_plate)
wear_col = np.array([0.32, 0.34, 0.36], dtype=np.float32)
bc = bc * (1.0 - 0.55 * edge_wear[:, :, None]) + wear_col[None, None, :] * (0.55 * edge_wear[:, :, None])
rough = rough * (1.0 - 0.50 * edge_wear) + 0.22 * (0.50 * edge_wear)
metal = np.maximum(metal, 0.94 * edge_wear)

# (c) Blued Ordnance Steel (Turrets, Throw-Lever, IR Knob, Diode Stem)
blued_col = np.array([0.022, 0.026, 0.032], dtype=np.float32) * (0.90 + 0.20 * fine_grain[:, :, None])
bc = np.where(is_blued_steel[:, :, None], blued_col, bc)
rough = np.where(is_blued_steel, 0.28 + (fine_grain - 0.5) * 0.06, rough)
metal = np.where(is_blued_steel, 0.95, metal)
height_micro = np.where(is_blued_steel, (fine_grain - 0.5) * 0.14, height_micro)

# (d) 48-Tooth Machined Knurling (Top & Starboard Turrets + Front Sunshade Collar) & 24-Tooth Brass Diode Collar!
knurl_top  = np.sin(ang_top  * 48.0) * 0.5 + 0.5
knurl_stbd = np.sin(ang_stbd * 48.0) * 0.5 + 0.5
knurl_sun  = np.sin(ang_opt  * 48.0) * 0.5 + 0.5
knurl_dio  = np.sin(np.arctan2(PY + 106.4, PX - 10.0) * 24.0) * 0.5 + 0.5

height_micro = np.where(is_top_knurl,      knurl_top  * 1.45, height_micro)
height_micro = np.where(is_stbd_knurl,     knurl_stbd * 1.45, height_micro)
height_micro = np.where(is_sunshade_knurl, knurl_sun  * 1.25, height_micro)
height_micro = np.where(is_diode_collar,   knurl_dio  * 1.35, height_micro)

# Subtle crevice darkening & peak gleam on knurling ridges
knurl_ao = np.ones((RES, RES), dtype=np.float32)
knurl_ao = np.where(is_top_knurl,      0.58 + 0.42 * knurl_top,  knurl_ao)
knurl_ao = np.where(is_stbd_knurl,     0.58 + 0.42 * knurl_stbd, knurl_ao)
knurl_ao = np.where(is_sunshade_knurl, 0.68 + 0.32 * knurl_sun,  knurl_ao)
knurl_ao = np.where(is_diode_collar,   0.60 + 0.40 * knurl_dio,  knurl_ao)

# (e) Turret Ballistic Scale Graduations (20 Crisp White Ticks + Vermilion Witness Arrow!)
def turret_ticks(ang, z_coord, z0, z1, is_skirt):
    u = ((ang / (2.0 * math.pi)) * 20.0) % 1.0
    dist_line = np.minimum(u, 1.0 - u)
    tick_idx = np.round((ang / (2.0 * math.pi)) * 20.0).astype(np.int32) % 20
    is_maj = (tick_idx % 2) == 0
    z_top = np.where(is_maj, z0 + (z1 - z0) * 0.72, z0 + (z1 - z0) * 0.44)
    return is_skirt & (dist_line < 0.085) & (z_coord > z0 + 0.4) & (z_coord < z_top)

t_ticks = turret_ticks(ang_top, PZ, 160.2, 166.8, is_top_skirt) | turret_ticks(ang_stbd, -PX, 13.8, 19.0, is_stbd_skirt)
# Soviet vermilion red index witness mark on port side of elevation skirt (ang_top near 0 -> +X port!)
t_red_idx = is_top_skirt & (np.abs(ang_top) < 0.08) & (PZ > 160.4) & (PZ < 166.5)

wht_enamel = np.array([0.66, 0.68, 0.70], dtype=np.float32)
red_enamel = np.array([0.64, 0.06, 0.04], dtype=np.float32)
bc = np.where(t_ticks[:, :, None], wht_enamel[None, None, :], bc)
bc = np.where(t_red_idx[:, :, None], red_enamel[None, None, :], bc)
rough = np.where(t_ticks | t_red_idx, 0.36, rough)
metal = np.where(t_ticks | t_red_idx, 0.05, metal)
height_micro = np.where(t_ticks, -0.35, height_micro)

# (f) Machined Brass Diode Collar + Exposed Battery Cap Brass Thread Ring + Glossy Amber Diode Plug
brass_col = np.array([0.42, 0.31, 0.12], dtype=np.float32) * (0.90 + 0.18 * fine_grain[:, :, None])
is_brass = is_diode_collar | is_batt_brass
bc = np.where(is_brass[:, :, None], brass_col, bc)
rough = np.where(is_brass, 0.25 + (fine_grain - 0.5) * 0.05, rough)
metal = np.where(is_brass, 1.00, metal)

amber_col = np.array([0.58, 0.23, 0.028], dtype=np.float32) * (0.92 + 0.14 * fine_grain[:, :, None])
bc = np.where(is_amber_diode[:, :, None], amber_col, bc)
rough = np.where(is_amber_diode, 0.22 + (fine_grain - 0.5) * 0.04, rough)
metal = np.where(is_amber_diode, 0.0, metal)
height_micro = np.where(is_amber_diode, (fine_grain - 0.5) * 0.08, height_micro)

# (g) Bright Machined Stainless Steel Rivets, Bolts & Turret Slotted Calibration Screws!
steel_col = np.array([0.34, 0.36, 0.38], dtype=np.float32) * (0.94 + 0.12 * fine_grain[:, :, None])
bc = np.where(is_bright_steel[:, :, None], steel_col, bc)
rough = np.where(is_bright_steel, 0.20 + (fine_grain - 0.5) * 0.04, rough)
metal = np.where(is_bright_steel, 1.00, metal)
# Carve crisp screwdriver slots across the twin turret zero-stop screws!
screw_slot = (is_top_cap & ((np.abs(PX - 10.0) < 0.35) & ((np.hypot(PX - 10.0, PY + 97.8 - 6.8) < 1.8) | (np.hypot(PX - 10.0, PY + 97.8 + 6.8) < 1.8)))) | \
             (is_stbd_cap & ((np.abs(PY + 96.5) < 0.35) & ((np.hypot(PY + 96.5, PZ - 139.4 - 6.4) < 1.7) | (np.hypot(PY + 96.5, PZ - 139.4 + 6.4) < 1.7))))
bc = np.where(screw_slot[:, :, None], np.array([0.04, 0.045, 0.05], dtype=np.float32)[None, None, :], bc)
height_micro = np.where(screw_slot, -1.1, height_micro)

# (h) Smooth Dark Satin Anodized ВКЛ / ВЫКЛ Switch Faceplate + Crisp Pure-White Cyrillic Lettering!
plate_col = np.array([0.022, 0.025, 0.029], dtype=np.float32) * (0.94 + 0.12 * fine_grain[:, :, None])
bc = np.where(is_vkl_plate[:, :, None], plate_col, bc)
rough = np.where(is_vkl_plate, 0.42, rough)
metal = np.where(is_vkl_plate, 0.30, metal)
height_micro = np.where(is_vkl_plate, (fine_grain - 0.5) * 0.04, height_micro)
bc = np.where(is_vkl_text[:, :, None], wht_enamel[None, None, :], bc)
rough = np.where(is_vkl_text, 0.36, rough)
metal = np.where(is_vkl_text, 0.0, metal)
height_micro = np.where(is_vkl_text, 0.16, height_micro)

# (i) Authentic Crisp Soviet Cyrillic Stamping 'ПСО-1М2 / 4Х24' projected cleanly onto Port Cast Barrel!
# Port flank smooth area: X > 25 mm (NX > 0.65), Y in [-76, -42], Z in [128, 146]
def rasterize_word_3d(word, height_mm, cy_mm, cz_mm, x_min_mm=22.0):
    loops = layout_word(word, height_mm, tracking=0.18)
    # Render word into a crisp high-res local 2D mask (20 px/mm) and lookup directly via (PY, PZ)!
    w_mm, h_mm = 34.0, 12.0
    ppmm = 20
    mw, mh = int(w_mm * ppmm), int(h_mm * ppmm)
    canvas = np.zeros((mh, mw), dtype=np.uint8)
    for poly in loops:
        pts = np.array([[int(round((u + w_mm * 0.5) * ppmm)), int(round((h_mm * 0.5 - v) * ppmm))] for u, v in poly], dtype=np.int32)
        cv2.fillPoly(canvas, [pts], 255)
    # Sample onto 4K UV pixels matching smooth port flank!
    region = valid_m & (~IS_MOUNT) & (~is_rubber) & (NX > 0.58) & (PX > x_min_mm) & \
             (np.abs(PY - cy_mm) < w_mm * 0.48) & (np.abs(PZ - cz_mm) < h_mm * 0.48)
    mask = np.zeros((RES, RES), dtype=bool)
    if region.any():
        # Looking at port side (+X normal): muzzle is -Y (left), rear is +Y (right) -> u = PY - cy_mm!
        u_px = np.clip(((PY[region] - cy_mm + w_mm * 0.5) * ppmm).astype(np.int32), 0, mw - 1)
        v_px = np.clip(((h_mm * 0.5 - (PZ[region] - cz_mm)) * ppmm).astype(np.int32), 0, mh - 1)
        mask[region] = canvas[v_px, u_px] > 127
    return mask

stamp_pso = rasterize_word_3d('ПСО-1М2', 3.2, -67.0, 140.0, x_min_mm=22.0)
stamp_4x  = rasterize_word_3d('4Х24',    2.4, -67.0, 135.8, x_min_mm=22.0)
stamp_all = stamp_pso | stamp_4x
bc = np.where(stamp_all[:, :, None], wht_enamel[None, None, :], bc)
rough = np.where(stamp_all, 0.38, rough)
metal = np.where(stamp_all, 0.0, metal)
height_micro = np.where(stamp_all, 0.15, height_micro)
print(f'STAMPED ПСО-1М2 / 4Х24 px={int(stamp_all.sum())}', flush=True)

# (j) Vulcanized Matte EPDM Rubber (Accordion Eyecup, Scalloped Battery Cap, Toggle Switch Boot)
rub_grain = fbm_2d(RES, ((384, 0.40), (1024, 0.40), (2048, 0.20)))
rub_col = np.array([0.016, 0.018, 0.020], dtype=np.float32) * (0.86 + 0.28 * rub_grain[:, :, None])
# Subtle satin highlight along accordion bellows crests (high convex curvature on rubber eyecup!)
rub_crest = np.clip(CONV * 1.1, 0.0, 1.0) * is_rubber_eyecup
rub_col = rub_col + rub_crest[:, :, None] * np.array([0.009, 0.010, 0.011], dtype=np.float32)
bc = np.where(is_rubber[:, :, None], rub_col, bc)
rough = np.where(is_rubber, 0.68 + (rub_grain - 0.5) * 0.09 - 0.08 * rub_crest, rough)
metal = np.where(is_rubber, 0.0, metal)
height_micro = np.where(is_rubber, (rub_grain - 0.5) * 0.38, height_micro)

# (k) Matte Pitch-Black Optical Anti-Glare Inner Sunshade Liner
bc = np.where(is_inner_baffle[:, :, None], np.array([0.003, 0.0035, 0.004], dtype=np.float32)[None, None, :], bc)
rough = np.where(is_inner_baffle, 0.90, rough)
metal = np.where(is_inner_baffle, 0.0, metal)

# 5) Combine Real Cycles 4K AO + Legacy Cavity + Knurling Crevice AO (Rich Depth, Never Muddy!)
ao_final = np.clip((0.35 + 0.65 * cyc_ao) * (0.55 + 0.45 * src_orm[:, :, 0]) * knurl_ao * (1.0 - 0.22 * CONC), 0.14, 1.0)
# Subtle crevice darkening into BaseColor (keep bright lettering & amber diode punchy!)
crev_darken = np.where(is_vkl_text | stamp_all | is_amber_diode, 1.0, 0.72 + 0.28 * ao_final)
bc_final_lin = np.clip(bc * crev_darken[:, :, None], 0.0, 1.0)
bc_final_srgb = lin_to_srgb(bc_final_lin)

# 6) Synthesize Tangent-Space Micro-Normal from height_micro & RNM-Blend onto Native T_SVD_pso_normal!
# Convert native OpenGL (+Y) normal to DirectX (-Y) first:
n1 = src_nrm_gl.copy()
n1[:, :, 1] = -n1[:, :, 1]  # Flip Y for UE5 DirectX NormalDX!
n1_len = np.maximum(1e-6, np.linalg.norm(n1, axis=2, keepdims=True))
n1 /= n1_len

# Compute screen-space gradient of height_micro (direct DX convention: +X right, +Y down!)
hm32 = height_micro.astype(np.float32)
gx = cv2.Sobel(hm32, cv2.CV_32F, 1, 0, ksize=3) * 0.18
gy = cv2.Sobel(hm32, cv2.CV_32F, 0, 1, ksize=3) * 0.18
n2 = np.stack([-gx, -gy, np.ones_like(gx)], axis=2)
n2 /= np.maximum(1e-6, np.linalg.norm(n2, axis=2, keepdims=True))

# Reoriented Normal Mapping (RNM — mathematically exact tangent normal composition!)
t = n1.copy(); t[:, :, 2] += 1.0
u = n2.copy(); u[:, :, 0] = -u[:, :, 0]; u[:, :, 1] = -u[:, :, 1]
dot_tu = np.sum(t * u, axis=2, keepdims=True)
n_rnm = t * dot_tu / np.maximum(1e-5, t[:, :, 2:3]) - u
n_rnm /= np.maximum(1e-6, np.linalg.norm(n_rnm, axis=2, keepdims=True))
n_dx_u8 = np.clip((n_rnm * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

# 7) Edge-dilate BaseColor & ORM cleanly into UV gutters so mipmaps stay razor clean!
bc_out  = dilate_mask(bc_final_srgb, valid_m, iters=10)
orm_raw = np.stack([ao_final, np.clip(rough, 0.05, 0.96), np.clip(metal, 0.0, 1.0)], axis=2)
orm_out = dilate_mask(orm_raw, valid_m, iters=10)

def save_rgb(path, arr_f01):
    u8 = np.clip(arr_f01 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    cv2.imwrite(str(path), cv2.cvtColor(u8, cv2.COLOR_RGB2BGR))

save_rgb(tex_out / 'T_PSO1_Refined_BaseColor_4K.png', bc_out)
save_rgb(tex_out / 'T_PSO1_Refined_ORM_4K.png', orm_out)
cv2.imwrite(str(tex_out / 'T_PSO1_Refined_NormalDX_4K.png'), cv2.cvtColor(n_dx_u8, cv2.COLOR_RGB2BGR))
print(f'PSO1_4K_PBR_SYNTH_DONE ({time.time()-t0:.1f}s) -> {tex_out}', flush=True)
