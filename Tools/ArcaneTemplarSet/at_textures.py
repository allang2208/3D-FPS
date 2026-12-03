"""Generate 10 museum-grade PBR texture sets for Sovereign Arcane-Templar Heavy Plate-Robe (ArcaneTemplarSet20261202)
matched 1:1 to approved V3 concept sheets (SourceAssets/ArcanePlateRobeDesign20261202/arcane-templar-v3-*.jpg):

  1. AT_PlatinumSteel - Bright burnished platinum-silver forged steel (subtle satin brushing, planishing micro-facets,
                        disciplined micro-scratches, cool aristocratic specular).
  2. AT_BluedSteel    - Deep tempered blued-silver / gunmetal-indigo steel for recessed vertical Gothic flutes
                        (delivers V3's signature two-tone platinum + blued-steel fluting contrast).
  3. AT_AntiqueGold   - Hammered antiqued burnished gold with hand-chased relief valleys for crown-diadem,
                        circular seal-clasp, chest diamond, dorsal spine rib, buckles & rolled rims.
  4. AT_RobeSkirt     - Dedicated 2048x2048 UV-atlas for the unified Chaos Cloth open-front coat-tails:
                          U in [0.0, 0.5] = Outer Raven-Obsidian heavy wool-velvet + razor-sharp antique-gold
                                            interlaced Gothic diamond/chevron brocade border along front split,
                                            back split, and wide angular bottom hem (true metallic gold thread!).
                          U in [0.5, 1.0] = Inner Deep Claret / Crimson-Burgundy woven silk lining.
  5. AT_RobeVelvet    - Deep Raven-Obsidian heavy wool-velvet with subtle dark-teal undertone (matte velvet pile).
  6. AT_GoldBrocade   - Seamless strip of antique-gold interlaced Gothic diamond & chevron embroidery on Raven-Obsidian
                        velvet (for standing collar trim, diagonal shoulder-stole border, and twin hanging front stoles).
  7. AT_ClaretSilk    - Deep Claret / Crimson-Burgundy woven silk lining for standing collar interior.
  8. AT_QuiltedSleeve - Charcoal-ebony diamond-quilted padded arcane fabric with crisp antique-gold double-stitching
                        along every diamond seam (1P & 3P sleeves + under-trousers).
  9. AT_EbonyLeather  - Matte jet-black full-grain pebble calfskin for war-belt, inner gloves, wrist straps & gussets.
 10. AT_DarkMaille    - Aged dark riveted 4-in-1 steel chainmail for armpit & groin/upper-thigh gussets.

Outputs: SourceAssets/ArcaneTemplarSet20261202/Textures/AT_<Mat>_{BaseColor,NormalGL,ORM}.png
ORM = (R: AO, G: Roughness, B: Metallic). NormalGL = OpenGL (+Y up); flip green channel in UE5.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

P = Path(__file__).resolve().parents[2]
ROOT = P / "SourceAssets/ArcaneTemplarSet20261202"
TEX_DIR = ROOT / "Textures"
REV_DIR = ROOT / "Review"
TEX_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)


def tile_noise(shape, freq_x, freq_y, seed, octaves=1, persistence=0.5):
    rng = np.random.default_rng(seed)
    h, w = shape
    acc = np.zeros((h, w), dtype=np.float32)
    amp, norm = 1.0, 0.0
    fy = np.fft.fftfreq(h) * h
    fx = np.fft.rfftfreq(w) * w
    gx, gy = np.meshgrid(fx, fy)
    for o in range(octaves):
        sx, sy = freq_x * (2 ** o), freq_y * (2 ** o)
        phase = rng.uniform(0, 2 * np.pi, size=(h, w // 2 + 1))
        r2 = (gx / max(sx, 1e-3)) ** 2 + (gy / max(sy, 1e-3)) ** 2
        mag = np.exp(-0.5 * r2) * np.clip(r2 * 1.8, 0.0, 1.0)
        layer = np.fft.irfft2(mag * (np.cos(phase) + 1j * np.sin(phase)), s=(h, w)).astype(np.float32)
        acc += amp * (layer / (float(layer.std()) + 1e-8))
        norm += amp
        amp *= persistence
    return acc / max(norm, 1e-8)


def tile_voronoi(shape, n_cells, seed):
    rng = np.random.default_rng(seed)
    h, w = shape
    cx = (np.arange(n_cells)[None, :] + rng.uniform(0.16, 0.84, (n_cells, n_cells))) / n_cells
    cy = (np.arange(n_cells)[:, None] + rng.uniform(0.16, 0.84, (n_cells, n_cells))) / n_cells
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xx / w, yy / h
    ix0 = np.floor(u * n_cells).astype(np.int32)
    iy0 = np.floor(v * n_cells).astype(np.int32)
    d1 = np.full(shape, 99.0, dtype=np.float32)
    d2 = np.full(shape, 99.0, dtype=np.float32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ix = (ix0 + ox) % n_cells
            iy = (iy0 + oy) % n_cells
            du = ((u - cx[iy, ix] + 0.5) % 1.0) - 0.5
            dv = ((v - cy[iy, ix] + 0.5) % 1.0) - 0.5
            dist = np.sqrt(du * du + dv * dv) * n_cells
            b1 = dist < d1
            d2 = np.where(b1, d1, np.minimum(d2, dist))
            d1 = np.where(b1, dist, d1)
    cup = np.clip(d1 * d1 * 1.15, 0.0, 1.0)
    ridge = np.exp(-(((d2 - d1) / 0.14) ** 2))
    return cup.astype(np.float32), ridge.astype(np.float32)


def height_to_normal(height, strength=4.0, wrap=True):
    h = height.astype(np.float32)
    if wrap:
        dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
        dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    else:
        dx = np.gradient(h, axis=1)
        dy = np.gradient(h, axis=0)
    nx = -dx * strength
    ny = dy * strength  # OpenGL +Y up
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    return np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)


def add_scratches(shape, n_lines, seed, width_range=(1, 2), len_range=(30, 140), amp=1.0):
    h, w = shape
    rng = np.random.default_rng(seed)
    im = Image.new("F", (w, h), 0.0)
    draw = ImageDraw.Draw(im)
    for _ in range(n_lines):
        x0 = rng.uniform(0, w)
        y0 = rng.uniform(0, h)
        ang = rng.uniform(0, 2 * np.pi)
        ln = rng.uniform(*len_range)
        bend = rng.uniform(-0.22, 0.22)
        pts = []
        for s in np.linspace(0.0, 1.0, 7):
            a = ang + bend * (s - 0.5)
            pts.append((x0 + np.cos(a) * ln * s, y0 + np.sin(a) * ln * s))
        wd = int(rng.integers(width_range[0], width_range[1] + 1))
        val = float(rng.uniform(0.45, 1.0) * amp)
        for ox in (-w, 0, w):
            for oy in (-h, 0, h):
                shifted = [(px + ox, py + oy) for px, py in pts]
                if any(-10 <= px <= w + 10 and -10 <= py <= h + 10 for px, py in shifted):
                    draw.line(shifted, fill=val, width=wd)
    return np.asarray(im, dtype=np.float32)


def save_set(name, base_rgb, normal_gl, ao, rough, metal):
    def to_u8(arr):
        return np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(to_u8(base_rgb), "RGB").save(TEX_DIR / f"{name}_BaseColor.png")
    Image.fromarray(to_u8(normal_gl), "RGB").save(TEX_DIR / f"{name}_NormalGL.png")
    orm = np.stack([np.clip(ao, 0.0, 1.0), np.clip(rough, 0.0, 1.0), np.clip(metal, 0.0, 1.0)], axis=-1)
    Image.fromarray(to_u8(orm), "RGB").save(TEX_DIR / f"{name}_ORM.png")
    print(f"  BAKED {name:18s} {base_rgb.shape[1]}x{base_rgb.shape[0]}  "
          f"meanRGB=({base_rgb[...,0].mean():.3f},{base_rgb[...,1].mean():.3f},{base_rgb[...,2].mean():.3f})  "
          f"rough={rough.mean():.3f} metal={metal.mean():.3f}", flush=True)


def draw_brocade_strip(h_px, w_px, tile_x=8, vertical=False):
    """Draw razor-sharp V3 antique-gold interlaced Gothic diamond & geometric chevron brocade pattern.
    Returns (gold_mask [0..1], detail_relief [0..1]) in (h_px, w_px)."""
    if vertical:
        m, r = draw_brocade_strip(w_px, h_px, tile_x=tile_x, vertical=False)
        return m.T, r.T
    yy, xx = np.mgrid[0:h_px, 0:w_px].astype(np.float32)
    u = (xx / w_px) * tile_x  # repeats tile_x times horizontally
    v = yy / max(h_px - 1, 1)  # 0..1 across border width

    # Outer & inner crisp double gold piping rails
    rail = (
        np.exp(-(((v - 0.065) / 0.022) ** 2))
        + np.exp(-(((v - 0.145) / 0.016) ** 2)) * 0.85
        + np.exp(-(((v - 0.855) / 0.016) ** 2)) * 0.85
        + np.exp(-(((v - 0.935) / 0.022) ** 2))
    )

    # Central band v in [0.18, 0.82]: crisp interlaced Gothic diamond + chevron knotwork!
    vc = (v - 0.50) / 0.30  # -1..+1 inside central embroidery band
    in_band = (np.abs(vc) < 1.04).astype(np.float32)
    uf = (u % 1.0) * 2.0 - 1.0  # -1..+1 per repeat
    uf2 = ((u + 0.5) % 1.0) * 2.0 - 1.0

    # Primary diagonal diamond lattice (crisp double-line knot)
    d1 = np.abs(np.abs(uf) + np.abs(vc) - 0.92)
    d2 = np.abs(np.abs(uf2) + np.abs(vc) - 0.92)
    d_inner = np.abs(np.abs(uf) + np.abs(vc) - 0.46)
    d_inner2 = np.abs(np.abs(uf2) + np.abs(vc) - 0.46)

    # Interlace wave modulation so over/under crossings read like woven gold filigree!
    knot = (
        np.exp(-((d1 / 0.082) ** 2))
        + np.exp(-((d2 / 0.082) ** 2))
        + 0.82 * np.exp(-((d_inner / 0.065) ** 2))
        + 0.72 * np.exp(-((d_inner2 / 0.058) ** 2))
    ) * in_band

    # Tiny center geometric studs inside each diamond
    stud = (
        np.exp(-((uf * uf + vc * vc) / 0.016))
        + np.exp(-((uf2 * uf2 + vc * vc) / 0.016))
    ) * in_band * 0.95

    # Fine herringbone stitch dots along the embroidery threads
    stitch = 0.82 + 0.18 * np.sin((xx + yy) * 0.95) * np.sin((xx - yy) * 0.95)

    mask = np.clip(np.maximum.reduce([rail, knot, stud]), 0.0, 1.0)
    relief = np.clip(mask * stitch, 0.0, 1.0)
    return mask.astype(np.float32), relief.astype(np.float32)


def bake_platinum_steel():
    sz = 2048
    n_macro = tile_noise((sz, sz), 6, 6, 101, octaves=3)
    n_temper = tile_noise((sz, sz), 16, 16, 108, octaves=3)
    n_med = tile_noise((sz, sz), 54, 54, 102, octaves=2)
    n_fine = tile_noise((sz, sz), 164, 164, 103, octaves=2)
    cup, ridge = tile_voronoi((sz, sz), 42, 104)
    pits = np.clip(-tile_noise((sz, sz), 72, 72, 105, octaves=2) - 1.62, 0.0, 1.35) * 0.42

    sc_hero = gaussian_filter(add_scratches((sz, sz), 26, 106, (1, 2), (42, 140), 0.85), 0.65, mode="wrap")
    sc_fine = gaussian_filter(add_scratches((sz, sz), 340, 107, (1, 1), (12, 48), 0.44), 0.45, mode="wrap")
    sc_tot = np.clip(sc_hero * 0.62 + sc_fine * 0.38, 0.0, 1.0)

    # Museum-forged isotropic medieval pewter-silver steel (v24.3 harmonized 1:1 with acclaimed AT_HelmetSteel!):
    # Silky fine forged micro-grain, ZERO cloudy galvanized blotches, ZERO brushed-aluminum banding, ZERO sun blowout!
    base = np.zeros((sz, sz, 3), dtype=np.float32)
    base[..., 0] = 0.555
    base[..., 1] = 0.580
    base[..., 2] = 0.625
    tone = 1.0 + 0.011 * n_macro + 0.008 * n_temper + 0.009 * n_med + 0.010 * ridge - 0.10 * pits - 0.011 * cup
    base *= np.clip(tone, 0.80, 1.05)[..., None]
    base = base * (1.0 - 0.055 * sc_tot[..., None]) + np.array([0.86, 0.88, 0.93], dtype=np.float32) * (0.10 * sc_hero[..., None])
    base = np.clip(base, 0.30, 0.86)

    h = 0.50 + 0.0085 * (1.0 - cup) + 0.004 * n_med + 0.0045 * n_fine - 0.044 * pits - 0.038 * sc_hero - 0.016 * sc_fine
    nrm = height_to_normal(h, strength=1.35, wrap=True)
    ao = np.clip(1.0 - 0.15 * pits - 0.050 * sc_hero - 0.022 * cup, 0.76, 1.0)
    rough = np.clip(0.320 + 0.012 * n_macro + 0.008 * n_temper + 0.010 * n_med + 0.095 * pits + 0.010 * cup - 0.038 * sc_hero, 0.25, 0.42)
    metal = np.clip(0.910 - 0.070 * pits, 0.80, 0.93)
    save_set("AT_PlatinumSteel", base, nrm, ao, rough, metal)


def bake_blued_steel():
    sz = 1024
    n_macro = tile_noise((sz, sz), 6, 6, 201, octaves=3)
    n_brush = tile_noise((sz, sz), 16, 88, 202, octaves=2)
    n_fine = tile_noise((sz, sz), 72, 72, 205, octaves=2)
    pits = np.clip(-tile_noise((sz, sz), 44, 44, 203, octaves=2) - 1.62, 0.0, 1.3) * 0.42
    sc = gaussian_filter(add_scratches((sz, sz), 110, 204, (1, 1), (14, 62), 0.40), 0.48, mode="wrap")

    # V19 Authentic Tempered Gunmetal Slate-Steel (replaces cheap bright painted blue -> restrained dark tempered steel
    # with subtle cool slate-indigo undertone, high metallic luster & vertical forged satin grain!)
    base = np.zeros((sz, sz, 3), dtype=np.float32)
    base[..., 0] = 0.168
    base[..., 1] = 0.186
    base[..., 2] = 0.236
    tone = 1.0 + 0.032 * n_macro + 0.016 * n_brush - 0.14 * pits
    base *= np.clip(tone, 0.78, 1.08)[..., None]
    base = np.clip(base + np.array([0.46, 0.49, 0.55], dtype=np.float32) * (0.12 * sc[..., None]), 0.10, 0.65)

    h = 0.50 + 0.009 * n_brush + 0.006 * n_fine + 0.007 * n_macro - 0.058 * pits - 0.038 * sc
    nrm = height_to_normal(h, strength=2.40, wrap=True)
    ao = np.clip(0.92 - 0.18 * pits, 0.70, 1.0)
    rough = np.clip(0.295 + 0.028 * n_macro + 0.018 * n_brush + 0.12 * pits - 0.042 * sc, 0.23, 0.46)
    metal = np.clip(0.89 - 0.07 * pits, 0.78, 0.92)
    save_set("AT_BluedSteel", base, nrm, ao, rough, metal)


def bake_antique_gold():
    sz = 1024
    n_macro = tile_noise((sz, sz), 8, 8, 301, octaves=3)
    n_brush = tile_noise((sz, sz), 22, 92, 305, octaves=2)
    n_fine = tile_noise((sz, sz), 72, 72, 302, octaves=2)
    cup, ridge = tile_voronoi((sz, sz), 44, 303)
    tarnish = np.clip(-n_macro * 0.48 + cup * 0.62 - 0.24, 0.0, 1.0)
    sc = gaussian_filter(add_scratches((sz, sz), 140, 304, (1, 1), (12, 52), 0.42), 0.45, mode="wrap")

    # V19 Dignified Weathered Champagne Cathedral Brass-Gold (harmonized with AT_HelmetCrownGold — refined muted pale-warm
    # brushed antique brass with dark patina micro-depth, ZERO cheap bright-yellow sticker glare!)
    hi_gold = np.array([0.585, 0.495, 0.295], dtype=np.float32)
    lo_gold = np.array([0.235, 0.190, 0.102], dtype=np.float32)
    base = hi_gold * (1.0 - 0.50 * tarnish[..., None]) + lo_gold * (0.50 * tarnish[..., None])
    base = np.clip(base * (1.0 + 0.038 * ridge[..., None] + 0.016 * n_brush[..., None] + 0.055 * sc[..., None]), 0.13, 0.72)

    h = 0.50 + 0.032 * (1.0 - cup) + 0.008 * n_brush + 0.008 * n_fine - 0.042 * sc
    nrm = height_to_normal(h, strength=2.6, wrap=True)
    ao = np.clip(1.0 - 0.34 * tarnish, 0.55, 1.0)
    rough = np.clip(0.375 + 0.11 * tarnish + 0.022 * n_fine + 0.012 * n_brush - 0.035 * sc, 0.31, 0.56)
    metal = np.clip(0.87 - 0.09 * tarnish, 0.74, 0.90)
    save_set("AT_AntiqueGold", base, nrm, ao, rough, metal)


def bake_robe_velvet_fields(sz, seed):
    """Shared Raven-Obsidian heavy wool-velvet material channels (ACES-calibrated so folds read richly in UE5!)."""
    n_mac = tile_noise((sz, sz), 8, 8, seed, octaves=3)
    n_pile = tile_noise((sz, sz), 120, 120, seed + 1, octaves=2)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    twill = 0.5 + 0.5 * np.sin((xx * 0.55 + yy * 0.55) * 2.0) * 0.45 + 0.25 * np.sin(xx * 0.9) * np.sin(yy * 0.9)
    # Deep Raven-Obsidian heavy wool-velvet with subtle aristocratic slate-teal velvet sheen so sculpted folds read clearly!
    base = np.zeros((sz, sz, 3), dtype=np.float32)
    base[..., 0] = 0.122
    base[..., 1] = 0.148
    base[..., 2] = 0.168
    base *= np.clip(1.0 + 0.12 * n_mac + 0.05 * n_pile + 0.05 * (twill - 0.5), 0.76, 1.24)[..., None]
    h = 0.50 + 0.022 * twill + 0.018 * n_pile + 0.012 * n_mac
    ao = np.clip(0.93 - 0.06 * (1.0 - twill) + 0.04 * n_mac, 0.80, 1.0)
    rough = np.clip(0.78 + 0.04 * n_mac + 0.025 * n_pile, 0.70, 0.88)
    metal = np.full((sz, sz), 0.02, dtype=np.float32)
    return base, h, ao, rough, metal


def bake_claret_silk_fields(sz, seed):
    """Shared Deep Claret / Crimson-Burgundy woven silk inner lining channels."""
    n_mac = tile_noise((sz, sz), 7, 7, seed, octaves=3)
    n_fine = tile_noise((sz, sz), 96, 96, seed + 1, octaves=2)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    twill = 0.5 + 0.5 * np.sin((xx * 0.65 - yy * 0.65) * 1.8)
    # Rich dark crimson-claret silk (ACES-calibrated so inner lining gleams distinctly burgundy!)
    base = np.zeros((sz, sz, 3), dtype=np.float32)
    base[..., 0] = 0.420
    base[..., 1] = 0.075
    base[..., 2] = 0.125
    base *= np.clip(1.0 + 0.14 * n_mac + 0.05 * (twill - 0.5), 0.76, 1.24)[..., None]
    h = 0.50 + 0.015 * twill + 0.012 * n_fine + 0.010 * n_mac
    ao = np.clip(0.95 - 0.05 * (1.0 - twill), 0.82, 1.0)
    rough = np.clip(0.54 + 0.05 * n_mac + 0.03 * n_fine, 0.44, 0.66)
    metal = np.full((sz, sz), 0.03, dtype=np.float32)
    return base, h, ao, rough, metal


def bake_robe_velvet():
    sz = 1024
    base, h, ao, rough, metal = bake_robe_velvet_fields(sz, 401)
    save_set("AT_RobeVelvet", base, height_to_normal(h, 4.0, True), ao, rough, metal)


def bake_claret_silk():
    sz = 1024
    base, h, ao, rough, metal = bake_claret_silk_fields(sz, 501)
    save_set("AT_ClaretSilk", base, height_to_normal(h, 3.0, True), ao, rough, metal)


def bake_gold_brocade():
    sz = 1024
    base, h, ao, rough, metal = bake_robe_velvet_fields(sz, 601)
    # Tile seamless gold brocade strip horizontally across U; V in [0..1] is border width!
    mask, relief = draw_brocade_strip(sz, sz, tile_x=4, vertical=False)
    n_var = tile_noise((sz, sz), 16, 16, 605, octaves=2)
    gold_rgb = np.array([0.72, 0.59, 0.31], dtype=np.float32) * np.clip(1.0 + 0.08 * n_var, 0.85, 1.10)[..., None]
    base = base * (1.0 - mask[..., None]) + gold_rgb * mask[..., None]
    h = h + 0.14 * relief
    ao = np.clip(ao * (1.0 - 0.15 * np.clip(mask - relief, 0.0, 1.0)), 0.68, 1.0)
    rough = rough * (1.0 - mask) + np.clip(0.36 + 0.06 * n_var, 0.28, 0.48) * mask
    metal = metal * (1.0 - mask) + 0.80 * mask
    save_set("AT_GoldBrocade", base, height_to_normal(h, 7.0, True), ao, rough, metal)


def bake_robe_skirt_atlas():
    """Dedicated 2048x2048 UV atlas for the unified Chaos Cloth RobeSkirt section!
      Left Half  (X in [0, 1024), U in [0.0, 0.5]):
        Outer Raven-Obsidian velvet panel (u_loc in [0,1] from front-split -> side -> back-split;
        v_loc in [0,1] from waist -> bottom hem) with razor-sharp antique-gold geometric brocade borders
        along BOTH front-split edge (u_loc=0..0.095), back-split edge (u_loc=0.915..1.0), AND bottom hem (v_loc=0.875..1.0)!
      Right Half (X in [1024, 2048), U in [0.5, 1.0]):
        Inner Deep Claret silk lining + subtle dark turned-hem trim right at v_loc=0.98..1.0!
    """
    sz = 2048
    half = sz // 2
    base = np.zeros((sz, sz, 3), dtype=np.float32)
    h = np.full((sz, sz), 0.5, dtype=np.float32)
    ao = np.ones((sz, sz), dtype=np.float32)
    rough = np.full((sz, sz), 0.85, dtype=np.float32)
    metal = np.full((sz, sz), 0.02, dtype=np.float32)

    # Outer half (2048 tall x 1024 wide -> tile velvet seamlessly)
    v_b, v_h, v_ao, v_r, v_m = bake_robe_velvet_fields(sz, 701)
    base[:, :half] = v_b[:, :half]
    h[:, :half] = v_h[:, :half]
    ao[:, :half] = v_ao[:, :half]
    rough[:, :half] = v_r[:, :half]
    metal[:, :half] = v_m[:, :half]

    # Inner half (2048 tall x 1024 wide -> deep claret silk!)
    c_b, c_h, c_ao, c_r, c_m = bake_claret_silk_fields(sz, 711)
    base[:, half:] = c_b[:, :half]
    h[:, half:] = c_h[:, :half]
    ao[:, half:] = c_ao[:, :half]
    rough[:, half:] = c_r[:, :half]
    metal[:, half:] = c_m[:, :half]

    # Compose crisp antique-gold geometric brocade borders on Outer Half (X in [0..half-1], Y in [0..sz-1]):
    # Note: in UE5/PIL image coords, Y=0 is V=0 (waist top), Y=sz-1 is V=1 (bottom hem)!
    bord_mask = np.zeros((sz, half), dtype=np.float32)
    bord_rel = np.zeros((sz, half), dtype=np.float32)

    # 1) Bottom hem wide gold geometric brocade band (bottom 12% of skirt height = 246 px!)
    hem_h = 246
    hm, hr = draw_brocade_strip(hem_h, half, tile_x=5, vertical=False)
    bord_mask[sz - hem_h:, :] = np.maximum(bord_mask[sz - hem_h:, :], hm)
    bord_rel[sz - hem_h:, :] = np.maximum(bord_rel[sz - hem_h:, :], hr)

    # 2) Front-split vertical gold brocade border (left 104 px of outer panel: u_loc in [0, 0.102])
    front_w = 104
    fm, fr = draw_brocade_strip(sz, front_w, tile_x=14, vertical=True)
    bord_mask[:, :front_w] = np.maximum(bord_mask[:, :front_w], fm)
    bord_rel[:, :front_w] = np.maximum(bord_rel[:, :front_w], fr)

    # 3) Back-split vertical refined gold piping trim ONLY along the open lower rear split (v_loc >= 0.26 -> exact V3 Back!)
    split_y0 = int(sz * 0.26)
    back_w = 34
    bm, br = draw_brocade_strip(sz - split_y0, back_w, tile_x=16, vertical=True)
    # Taper smoothly to a clean pointed apex right at split_y0
    taper_v = np.clip(np.arange(sz - split_y0, dtype=np.float32) / 56.0, 0.0, 1.0)[:, None]
    bord_mask[split_y0:, half - back_w:] = np.maximum(bord_mask[split_y0:, half - back_w:], bm * 0.92 * taper_v)
    bord_rel[split_y0:, half - back_w:] = np.maximum(bord_rel[split_y0:, half - back_w:], br * 0.92 * taper_v)

    # Apply antique gold embroidery threads onto outer half!
    n_var = tile_noise((sz, half), 12, 12, 725, octaves=2)
    gold_rgb = np.array([0.78, 0.64, 0.34], dtype=np.float32) * np.clip(1.0 + 0.09 * n_var, 0.85, 1.12)[..., None]
    base[:, :half] = base[:, :half] * (1.0 - bord_mask[..., None]) + gold_rgb * bord_mask[..., None]
    h[:, :half] += 0.14 * bord_rel
    ao[:, :half] = np.clip(ao[:, :half] * (1.0 - 0.16 * np.clip(bord_mask - bord_rel, 0.0, 1.0)), 0.66, 1.0)
    rough[:, :half] = rough[:, :half] * (1.0 - bord_mask) + np.clip(0.36 + 0.06 * n_var, 0.28, 0.48) * bord_mask
    metal[:, :half] = metal[:, :half] * (1.0 - bord_mask) + 0.80 * bord_mask

    # Subtle dark hem piping along very bottom of Inner Claret lining (bottom 24 px) for clean turned-hem seam
    base[sz - 24:, half:] = base[sz - 24:, half:] * 0.35 + np.array([0.07, 0.09, 0.10], dtype=np.float32) * 0.65

    # Compute normal separately on left & right halves so the U=0.5 split has ZERO bleed!
    nrm = np.empty((sz, sz, 3), dtype=np.float32)
    nrm[:, :half] = height_to_normal(h[:, :half], strength=6.5, wrap=False)
    nrm[:, half:] = height_to_normal(h[:, half:], strength=3.0, wrap=False)
    save_set("AT_RobeSkirt", base, nrm, ao, rough, metal)


def bake_quilted_sleeve():
    """Charcoal-ebony diamond-quilted padded arcane fabric with crisp antique-gold double-stitching along seams!"""
    sz = 2048
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    reps = 10.0  # 10 diamonds per tile -> ~2.6 cm crisp medieval quilting
    u = (xx / sz) * reps
    v = (yy / sz) * reps
    # Rotated diamond coordinates
    d1 = np.abs(((u + v) % 1.0) - 0.5) * 2.0  # 0 at seam, 1 at center
    d2 = np.abs(((u - v) % 1.0) - 0.5) * 2.0
    seam_dist = np.minimum(d1, d2)
    # Soft puffed diamond pillow height
    pillow = np.sqrt(np.clip(seam_dist, 0.0, 1.0)) ** 0.72
    seam_groove = np.exp(-((seam_dist / 0.075) ** 2))

    # Crisp antique-gold dashed stitching running right along each quilted seam (exact V3 detail!)
    dash1 = (np.sin((u - v) * 2.0 * np.pi * 12.0) > -0.15).astype(np.float32)
    dash2 = (np.sin((u + v) * 2.0 * np.pi * 12.0) > -0.15).astype(np.float32)
    st1 = np.exp(-((d1 / 0.030) ** 2)) * dash1
    st2 = np.exp(-((d2 / 0.030) ** 2)) * dash2
    gold_stitch = np.clip(np.maximum(st1, st2), 0.0, 1.0)

    n_mac = tile_noise((sz, sz), 10, 10, 801, octaves=3)
    n_weave = np.sin(xx * 0.7) * np.sin(yy * 0.7) * 0.5 + 0.5
    base = np.zeros((sz, sz, 3), dtype=np.float32)
    base[..., 0] = 0.092
    base[..., 1] = 0.098
    base[..., 2] = 0.112
    base *= np.clip(0.86 + 0.20 * pillow + 0.08 * n_mac + 0.04 * (n_weave - 0.5) - 0.25 * seam_groove, 0.45, 1.18)[..., None]
    gold_rgb = np.array([0.74, 0.60, 0.30], dtype=np.float32)
    base = base * (1.0 - gold_stitch[..., None]) + gold_rgb * gold_stitch[..., None]

    h = 0.40 + 0.24 * pillow - 0.10 * seam_groove + 0.018 * n_weave + 0.045 * gold_stitch
    nrm = height_to_normal(h, strength=8.5, wrap=True)
    ao = np.clip(0.55 + 0.45 * pillow - 0.16 * seam_groove, 0.38, 1.0)
    rough = np.clip(0.84 + 0.05 * n_mac - 0.04 * pillow, 0.74, 0.94) * (1.0 - gold_stitch) + 0.40 * gold_stitch
    metal = 0.02 * (1.0 - gold_stitch) + 0.72 * gold_stitch
    save_set("AT_QuiltedSleeve", base, nrm, ao, rough, metal)


def bake_ebony_leather():
    """Rich deep ebony-charcoal full-grain European calfskin (v24.2):
    Deep true-black leather tone (ZERO gray concrete blotches!) paired with crisp high-definition
    220-cell micro-pebble normal relief & oiled satin specular crowns so leather grain gleams cleanly
    in BOTH sunlight and dark interiors!"""
    sz = 2048
    n_mac = tile_noise((sz, sz), 5, 5, 901, octaves=2)
    n_crease = tile_noise((sz, sz), 16, 44, 902, octaves=2)
    n_fine = tile_noise((sz, sz), 130, 130, 906, octaves=2)
    cup_f, ridge_f = tile_voronoi((sz, sz), 220, 903)
    cup_m, ridge_m = tile_voronoi((sz, sz), 110, 907)
    pebble = 0.78 * (1.0 - cup_f) + 0.22 * (1.0 - cup_m)
    valley = 0.78 * ridge_f + 0.22 * ridge_m
    pores = np.clip(-tile_noise((sz, sz), 210, 210, 904, octaves=2) - 1.15, 0.0, 1.0) * 0.45
    sc = gaussian_filter(add_scratches((sz, sz), 180, 905, (1, 1), (10, 44), 0.36), 0.50, mode="wrap")

    # Rich obsidian-ebony luxury calfskin (v24.3: true deep black leather, ZERO gray concrete tint, crisp micro-pebble catchlights!)
    base = np.zeros((sz, sz, 3), dtype=np.float32)
    base[..., 0] = 0.092
    base[..., 1] = 0.086
    base[..., 2] = 0.085
    tone = 1.0 + 0.035 * n_mac + 0.15 * pebble - 0.25 * valley + 0.20 * sc
    base = np.clip(base * np.clip(tone, 0.55, 1.38)[..., None], 0.038, 0.18)

    # Crisp micro-pebble normal + fine natural hide creases so direct light reveals rich European calfskin grain!
    h = 0.50 + 0.056 * pebble - 0.028 * valley + 0.015 * n_crease + 0.010 * n_fine - 0.042 * pores - 0.028 * sc
    nrm = height_to_normal(h, strength=8.4, wrap=True)
    ao = np.clip(0.95 - 0.30 * valley - 0.12 * pores, 0.52, 1.0)
    # Supple oiled calfskin: burnished satin crowns (~0.38) vs matte grain valleys (~0.66)
    rough = np.clip(0.47 + 0.025 * n_mac + 0.17 * valley - 0.11 * pebble - 0.05 * sc, 0.35, 0.67)
    metal = np.full((sz, sz), 0.02, dtype=np.float32)
    save_set("AT_EbonyLeather", base, nrm, ao, rough, metal)


def bake_dark_maille():
    """Darkened riveted 4-in-1 steel chainmail for armpit & groin gussets."""
    sz = 1024
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    nx, ny = 22.0, 26.0
    h_acc = np.zeros((sz, sz), dtype=np.float32)
    mask = np.zeros((sz, sz), dtype=np.float32)
    for row_off, col_off, tilt in ((0.0, 0.0, 0.35), (0.5, 0.5, -0.35)):
        u = ((xx / sz) * nx + col_off) % 1.0 - 0.5
        v = ((yy / sz) * ny + row_off) % 1.0 - 0.5
        r = np.sqrt((u * 1.15) ** 2 + (v * 1.28) ** 2)
        ring = np.exp(-(((r - 0.36) / 0.095) ** 2))
        crown = ring * (0.65 + 0.35 * np.clip(0.5 + tilt * u * 2.2, 0.0, 1.0))
        h_acc = np.maximum(h_acc, crown)
        mask = np.maximum(mask, (ring > 0.25).astype(np.float32))
    n_var = tile_noise((sz, sz), 12, 12, 1001, octaves=2)
    base = np.zeros((sz, sz, 3), dtype=np.float32)
    base[..., 0] = 0.055 + 0.26 * h_acc
    base[..., 1] = 0.058 + 0.275 * h_acc
    base[..., 2] = 0.065 + 0.305 * h_acc
    base = np.clip(base * np.clip(1.0 + 0.08 * n_var, 0.85, 1.15)[..., None], 0.03, 0.55)
    nrm = height_to_normal(h_acc, strength=11.0, wrap=True)
    ao = np.clip(0.24 + 0.76 * h_acc, 0.22, 1.0)
    rough = np.clip(0.68 - 0.32 * h_acc + 0.04 * n_var, 0.28, 0.78)
    metal = np.clip(0.18 + 0.76 * h_acc, 0.15, 0.94)
    save_set("AT_DarkMaille", base, nrm, ao, rough, metal)


def bake_helmet_steel():
    """Dedicated 2K Hero Close-Up Forged Knight Steel for Sovereign Cathedral-Crest Close-Helm (exact V3 Top-Left!).
    Ultra-fine isotropic museum-forged pewter-silver micro-grain, delicate hairline scratches, ZERO horizontal zebra streaks."""
    sz = 2048
    n_macro = tile_noise((sz, sz), 6, 6, 1101, octaves=3)
    n_temper = tile_noise((sz, sz), 16, 16, 1102, octaves=3)
    n_med = tile_noise((sz, sz), 54, 54, 1103, octaves=2)
    n_fine = tile_noise((sz, sz), 164, 164, 1104, octaves=2)
    cup, ridge = tile_voronoi((sz, sz), 46, 1105)
    pits = np.clip(-tile_noise((sz, sz), 78, 78, 1106, octaves=2) - 1.65, 0.0, 1.3) * 0.38

    sc_hero = gaussian_filter(add_scratches((sz, sz), 18, 1107, (1, 1), (32, 115), 0.72), 0.60, mode="wrap")
    sc_fine = gaussian_filter(add_scratches((sz, sz), 260, 1108, (1, 1), (10, 38), 0.36), 0.45, mode="wrap")
    sc_tot = np.clip(sc_hero * 0.60 + sc_fine * 0.40, 0.0, 1.0)

    # Noble museum-forged dark-fantasy satin knight pewter-silver (silky, refined, ZERO horizontal banding, ZERO smoky spots!)
    base = np.zeros((sz, sz, 3), dtype=np.float32)
    base[..., 0] = 0.618
    base[..., 1] = 0.640
    base[..., 2] = 0.678
    tone = 1.0 + 0.012 * n_macro + 0.009 * n_temper + 0.010 * n_med + 0.011 * ridge - 0.11 * pits - 0.012 * cup
    base *= np.clip(tone, 0.82, 1.05)[..., None]
    base = base * (1.0 - 0.055 * sc_tot[..., None]) + np.array([0.86, 0.88, 0.93], dtype=np.float32) * (0.095 * sc_hero[..., None])
    base = np.clip(base, 0.34, 0.88)

    h = (
        0.50
        + 0.008 * (1.0 - cup)
        + 0.004 * n_med
        + 0.0045 * n_fine
        - 0.042 * pits
        - 0.036 * sc_hero
        - 0.015 * sc_fine
    )
    nrm = height_to_normal(h, strength=1.22, wrap=True)
    ao = np.clip(1.0 - 0.14 * pits - 0.045 * sc_hero - 0.020 * cup, 0.78, 1.0)
    rough = np.clip(0.336 + 0.012 * n_macro + 0.008 * n_temper + 0.010 * n_med + 0.09 * pits + 0.010 * cup - 0.035 * sc_hero, 0.28, 0.43)
    metal = np.clip(0.905 - 0.07 * pits, 0.80, 0.92)
    save_set("AT_HelmetSteel", base, nrm, ao, rough, metal)


def bake_helmet_crown_gold():
    """Dedicated 1K Luminous Royal Antique Champagne-Gold with Crisp Chased Gothic Filigree & Beaded Brow Gallery!
    Calibrated to match V3 Top-Left Macro: gleaming pale antique royal gold (meanRGB~0.58/0.46/0.24, rough~0.34, metal~0.88)
    with dark oxidized recess accents ONLY inside finely carved filigree troughs (ZERO muddy brown slab!)."""
    sz = 1024
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    u = xx / sz          # 0..1 periodic around brow
    v = 1.0 - (yy / sz)  # 0=bottom brow rim, 1=top spire tips (OpenGL UV v=0 at bottom!)

    # 1. Crisp double lower brow gallery rails + fine gold micro-beading
    n_beads = 56.0
    bu = ((u * n_beads) % 1.0) - 0.5
    b_lo = np.exp(-((bu / 0.30) ** 2 + ((v - 0.065) / 0.024) ** 2))
    b_mid = np.exp(-((bu / 0.30) ** 2 + ((v - 0.205) / 0.022) ** 2))
    rail_lo = np.exp(-(((v - 0.018) / 0.016) ** 2)) + 0.92 * np.exp(-(((v - 0.115) / 0.014) ** 2))
    rail_mid = 0.96 * np.exp(-(((v - 0.255) / 0.016) ** 2))

    # 2. Delicate chased Gothic quatrefoil & acanthus vine filigree across lower band & spires!
    n_rep = 14.0
    uf = ((u * n_rep) % 1.0) * 2.0 - 1.0
    uf2 = (((u * n_rep) + 0.5) % 1.0) * 2.0 - 1.0
    vc1 = (v - 0.160) / 0.042
    in_b1 = np.clip(1.0 - np.maximum(0.0, np.abs(vc1) - 0.95) * 8.0, 0.0, 1.0)
    d_ch1 = np.abs(np.abs(uf) + np.abs(vc1) - 0.82)
    d_ch2 = np.abs(np.abs(uf2) + np.abs(vc1) - 0.82)
    band1 = (np.exp(-((d_ch1 / 0.18) ** 2)) + np.exp(-((d_ch2 / 0.18) ** 2))) * in_b1

    # Luminous Gothic pointed-arch filigree scrollwork on spire bodies (v in [0.26, 0.88])
    vc2 = (v - 0.52) / 0.24
    in_b2 = np.clip(1.0 - np.maximum(0.0, np.abs(vc2) - 1.08) * 5.0, 0.0, 1.0)
    ogee1 = np.abs(vc2 - (0.76 * (np.maximum(0.0, np.cos(uf * np.pi * 0.5)) ** 1.35) - 0.24))
    ogee2 = np.abs(vc2 - (0.76 * (np.maximum(0.0, np.cos(uf2 * np.pi * 0.5)) ** 1.35) - 0.24))
    quat = np.abs(np.abs(uf) * 0.84 + np.abs(vc2 + 0.08) - 0.58)
    boss = np.exp(-((uf * uf * 4.2 + (vc2 + 0.06) ** 2 * 3.4) / 0.20))
    scroll = np.maximum.reduce([
        np.exp(-((ogee1 / 0.15) ** 2)),
        np.exp(-((ogee2 / 0.15) ** 2)),
        0.92 * np.exp(-((quat / 0.14) ** 2)),
        0.98 * boss,
    ]) * in_b2

    # 3. Gleaming burnished gold spire tips & upper molding (keeps tips bright royal gold, never muddy!)
    tip_glow = np.clip((v - 0.60) / 0.28, 0.0, 1.0) * (0.78 + 0.22 * np.cos(u * n_rep * 2.0 * np.pi))

    relief = np.clip(np.maximum.reduce([b_lo, b_mid, rail_lo, rail_mid, band1 * 0.94, scroll * 0.98, tip_glow]), 0.0, 1.0)
    trough = np.clip(1.0 - relief, 0.0, 1.0) ** 1.85

    n_macro = tile_noise((sz, sz), 8, 8, 1201, octaves=3)
    n_fine = tile_noise((sz, sz), 88, 88, 1202, octaves=2)
    cup, ridge = tile_voronoi((sz, sz), 48, 1203)
    sc = gaussian_filter(add_scratches((sz, sz), 70, 1204, (1, 1), (10, 38), 0.35), 0.45, mode="wrap")

    # V3 Dignified Weathered Antique Cathedral Brass-Gold (authentic aristocratic antique tone, ZERO flashy chrome-yellow!)
    hi_gold = np.array([0.66, 0.55, 0.32], dtype=np.float32)
    mid_gold = np.array([0.52, 0.42, 0.23], dtype=np.float32)
    patina = np.array([0.23, 0.18, 0.09], dtype=np.float32)

    base = mid_gold * (1.0 - 0.62 * trough[..., None]) + patina * (0.62 * trough[..., None])
    base = base * (1.0 - 0.44 * relief[..., None]) + hi_gold * (0.44 * relief[..., None])
    base = np.clip(base * (1.0 + 0.028 * n_macro[..., None] + 0.030 * ridge[..., None] + 0.042 * sc[..., None]), 0.14, 0.78)

    h = 0.36 + 0.48 * relief + 0.018 * (1.0 - cup) + 0.006 * n_fine - 0.025 * sc
    nrm = height_to_normal(h, strength=4.4, wrap=True)
    ao = np.clip(1.0 - 0.48 * trough - 0.05 * cup, 0.46, 1.0)
    rough = np.clip(0.36 + 0.22 * trough + 0.022 * n_macro - 0.025 * sc, 0.31, 0.60)
    metal = np.clip(0.86 - 0.16 * trough, 0.68, 0.90)
    save_set("AT_HelmetCrownGold", base, nrm, ao, rough, metal)


def write_review_sheet():
    names = [
        "AT_PlatinumSteel", "AT_BluedSteel", "AT_AntiqueGold", "AT_HelmetSteel", "AT_HelmetCrownGold", "AT_RobeSkirt",
        "AT_GoldBrocade", "AT_RobeVelvet", "AT_ClaretSilk", "AT_QuiltedSleeve", "AT_EbonyLeather", "AT_DarkMaille",
    ]
    tw, th = 320, 320
    pad = 12
    cols, rows = 6, 2
    canvas = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + 22) + (rows + 1) * pad), (24, 26, 30))
    draw = ImageDraw.Draw(canvas)
    for i, nm in enumerate(names):
        im = Image.open(TEX_DIR / f"{nm}_BaseColor.png").convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        c, r = i % cols, i // cols
        x = pad + c * (tw + pad)
        y = pad + r * (th + 22 + pad)
        canvas.paste(im, (x, y + 22))
        draw.text((x + 6, y + 4), nm, fill=(235, 222, 185))
    out = REV_DIR / "AT_Textures_Review.png"
    canvas.save(out)
    print(f"REVIEW_SHEET: {out}", flush=True)


def main():
    print("Baking 12 Sovereign Arcane-Templar PBR texture sets...", flush=True)
    bake_platinum_steel()
    bake_blued_steel()
    bake_antique_gold()
    bake_helmet_steel()
    bake_helmet_crown_gold()
    bake_robe_velvet()
    bake_claret_silk()
    bake_gold_brocade()
    bake_robe_skirt_atlas()
    bake_quilted_sleeve()
    bake_ebony_leather()
    bake_dark_maille()
    write_review_sheet()
    print("ALL 12 AT TEXTURE SETS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
