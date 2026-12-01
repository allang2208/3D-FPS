"""Generate 3 bespoke 2048x2048 4-channel linear BC7 source PNGs for Thunder Judgment V2 (Six-Pillar Thunder Prison).

4K supersampled -> Lanczos 2048x2048 RGBA outputs to SourceAssets/ThunderJudgmentPrisonV2_20261129/Textures/:
  1. T_TJ_PrisonSigil_2K.png:
       R: Outer hexagonal containment frame, 6 pylon anchor sockets at 0/60/120/180/240/300 deg, hexagram prison bars & 360-deg vernier
       G: 36 sharp angular storm-judgment runes + zigzag lightning dividers (counter-rotating mid ring)
       B: Inner supercritical containment astrolabe + central singularity reticle
       A: Band-isolated stroke-hugging glow + 6 pylon socket flares (zero cross-band ghosting!)
  2. T_TJ_LichtenbergScorch_2K.png:
       R: Recursive branching fractal Lichtenberg lightning burn fissures radiating from center
       G: Soft radial charred blast soot & scorched concrete/earth halo
       B: Hot ember nodes & outer radial blast dust streaks
       A: Soft organic radial falloff mask
  3. T_TJ_SkyVortex_2K.png:
       R: Multi-arm logarithmic cyclonic supercell storm cloud folds with open Judgment Eye center
       G: Internal branching sheet-lightning veins embedded inside cloud ridges
       B: Inward-rushing fine ionization wisps
       A: Soft radial atmospheric edge falloff
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "SourceAssets" / "ThunderJudgmentPrisonV2_20261129" / "Textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else (hi if v > hi else v)


def draw_poly(draw, pts, width, fill=255):
    for i in range(len(pts)):
        draw.line([pts[i], pts[(i + 1) % len(pts)]], fill=fill, width=width)


def build_prison_sigil():
    S = 4096
    cx = cy = S * 0.5
    R = S * 0.485

    img_r = Image.new("L", (S, S), 0)
    img_g = Image.new("L", (S, S), 0)
    img_b = Image.new("L", (S, S), 0)
    dr = ImageDraw.Draw(img_r)
    dg = ImageDraw.Draw(img_g)
    db = ImageDraw.Draw(img_b)

    # ── R CHANNEL: Fixed outer hexagonal 6-pillar containment frame (band r > 0.78 + 6 radial spokes) ──
    for rad_f, w in [(0.985, 16), (0.955, 8), (0.835, 14), (0.808, 6)]:
        r = R * rad_f
        dr.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=w)

    # Primary hexagon connecting the 6 actual pylon sockets (0, 60, ..., 300 deg)
    hex_pts = [(cx + math.cos(math.radians(k * 60)) * R * 0.945,
                cy + math.sin(math.radians(k * 60)) * R * 0.945) for k in range(6)]
    draw_poly(dr, hex_pts, width=18, fill=255)
    hex_in = [(cx + math.cos(math.radians(k * 60 + 30)) * R * 0.895,
               cy + math.sin(math.radians(k * 60 + 30)) * R * 0.895) for k in range(6)]
    draw_poly(dr, hex_in, width=10, fill=215)

    # Two interlocking hexagram triangles spanning the outer containment zone
    tri_a = [hex_pts[0], hex_pts[2], hex_pts[4]]
    tri_b = [hex_pts[1], hex_pts[3], hex_pts[5]]
    draw_poly(dr, tri_a, width=10, fill=190)
    draw_poly(dr, tri_b, width=10, fill=190)

    # 6 reinforced hexagonal pylon anchor sockets + radial high-voltage conduit spokes
    for k in range(6):
        ang = math.radians(k * 60)
        ca, sa = math.cos(ang), math.sin(ang)
        sx, sy = cx + ca * R * 0.945, cy + sa * R * 0.945
        for sr, sw in [(R * 0.058, 12), (R * 0.036, 8)]:
            sock = [(sx + math.cos(ang + math.radians(m * 60)) * sr,
                     sy + math.sin(ang + math.radians(m * 60)) * sr) for m in range(6)]
            draw_poly(dr, sock, width=sw, fill=255)
        dr.ellipse((sx - 24, sy - 24, sx + 24, sy + 24), fill=255)
        # Double parallel conduit spoke running from socket inward toward singularity hub
        px, py = -sa, ca
        for off in (-10, 10):
            p0 = (cx + ca * R * 0.88 + px * off, cy + sa * R * 0.88 + py * off)
            p1 = (cx + ca * R * 0.36 + px * off, cy + sa * R * 0.36 + py * off)
            dr.line([p0, p1], fill=210, width=7)

    # 72 crisp vernier ticks around outer rim
    for i in range(72):
        ang = math.radians(i * 5)
        r0 = R * (0.955 if i % 6 == 0 else 0.962)
        r1 = R * 0.985
        dr.line(
            [(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0),
             (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)],
            fill=240 if i % 6 == 0 else 170,
            width=9 if i % 6 == 0 else 5,
        )

    # ── G CHANNEL: 36 sharp angular storm-judgment runes + zigzag lightning dividers (band 0.56..0.79) ──
    for rad_f, w in [(0.785, 10), (0.585, 10)]:
        r = R * rad_f
        dg.ellipse((cx - r, cy - r, cx + r, cy + r), outline=235, width=w)

    rng = np.random.default_rng(20261129)
    rune_r = R * 0.685
    rune_h = R * 0.072
    rune_w = R * 0.036
    for i in range(36):
        ang = math.radians(i * 10.0)
        ca, sa = math.cos(ang), math.sin(ang)
        tx, ty = -sa, ca
        rcx, rcy = cx + ca * rune_r, cy + sa * rune_r

        def pt(u, v):
            return (rcx + tx * u * rune_w + ca * v * rune_h, rcy + ty * u * rune_w + sa * v * rune_h)

        # Deterministic Elder-Futhark inspired sharp storm rune glyph
        kind = i % 9
        if kind == 0:  # Sowilo (lightning rune)
            dg.line([pt(-0.8, 0.9), pt(0.5, 0.15), pt(-0.5, -0.15), pt(0.8, -0.9)], fill=255, width=11)
        elif kind == 1:  # Algiz (trident ward)
            dg.line([pt(0, -0.95), pt(0, 0.95)], fill=255, width=10)
            dg.line([pt(-0.85, 0.85), pt(0, 0.1), pt(0.85, 0.85)], fill=255, width=10)
        elif kind == 2:  # Thurisaz (thorns/thunder)
            dg.line([pt(-0.45, -0.95), pt(-0.45, 0.95)], fill=255, width=10)
            dg.line([pt(-0.45, 0.45), pt(0.75, 0.0), pt(-0.45, -0.45)], fill=255, width=10)
        elif kind == 3:  # Tiwaz (judgment spear)
            dg.line([pt(0, -0.95), pt(0, 0.95)], fill=255, width=10)
            dg.line([pt(-0.8, 0.25), pt(0, 0.95), pt(0.8, 0.25)], fill=255, width=10)
        elif kind == 4:  # Dagaz (containment hourglass)
            draw_poly(dg, [pt(-0.7, 0.85), pt(0.7, -0.85), pt(0.7, 0.85), pt(-0.7, -0.85)], width=9, fill=255)
        elif kind == 5:  # Hagalaz (hail/storm bind)
            dg.line([pt(-0.65, -0.9), pt(-0.65, 0.9)], fill=255, width=10)
            dg.line([pt(0.65, -0.9), pt(0.65, 0.9)], fill=255, width=10)
            dg.line([pt(-0.65, 0.45), pt(0.65, -0.45)], fill=255, width=10)
        elif kind == 6:  # Othala (seal enclosure)
            dg.line([pt(-0.7, -0.9), pt(0.65, 0.25), pt(0, 0.95), pt(-0.65, 0.25), pt(0.7, -0.9)], fill=255, width=10)
        elif kind == 7:  # Eihwaz (conduit staff)
            dg.line([pt(0, -0.95), pt(0, 0.95)], fill=255, width=10)
            dg.line([pt(0, 0.95), pt(0.7, 0.45)], fill=255, width=10)
            dg.line([pt(0, -0.95), pt(-0.7, -0.45)], fill=255, width=10)
        else:  # Ansuz (storm decree)
            dg.line([pt(-0.5, -0.95), pt(-0.5, 0.95)], fill=255, width=10)
            dg.line([pt(-0.5, 0.85), pt(0.75, 0.25)], fill=255, width=10)
            dg.line([pt(-0.5, 0.25), pt(0.75, -0.35)], fill=255, width=10)

        # Zigzag divider every 3 runes
        if i % 3 == 0:
            da = math.radians(i * 10.0 + 5.0)
            dca, dsa = math.cos(da), math.sin(da)
            dtx, dty = -dsa, dca
            zpts = [
                (cx + dca * R * 0.60, cy + dsa * R * 0.60),
                (cx + dca * R * 0.66 + dtx * 28, cy + dsa * R * 0.66 + dty * 28),
                (cx + dca * R * 0.72 - dtx * 28, cy + dsa * R * 0.72 - dty * 28),
                (cx + dca * R * 0.77, cy + dsa * R * 0.77),
            ]
            dg.line(zpts, fill=210, width=7)

    # ── B CHANNEL: Inner supercritical singularity astrolabe (band r < 0.56) ──
    for rad_f, w in [(0.545, 12), (0.485, 7), (0.345, 11), (0.195, 10), (0.105, 8)]:
        r = R * rad_f
        db.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=w)

    # Inner 6-point star + 12-ray singularity compass
    in_hex_a = [(cx + math.cos(math.radians(k * 120)) * R * 0.53,
                 cy + math.sin(math.radians(k * 120)) * R * 0.53) for k in range(3)]
    in_hex_b = [(cx + math.cos(math.radians(k * 120 + 60)) * R * 0.53,
                 cy + math.sin(math.radians(k * 120 + 60)) * R * 0.53) for k in range(3)]
    draw_poly(db, in_hex_a, width=10, fill=235)
    draw_poly(db, in_hex_b, width=10, fill=235)

    for k in range(12):
        ang = math.radians(k * 30)
        r0 = R * (0.12 if k % 2 == 0 else 0.21)
        r1 = R * (0.48 if k % 2 == 0 else 0.34)
        db.line(
            [(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0),
             (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)],
            fill=240 if k % 2 == 0 else 185,
            width=8 if k % 2 == 0 else 5,
        )

    # ── A CHANNEL: Band-isolated stroke-hugging glow (prevents ghosting during counter-rotation!) ──
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    rn = np.hypot(xx - cx, yy - cy) / R
    m_out = np.clip((rn - 0.785) / 0.025, 0.0, 1.0)
    m_mid = np.clip((rn - 0.555) / 0.025, 0.0, 1.0) * (1.0 - np.clip((rn - 0.785) / 0.025, 0.0, 1.0))
    m_in = 1.0 - np.clip((rn - 0.555) / 0.025, 0.0, 1.0)

    glow_r = np.asarray(img_r.filter(ImageFilter.GaussianBlur(radius=22)), dtype=np.float32) * m_out
    glow_g = np.asarray(img_g.filter(ImageFilter.GaussianBlur(radius=18)), dtype=np.float32) * m_mid
    glow_b = np.asarray(img_b.filter(ImageFilter.GaussianBlur(radius=20)), dtype=np.float32) * m_in
    a_arr = np.clip((glow_r + glow_g + glow_b) * 1.45, 0, 255).astype(np.uint8)

    rgba = np.stack([
        np.asarray(img_r, dtype=np.uint8),
        np.asarray(img_g, dtype=np.uint8),
        np.asarray(img_b, dtype=np.uint8),
        a_arr,
    ], axis=-1)
    out = Image.fromarray(rgba, "RGBA").resize((2048, 2048), Image.Resampling.LANCZOS)
    p = OUT_DIR / "T_TJ_PrisonSigil_2K.png"
    out.save(p, "PNG")
    print("TJ_V2_TEX_SAVED", p)


def build_lichtenberg_scorch():
    """Generate a high-resolution fractal Lichtenberg lightning burn crater & charred soot texture."""
    S = 2048
    cx = cy = S * 0.5
    R = S * 0.46
    rng = np.random.default_rng(20261130)

    crack_img = Image.new("L", (S, S), 0)
    ember_img = Image.new("L", (S, S), 0)
    dc = ImageDraw.Draw(crack_img)
    de = ImageDraw.Draw(ember_img)

    def branch(x, y, ang, length, width, depth, intensity):
        if depth <= 0 or length < 10:
            return
        steps = max(4, int(length / 18))
        px, py = x, y
        cur_ang = ang
        for s in range(steps):
            cur_ang += rng.uniform(-0.24, 0.24)
            step_len = length / steps
            nx = px + math.cos(cur_ang) * step_len
            ny = py + math.sin(cur_ang) * step_len
            if math.hypot(nx - cx, ny - cy) > R * 1.02:
                break
            w = max(1, int(round(width * (1.0 - 0.45 * (s / steps)))))
            val = int(clamp(intensity * (1.0 - 0.35 * (s / steps)), 0.0, 1.0) * 255)
            dc.line([(px, py), (nx, ny)], fill=val, width=w)
            if depth >= 3 and s % 2 == 0:
                de.line([(px, py), (nx, ny)], fill=min(255, int(val * 1.1)), width=max(1, w // 2))
            if depth > 1 and rng.random() < 0.34:
                fork_ang = cur_ang + rng.choice([-1.0, 1.0]) * rng.uniform(0.32, 0.78)
                branch(nx, ny, fork_ang, length * rng.uniform(0.45, 0.68), max(1, width * 0.62), depth - 1, intensity * 0.78)
            px, py = nx, ny

    # 18 main dendritic lightning fissure trunks radiating from the detonation crater
    for k in range(18):
        base_ang = (2.0 * math.pi * k) / 18.0 + rng.uniform(-0.14, 0.14)
        start_r = rng.uniform(18.0, 72.0)
        sx = cx + math.cos(base_ang) * start_r
        sy = cy + math.sin(base_ang) * start_r
        branch(sx, sy, base_ang, rng.uniform(R * 0.55, R * 0.92), width=11, depth=4, intensity=1.0)

    # Central shattered glass/slag fracture core
    dc.ellipse((cx - 88, cy - 88, cx + 88, cy + 88), fill=235)
    de.ellipse((cx - 62, cy - 62, cx + 62, cy + 62), fill=255)

    r_sharp = np.asarray(crack_img, dtype=np.float32)
    r_glow = np.asarray(crack_img.filter(ImageFilter.GaussianBlur(radius=9)), dtype=np.float32)
    r_ch = np.clip(r_sharp * 0.85 + r_glow * 0.55, 0, 255)

    # Procedural soot + radial blast streaks in G, ember hot-nodes in B, clean falloff in A
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    dx, dy = (xx - cx) / R, (yy - cy) / R
    rad = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)

    streaks = (
        0.5
        + 0.25 * np.sin(ang * 17.0 + 0.4)
        + 0.15 * np.cos(ang * 29.0 - 1.2)
        + 0.10 * np.sin(ang * 43.0 + rad * 6.0)
    )
    soot_core = np.exp(-(rad ** 2) * 3.2)
    soot_outer = np.clip(1.0 - np.clip((rad - 0.18) / 0.82, 0.0, 1.0), 0.0, 1.0) ** 1.65 * (0.62 + 0.38 * streaks)
    g_ch = np.clip((soot_core * 0.95 + soot_outer * 0.72 + (r_glow / 255.0) * 0.45) * 255.0, 0, 255)

    ember_blur = np.asarray(ember_img.filter(ImageFilter.GaussianBlur(radius=5)), dtype=np.float32)
    dust_ring = np.exp(-((rad - 0.76) / 0.16) ** 2) * (0.55 + 0.45 * streaks) * 165.0
    b_ch = np.clip(ember_blur * 0.95 + dust_ring, 0, 255)

    alpha = np.clip((1.0 - np.clip((rad - 0.65) / 0.35, 0.0, 1.0)) * 255.0, 0, 255)
    rgba = np.stack([r_ch, g_ch, b_ch, alpha], axis=-1).astype(np.uint8)
    p = OUT_DIR / "T_TJ_LichtenbergScorch_2K.png"
    Image.fromarray(rgba, "RGBA").save(p, "PNG")
    print("TJ_V2_TEX_SAVED", p)


def _fbm_2d(size, octaves, seed):
    """Fast multi-octave smooth 2D FBM noise in [0, 1] using bicubic-upsampled value octaves."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    weight_sum = 0.0
    for grid, weight in octaves:
        base = rng.uniform(0.0, 1.0, (grid, grid)).astype(np.float32)
        up = np.asarray(
            Image.fromarray(base, mode="F").resize((size, size), Image.Resampling.BICUBIC),
            dtype=np.float32,
        )
        acc += up * weight
        weight_sum += weight
    acc /= max(weight_sum, 1e-6)
    lo, hi = float(acc.min()), float(acc.max())
    return np.clip((acc - lo) / max(hi - lo, 1e-6), 0.0, 1.0)


def _sample_bilinear(field, gx, gy):
    """Sample a 2D float32 array at continuous pixel coordinates (gx, gy)."""
    h, w = field.shape
    x = np.clip(gx, 0.0, w - 1.001)
    y = np.clip(gy, 0.0, h - 1.001)
    x0 = x.astype(np.int32)
    y0 = y.astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    fx = x - x0
    fy = y - y0
    v00 = field[y0, x0]
    v10 = field[y0, x1]
    v01 = field[y1, x0]
    v11 = field[y1, x1]
    return (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy


def build_sky_vortex():
    """Generate a 2K organic cyclonic supercell thundercloud vortex & jagged sheet-lightning veins."""
    S = 2048
    cx = cy = S * 0.5
    R = S * 0.48
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    dx, dy = (xx - cx) / R, (yy - cy) / R
    rad = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)

    # Organic multi-octave turbulence fields for domain-warped storm cloud advection
    fbm_macro = _fbm_2d(S, [(8, 0.50), (16, 0.28), (32, 0.14), (64, 0.08)], seed=20261141)
    fbm_billow = _fbm_2d(S, [(12, 0.36), (24, 0.30), (48, 0.20), (96, 0.10), (192, 0.04)], seed=20261142)
    fbm_warp = _fbm_2d(S, [(10, 0.55), (22, 0.30), (44, 0.15)], seed=20261143)

    # Logarithmic cyclonic swirl coordinate warp + organic turbulence distortion
    twist = 2.55 * np.log(rad + 0.16) + 1.15 * (fbm_warp - 0.5)
    ct, st = np.cos(twist), np.sin(twist)
    wx = dx * ct - dy * st
    wy = dx * st + dy * ct
    sx = cx + (wx + 0.18 * (fbm_macro - 0.5)) * R
    sy = cy + (wy + 0.18 * (fbm_warp - 0.5)) * R

    swirled_billow = _sample_bilinear(fbm_billow, sx, sy)
    swirled_macro = _sample_bilinear(fbm_macro, sx * 0.85 + cx * 0.15, sy * 0.85 + cy * 0.15)
    # Secondary counter-sheared wisps for volumetric cloud depth
    twist2 = 3.8 * np.log(rad + 0.12) - 0.8 * (fbm_macro - 0.5)
    sx2 = cx + (dx * np.cos(twist2) - dy * np.sin(twist2)) * R
    sy2 = cy + (dx * np.sin(twist2) + dy * np.cos(twist2)) * R
    swirled_wisp = _sample_bilinear(fbm_billow, sx2, sy2)

    # Irregular organic eye-wall & supercell cloud envelope
    rad_jagged = rad + 0.075 * (fbm_macro - 0.5) + 0.035 * (swirled_billow - 0.5)
    eye_cut = np.clip((rad_jagged - 0.14) / 0.18, 0.0, 1.0)
    outer_env = 1.0 - np.clip((rad_jagged - 0.52) / 0.48, 0.0, 1.0)
    eye_wall = np.exp(-((rad_jagged - 0.28) / 0.14) ** 2) * (0.65 + 0.55 * swirled_billow)
    billow_shape = np.power(np.clip(swirled_billow * 0.62 + swirled_macro * 0.38, 0.0, 1.0), 1.15)
    cloud_density = np.clip(billow_shape * eye_cut * outer_env * 1.25 + eye_wall * 0.42, 0.0, 1.0)

    # G CHANNEL: Organic branching jagged sheet-lightning arcs curving inside the supercell wall
    rng = np.random.default_rng(20261144)
    vein_img = Image.new("L", (S, S), 0)
    dv = ImageDraw.Draw(vein_img)

    def draw_arc(r_cur, a_cur, steps, dir_sign, width, depth, bright):
        if depth <= 0 or steps < 3:
            return
        px = cx + math.cos(a_cur) * (r_cur * R)
        py = cy + math.sin(a_cur) * (r_cur * R)
        for s in range(steps):
            a_cur += dir_sign * rng.uniform(0.055, 0.115) + rng.uniform(-0.04, 0.04)
            r_cur += rng.uniform(-0.022, 0.030)
            r_cur = clamp(r_cur, 0.17, 0.90)
            nx = cx + math.cos(a_cur) * (r_cur * R)
            ny = cy + math.sin(a_cur) * (r_cur * R)
            w = max(1, int(round(width * (1.0 - 0.42 * (s / steps)))))
            val = int(clamp(bright * (1.0 - 0.30 * (s / steps)), 0.0, 1.0) * 255)
            dv.line([(px, py), (nx, ny)], fill=val, width=w)
            if depth > 1 and rng.random() < 0.28:
                fork_dir = dir_sign if rng.random() < 0.7 else -dir_sign
                draw_arc(
                    r_cur + rng.uniform(-0.02, 0.03),
                    a_cur + rng.uniform(-0.22, 0.22),
                    max(4, int(steps * 0.55)),
                    fork_dir,
                    max(1, width * 0.58),
                    depth - 1,
                    bright * 0.78,
                )
            px, py = nx, ny

    for k in range(16):
        start_a = (2.0 * math.pi * k) / 16.0 + rng.uniform(-0.25, 0.25)
        start_r = rng.uniform(0.24, 0.66)
        draw_arc(start_r, start_a, steps=int(rng.integers(14, 26)), dir_sign=1.0, width=7, depth=3, bright=1.0)

    vein_sharp = np.asarray(vein_img, dtype=np.float32) / 255.0
    vein_glow = np.asarray(vein_img.filter(ImageFilter.GaussianBlur(radius=14)), dtype=np.float32) / 255.0
    cloud_pocket = np.power(np.clip(swirled_billow * swirled_wisp, 0.0, 1.0), 1.6) * outer_env * eye_cut
    sheet_veins = np.clip(vein_sharp * 0.92 + vein_glow * 0.75 + cloud_pocket * 0.45, 0.0, 1.0)

    # B CHANNEL: Inward-rushing ionization shear wisps spiraling toward the open eye
    wisps = np.power(np.clip(swirled_wisp * (0.45 + 0.55 * swirled_billow), 0.0, 1.0), 2.1) * np.clip(1.0 - rad_jagged * 0.92, 0.0, 1.0) * np.clip(rad_jagged / 0.20, 0.0, 1.0)
    wisps = np.clip(wisps * 1.9 + vein_glow * 0.35, 0.0, 1.0)

    edge_fade = 1.0 - np.clip((rad_jagged - 0.56) / 0.42, 0.0, 1.0)
    alpha = np.clip(edge_fade * np.clip(cloud_density * 1.15 + sheet_veins * 0.35, 0.0, 1.0), 0.0, 1.0)

    rgba = np.stack([
        np.clip(cloud_density * 255.0, 0, 255),
        np.clip(sheet_veins * 255.0, 0, 255),
        np.clip(wisps * 255.0, 0, 255),
        np.clip(alpha * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    p = OUT_DIR / "T_TJ_SkyVortex_2K.png"
    Image.fromarray(rgba, "RGBA").save(p, "PNG")
    print("TJ_V2_TEX_SAVED", p)


def main():
    build_prison_sigil()
    build_lichtenberg_scorch()
    build_sky_vortex()
    print("TJ_V2_ALL_TEXTURES_DONE")


if __name__ == "__main__":
    main()
