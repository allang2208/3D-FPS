"""Phase 1 — Shadow Graphite Tier-1 Tactical Helmet V2 PBR Texture Generator.
Follows `blender-hardsurface-checklist.md` & `glove-clothing-surface-production.md`:
  - Explicit linear-albedo calibration -> sRGB encode (eliminates muddy/dead-black shadows).
  - 4-tier Shadow Graphite value & roughness separation:
      M1 Slate-Grey Tactical Fabrics (`V2_MeshCover`, `V2_Cordura`, `V2_LoopPile`)
      M2 Deep Charcoal Knit/Webbing (`V2_Webbing`, `V2_PadMesh`, `V2_Composite`)
      M3 Matte Carbon-Black Polymer & Rubber (`V2_DarkPolymer`, `V2_Rubber`, `V2_Lens`)
      M4 Brushed Anodized Gunmetal Aluminum (`V2_Gunmetal`, `V2_Label`)
  - Low-passed physical micro-height -> OpenGL Normal (`Z_mean >= 0.90` assertion on every map).
Outputs:
  - D:/FPS3D/FPSGAME/SourceAssets/ModernTacticalSet20261113/HelmetV2_20261206/Textures/V2_*.png
  - D:/FPS3D/FPSGAME/SourceAssets/ModernTacticalSet20261113/HelmetV2_20261206/surfaces.json
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\ModernTacticalSet20261113\HelmetV2_20261206")
TEX_DIR = ROOT / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)


def lin_to_srgb(lin):
    a = np.clip(lin, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * (a ** (1.0 / 2.4)) - 0.055)


def srgb_to_lin(srgb):
    a = np.clip(srgb, 0.0, 1.0)
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def unit_noise(rng, n, sigma):
    f = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), sigma, mode="wrap")
    return np.clip((f - f.mean()) / max(float(f.std()), 1e-7), -3.0, 3.0) / 3.0


def hex_mesh_pattern(xx, yy, nx=19.0, ny=11.0):
    """True equilateral 3D hexagonal honeycomb tactical mesh (zero oval stretch!).
    19 / 11 = 1.7273 vs sqrt(3) = 1.7321 (<0.3% aspect error -> crisp periodic hexagons!)."""
    s3 = math.sqrt(3.0)
    u = xx * nx
    v = yy * ny * s3

    # Two staggered rectangular sublattices forming exact periodic hexagonal Voronoi cells
    du1 = (u % 1.0) - 0.5
    dv1 = (v % s3) - 0.5 * s3
    h1 = np.maximum(np.abs(du1), 0.5 * np.abs(du1) + (0.5 * s3) * np.abs(dv1))

    du2 = ((u + 0.5) % 1.0) - 0.5
    dv2 = ((v + 0.5 * s3) % s3) - 0.5 * s3
    h2 = np.maximum(np.abs(du2), 0.5 * np.abs(du2) + (0.5 * s3) * np.abs(dv2))

    # Exact flat-wall hexagon distance: 0 at cell center, 0.5 on hex wall
    hd = np.minimum(h1, h2)
    # Crisp raised woven ribs (0.33..0.50) framing deep hexagonal mesh voids (0..0.33)
    hole = np.clip((0.36 - hd) / 0.085, 0.0, 1.0)
    hole = hole * hole * (3.0 - 2.0 * hole)
    rib = 1.0 - hole
    # Micro braided nylon yarn texture along the raised ribs
    yarn = 0.5 + 0.5 * np.sin(2.0 * math.pi * (xx * 170.0 + yy * 135.0)) * np.cos(2.0 * math.pi * (xx * 115.0 - yy * 155.0))
    return rib.astype(np.float32), hole.astype(np.float32), yarn.astype(np.float32)


def build_ts01_label_patch(size=1024):
    """Subdued dark-silver & matte-charcoal embroidered/PVC `TS01 BALLISTIC` patch (zero third-party trademarks)."""
    w, h = 1024, 560
    art = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(art)
    # Crisp double stitched outer border
    d.rounded_rectangle((12, 12, w - 13, h - 13), radius=34, outline=220, width=14)
    d.rounded_rectangle((36, 36, w - 37, h - 37), radius=22, outline=95, width=4)
    # Center tactical divider rule
    d.rounded_rectangle((86, 294, w - 86, 306), radius=4, fill=215)

    font_path = r"C:\Windows\Fonts\arialbd.ttf"
    if not Path(font_path).is_file():
        font_path = r"C:\Windows\Fonts\segoeui.ttf"

    def draw_line(text, y, tw, th, fill=242):
        font = ImageFont.truetype(font_path, 170)
        box = font.getbbox(text)
        g = Image.new("L", (box[2] - box[0] + 6, box[3] - box[1] + 6), 0)
        ImageDraw.Draw(g).text((2 - box[0], 2 - box[1]), text, font=font, fill=fill, stroke_width=2)
        g = g.resize((tw, th), Image.Resampling.LANCZOS)
        art.paste(g, ((w - tw) // 2, y))

    draw_line("TS01", 62, 540, 120, fill=248)
    draw_line("BALLISTIC", 192, 660, 82, fill=225)
    draw_line("TACTICAL SYSTEM 01", 338, 520, 44, fill=210)
    draw_line("V2 TIER-1 SPEC", 412, 340, 38, fill=185)
    return np.asarray(art.resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0


# (linear_rgb, base_rough, metallic, res, tile_cm, specular, cloth_sheen)
SURFACES_SHADOW_GRAPHITE = {
    # M1 — Slate-Grey Tactical Fabrics (preserved for future Shadow Graphite Heavy Tactical Set!)
    "MeshCover":   ((0.160, 0.170, 0.184), 0.80, 0.00, 2048, 8.0, 0.34, 0.14),
    "Cordura":     ((0.098, 0.105, 0.115), 0.83, 0.00, 2048, 6.0, 0.30, 0.10),
    "LoopPile":    ((0.068, 0.073, 0.080), 0.90, 0.00, 1024, 5.0, 0.24, 0.22),
    "Composite":   ((0.044, 0.048, 0.054), 0.62, 0.04, 2048, 8.0, 0.42, 0.00),
    "Webbing":     ((0.048, 0.052, 0.058), 0.85, 0.00, 1024, 4.0, 0.28, 0.12),
    "PadMesh":     ((0.028, 0.031, 0.035), 0.88, 0.00, 1024, 4.0, 0.25, 0.14),
    "DarkPolymer": ((0.024, 0.027, 0.031), 0.52, 0.04, 1024, 5.0, 0.44, 0.00),
    "Rubber":      ((0.018, 0.020, 0.023), 0.54, 0.00, 1024, 4.0, 0.44, 0.00),
    "Lens":        ((0.042, 0.050, 0.064), 0.05, 0.16,  512, 4.0, 0.96, 0.00),
    "Gunmetal":    ((0.300, 0.320, 0.355), 0.30, 0.90, 1024, 5.0, 0.60, 0.00),
    "Label":       ((0.026, 0.029, 0.034), 0.72, 0.00, 1024, 6.0, 0.34, 0.06),
}

# Authentic Military Coyote Tan / Desert FDE 4-tier palette harmonized 1:1 with TS01 Carrier/Shirt/Pants/Gloves/Boots
SURFACES_COYOTE = {
    # T1 — Desert Coyote Shell & Tactical Cover Fabrics (rich woven honeycomb & 500D Cordura contrast!)
    "MeshCover":   ((0.308, 0.212, 0.112), 0.81, 0.00, 2048, 8.0, 0.32, 0.14),
    "Cordura":     ((0.232, 0.153, 0.077), 0.83, 0.00, 2048, 6.0, 0.29, 0.10),
    "LoopPile":    ((0.174, 0.115, 0.060), 0.91, 0.00, 1024, 5.0, 0.24, 0.22),
    "Composite":   ((0.288, 0.194, 0.098), 0.66, 0.02, 2048, 8.0, 0.38, 0.00),

    # T2 — Coyote Brown Chinstrap Webbing & Espresso Comfort Liner
    "Webbing":     ((0.180, 0.121, 0.063), 0.85, 0.00, 1024, 4.0, 0.28, 0.12),
    "PadMesh":     ((0.028, 0.024, 0.020), 0.88, 0.00, 1024, 4.0, 0.25, 0.14),

    # T3 — Warm Espresso-Charcoal Polymer (matches Carrier R5 ROC buckles!) & Matte Umber Rubber & Smoked Optics
    "DarkPolymer": ((0.044, 0.036, 0.028), 0.52, 0.04, 1024, 5.0, 0.42, 0.00),
    "Rubber":      ((0.024, 0.021, 0.018), 0.56, 0.00, 1024, 4.0, 0.42, 0.00),
    "Lens":        ((0.044, 0.048, 0.056), 0.05, 0.16,  512, 4.0, 0.96, 0.00),

    # T4 — Anodized Dark FDE-Bronze Aluminum (L4G24 Shroud / Flashlight / ComTac Arms) & Coyote-Gold Patch
    "Gunmetal":    ((0.278, 0.238, 0.188), 0.31, 0.88, 1024, 5.0, 0.58, 0.00),
    "Label":       ((0.032, 0.028, 0.024), 0.72, 0.00, 1024, 6.0, 0.34, 0.06),
}

SURFACES = SURFACES_COYOTE


def generate_surface(name, idx, spec, palette="coyote"):
    lin_rgb, rough, metal, n, span_cm, specular, sheen = spec
    rng = np.random.default_rng(20261206 + idx * 1337)
    yy, xx = np.indices((n, n), dtype=np.float32) / n

    macro = unit_noise(rng, n, max(2.0, n / 22.0))
    mid = unit_noise(rng, n, max(1.2, n / 72.0))
    grit = unit_noise(rng, n, max(0.8, n / 320.0))
    fine = unit_noise(rng, n, max(0.6, n / 640.0))

    h = 0.0025 * grit + 0.0008 * fine
    var = 0.04 * macro + 0.03 * mid + 0.025 * grit
    r_map = np.full((n, n), rough, dtype=np.float32) + 0.035 * mid + 0.02 * grit
    m_map = np.full((n, n), metal, dtype=np.float32)
    ao = np.full((n, n), 0.985, dtype=np.float32)
    base_lin = np.broadcast_to(np.asarray(lin_rgb, dtype=np.float32), (n, n, 3)).copy()

    if name == "MeshCover":
        rib, hole, yarn = hex_mesh_pattern(xx, yy, nx=19.0, ny=11.0)
        h = 0.038 * rib + 0.004 * yarn * rib + 0.0015 * grit
        void_base = 0.16 if palette == "coyote" else 0.10
        cell_mul = void_base + (1.04 - void_base) * rib + 0.07 * (yarn - 0.5) * rib
        base_lin *= cell_mul[:, :, None] * (1.0 + 0.04 * macro[:, :, None] + 0.03 * mid[:, :, None])
        ao = np.clip(0.28 + 0.70 * rib, 0.24, 1.0)
        r_map = np.clip(rough - 0.06 * rib + 0.10 * hole + 0.03 * mid, 0.45, 0.96)
    elif name == "Cordura":
        # 500D Cordura basketweave + crisp tactical ripstop grid (tactile at both 3P and macro!)
        u = 2.0 * math.pi * xx * 76.0
        v = 2.0 * math.pi * yy * 76.0
        weave = 0.5 + 0.5 * np.sin(u) * np.sin(v)
        rip_x = np.exp(-((np.sin(math.pi * xx * 14.0)) ** 2) / 0.018)
        rip_y = np.exp(-((np.sin(math.pi * yy * 14.0)) ** 2) / 0.018)
        rip = np.maximum(rip_x, rip_y)
        h = 0.0125 * weave + 0.0110 * rip + 0.0020 * grit
        base_lin *= (0.90 + 0.16 * weave + 0.12 * rip + 0.05 * macro)[:, :, None]
        ao = np.clip(0.82 + 0.15 * weave + 0.04 * rip, 0.70, 1.0)
        r_map = np.clip(rough - 0.04 * rip + 0.03 * mid, 0.55, 0.96)
    elif name == "Composite":
        # Fine matte ballistic aramid anti-reflective stipple coating
        stipple = unit_noise(rng, n, max(1.0, n / 190.0))
        pellets = (np.maximum(stipple + 0.15, 0.0) ** 1.35)
        h = 0.0065 * pellets + 0.0025 * grit + 0.0012 * fine
        base_lin *= (1.0 + 0.07 * macro + 0.06 * stipple + 0.04 * grit)[:, :, None]
        ao = np.clip(0.95 - 0.04 * np.maximum(-stipple, 0.0), 0.85, 1.0)
        r_map = np.clip(rough + 0.05 * grit - 0.04 * pellets + 0.03 * macro, 0.42, 0.82)
    elif name == "DarkPolymer":
        # Fine injection-molded bead-blasted tactical glass-filled nylon grain (satin-matte, never glossy!)
        h = 0.0038 * grit + 0.0014 * fine
        base_lin *= (1.0 + 0.05 * macro + 0.04 * mid + 0.02 * grit)[:, :, None]
        r_map = np.clip(rough + 0.05 * macro + 0.04 * grit, 0.42, 0.66)
    elif name == "Gunmetal":
        # Anodized brushed CNC aluminum with subtle directional machining micro-lines & edge wear feel
        brush = np.sin(2.0 * math.pi * yy * 260.0 + 0.8 * mid) * 0.5 + 0.5
        scratches = unit_noise(rng, n, max(0.8, n / 280.0))
        h = 0.0012 * brush + 0.0007 * grit
        base_lin *= (0.95 + 0.09 * brush + 0.06 * macro + 0.04 * scratches)[:, :, None]
        r_map = np.clip(rough + 0.05 * macro - 0.04 * brush + 0.03 * grit, 0.18, 0.44)
    elif name == "Webbing":
        # Heavy nylon herringbone tactical strap weave
        u = 2.0 * math.pi * xx * 84.0
        v = 2.0 * math.pi * yy * 48.0
        chevron = np.sin(u + 1.8 * np.abs(((yy * 16.0) % 1.0) - 0.5) * math.pi)
        over = np.tanh(3.5 * np.sin(u * 0.5) * np.sin(v * 0.5))
        threads = 0.5 + 0.35 * chevron + 0.15 * over
        h = 0.011 * threads + 0.0018 * grit
        base_lin *= (0.90 + 0.18 * threads + 0.04 * macro)[:, :, None]
        ao = np.clip(0.84 + 0.14 * threads, 0.72, 1.0)
    elif name == "LoopPile":
        curls = unit_noise(rng, n, 1.5) - 0.65 * unit_noise(rng, n, 4.2)
        fiber = np.sin(2.0 * math.pi * (xx * 110.0 + yy * 95.0) + 8.0 * curls)
        h = 0.0095 * grit + 0.0035 * fiber + 0.0025 * mid
        base_lin *= (1.0 + 0.14 * curls + 0.05 * fiber + 0.04 * macro)[:, :, None]
        ao = np.clip(0.92 - 0.08 * np.maximum(-curls, 0.0), 0.75, 1.0)
    elif name == "PadMesh":
        rib, hole, _ = hex_mesh_pattern(xx, yy, nx=26.0, ny=15.0)
        h = 0.015 * rib + 0.002 * grit
        base_lin *= (0.35 + 0.70 * rib)[:, :, None]
        ao = np.clip(0.45 + 0.53 * rib, 0.35, 1.0)
    elif name == "Rubber":
        h = 0.0028 * grit + 0.0010 * fine
        base_lin *= (1.0 + 0.04 * macro + 0.03 * grit)[:, :, None]
        r_map = np.clip(rough + 0.04 * mid + 0.03 * grit, 0.42, 0.68)
    elif name == "Lens":
        # Smoked IR optical polycarbonate/glass with subtle internal reflector core highlight
        rr = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2)
        ring = 0.5 + 0.5 * np.cos(rr * 36.0)
        core = np.exp(-(rr * rr) / 0.022)
        h = 0.0012 * ring
        base_lin = base_lin * (0.75 + 0.30 * ring)[:, :, None] + np.array([0.08, 0.095, 0.12], dtype=np.float32) * core[:, :, None]
        r_map = np.clip(rough + 0.02 * (1.0 - ring), 0.03, 0.12)
    elif name == "Label":
        relief = build_ts01_label_patch(n)
        rel_sm = gaussian_filter(relief, 1.6)
        h = 0.026 * rel_sm + 0.002 * grit
        if palette == "coyote":
            # Crisp subdued Coyote-Gold lettering on warm dark charcoal PVC backing (matches TS01 heritage!)
            letter_lin = np.array([0.560, 0.415, 0.215], dtype=np.float32) * (1.0 + 0.035 * grit[:, :, None])
            m_map = np.clip(0.18 * relief, 0.0, 0.24)
        else:
            letter_lin = np.array([0.48, 0.50, 0.54], dtype=np.float32) * (1.0 + 0.04 * grit[:, :, None])
            m_map = np.clip(0.32 * relief, 0.0, 0.38)
        base_lin = base_lin * (1.0 - relief[:, :, None]) + letter_lin * relief[:, :, None]
        r_map = np.clip(rough - 0.24 * relief + 0.03 * grit, 0.30, 0.85)

    # Anti-static low-pass before finite difference (strict `blender-hardsurface-checklist` Z_mean >= 0.90!)
    h_lp = gaussian_filter(h.astype(np.float32), 0.85, mode="wrap")
    px = span_cm / float(n)
    dx = (np.roll(h_lp, -1, axis=1) - np.roll(h_lp, 1, axis=1)) / (2.0 * px)
    dy = (np.roll(h_lp, -1, axis=0) - np.roll(h_lp, 1, axis=0)) / (2.0 * px)
    # Cap extreme slopes gently so Z_mean stays cleanly >= 0.92
    slope = np.sqrt(dx * dx + dy * dy)
    cap = np.maximum(1.0, slope / 0.65)
    dx /= cap
    dy /= cap
    normals = np.stack((-dx, dy, np.ones_like(dx)), axis=-1)
    normals /= np.linalg.norm(normals, axis=2, keepdims=True)
    z_mean = float(normals[:, :, 2].mean())
    if z_mean < 0.90:
        raise RuntimeError(f"Normal Z_mean too low on {name}: {z_mean:.4f}")

    base_srgb = np.uint8(np.clip(lin_to_srgb(base_lin) * 255.0, 0, 255))
    norm_u8 = np.uint8(np.clip((normals * 0.5 + 0.5) * 255.0, 0, 255))
    orm_u8 = np.uint8(np.clip(np.stack((ao, r_map, m_map), axis=-1) * 255.0, 0, 255))

    digests = {}
    for ch, arr in (("BaseColor", base_srgb), ("NormalGL", norm_u8), ("ORM", orm_u8)):
        fp = TEX_DIR / f"V2_{name}_{ch}.png"
        Image.fromarray(arr).save(fp, compress_level=3)
        digests[ch] = hashlib.sha256(fp.read_bytes()).hexdigest()

    mean_srgb = [round(float(base_srgb[:, :, c].mean()), 1) for c in range(3)]
    mean_lin = [round(float(base_lin[:, :, c].mean()), 4) for c in range(3)]
    print(f"V2_TEX {name:12s} {n:4d}px sRGB={mean_srgb} lin={mean_lin} normZ={z_mean:.4f} rough={float(r_map.mean()):.3f} metal={float(m_map.mean()):.3f}")
    return {
        "resolution": n,
        "tile_cm": span_cm,
        "base_srgb": mean_srgb,
        "base_linear": mean_lin,
        "roughness": round(float(r_map.mean()), 4),
        "metallic": round(float(m_map.mean()), 4),
        "specular": specular,
        "sheen": sheen,
        "normal_z_mean": round(z_mean, 4),
        "sha256": digests,
    }


def main():
    palette = "coyote"
    for arg in sys.argv[1:]:
        if arg in ("coyote", "shadow_graphite"):
            palette = arg
    table = SURFACES_COYOTE if palette == "coyote" else SURFACES_SHADOW_GRAPHITE
    meta = {}
    for idx, (name, spec) in enumerate(table.items()):
        meta[name] = generate_surface(name, idx, spec, palette=palette)
    out = ROOT / "surfaces.json"
    out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"HELMET_V2_TEXTURES_COMPLETE: palette={palette} count={len(meta)} out={out}")


if __name__ == "__main__":
    main()
