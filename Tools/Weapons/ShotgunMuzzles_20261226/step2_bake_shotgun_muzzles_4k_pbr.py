r"""FPSGAME | 12-Gauge Shotgun Exclusive Muzzles Upgrade (`ShotgunMuzzles_20261226`)
Step 2 — 4K UV0 MaxRects Packing + Blender 5.1 MikkTSpace + Embree 4 10-Map 4K PBR Baker + UE-cm `.bin` Export!

Processes ALL 5 production meshes (`CK12F`, `BC12V`, `SV12X`, `SV12XLP`, `DB12W`):
  1. MaxRects UV0 packing (`4096x4096`, 7 px padding, 0 overlaps) + 2K UV diagnostic PNGs on F: ArtReviews.
  2. Exact Blender 5.1 MikkTSpace tangent basis (`mikk.npz`).
  3. Embree 4 High->Low per-part raycast transfer + 20-sample stratified cosine-hemisphere AO.
  4. Calibrated 10-ID Special-Tier 12G Military Palette (Nitrided Steel, DLC Armor, Gunmetal, Satin/Brushed Ti-6Al-4V,
     17-4PH Stainless, Champagne TiN-PVD, directional Burnt-Ti heat gradient, Carbon Bore soot, Crimson TDC).
  5. Crisp World-Space 4K Laser-Etched Industrial Stencil Typography (`industrial_font.py`) baked directly into
     BaseColor / Roughness / Metallic / NormalDX (ZERO floating decal triangles!).
  6. Archives ALL 50 x 4K PBR PNGs (10 maps x 5 meshes) to F:\...\Model_R2\Textures\{TAG}\ and exports UE-cm `.bin`
     with exact `Muzzle` & `AimGuide` socket metadata to F:\...\Model_R2\Meshes\!
"""
import json, math, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt

sys.dont_write_bytecode = True
LMG_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
SUP_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\Suppressors_20261220")
for p in (str(LMG_TOOLS), str(SUP_TOOLS), r"F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py"):
    if p not in sys.path:
        sys.path.insert(0, p)

from lmg201_v3_uv_packer import unwrap_and_pack_npz
from lmg201_v3_baker import unit, vec, blur, srgb, raster_uv, make_embree_scene, mix3, raycast
from industrial_font import layout_word

cv2.setNumThreads(6)

BL        = r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Model_R2")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Model_R2")
TEX_ROOT  = PROD_ROOT / "Textures"
MESH_ROOT = PROD_ROOT / "Meshes"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\ShotgunMuzzles_20261226\Model_R2")
for d in (TEX_ROOT, MESH_ROOT, REV_ROOT):
    d.mkdir(parents=True, exist_ok=True)

# ==============================================================================
# 10-ID Special-Tier 12G Shotgun Military Palette (UE 5.8 ACES Filmic calibrated!)
# [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
# ==============================================================================
PALETTE = np.array([
    [0.000,  0.000,  0.000,  0.00, 0.50, 0.0000],  # 00 unused
    [0.068,  0.074,  0.084,  0.92, 0.34, 0.0085],  # 01 MAT_NITRIDE_STEEL (4140 black-nitride barrel steel)
    [0.032,  0.036,  0.044,  0.88, 0.32, 0.0072],  # 02 MAT_DLC_ARMOR     (Deep matte DLC armor housing / collar / bumper)
    [0.155,  0.168,  0.184,  0.94, 0.27, 0.0068],  # 03 MAT_GUNMETAL      (Machined gunmetal knurl & breacher crown)
    [0.320,  0.336,  0.358,  0.95, 0.30, 0.0065],  # 04 MAT_TI_SATIN      (Bead-blasted satin Ti-6Al-4V ribs/endcaps/cheeks)
    [0.455,  0.472,  0.495,  0.96, 0.23, 0.0052],  # 05 MAT_TI_BRUSHED    (Brushed Ti-6Al-4V top spine & duckbill bridge)
    [0.590,  0.608,  0.630,  0.97, 0.19, 0.0040],  # 06 MAT_STAINLESS     (17-4PH satin stainless tie-rods & crush washer)
    [0.610,  0.445,  0.175,  0.95, 0.20, 0.0042],  # 07 MAT_TIN_GOLD      (Champagne TiN-PVD rings & hex bolts)
    [0.380,  0.280,  0.160,  0.96, 0.24, 0.0048],  # 08 MAT_HEAT_TI       (Burnt heat-anodized titanium -> X gradient!)
    [0.008,  0.0085, 0.010,  0.45, 0.80, 0.0140],  # 09 MAT_CARBON_BORE   (Deep matte carbon bore & dark hex bolt socket)
    [0.560,  0.040,  0.036,  0.28, 0.26, 0.0035],  # 10 MAT_CRIMSON_TDC   (Anodized crimson 12-o'clock TDC witness)
], dtype=np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 00
    [0.24, 0.32, 0.44],  # 01 Nitrided Steel
    [0.12, 0.15, 0.20],  # 02 DLC Armor
    [0.44, 0.48, 0.56],  # 03 Gunmetal
    [0.68, 0.72, 0.78],  # 04 Ti Satin
    [0.84, 0.86, 0.90],  # 05 Ti Brushed
    [0.95, 0.96, 0.98],  # 06 Stainless
    [0.95, 0.74, 0.24],  # 07 TiN Gold
    [0.52, 0.36, 0.88],  # 08 Burnt Heat-Ti
    [0.08, 0.08, 0.08],  # 09 Carbon Bore
    [0.92, 0.14, 0.12],  # 10 Crimson TDC
], dtype=np.float32)

MESH_CONFIGS = {
    "CK12F": {
        "sm_name": "SM_CK12F_Choke",
        "mi_name": "MI_CK12F_Choke",
        "tex_prefix": "T_CK12F",
        "heat_x_front": 115.6, "heat_x_back": 96.0,
        "soot_x_start": 88.0,  "soot_x_tip": 116.0,
        "seed": 26121,
    },
    "BC12V": {
        "sm_name": "SM_BC12V_Birdcage",
        "mi_name": "MI_BC12V_Birdcage",
        "tex_prefix": "T_BC12V",
        "heat_x_front": 71.5, "heat_x_back": 27.0,
        "soot_x_start": 48.0, "soot_x_tip": 76.0,
        "seed": 26122,
    },
    "SV12X": {
        "sm_name": "SM_SV12X_Suppressor",
        "mi_name": "MI_SV12X_Suppressor",
        "tex_prefix": "T_SV12X",
        "heat_x_front": 240.4, "heat_x_back": 228.0,
        "soot_x_start": 224.0, "soot_x_tip": 240.6,
        "seed": 26123,
    },
    "SV12XLP": {
        "sm_name": "SM_SV12XLP_Suppressor",
        "mi_name": "MI_SV12XLP_Suppressor",
        "tex_prefix": "T_SV12XLP",
        "heat_x_front": 240.3, "heat_x_back": 228.0,
        "soot_x_start": 224.0, "soot_x_tip": 240.4,
        "seed": 26124,
    },
    "DB12W": {
        "sm_name": "SM_DB12W_Duckbill",
        "mi_name": "MI_DB12W_Duckbill",
        "tex_prefix": "T_DB12W",
        "heat_x_front": 105.0, "heat_x_back": 76.0,
        "soot_x_start": 82.0,  "soot_x_tip": 108.6,
        "seed": 26125,
    },
}


def load_ui_font(sz):
    for p in ("C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/consolab.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


# ==============================================================================
# High-Resolution Industrial Cut-Stencil Rasterizer (using exact Concept R1 font!)
# ==============================================================================
STENCIL_CACHE = {}


def raster_stencil_word(text, tracking=0.20, img_w=1600, img_h=320, pad_frac=0.06):
    key = (text, tracking, img_w, img_h)
    if key in STENCIL_CACHE:
        return STENCIL_CACHE[key]
    polys = layout_word(text, height=1.0, tracking=tracking)
    all_x = [p[0] for poly in polys for p in poly]
    all_y = [p[1] for poly in polys for p in poly]
    x0, x1 = min(all_x), max(all_x)
    y0, y1 = min(all_y), max(all_y)
    bw = max(1e-4, x1 - x0)
    bh = max(1e-4, y1 - y0)

    # Render at 2x supersampling for crisp anti-aliased laser edges!
    sw, sh = img_w * 2, img_h * 2
    usable_w = sw * (1.0 - 2.0 * pad_frac)
    usable_h = sh * (1.0 - 2.0 * pad_frac)
    sc = min(usable_w / bw, usable_h / bh)
    ox = (sw - bw * sc) * 0.5 - x0 * sc
    oy = (sh - bh * sc) * 0.5 + y1 * sc  # flip Y so +y_font is top of image (v=0)

    im = Image.new("L", (sw, sh), 0)
    dr = ImageDraw.Draw(im)
    for poly in polys:
        pts = [(px * sc + ox, oy - py * sc) for px, py in poly]
        if len(pts) >= 3:
            dr.polygon(pts, fill=255)
    im = im.resize((img_w, img_h), Image.Resampling.LANCZOS)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    STENCIL_CACHE[key] = arr
    return arr


def project_stencil_mask(pos, wn, mask_arr, mat_ok, plane, x0, x1, v0, v1, both_sides=True):
    """Project crisp 2D laser-etch bitmap onto a known world-space plane in Model R2 Blender mm coordinates.
    Planes:
      - 'side_y'       : flat port (+Y_bl) & starboard (-Y_bl) walls; v = Z (top=v1 -> bottom=v0)
      - 'bevel_top_y'  : 45-deg upper port/starboard bevels (CK-12F); v = Z
      - 'bevel_bot_y'  : 45-deg lower port/starboard bevels (BC-12V); v = Z
      - 'top_z'        : top flat (wn_z > 0.85), reads left-to-right from port (+Y_bl) perspective; v = Y_bl (top=v0=-hy, bot=v1=+hy)
    """
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
    nx, ny, nz = wn[:, :, 0], wn[:, :, 1], wn[:, :, 2]
    mh, mw = mask_arr.shape
    out = np.zeros(pos.shape[:2], dtype=np.float32)

    if plane == "top_z":
        sel = mat_ok & (nz > 0.85) & (px >= x0) & (px <= x1) & (py >= v0) & (py <= v1)
        if np.any(sel):
            # Viewed from Port (+Y_bl, +Z): left = +X (x1), right = -X (x0); top = -Y_bl (v0), bottom = +Y_bl (v1)
            u = (x1 - px[sel]) / max(1e-4, x1 - x0)
            v = (py[sel] - v0) / max(1e-4, v1 - v0)
            ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
            iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
            out[sel] = mask_arr[iy, ix]
        return out

    sides = (+1.0, -1.0) if both_sides else (+1.0,)
    for side in sides:
        if plane == "side_y":
            n_ok = (ny * side) > 0.80
        elif plane == "bevel_top_y":
            n_ok = ((ny * side) > 0.45) & (nz > 0.45)
        elif plane == "bevel_bot_y":
            n_ok = ((ny * side) > 0.45) & (nz < -0.45)
        else:
            continue
        sel = mat_ok & n_ok & ((py * side) > 6.0) & (px >= x0) & (px <= x1) & (pz >= v0) & (pz <= v1)
        if not np.any(sel):
            continue
        # Port (+Y_bl, side=+1): looking from +Y -> left is +X (x1), right is -X (x0)
        # Starboard (-Y_bl, side=-1): looking from -Y -> left is -X (x0), right is +X (x1)
        u = ((x1 - px[sel]) / max(1e-4, x1 - x0)) if side > 0 else ((px[sel] - x0) / max(1e-4, x1 - x0))
        v = (v1 - pz[sel]) / max(1e-4, v1 - v0)
        ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
        iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
        out[sel] = np.maximum(out[sel], mask_arr[iy, ix])
    return out


def eval_heat_ti_gradient(px, x_front, x_back):
    """Authentic burnt heat-anodized titanium multi-stop color ramp (linear RGB):
      t = 0.00 (front muzzle exit) -> Heat-blued cobalt/indigo
      t = 0.24 -> Violet-bronze transition
      t = 0.50 -> Straw bronze
      t = 0.78 -> Champagne gold
      t = 1.00 (rear cooler end) -> Warm raw titanium
    """
    t = np.clip((x_front - px) / max(1e-4, x_front - x_back), 0.0, 1.0)
    stops = np.array([0.00, 0.22, 0.48, 0.78, 1.00], dtype=np.float32)
    cols  = np.array([
        [0.125, 0.215, 0.395],  # heat-blued crown
        [0.260, 0.185, 0.340],  # violet tempering band
        [0.425, 0.290, 0.140],  # straw bronze
        [0.545, 0.400, 0.175],  # champagne gold
        [0.310, 0.275, 0.235],  # warm titanium transition
    ], dtype=np.float32)
    out = np.zeros((*px.shape, 3), dtype=np.float32)
    for ch in range(3):
        out[:, :, ch] = np.interp(t, stops, cols[:, ch]).astype(np.float32)
    return out


def apply_shotgun_muzzle_post(tag, cfg, S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    wn  = S[:, :, 3:6]
    px  = pos[:, :, 0]

    # 1) Directional Burnt Heat-Anodized Titanium gradient on MAT_HEAT_TI (M == 8)
    is_heat = (M == 8)
    if np.any(is_heat):
        h_rgb = eval_heat_ti_gradient(px, cfg["heat_x_front"], cfg["heat_x_back"])
        # Subtle heat iridescence micro-modulation
        h_mod = (1.0 + 0.05 * np.clip(lobes, -1.5, 1.5))[:, :, None]
        rgb[is_heat] = (h_rgb * h_mod)[is_heat]

    # 2) Subtle muzzle-front ballistic carbon powder fouling near exit crown & ports (authentic gunsmith detail!)
    fwd = np.clip((px - cfg["soot_x_start"]) / max(1e-4, cfg["soot_x_tip"] - cfg["soot_x_start"]), 0.0, 1.0)
    soot_mask = np.clip(fwd * (0.28 + 0.72 * cavity) * np.isin(M, [1, 2, 3, 4, 8]).astype(np.float32), 0.0, 1.0)
    soot_str  = soot_mask * np.clip(0.32 + 0.16 * lobes, 0.10, 0.50) * 0.45
    rgb   = rgb * (1.0 - soot_str[:, :, None]) + np.array([0.011, 0.011, 0.013], dtype=np.float32) * soot_str[:, :, None]
    rough = np.clip(rough + soot_str * 0.34, 0.12, 0.94)
    metal = np.clip(metal - soot_str * 0.25, 0.10, 0.98)

    # 3) Crisp World-Space 4K Laser-Etched Industrial Typography (0 floating tris!)
    etch_light = np.zeros(M.shape, dtype=np.float32)
    etch_ti    = np.zeros(M.shape, dtype=np.float32)
    etch_dark  = np.zeros(M.shape, dtype=np.float32)

    if tag == "CK12F":
        w1 = raster_stencil_word("/// CK-12F", tracking=0.18, img_w=1200, img_h=240)
        w2 = raster_stencil_word("FULL • 18.0MM • 12GA", tracking=0.20, img_w=1800, img_h=220)
        etch_light = np.maximum(etch_light, project_stencil_mask(pos, wn, w1, (M == 1), "bevel_top_y", 76.2, 93.4, 12.2, 14.9, both_sides=True))
        etch_light = np.maximum(etch_light, project_stencil_mask(pos, wn, w2, (M == 1), "top_z", 37.5, 69.0, -2.0, 2.0))

    elif tag == "BC12V":
        w1 = raster_stencil_word("/// BC-12V • 12GA", tracking=0.18, img_w=1600, img_h=240)
        etch_light = np.maximum(etch_light, project_stencil_mask(pos, wn, w1, (M == 1), "bevel_bot_y", 29.0, 59.0, -13.1, -10.5, both_sides=True))

    elif tag == "SV12X":
        for text, x0, x1, is_ti in [
            ("/// SV-12X",  32.0,  68.0, False),
            ("SALVO-12",    82.0, 118.0, True),
            ("12GA • TI",  132.0, 168.0, False),
            ("MODULAR",    182.0, 220.0, True),
        ]:
            wm = raster_stencil_word(text, tracking=0.20, img_w=1400, img_h=260)
            m_proj = project_stencil_mask(pos, wn, wm, (M == 2), "side_y", x0, x1, -4.6, 1.8, both_sides=True)
            if is_ti:
                etch_ti = np.maximum(etch_ti, m_proj)
            else:
                etch_light = np.maximum(etch_light, m_proj)

    elif tag == "SV12XLP":
        for text, x0, x1, is_ti in [
            ("/// SV-12X-LP",  31.0,  69.0, False),
            ("TUBE-FIT",       82.0, 118.0, True),
            ("12GA • TI",     132.0, 168.0, False),
            ("SALVO-12",      182.0, 220.0, True),
        ]:
            wm = raster_stencil_word(text, tracking=0.20, img_w=1400, img_h=260)
            m_proj = project_stencil_mask(pos, wn, wm, (M == 2), "top_z", x0, x1, -3.4, 3.4)
            if is_ti:
                etch_ti = np.maximum(etch_ti, m_proj)
            else:
                etch_light = np.maximum(etch_light, m_proj)

    elif tag == "DB12W":
        w1 = raster_stencil_word("/// DB-12W • WIDE • 12GA", tracking=0.20, img_w=2048, img_h=260)
        etch_dark = np.maximum(etch_dark, project_stencil_mask(pos, wn, w1, (M == 5), "top_z", 46.5, 97.0, -3.2, 3.2))

    if np.any(etch_light > 0.02):
        e = np.clip(etch_light * 0.90, 0.0, 1.0)
        rgb = rgb * (1.0 - e[:, :, None]) + np.array([0.62, 0.65, 0.68], dtype=np.float32) * e[:, :, None]
        rough = rough * (1.0 - e * 0.35) + 0.42 * (e * 0.35)
        metal = metal * (1.0 - e * 0.65) + 0.25 * (e * 0.65)
        micro_h = micro_h - e * np.float32(0.015)

    if np.any(etch_ti > 0.02):
        e = np.clip(etch_ti * 0.90, 0.0, 1.0)
        rgb = rgb * (1.0 - e[:, :, None]) + np.array([0.46, 0.48, 0.51], dtype=np.float32) * e[:, :, None]
        rough = rough * (1.0 - e * 0.30) + 0.28 * (e * 0.30)
        metal = metal * (1.0 - e * 0.10) + 0.92 * (e * 0.10)
        micro_h = micro_h - e * np.float32(0.014)

    if np.any(etch_dark > 0.02):
        e = np.clip(etch_dark * 0.92, 0.0, 1.0)
        rgb = rgb * (1.0 - e[:, :, None]) + np.array([0.024, 0.028, 0.034], dtype=np.float32) * e[:, :, None]
        rough = rough * (1.0 - e * 0.45) + 0.50 * (e * 0.45)
        metal = metal * (1.0 - e * 0.55) + 0.28 * (e * 0.55)
        micro_h = micro_h - e * np.float32(0.016)

    return rgb, rough, metal, micro_h, M


def write_png(out_dir, tex_prefix, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype("uint16" if bits == 16 else "uint8")
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = Path(out_dir) / f"{tex_prefix}_{name}_4K.png"
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    return loc


def run_mikk(work_dir):
    cmd = [BL, "--background", "--factory-startup", "--python", str(LMG_TOOLS / "lmg201_v3_mikk.py"), "--", str(work_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1200:], r.stderr[-1200:])
        raise RuntimeError(f"MikkTSpace extraction failed on {work_dir}")
    for line in r.stdout.splitlines():
        if "MIKK_OK" in line:
            print(" ", line, flush=True)


def bake_one_4k(tag, cfg, work_dir, out_tex_dir, N=4096, ao_dist=18.0, ao_samples=20):
    t0 = time.time()
    out_tex_dir.mkdir(parents=True, exist_ok=True)
    L  = dict(np.load(work_dir / "low.npz"))
    B  = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy")
    low_meta  = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))
    H  = dict(np.load(work_dir / "high.npz"))
    high_meta = json.loads((work_dir / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}

    print(f"\n=== EMBREE 4 10-MAP 4K PBR BAKE [{tag}] ({N}x{N}) ===", flush=True)
    ao_scene, _ao_m = make_embree_scene(H["p"], H["f"], np.arange(len(H["f"]), dtype=np.int32))

    uv_px = (UV * N - 0.5).astype("float32")
    ids, ab = raster_uv(uv_px, N)
    pixels = np.flatnonzero(ids.ravel() >= 0)
    fid = ids.ravel()[pixels]
    order = np.argsort(fid, kind="stable")
    pixels = pixels[order]
    fid = fid[order]
    groups = L["i"][fid]
    ab_flat = ab.reshape(-1, 2)[pixels]

    buf = np.zeros((N * N, 12), dtype=np.float32)

    for oi_idx, rec in enumerate(low_meta):
        lo_i, hi_i = np.searchsorted(groups, [oi_idx, oi_idx + 1])
        if lo_i == hi_i:
            continue
        name = rec["name"]
        cage = float(rec.get("cage", 0.65))
        depth = float(rec.get("depth", 2.20))
        h_ids = [high_by_name[name]] if name in high_by_name else []
        chosen = np.flatnonzero(np.isin(H["i"], h_ids)) if h_ids else np.empty(0, dtype=np.int32)
        part_sc, _pm = make_embree_scene(H["p"], H["f"], chosen) if len(chosen) else (None, None)

        for a in range(lo_i, hi_i, 240000):
            q = slice(a, min(a + 240000, hi_i))
            fi = fid[q]
            u, v = ab_flat[q].T
            pos = mix3(L["p"][L["f"]], fi, u, v)
            normal = unit(mix3(B["n"], fi, u, v))
            t = mix3(B["t"], fi, u, v)
            t = unit(t - normal * np.sum(t * normal, axis=1)[:, None])
            b = np.cross(normal, t) * B["s"][fi, 0]

            hn = normal.copy()
            col_id = L["m"][fi].copy()
            h_val = np.zeros(len(fi), dtype="f")

            if len(chosen):
                hit, j, nn, dh = raycast(part_sc, H["n"], chosen, pos, normal, cage, depth)
                if len(j):
                    align = np.sum(normal[hit] * nn, axis=1) > -0.15
                    h_idx = np.flatnonzero(hit)[align]
                    j_ok = j[align]
                    hn[h_idx] = nn[align]
                    h_val[h_idx] = dh[align]
                    col_id[h_idx] = H["m"][j_ok]

            local_n = unit(np.stack([
                (t * hn).sum(1),
                (b * hn).sum(1),
                np.maximum(0.18, (normal * hn).sum(1)),
            ], axis=1))
            out_px = pixels[q]
            buf[out_px, :3] = pos + h_val[:, None] * normal
            buf[out_px, 3:6] = hn
            buf[out_px, 6:9] = local_n
            buf[out_px, 9] = h_val
            buf[out_px, 10] = col_id
            buf[out_px, 11] = oi_idx

    print(f"  [{tag}] High->Low raycast transfer done ({time.time()-t0:.1f}s)", flush=True)

    # 20-sample stratified cosine-hemisphere Embree 4 AO
    seed = cfg["seed"]
    rng_ao = np.random.default_rng(seed)
    full = (ids >= 0)
    base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
    for d_off in (1, N, N + 1):
        cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
        base_idx = np.where((~full.ravel()[base_idx]) & full.ravel()[cand], cand, base_idx)
    valid_half = np.flatnonzero(full.ravel()[base_idx.ravel()])
    ao_half = np.zeros(base_idx.size, dtype="f")
    for a in range(0, len(valid_half), 160000):
        grp = valid_half[a:a + 160000]
        vals = buf[base_idx.ravel()[grp]]
        p_ao = vals[:, :3]; n_ao = vals[:, 3:6]
        ori = vec(p_ao + n_ao * 0.04)
        ax_ref = np.zeros_like(p_ao); ax_ref[:, 2] = 1.0
        ax_ref[np.abs(n_ao[:, 2]) > 0.87] = (0.0, 1.0, 0.0)
        t_ao = unit(np.cross(n_ao, ax_ref))
        b_ao = np.cross(n_ao, t_ao)
        theta = rng_ao.uniform(0.0, math.tau, len(p_ao)).astype("f")
        hits_acc = np.zeros(len(p_ao), dtype="f")
        for j in range(ao_samples):
            r2 = (j + rng_ao.random(len(p_ao), dtype=np.float32)) / ao_samples
            phi = theta + 2.3999632 * j
            zz = np.sqrt(1.0 - r2); rr = np.sqrt(r2)
            dirs = t_ao * (rr * np.cos(phi))[:, None] + b_ao * (rr * np.sin(phi))[:, None] + n_ao * zz[:, None]
            dist = ao_scene.run(ori, vec(dirs), query="DISTANCE")
            hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.35) * (dist > 0)
        ao_half[grp] = 1.0 - 0.80 * hits_acc / ao_samples
    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype("f")
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f"  [{tag}] {ao_samples}-sample Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    rng = np.random.default_rng(seed + 73)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_peb = blur(raw, 0.52)
    mid_peb  = blur(raw, 1.45) * 3.0
    coarse_p = blur(rng.standard_normal((N, N), dtype=np.float32), 3.6) * 4.5
    lobes = np.clip(0.55 * fine_peb + 0.50 * mid_peb + 0.22 * coarse_p, -2.5, 2.5)

    macro_oil = cv2.resize(rng.standard_normal((48, 48), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((128, 128), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.42, -1.0, 1.0)

    is_metal = np.isin(M, [1, 2, 3, 4, 5, 6, 7, 8])
    is_ti    = np.isin(M, [4, 5, 6, 7, 8])
    # Subtle lathe / CNC brushed machining direction along X (axial) & circumferential angle
    tool = (np.sin(S[:, :, 0] * 11.5 + mid_peb * 0.20) * 0.62
            + np.sin(S[:, :, 1] * 16.0 + S[:, :, 2] * 16.0) * 0.38) * is_metal

    wn_pad = S[:, :, 3:6][ij]
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    tilt = np.clip((1.0 - S[:, :, 8]) * 3.0, 0.0, 1.0)
    convex = np.clip((np.maximum(tilt * 0.76, np.clip(grad_mag * 1.40, 0.0, 1.0))) * np.clip((ao_full - 0.48) / 0.36, 0.0, 1.0), 0.0, 1.0)
    cavity = np.clip((0.72 - ao_full) / 0.54, 0.0, 1.0)
    curv_map = np.clip(0.50 + 0.48 * convex - 0.46 * cavity, 0.0, 1.0)

    wear_break = np.clip(0.45 + 0.45 * (lobes * 0.40 + 0.5) + 0.25 * macro_oil, 0.0, 1.0)
    edge_wear_dark = np.clip(convex * wear_break * np.isin(M, [1, 2, 3]), 0.0, 1.0)
    edge_wear_ti   = np.clip(convex * wear_break * is_ti, 0.0, 1.0)

    rgb    = PALETTE[M, :3].copy()
    metal  = PALETTE[M, 3].copy()
    rough  = PALETTE[M, 4].copy()
    height = S[:, :, 9].copy()
    normal = S[:, :, 6:9].copy()

    micro_amp = PALETTE[M, 5]
    metal_grain = (fine_peb * 0.55 + mid_peb * 0.45) * 0.42
    micro_h = (metal_grain + tool * 0.26) * micro_amp

    speck = 0.025 * np.clip(fine_peb * 0.6 + mid_peb * 0.4, -1.8, 1.8)
    rgb *= (1.0 + speck + tool * 0.015 + macro_oil * 0.026)[:, :, None]
    rgb += edge_wear_dark[:, :, None] * np.array([0.048, 0.052, 0.058], dtype=np.float32)
    rgb += edge_wear_ti[:, :, None]   * np.array([0.036, 0.038, 0.042], dtype=np.float32)
    grime = np.clip((0.54 - ao_full) / 0.44, 0.0, 1.0)
    rgb *= (1.0 - grime * 0.30)[:, :, None]

    rough += (lobes * 0.022 + tool * 0.014 + macro_oil * 0.036)
    rough -= edge_wear_dark * 0.095
    rough -= edge_wear_ti * 0.070
    rough += grime * 0.14

    metal += (edge_wear_dark + edge_wear_ti) * 0.03
    metal -= grime * is_metal * 0.06

    rgb, rough, metal, micro_h, M = apply_shotgun_muzzle_post(tag, cfg, S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes)

    height_pad = (height + micro_h)[ij]
    ao_pad     = np.clip(ao_full[ij], 0.20, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.32), 0.10, 0.96)
    metal_pad  = np.clip(blur(metal[ij], 0.32), 0.00, 0.98)
    curv_pad   = np.clip(blur(curv_map[ij], 0.35), 0.0, 1.0)
    bc_pad     = srgb(blur(rgb[ij], 0.32))
    id_pad     = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    nrm_pad = normal[ij].copy()
    gh = blur(micro_h[ij].astype("f"), 0.48)
    nrm_pad[:, :, 0] -= cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=2.10)
    nrm_pad[:, :, 1] -= cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=2.10)
    nrm_pad = blur(nrm_pad, 0.28)
    nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

    tp = cfg["tex_prefix"]
    write_png(out_tex_dir, tp, "BaseColor",  bc_pad, bits=8)
    write_png(out_tex_dir, tp, "NormalGL",   nrm_pad * 0.5 + 0.5, bits=8)
    nrm_dx = nrm_pad.copy(); nrm_dx[:, :, 1] *= -1.0
    write_png(out_tex_dir, tp, "NormalDX",   nrm_dx * 0.5 + 0.5, bits=8)
    write_png(out_tex_dir, tp, "Roughness",  rough_pad, bits=8)
    write_png(out_tex_dir, tp, "Metallic",   metal_pad, bits=8)
    write_png(out_tex_dir, tp, "AO",         ao_pad, bits=8)
    write_png(out_tex_dir, tp, "Height16",   0.50 + height_pad / 3.20, bits=16)
    write_png(out_tex_dir, tp, "Curvature",  curv_pad, bits=8)
    write_png(out_tex_dir, tp, "MaterialID", id_pad, bits=8)
    write_png(out_tex_dir, tp, "ORM",        np.stack([ao_pad, rough_pad, metal_pad], axis=2), bits=8)

    dt = time.time() - t0
    print(f"  10_MAPS_SAVED [{tag:7s}] in {dt:.1f}s | sRGB={bc_pad[valid].mean()*255:.1f} "
          f"AO={ao_pad[valid].mean():.3f} Rgh={rough_pad[valid].mean():.3f} Met={metal_pad[valid].mean():.3f}", flush=True)
    return {
        "res": N, "seconds": round(dt, 1),
        "srgb_mean": round(float(bc_pad[valid].mean() * 255), 1),
        "ao_mean":   round(float(ao_pad[valid].mean()), 3),
        "rgh_mean":  round(float(rough_pad[valid].mean()), 3),
        "met_mean":  round(float(metal_pad[valid].mean()), 3),
    }


def export_ue_bin(tag, cfg, work_dir: Path, out_bin_paths: list, sockets: dict):
    L  = dict(np.load(work_dir / "low.npz"))
    B  = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy").astype(np.float32)

    co_ue = (L["p"].astype(np.float64) * np.array([0.1, -0.1, 0.1])).astype(np.float32)
    tris  = L["f"].astype(np.int32)
    n_ue  = (B["n"].astype(np.float64) * np.array([1.0, -1.0, 1.0]))
    n_ue  = (n_ue / np.maximum(np.linalg.norm(n_ue, axis=2, keepdims=True), 1e-8)).astype(np.float32)

    _, inv, counts = np.unique(np.sort(tris, axis=1), axis=0, return_inverse=True, return_counts=True)
    keep = (counts[inv] == 1)
    tris = tris[keep]
    n_ue = n_ue[keep]
    uv0  = UV[keep].copy()
    uv0[:, :, 1] = 1.0 - uv0[:, :, 1]
    mat_ids = np.zeros(len(tris), dtype=np.int32)

    head = {
        "name": cfg["sm_name"],
        "file": f"{cfg['sm_name']}.bin",
        "slots": [cfg["mi_name"]],
        "vertices": int(len(co_ue)),
        "triangles": int(len(tris)),
        "uv_sets": 2,
        "bbox_min_cm": [round(float(x), 3) for x in co_ue.min(axis=0)],
        "bbox_max_cm": [round(float(x), 3) for x in co_ue.max(axis=0)],
        "sockets": sockets,
    }
    for bp in out_bin_paths:
        bp.parent.mkdir(parents=True, exist_ok=True)
        with bp.open("wb") as fp:
            fp.write((json.dumps(head) + "\n").encode("utf-8"))
            co_ue.tofile(fp)
            tris.tofile(fp)
            n_ue.tofile(fp)
            uv0.tofile(fp)
            uv0.tofile(fp)
            mat_ids.tofile(fp)
        print(f"  EXPORTED_BIN {bp.name:28s} verts={head['vertices']:5,d} tris={head['triangles']:5,d} bbox={head['bbox_min_cm']}..{head['bbox_max_cm']}", flush=True)
    return head


def main():
    t_all = time.time()
    req_tags = [a for a in sys.argv[1:] if a in MESH_CONFIGS]
    tags = req_tags or list(MESH_CONFIGS.keys())
    hilo_man = json.loads((WORK_ROOT / "hilo_build_manifest.json").read_text(encoding="utf-8"))

    manifest = {}
    if (PROD_ROOT / "pbr_bake_manifest.json").exists():
        try:
            manifest = json.loads((PROD_ROOT / "pbr_bake_manifest.json").read_text(encoding="utf-8"))
        except Exception:
            manifest = {}

    for idx, tag in enumerate(tags, 1):
        cfg = MESH_CONFIGS[tag]
        wdir = WORK_ROOT / tag
        shutil.copy2(wdir / "low_meta.json",  wdir / "low.json")
        shutil.copy2(wdir / "high_meta.json", wdir / "high.json")

        uv_proof = REV_ROOT / f"UV_{idx:02d}_{tag}_4K.png"
        uv_info = unwrap_and_pack_npz(wdir, f"{tag}_Hero", gap=7, proof_png=uv_proof, use_nest=True)

        im = Image.open(uv_proof).convert("RGB")
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, im.width, 46], fill=(16, 18, 22))
        fill = uv_info.get("util_pct", uv_info.get("util", 0.0))
        rate = uv_info.get("rate_px_mm", uv_info.get("rate", uv_info.get("texel_px_mm", 0.0)))
        title = f"{tag} ({cfg['sm_name']}) Model R2 UV0  |  4096x4096  |  Fill: {fill:.2f}%  |  Texel: {rate:.2f} px/mm" if rate else f"{tag} Model R2 UV0  |  4096x4096  |  Fill: {fill:.2f}%"
        dr.text((18, 10), title, fill=(232, 224, 206), font=load_ui_font(22))
        im.save(uv_proof)

        run_mikk(wdir)
        stats = bake_one_4k(tag, cfg, wdir, TEX_ROOT / tag, N=4096, ao_dist=18.0, ao_samples=20)
        sockets = {
            "Muzzle":   hilo_man[tag]["muzzle_socket_cm"],
            "AimGuide": hilo_man[tag]["aim_guide_socket_cm"],
        }
        bin_meta = export_ue_bin(
            tag, cfg, wdir,
            [wdir / f"{cfg['sm_name']}.bin", MESH_ROOT / f"{cfg['sm_name']}.bin"],
            sockets=sockets,
        )
        stats["uv"] = uv_info
        stats["bin"] = bin_meta
        stats["sockets"] = sockets
        manifest[tag] = stats

    manifest["_summary"] = {"tags": list(MESH_CONFIGS.keys()), "total_seconds": round(time.time() - t_all, 1)}
    (PROD_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (WORK_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nSHOTGUN_MUZZLES_4K_PBR_BAKE_ALL_PASS ({time.time() - t_all:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
