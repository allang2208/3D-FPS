"""Generate 6 museum-grade battle-worn 2048x2048 tileable PBR texture sets for Knight Heavy Plate Armor:
  1. KP_Steel    - Hand-forged tempered battle-worn dark gunmetal spring steel:
                   planishing hammer dimples, fine whetstone brushing, 3-tier combat scratches
                   (curved hero sword slashes with V-gouge + displaced burr lip + raw steel glint,
                    clustered skirmish scuffs, 700 fine hairline polish scratches),
                   and disciplined oil-quenched charcoal/warm-umber aged patina in forge pits.
  2. KP_Brass    - Heavily antiqued burnished bronze/brass trim & rivets with deep oxidized patina
                   pockets, fine nicks/scratches, and warm rubbed specular highlights.
  3. KP_Gambeson - Deep charcoal-slate diamond-quilted linen arming doublet with subtle battlefield
                   dust on pillow crowns, darkened oil grime in stitched seams, and frayed slub weave.
  4. KP_Leather  - Seasoned walnut-chestnut saddle leather with pebbled grain, flex crease wrinkles,
                   pale tan wear scuffs, micro-scratches, and darkened hand-oiled crease patina.
  5. KP_Maille   - Aged oil-blackened riveted 4-in-1 European steel chainmail with burnished ring
                   crowns and dark soot/iron-oxide aged recesses.
  6. KP_Oxblood  - Weathered heavy woven dark oxblood wool piping trim.

Outputs to: SourceAssets/KnightPlateSet20261201/Textures/KP_<Mat>_{BaseColor,NormalGL,ORM}.png
ORM = (R: AO, G: Roughness, B: Metallic). NormalGL = OpenGL (+Y up); flip green channel on UE5 import.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

P = Path(__file__).resolve().parents[2]
ROOT = P / "SourceAssets/KnightPlateSet20261201"
TEX_DIR = ROOT / "Textures"
REV_DIR = ROOT / "Review"
TEX_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

SIZE = 2048


def tile_noise(shape, freq_x, freq_y, seed, octaves=1, persistence=0.5):
    """Exact seamless periodic gradient noise via FFT spectral synthesis."""
    rng = np.random.default_rng(seed)
    h, w = shape
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    fy = np.fft.fftfreq(h) * h
    fx = np.fft.rfftfreq(w) * w
    gx, gy = np.meshgrid(fx, fy)
    for o in range(octaves):
        sx = freq_x * (2 ** o)
        sy = freq_y * (2 ** o)
        phase = rng.uniform(0, 2 * np.pi, size=(h, w // 2 + 1))
        r2 = (gx / max(sx, 1e-3)) ** 2 + (gy / max(sy, 1e-3)) ** 2
        mag = np.exp(-0.5 * r2) * np.clip(r2 * 1.8, 0.0, 1.0)
        spec = mag * (np.cos(phase) + 1j * np.sin(phase))
        layer = np.fft.irfft2(spec, s=(h, w)).astype(np.float32)
        std = float(layer.std()) + 1e-8
        acc += amp * (layer / std)
        norm += amp
        amp *= persistence
    return acc / max(norm, 1e-8)


def tile_voronoi_dimples(shape, n_cells, seed):
    """Exact periodic Voronoi distance field simulating hand-forged armorer planishing hammer facets."""
    rng = np.random.default_rng(seed)
    h, w = shape
    # Jittered periodic grid of hammer strikes
    gx = n_cells
    gy = n_cells
    cx = (np.arange(gx)[None, :] + rng.uniform(0.15, 0.85, (gy, gx))) / gx
    cy = (np.arange(gy)[:, None] + rng.uniform(0.15, 0.85, (gy, gx))) / gy
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / w
    v = yy / h
    ix0 = np.floor(u * gx).astype(np.int32)
    iy0 = np.floor(v * gy).astype(np.int32)
    d1 = np.full(shape, 99.0, dtype=np.float32)
    d2 = np.full(shape, 99.0, dtype=np.float32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ix = (ix0 + ox) % gx
            iy = (iy0 + oy) % gy
            du = ((u - cx[iy, ix] + 0.5) % 1.0) - 0.5
            dv = ((v - cy[iy, ix] + 0.5) % 1.0) - 0.5
            dist = np.sqrt(du * du + dv * dv) * gx
            better1 = dist < d1
            d2 = np.where(better1, d1, np.minimum(d2, dist))
            d1 = np.where(better1, dist, d1)
    # Shallow concave planishing cup (smooth dome interior, crisp subtle hammer facet ridge!)
    cup = np.clip(d1 * d1 * 1.15, 0.0, 1.0)
    ridge = np.exp(-(((d2 - d1) / 0.14) ** 2))
    return cup.astype(np.float32), ridge.astype(np.float32)


def stamp_curved_scratch(buf_cut, buf_burr, buf_glint, x0, y0, ang, length, width, curve, depth, glint, rng):
    """Stamp ONE periodic curved combat scratch with V-gouge groove + asymmetric displaced metal burr lip!"""
    h, w = buf_cut.shape
    n_steps = max(24, int(length * 1.4))
    pad = int(width * 5 + 6)
    s_vals = np.linspace(-0.5, 0.5, n_steps, dtype=np.float32)
    ca, sa = np.cos(ang), np.sin(ang)
    # Subtle natural arc + slight organic wobble along blade travel
    wob = np.sin(s_vals * rng.uniform(5.0, 11.0) + rng.uniform(0, 6.28)) * (width * 0.25)
    local_x = s_vals * length
    local_y = curve * length * (s_vals * s_vals - 0.25) + wob
    px = (x0 + local_x * ca - local_y * sa) % w
    py = (y0 + local_x * sa + local_y * ca) % h
    # Bounding box in local periodic coordinates using fast vectorized stamp around each sample?
    # Even faster & cleaner: evaluate exact signed perpendicular distance on a compact rotated bbox!
    r_max = int(length * 0.58 + abs(curve) * length * 0.35 + pad)
    xs = np.arange(-r_max, r_max + 1, dtype=np.float32)
    ys = np.arange(-r_max, r_max + 1, dtype=np.float32)
    ly, lx = np.meshgrid(ys, xs, indexing="ij")
    along = lx * ca + ly * sa
    perp = -lx * sa + ly * ca
    # Curved centerline offset as function of along
    u = along / max(length, 1e-3)  # [-0.5, +0.5]
    c_off = curve * length * (u * u - 0.25) + np.sin(u * 9.0 + x0 * 0.03) * (width * 0.22)
    dp = perp - c_off
    # Taper ends smoothly + add organic blade chatter/skip along the stroke so scratches look 100% REAL (not vector needles!)
    end_env = np.clip(1.0 - (2.0 * u) ** 2, 0.0, 1.0) ** 0.70
    chatter = np.clip(
        0.72 + 0.28 * np.sin(u * rng.uniform(19.0, 38.0) + x0 * 0.11)
        + 0.20 * np.cos(u * rng.uniform(43.0, 75.0) + y0 * 0.17),
        0.15, 1.15,
    )
    w_eff = np.maximum(0.40, width * (0.42 + 0.58 * end_env))
    # Deep sharp V-groove center (dark occluded core!)
    groove = np.exp(-0.5 * (dp / w_eff) ** 2) * end_env * chatter * depth
    # Asymmetric displaced metallic burr lip pushed up beside the cut (catches bright metallic specular glint!)
    burr_side = 1.0 if (int(x0 + y0) % 2 == 0) else -1.0
    burr = np.exp(-0.5 * ((dp - burr_side * w_eff * 1.35) / (w_eff * 0.68)) ** 2) * end_env * chatter * (depth * 0.55)
    # Bright freshly sheared glint concentrated on the burr edge & micro-skid, NOT painting the whole trench solid white!
    shine = np.clip(burr * 1.45 + groove * 0.32, 0.0, 1.25) * glint

    mask = (groove > 0.004) | (burr > 0.004)
    if not np.any(mask):
        return
    iy, ix = np.where(mask)
    gy = (int(y0) + iy - r_max) % h
    gx = (int(x0) + ix - r_max) % w
    buf_cut[gy, gx] = np.maximum(buf_cut[gy, gx], groove[iy, ix])
    buf_burr[gy, gx] = np.maximum(buf_burr[gy, gx], burr[iy, ix])
    buf_glint[gy, gx] = np.maximum(buf_glint[gy, gx], shine[iy, ix])


def height_to_normal_gl(height, strength=2.0):
    """Convert seamless 2D height field to OpenGL tangent-space Normal map (+X right, +Y up)."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    out = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8)


def save_pbr(name, base_rgb, normal_gl, ao, rough, metal):
    Image.fromarray(np.clip(base_rgb, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / f"{name}_BaseColor.png")
    Image.fromarray(normal_gl, "RGB").save(TEX_DIR / f"{name}_NormalGL.png")
    orm = np.stack([
        np.clip(ao * 255.0 + 0.5, 0, 255),
        np.clip(rough * 255.0 + 0.5, 0, 255),
        np.clip(metal * 255.0 + 0.5, 0, 255),
    ], axis=-1).astype(np.uint8)
    Image.fromarray(orm, "RGB").save(TEX_DIR / f"{name}_ORM.png")
    print(
        f"GENERATED_TEX {name:11s}: BaseColor mean={base_rgb.mean((0,1)).round(1).tolist()} "
        f"rough=[{rough.min():.2f},{rough.mean():.3f},{rough.max():.2f}] metal={metal.mean():.3f}",
        flush=True,
    )


def gen_steel():
    """Battle-worn hand-forged tempered dark gunmetal plate steel:
    - Real planishing hammer dimples + fine whetstone directional grain (ZERO blurry camo clouds!)
    - 3-Tier combat scratches: 36 curved hero sword slashes (V-gouge + displaced burr + raw silver glint),
      28 clustered skirmish scuff bursts, and 680 fine hairline polish/maintenance scratches!
    - Disciplined aged oil-quenched charcoal & subtle warm-umber oxidation patina in hammer pits & pockets!
    """
    sh = (SIZE, SIZE)
    # 1. Forged metal foundation: subtle planished spring-steel ripples + fine whetstone polish grain (smooth, NOT cast-iron orange-peel!)
    cup_lg, _ = tile_voronoi_dimples(sh, 15, seed=101)
    cup_md, _ = tile_voronoi_dimples(sh, 29, seed=109)
    cup_sm, _ = tile_voronoi_dimples(sh, 53, seed=102)
    org_forge = tile_noise(sh, 18, 18, 111, octaves=2, persistence=0.45)
    hammer = 0.44 * cup_lg + 0.28 * cup_md + 0.08 * cup_sm + 0.20 * org_forge
    hammer = (hammer - hammer.mean()) / (hammer.std() + 1e-6)

    # Fine criss-crossed hand-burnishing whetstone grain
    brush_a = tile_noise(sh, 18, 175, 103, octaves=2, persistence=0.45)
    brush_b = tile_noise(sh, 165, 22, 104, octaves=2, persistence=0.45)
    fine_grain = 0.55 * brush_a + 0.45 * brush_b

    # Subtle broad smoky oil-quenched tempering clouds (disciplined, NO high-contrast dalmatian blotches!)
    patina_raw = tile_noise(sh, 5, 5, 105, octaves=2, persistence=0.50)
    patina_det = tile_noise(sh, 19, 19, 106, octaves=2, persistence=0.48)
    patina = np.clip((0.68 * patina_raw + 0.32 * patina_det - 0.10) * 0.65, 0.0, 1.0) ** 1.35

    # Deep forge scale micro-pits & subtle warm aged iron-oxide flecks nestled inside patina pockets
    pit_raw = -tile_noise(sh, 115, 115, 107, octaves=3, persistence=0.55)
    forge_pits = np.clip(pit_raw - 1.28, 0.0, 1.7)
    oxide_specks = np.clip((-tile_noise(sh, 72, 72, 108, octaves=2, persistence=0.55) - 1.18) * (0.45 + 0.95 * patina), 0.0, 1.0)

    # 2. 3-TIER AUTHENTIC BATTLE SCRATCHES (crisp real gouges, zero fat airbrushed needles!)
    rng = np.random.default_rng(119)
    cut_h = np.zeros(sh, dtype=np.float32)
    burr_h = np.zeros(sh, dtype=np.float32)
    glint_m = np.zeros(sh, dtype=np.float32)

    # Tier 1: 42 Hero Combat Blade Glances (razor-sharp curved gouges with dark cut core + gleaming burr lip!)
    for _ in range(42):
        x0, y0 = rng.uniform(0, SIZE, 2)
        ang = rng.choice([rng.uniform(0.18, 1.38), rng.uniform(1.76, 2.96)])
        length = rng.uniform(75.0, 240.0)
        width = rng.uniform(0.95, 1.85)
        curve = rng.uniform(-0.20, 0.20)
        depth = rng.uniform(0.75, 1.15)
        stamp_curved_scratch(cut_h, burr_h, glint_m, x0, y0, ang, length, width, curve, depth, glint=1.0, rng=rng)

    # Tier 2: 34 Clustered Skirmish Scuff Bursts (4-8 parallel abrasion scrapes per cluster)
    for _ in range(34):
        cx0, cy0 = rng.uniform(0, SIZE, 2)
        base_ang = rng.uniform(0, np.pi)
        n_s = int(rng.integers(4, 9))
        for _ in range(n_s):
            off_p = rng.uniform(-24.0, 24.0)
            off_a = rng.uniform(-28.0, 28.0)
            x0 = (cx0 + off_a * np.cos(base_ang) - off_p * np.sin(base_ang)) % SIZE
            y0 = (cy0 + off_a * np.sin(base_ang) + off_p * np.cos(base_ang)) % SIZE
            ang = base_ang + rng.uniform(-0.15, 0.15)
            length = rng.uniform(38.0, 125.0)
            width = rng.uniform(0.60, 1.15)
            curve = rng.uniform(-0.08, 0.08)
            depth = rng.uniform(0.35, 0.68)
            stamp_curved_scratch(cut_h, burr_h, glint_m, x0, y0, ang, length, width, curve, depth, glint=0.80, rng=rng)

    # Tier 3: 750 Fine Hairline Maintenance & Battle Micro-Scratches
    for _ in range(750):
        x0, y0 = rng.uniform(0, SIZE, 2)
        ang = rng.uniform(0, np.pi)
        length = rng.uniform(16.0, 78.0)
        width = rng.uniform(0.45, 0.78)
        curve = rng.uniform(-0.06, 0.06)
        depth = rng.uniform(0.16, 0.36)
        stamp_curved_scratch(cut_h, burr_h, glint_m, x0, y0, ang, length, width, curve, depth, glint=0.55, rng=rng)

    gouge_halo = np.clip(gaussian_filter(cut_h, sigma=1.8, mode="wrap") - cut_h * 0.65, 0.0, 1.0)

    # 3. High-definition forged steel NormalGL: silky hand-planished tempered plate with RAZOR-SHARP combat gouges & displaced burr crests!
    height = (
        0.036 * hammer
        + 0.016 * fine_grain
        - 0.22 * forge_pits
        - 0.08 * oxide_specks
        - 0.98 * cut_h
        + 0.72 * burr_h
    )
    normal = height_to_normal_gl(height, strength=1.70)

    # 4. BaseColor: cohesive dark tempered gunmetal + disciplined aged patina/iron-oxide flecks + DARK cut trench + GLEAMING thin burr lip!
    base_r = 104.0 + 9.0 * np.clip(0.5 + 0.18 * hammer + 0.10 * fine_grain, 0.0, 1.0)
    base_g = 108.0 + 9.5 * np.clip(0.5 + 0.18 * hammer + 0.10 * fine_grain, 0.0, 1.0)
    base_b = 115.0 + 10.0 * np.clip(0.5 + 0.18 * hammer + 0.10 * fine_grain, 0.0, 1.0)

    pat_w = np.clip(patina * 0.24 + forge_pits * 0.34 + gouge_halo * 0.38, 0.0, 0.72)
    base_r = base_r * (1.0 - pat_w) + 56.0 * pat_w
    base_g = base_g * (1.0 - pat_w) + 55.0 * pat_w
    base_b = base_b * (1.0 - pat_w) + 57.0 * pat_w

    ox_w = np.clip(oxide_specks * 0.52, 0.0, 0.62)
    base_r = base_r * (1.0 - ox_w) + 76.0 * ox_w
    base_g = base_g * (1.0 - ox_w) + 55.0 * ox_w
    base_b = base_b * (1.0 - ox_w) + 42.0 * ox_w

    # Dark micro-shadow inside deep blade cut trench (photorealistic depth!)
    trench_w = np.clip((cut_h - 0.22) * 0.88, 0.0, 0.76)
    base_r = base_r * (1.0 - trench_w) + 32.0 * trench_w
    base_g = base_g * (1.0 - trench_w) + 34.0 * trench_w
    base_b = base_b * (1.0 - trench_w) + 38.0 * trench_w

    # Crisp sheared raw silver steel ONLY along displaced burr lips & fine scuff glints!
    sc_w = np.clip(glint_m * 0.72, 0.0, 0.78)
    base_r = base_r * (1.0 - sc_w) + 174.0 * sc_w
    base_g = base_g * (1.0 - sc_w) + 180.0 * sc_w
    base_b = base_b * (1.0 - sc_w) + 190.0 * sc_w
    base = np.stack([base_r, base_g, base_b], axis=-1)

    # 5. Cohesive dark tempered plate PBR ORM: unified satin steel (0.34..0.46) so blade scratches, burr glints (0.14) & pits pop cleanly!
    ao = np.clip(0.98 - 0.22 * forge_pits - 0.36 * np.clip(cut_h, 0, 1) - 0.06 * patina - 0.04 * np.clip(-hammer, 0, 2), 0.54, 1.0)
    rough = np.clip(
        0.345
        + 0.11 * patina
        + 0.22 * forge_pits
        + 0.20 * oxide_specks
        + 0.025 * (-hammer)
        + 0.020 * (-fine_grain)
        + 0.14 * trench_w
        - 0.22 * np.clip(glint_m, 0.0, 1.0),
        0.14, 0.74,
    )
    metal = np.clip(
        0.90
        - 0.06 * patina
        - 0.30 * forge_pits
        - 0.42 * oxide_specks
        - 0.16 * trench_w
        + 0.08 * np.clip(glint_m, 0.0, 1.0),
        0.45, 0.96,
    )
    save_pbr("KP_Steel", base, normal, ao, rough, metal)


def gen_brass():
    """Heavily antiqued aged bronze/brass trim & rivets:
    dark oxidized brown-olive patina pockets + warm burnished raised wear + fine tool nicks & scratches!"""
    sh = (SIZE, SIZE)
    broad = tile_noise(sh, 10, 10, 201, octaves=3, persistence=0.52)
    fine = tile_noise(sh, 58, 58, 202, octaves=3, persistence=0.50)
    brush = tile_noise(sh, 26, 155, 203, octaves=2, persistence=0.45)
    pits = np.clip(-tile_noise(sh, 125, 125, 204, octaves=2, persistence=0.55) - 1.35, 0.0, 1.4)
    tarnish = np.clip(0.50 - 0.30 * broad + 0.18 * fine + 0.32 * pits, 0.0, 1.0)

    # 85 fine crisp nicks & edge-burnish scratches on antique bronze borders!
    rng = np.random.default_rng(209)
    cut_h = np.zeros(sh, dtype=np.float32)
    burr_h = np.zeros(sh, dtype=np.float32)
    glint_m = np.zeros(sh, dtype=np.float32)
    for _ in range(85):
        x0, y0 = rng.uniform(0, SIZE, 2)
        ang = rng.uniform(0, np.pi)
        length = rng.uniform(22.0, 115.0)
        width = rng.uniform(0.70, 1.65)
        curve = rng.uniform(-0.10, 0.10)
        depth = rng.uniform(0.28, 0.72)
        stamp_curved_scratch(cut_h, burr_h, glint_m, x0, y0, ang, length, width, curve, depth, glint=0.90, rng=rng)

    height = 0.08 * broad + 0.06 * fine + 0.04 * brush - 0.22 * pits - 0.55 * cut_h + 0.32 * burr_h
    normal = height_to_normal_gl(height, strength=0.82)

    # Rich antique olive-bronze spectrum: dark oxidized bronze -> warm burnished brass -> gleaming nicked raw brass!
    bright = np.array([174.0, 150.0, 92.0], dtype=np.float32)
    aged = np.array([70.0, 58.0, 36.0], dtype=np.float32)
    raw_nick = np.array([204.0, 182.0, 122.0], dtype=np.float32)
    t = np.clip(0.22 + 0.54 * tarnish - 0.10 * brush, 0.0, 0.92)[..., None]
    base = bright * (1.0 - t) + aged * t
    sc = np.clip(glint_m * 0.80, 0.0, 0.85)[..., None]
    base = base * (1.0 - sc) + raw_nick * sc

    ao = np.clip(0.96 - 0.16 * tarnish - 0.18 * pits - 0.16 * cut_h, 0.65, 1.0)
    rough = np.clip(0.36 + 0.28 * tarnish + 0.14 * pits - 0.04 * brush - 0.18 * glint_m, 0.20, 0.72)
    metal = np.clip(0.88 - 0.34 * np.clip(tarnish - 0.35, 0, 1) - 0.25 * pits + 0.08 * glint_m, 0.45, 0.94)
    save_pbr("KP_Brass", base, normal, ao, rough, metal)


def gen_gambeson():
    """Battle-worn earthy dark-brown diamond-quilted linen/wool arming gambeson + weathered russet-oxblood piping."""
    sh = (SIZE, SIZE)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    u = xx / SIZE
    v = 1.0 - yy / SIZE

    weave_u = np.sin(2 * np.pi * u * 384.0)
    weave_v = np.sin(2 * np.pi * v * 384.0)
    twill = 0.5 * np.sin(2 * np.pi * (u * 256.0 + v * 256.0)) + 0.5 * weave_u * weave_v
    slub = tile_noise(sh, 18, 95, 301, octaves=2, persistence=0.5)
    wear = tile_noise(sh, 9, 9, 302, octaves=3, persistence=0.55)
    dust = np.clip(tile_noise(sh, 14, 14, 303, octaves=3, persistence=0.55) * 0.55 + 0.35, 0.0, 1.0)

    q_freq = 12.0
    du = (u * q_freq + v * q_freq) % 1.0
    dv = (u * q_freq - v * q_freq) % 1.0
    d1 = np.minimum(du, 1.0 - du) * 2.0
    d2 = np.minimum(dv, 1.0 - dv) * 2.0
    pillow = (np.sin(np.pi * 0.5 * np.clip(d1, 0, 1)) ** 0.55) * (np.sin(np.pi * 0.5 * np.clip(d2, 0, 1)) ** 0.55)
    seam_groove = np.clip(np.exp(-((d1 / 0.085) ** 2)) + np.exp(-((d2 / 0.085) ** 2)), 0.0, 1.35)
    stitch1 = (d1 < 0.035) & (np.sin(2 * np.pi * dv * 9.0) > 0.15)
    stitch2 = (d2 < 0.035) & (np.sin(2 * np.pi * du * 9.0) > 0.15)
    stitch_mask = (stitch1 | stitch2).astype(np.float32)

    height = 1.85 * pillow - 0.72 * seam_groove + 0.24 * stitch_mask + 0.10 * twill + 0.08 * slub
    normal = height_to_normal_gl(height, strength=3.1)

    # Rich deep earthy walnut-umber brown quilted linen/wool (~[62, 43, 30]) — grounded dark brown (NOT pale tan/peach, NOT cold grey!)
    crown_dust = dust * (pillow ** 1.55)
    base = np.stack([
        52.0 + 22.0 * pillow + 9.0 * crown_dust - 22.0 * seam_groove + 5.0 * wear + 3.5 * slub + 11.0 * stitch_mask + 2.0 * twill,
        36.0 + 16.0 * pillow + 6.8 * crown_dust - 15.5 * seam_groove + 3.6 * wear + 2.5 * slub + 8.0 * stitch_mask + 1.4 * twill,
        24.5 + 11.0 * pillow + 4.8 * crown_dust - 11.0 * seam_groove + 2.5 * wear + 1.8 * slub + 5.5 * stitch_mask + 1.0 * twill,
    ], axis=-1)
    ao = np.clip(0.95 - 0.44 * seam_groove + 0.05 * pillow - 0.06 * np.clip(-wear, 0, 2), 0.36, 1.0)
    rough = np.clip(0.87 + 0.06 * seam_groove + 0.04 * crown_dust - 0.03 * pillow + 0.03 * wear, 0.80, 0.98)
    metal = np.zeros(sh, dtype=np.float32)
    save_pbr("KP_Gambeson", base, normal, ao, rough, metal)

    # Weathered dark russet-oxblood woven wool piping trim (512x512, harmonizes with warm brown gambeson & bronze!)
    s2 = 512
    y2, x2 = np.mgrid[0:s2, 0:s2].astype(np.float32)
    u2, v2 = x2 / s2, 1.0 - y2 / s2
    tw2 = 0.5 * np.sin(2 * np.pi * (u2 * 128.0 + v2 * 128.0)) + 0.5 * np.sin(2 * np.pi * u2 * 192.0) * np.sin(2 * np.pi * v2 * 192.0)
    w2 = tile_noise((s2, s2), 8, 8, 309, octaves=3, persistence=0.55)
    sl2 = tile_noise((s2, s2), 14, 60, 310, octaves=2, persistence=0.5)
    h2 = 0.24 * tw2 + 0.12 * sl2 + 0.07 * w2
    n2 = height_to_normal_gl(h2, strength=2.0)
    b2 = np.stack([
        82.0 + 12.0 * w2 + 6.0 * sl2 + 4.0 * tw2,
        29.0 + 5.5 * w2 + 2.8 * sl2 + 2.0 * tw2,
        24.0 + 4.5 * w2 + 2.2 * sl2 + 1.6 * tw2,
    ], axis=-1)
    ao2 = np.clip(0.92 + 0.04 * tw2 - 0.06 * np.abs(w2), 0.74, 1.0)
    r2 = np.clip(0.89 + 0.05 * w2, 0.80, 0.97)
    m2 = np.zeros((s2, s2), dtype=np.float32)
    save_pbr("KP_Oxblood", b2, n2, ao2, r2, m2)


def gen_leather():
    """Battle-seasoned fine-grain oiled walnut-chestnut saddle & riding leather (crisp 1P palm & armor straps!)."""
    sh = (SIZE, SIZE)
    broad = tile_noise(sh, 8, 8, 401, octaves=3, persistence=0.52)
    # Realistic flex-wrinkle crease lines (natural palm/strap fold grain)
    crease_a = np.abs(tile_noise(sh, 18, 42, 402, octaves=3, persistence=0.52))
    crease_line = np.exp(-((crease_a / 0.16) ** 2))
    # Tactile high-frequency full-grain calfskin pebble + fine pores (reads crisp at 15 cm 1P grip distance!)
    g1 = np.abs(tile_noise(sh, 155, 155, 403, octaves=2, persistence=0.5))
    g2 = np.abs(tile_noise(sh, 225, 225, 404, octaves=2, persistence=0.5))
    pebble = 1.0 - np.minimum(g1, g2)
    pores = np.clip(-tile_noise(sh, 290, 290, 405, octaves=1) - 1.22, 0.0, 1.45)

    # 95 disciplined leather wear scuffs & fine scratches (warm weathered saddle wear, zero blotchy stripes!)
    rng = np.random.default_rng(409)
    cut_h = np.zeros(sh, dtype=np.float32)
    burr_h = np.zeros(sh, dtype=np.float32)
    scuff_m = np.zeros(sh, dtype=np.float32)
    for _ in range(95):
        x0, y0 = rng.uniform(0, SIZE, 2)
        ang = rng.uniform(0, np.pi)
        length = rng.uniform(20.0, 120.0)
        width = rng.uniform(0.85, 2.2)
        curve = rng.uniform(-0.12, 0.12)
        depth = rng.uniform(0.20, 0.50)
        stamp_curved_scratch(cut_h, burr_h, scuff_m, x0, y0, ang, length, width, curve, depth, glint=0.75, rng=rng)

    height = 0.08 * broad - 0.22 * crease_line + 0.36 * pebble - 0.14 * pores - 0.32 * cut_h + 0.10 * burr_h
    normal = height_to_normal_gl(height, strength=2.45)

    # Rich oiled dark mahogany-chestnut saddle leather (~[56, 35, 22]) — tactile even tone without broad pale patches
    tone = np.clip(0.50 + 0.09 * broad + 0.13 * pebble - 0.16 * crease_line - 0.11 * pores, 0.0, 1.0)
    r = 38.0 + 36.0 * tone
    g = 23.0 + 23.0 * tone
    b = 15.0 + 15.0 * tone
    sc = np.clip(scuff_m * 0.62, 0.0, 0.68)
    r = r * (1.0 - sc) + 94.0 * sc
    g = g * (1.0 - sc) + 64.0 * sc
    b = b * (1.0 - sc) + 42.0 * sc
    base = np.stack([r, g, b], axis=-1)

    ao = np.clip(0.95 - 0.17 * (1.0 - pebble) - 0.20 * crease_line - 0.12 * pores - 0.10 * cut_h, 0.54, 1.0)
    # Supple matte-satin oiled riding leather (0.54..0.88, median ~0.68 -> zero waxy plastic specular in direct sun!)
    rough = np.clip(0.70 - 0.09 * pebble - 0.09 * crease_line - 0.03 * broad + 0.11 * pores + 0.16 * sc, 0.52, 0.88)
    metal = np.zeros(sh, dtype=np.float32)
    save_pbr("KP_Leather", base, normal, ao, rough, metal)


def gen_maille():
    """Battle-worn oil-blackened riveted 4-in-1 European chainmail:
    burnished steel ring crowns catching light vs dark aged soot & faint iron-oxide tarnish in overlaps!"""
    sh = (SIZE, SIZE)
    nx_rings, ny_rings = 22, 36
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    u = xx / SIZE
    v = yy / SIZE

    height = np.zeros(sh, dtype=np.float32)
    ring_mask = np.zeros(sh, dtype=np.float32)
    ring_tone = np.zeros(sh, dtype=np.float32)

    cell_w = 1.0 / nx_rings
    cell_h = 1.0 / ny_rings
    rx = cell_w * 0.62
    ry = cell_h * 0.96
    wire_r = cell_w * 0.145

    gx0 = np.floor(u * nx_rings).astype(np.int32)
    gy0 = np.floor(v * ny_rings).astype(np.int32)

    for dy in (-2, -1, 0, 1, 2):
        for dx in (-1, 0, 1):
            iy = (gy0 + dy) % ny_rings
            odd = (iy % 2)
            ix = (gx0 + dx) % nx_rings
            cx = (ix + 0.5 + 0.5 * odd) * cell_w
            cy = (iy + 0.5) * cell_h
            du = ((u - cx + 0.5) % 1.0) - 0.5
            dv = ((v - cy + 0.5) % 1.0) - 0.5

            sgn = np.where(odd == 0, 1.0, -1.0)
            ca, sa = 0.87, 0.49 * sgn
            lu = du * ca + dv * sa
            lv = -du * sa + dv * ca

            ex = lu / rx
            ey = lv / ry
            rad = np.sqrt(ex * ex + ey * ey + 1e-12)
            nx_e = ex / rx
            ny_e = ey / ry
            grad = np.sqrt(nx_e * nx_e + ny_e * ny_e + 1e-12)
            dist_wire = np.abs(rad - 1.0) / grad
            profile = np.sqrt(np.clip(1.0 - (dist_wire / wire_r) ** 2, 0.0, 1.0))

            tilt_z = 0.52 + 0.42 * np.clip(ey, -1.0, 1.0) + 0.16 * sgn * np.clip(ex, -1.0, 1.0)
            z_ring = np.where(profile > 0.02, profile * tilt_z, 0.0)
            rivet = np.exp(-(((lu - rx * 0.85) / (wire_r * 1.1)) ** 2 + (lv / (wire_r * 1.1)) ** 2)) * 0.24
            z_tot = np.where(profile > 0.02, z_ring + rivet, 0.0)

            h_hash = ((ix * 73856093) ^ (iy * 19349663)) & 255
            t_ring = 0.82 + 0.36 * (h_hash / 255.0)
            higher = z_tot > height
            height = np.where(higher, z_tot, height)
            ring_mask = np.where(higher, np.clip(profile * 2.2, 0.0, 1.0), ring_mask)
            ring_tone = np.where(higher, t_ring, ring_tone)

    fine = tile_noise(sh, 130, 130, 501, octaves=2, persistence=0.5)
    age_pat = np.clip(tile_noise(sh, 12, 12, 502, octaves=2, persistence=0.55) * 0.5 + 0.4, 0.0, 1.0)
    height_final = height * 1.65 + 0.03 * fine * ring_mask
    normal = height_to_normal_gl(height_final, strength=3.3)

    m = ring_mask
    # Topmost rubbed ring crowns catch subtle burnished iron glint; recessed overlaps hold dark soot/warm-iron tarnish!
    crown_rub = np.clip((height - 0.58) / 0.38, 0.0, 1.0) ** 1.4
    shade = np.clip(0.38 + 0.62 * height, 0.0, 1.0) * np.where(m > 0.05, ring_tone, 1.0)
    r = 9.0 * (1.0 - m) + (34.0 + 40.0 * shade + 26.0 * crown_rub - 9.0 * age_pat * (1.0 - crown_rub) + 3.0 * fine) * m
    g = 9.5 * (1.0 - m) + (35.0 + 41.0 * shade + 27.0 * crown_rub - 12.0 * age_pat * (1.0 - crown_rub) + 3.0 * fine) * m
    b = 11.0 * (1.0 - m) + (38.0 + 44.0 * shade + 29.0 * crown_rub - 14.0 * age_pat * (1.0 - crown_rub) + 3.0 * fine) * m
    base = np.stack([r, g, b], axis=-1)

    ao = np.clip(0.10 + 0.90 * np.clip(height * 1.12, 0.0, 1.0) - 0.08 * age_pat * (1.0 - crown_rub), 0.08, 1.0)
    rough = np.clip(0.95 * (1.0 - m) + (0.54 - 0.20 * crown_rub + 0.14 * age_pat * (1.0 - crown_rub) + 0.03 * fine) * m, 0.28, 0.96)
    metal = np.clip((0.82 + 0.08 * crown_rub - 0.24 * age_pat * (1.0 - crown_rub)) * m, 0.0, 0.90)
    save_pbr("KP_Maille", base, normal, ao, rough, metal)


def make_swatch_preview():
    """Save 6-material preview sheet (BaseColor | Normal | ORM) + 1:1 512px macro crop of KP_Steel scratches!"""
    names = ["KP_Steel", "KP_Brass", "KP_Gambeson", "KP_Leather", "KP_Maille", "KP_Oxblood"]
    tile = 280
    pad = 14
    W = len(names) * tile + (len(names) + 1) * pad
    H = 3 * tile + 4 * pad
    canvas = Image.new("RGB", (W, H), (36, 38, 42))
    d = ImageDraw.Draw(canvas)
    for i, n in enumerate(names):
        bc = Image.open(TEX_DIR / f"{n}_BaseColor.png").resize((tile, tile), Image.LANCZOS)
        nm = Image.open(TEX_DIR / f"{n}_NormalGL.png").resize((tile, tile), Image.LANCZOS)
        orm = Image.open(TEX_DIR / f"{n}_ORM.png").resize((tile, tile), Image.LANCZOS)
        x = pad + i * (tile + pad)
        canvas.paste(bc, (x, pad))
        canvas.paste(nm, (x, 2 * pad + tile))
        canvas.paste(orm, (x, 3 * pad + 2 * tile))
        d.rectangle([x + 4, pad + 4, x + 130, pad + 24], fill=(0, 0, 0))
        d.text((x + 8, pad + 8), n, fill=(245, 245, 245))
    out = REV_DIR / "kp_materials_preview_v13.png"
    canvas.save(out)

    # Also save 1:1 640px macro crop of KP_Steel (BaseColor | NormalGL | Roughness) so every scratch is auditable!
    st_bc = Image.open(TEX_DIR / "KP_Steel_BaseColor.png").crop((0, 0, 640, 640))
    st_nm = Image.open(TEX_DIR / "KP_Steel_NormalGL.png").crop((0, 0, 640, 640))
    st_orm = Image.open(TEX_DIR / "KP_Steel_ORM.png").crop((0, 0, 640, 640))
    macro = Image.new("RGB", (640 * 3 + 24, 640 + 16), (24, 26, 30))
    macro.paste(st_bc, (6, 8))
    macro.paste(st_nm, (652, 8))
    macro.paste(st_orm, (1298, 8))
    macro.save(REV_DIR / "kp_steel_macro_v13.png")
    print(f"SAVED_SWATCH_PREVIEW {out}", flush=True)


if __name__ == "__main__":
    gen_steel()
    gen_brass()
    gen_gambeson()
    gen_leather()
    gen_maille()
    make_swatch_preview()
    (ROOT / "textures-manifest.json").write_text(json.dumps({
        "materials": ["KP_Steel", "KP_Brass", "KP_Gambeson", "KP_Leather", "KP_Maille", "KP_Oxblood"],
        "resolution": SIZE,
        "version": "v13_battle_worn_scratched",
    }, indent=2), encoding="utf-8")
