"""Synthesize Photoreal 4K PBR Texture Suite (BaseColor, ORM, Normal_GL, Normal_DX) for
M-440 INCENDIARY / THERMITE GRENADE from true 4K Cycles OptiX baked masks.

Follows FPSGAME prop-color-contrast-standard.md (linear-light calibrated oxide terracotta-red enamel,
burnt amber hazard stripes, burnished metallic copper-bronze thermite core, dark parkerized gunmetal
collars/shoulders/fuse/louvers, bare steel edge chipping, and crisp weathered tactical stenciling).

Outputs (F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M440Incendiary/Textures/):
  - T_M440_Incendiary_BaseColor.png   (4096x4096 sRGB)
  - T_M440_Incendiary_ORM.png         (4096x4096 Linear: R=AO, G=Roughness, B=Metallic)
  - T_M440_Incendiary_Normal_GL.png   (4096x4096 OpenGL tangent-space normal for Blender)
  - T_M440_Incendiary_Normal_DX.png   (4096x4096 DirectX tangent-space normal for UE 5.8)

Run:
  python -I D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/synth_m440_pbr.py
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M440Incendiary")
BAKE_DIR = PROD_DIR / "Bake"
TEX_DIR = PROD_DIR / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

RES = 4096
rng = np.random.default_rng(4402026)


def load_gray(path: Path) -> np.ndarray:
    im = Image.open(path).convert("L")
    if im.size != (RES, RES):
        im = im.resize((RES, RES), Image.Resampling.BILINEAR)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_rgb(path: Path) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (RES, RES):
        im = im.resize((RES, RES), Image.Resampling.BILINEAR)
    return np.asarray(im, dtype=np.float32) / 255.0


def smooth_noise_2d(grid_size: int, seed: int) -> np.ndarray:
    r = np.random.default_rng(seed)
    g = r.random((grid_size, grid_size), dtype=np.float32)
    im = Image.fromarray((g * 255.0).astype(np.uint8), mode="L").resize((RES, RES), Image.Resampling.BICUBIC)
    return np.asarray(im, dtype=np.float32) / 255.0


def fbm_noise(seed_base: int) -> np.ndarray:
    acc = np.zeros((RES, RES), dtype=np.float32)
    w_sum = 0.0
    for idx, (gs, w) in enumerate(((16, 0.35), (48, 0.30), (144, 0.20), (420, 0.15))):
        acc += smooth_noise_2d(gs, seed_base + idx * 19) * w
        w_sum += w
    return acc / w_sum


def make_scratches_map(n_scratches: int = 2600) -> np.ndarray:
    im = Image.new("L", (RES, RES), 0)
    draw = ImageDraw.Draw(im)
    r = np.random.default_rng(440909)
    for _ in range(n_scratches):
        x0 = float(r.uniform(0, RES))
        y0 = float(r.uniform(0, RES))
        length = float(r.exponential(70.0) + 16.0)
        ang = float(r.uniform(0, 2.0 * math.pi))
        xm = x0 + math.cos(ang) * length * 0.5 + float(r.normal(0, 3.8))
        ym = y0 + math.sin(ang) * length * 0.5 + float(r.normal(0, 3.8))
        x1 = x0 + math.cos(ang) * length
        y1 = y0 + math.sin(ang) * length
        val = int(r.integers(70, 220))
        width = 1 if r.random() < 0.78 else 2
        draw.line([(x0, y0), (xm, ym), (x1, y1)], fill=val, width=width)
    im = im.filter(ImageFilter.GaussianBlur(radius=0.6))
    return np.asarray(im, dtype=np.float32) / 255.0


def find_font(size: int, bold: bool = True):
    candidates = (
        [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]
        if bold else
        [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf"]
    )
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def render_hazard_and_stencils(meta: dict):
    """Paint crisp diagonal amber-orange hazard stripes + razor-sharp vertical/horizontal tactical stencils
    onto the exact locked planar UV islands of M-440!"""
    im_hazard = Image.new("L", (RES, RES), 0)
    im_stencil = Image.new("L", (RES, RES), 0)
    d_haz = ImageDraw.Draw(im_hazard)
    d_stn = ImageDraw.Draw(im_stencil)

    boxes = meta["planar_uv_boxes"]

    def uv_to_px_box(uv_box):
        u0, u1, v0, v1 = uv_box
        x0 = int(round(u0 * RES))
        x1 = int(round(u1 * RES))
        y0 = int(round((1.0 - v1) * RES))  # UV v=1 is TOP -> PIL y=0
        y1 = int(round((1.0 - v0) * RES))
        return x0, y0, x1, y1

    # 1. Diagonal 45-deg hazard warning stripes on TOP 13.5% & BOTTOM 13.5% bands of ALL 4 solid red faces!
    for skey in ("solid_k6", "solid_k2", "solid_k0", "solid_k4"):
        x0, y0, x1, y1 = uv_to_px_box(boxes[skey]["uv_box"])
        pw = x1 - x0
        ph = y1 - y0
        band_h = int(ph * 0.132)
        margin_x = int(pw * 0.03)
        margin_y = int(ph * 0.015)

        # Draw crisp 45-deg slanted stripes inside top and bottom bands (using local patch clip!)
        for by0, by1 in ((y0 + margin_y, y0 + margin_y + band_h), (y1 - margin_y - band_h, y1 - margin_y)):
            bw = max(1, (x1 - margin_x) - (x0 + margin_x))
            bh = max(1, by1 - by0)
            patch = Image.new("L", (bw, bh), 0)
            dp = ImageDraw.Draw(patch)
            period = max(24, int(pw * 0.21))
            stripe_w = int(period * 0.48)
            for sx in range(-bh - period, bw + bh + period, period):
                # 45-deg bottom-left to top-right hazard slant matching M440_Ref!
                poly = [
                    (sx, bh),
                    (sx + stripe_w, bh),
                    (sx + stripe_w + bh, 0),
                    (sx + bh, 0),
                ]
                dp.polygon(poly, fill=255)
            im_hazard.paste(patch, (x0 + margin_x, by0))

    # 2. Razor-sharp VERTICAL 90-deg CCW rotated military stencil on Front Hero solid_k6 & Back solid_k2!
    #    Reads bottom-to-top exactly like M440_Ref Front View & Side View:
    #      "INCENDIARY / THERMITE"  (bold primary)
    #      "GRENADE, INCEND, M-440" (crisp secondary)
    #      "LOT 26-711-02"          (compact lot line)
    for skey in ("solid_k6", "solid_k2"):
        x0, y0, x1, y1 = uv_to_px_box(boxes[skey]["uv_box"])
        pw = x1 - x0
        ph = y1 - y0
        # Render horizontally onto a canvas of size (ph, pw), then rotate +90 deg CCW!
        # Keep clear of the top & bottom 16% hazard stripe bands!
        inner_len = int(ph * 0.66)
        inner_h = int(pw * 0.84)
        txt_im = Image.new("L", (inner_len, inner_h), 0)
        dt = ImageDraw.Draw(txt_im)

        lines = [
            ("INCENDIARY / THERMITE", find_font(int(pw * 0.145), bold=True)),
            ("GRENADE, INCEND, M-440", find_font(int(pw * 0.088), bold=True)),
            ("LOT 26-711-02", find_font(int(pw * 0.072), bold=False)),
        ]
        # Measure & stack centered vertically on txt_im
        bboxes = [dt.textbbox((0, 0), s, font=f) for s, f in lines]
        hs = [bb[3] - bb[1] for bb in bboxes]
        gaps = [int(pw * 0.045), int(pw * 0.032), 0]
        total_stack = sum(hs) + sum(gaps)
        cy = (inner_h - total_stack) * 0.5
        for (s, f), bb, lh, gp in zip(lines, bboxes, hs, gaps):
            tw = bb[2] - bb[0]
            # Left-aligned subtly or centered cleanly along the barrel axis (centered matches ref cleanly!)
            tx = (inner_len - tw) * 0.5 - bb[0]
            dt.text((tx, cy - bb[1]), s, fill=255, font=f)
            cy += lh + gp

        rot_im = txt_im.rotate(90, expand=True)
        px = x0 + (pw - rot_im.width) // 2
        py = y0 + (ph - rot_im.height) // 2
        im_stencil.paste(rot_im, (px, py), rot_im)

    # 3. Crisp HORIZONTAL warning stencils on the 4 vented diagonal faces' lower red aprons!
    apron_texts = {
        "vent_apron_k5": [("DANGER:", 0.19), ("HIGH TEMP", 0.19)],     # Front-Left (exact ref position, typo fixed!)
        "vent_apron_k7": [("WARNING: THERMAL", 0.17)],                 # Front-Right (exact ref Front & Side View!)
        "vent_apron_k3": [("WARNING: THERMAL", 0.17)],                 # Rear-Left
        "vent_apron_k1": [("DANGER:", 0.19), ("HIGH TEMP", 0.19)],     # Rear-Right
    }
    for akey, spec in apron_texts.items():
        x0, y0, x1, y1 = uv_to_px_box(boxes[akey]["uv_box"])
        pw = x1 - x0
        ph = y1 - y0
        cx = (x0 + x1) * 0.5
        cy = (y0 + y1) * 0.5
        items = [(txt, find_font(max(14, int(ph * scale)), bold=True)) for txt, scale in spec]
        bboxes = [d_stn.textbbox((0, 0), s, font=f) for s, f in items]
        hs = [bb[3] - bb[1] for bb in bboxes]
        gap = int(ph * 0.10) if len(items) > 1 else 0
        tot_h = sum(hs) + gap * (len(items) - 1)
        cur_y = cy - tot_h * 0.5
        for (s, f), bb, lh in zip(items, bboxes, hs):
            tw = bb[2] - bb[0]
            # Auto-fit horizontally inside apron width with 10% side margins
            if tw > pw * 0.84:
                f = find_font(max(12, int(ph * spec[0][1] * (pw * 0.84 / tw))), bold=True)
                bb = d_stn.textbbox((0, 0), s, font=f)
                tw = bb[2] - bb[0]
                lh = bb[3] - bb[1]
            d_stn.text((cx - tw * 0.5 - bb[0], cur_y - bb[1]), s, fill=255, font=f)
            cur_y += lh + gap

    im_hazard = im_hazard.filter(ImageFilter.GaussianBlur(radius=0.55))
    im_stencil = im_stencil.filter(ImageFilter.GaussianBlur(radius=0.45))
    return (
        np.asarray(im_hazard, dtype=np.float32) / 255.0,
        np.asarray(im_stencil, dtype=np.float32) / 255.0,
    )


def main():
    meta = json.loads((PROD_DIR / "m440_cad_meta.json").read_text("utf-8"))
    print("Loading 4K Cycles OptiX bakes for M-440...", flush=True)
    ao_raw = load_gray(BAKE_DIR / "T_M440_Bake_AO.png")
    edge_raw = load_gray(BAKE_DIR / "T_M440_Bake_EdgeWear.png")
    nrm_raw = load_rgb(BAKE_DIR / "T_M440_Bake_Normal.png")
    part_pos = load_rgb(BAKE_DIR / "T_M440_Bake_PartPos.png")

    part_id = np.round(part_pos[:, :, 0] * 10.0).astype(np.int32)
    z_norm = part_pos[:, :, 1]

    print("Generating multi-scale oxide enamel, copper patina, gunmetal grain & scratches...", flush=True)
    mottle_coarse = fbm_noise(4401)
    mottle_fine = smooth_noise_2d(768, 4409)
    grain_x = smooth_noise_2d(1024, 4421)
    grain_y = np.asarray(
        Image.fromarray((rng.random((256, 1024)) * 255).astype(np.uint8), mode="L").resize((RES, RES), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    brushed = 0.55 * grain_y + 0.45 * grain_x
    scratches = make_scratches_map(2600)

    ao = np.clip(ao_raw, 0.0, 1.0)
    ao_crevice = np.clip((ao - 0.08) / 0.92, 0.0, 1.0) ** 1.16
    grime = np.clip(1.0 - ao_crevice, 0.0, 1.0) ** 1.45

    wear_breakup = np.clip(0.58 + 0.62 * (mottle_coarse - 0.35) + 0.25 * (mottle_fine - 0.5), 0.25, 1.25)
    exposed_mask = np.clip((ao - 0.30) / 0.48, 0.0, 1.0)
    edge_wear = np.clip(edge_raw * wear_breakup * (0.25 + 0.75 * exposed_mask), 0.0, 1.0)
    edge_ridge = np.clip((edge_raw - 0.34) / 0.56, 0.0, 1.0) * exposed_mask
    scratch_vis = np.clip(scratches * (0.35 + 0.65 * exposed_mask) * (0.55 + 0.65 * mottle_coarse), 0.0, 1.0)

    # -----------------------------------------------------------------------
    # 1. BASECOLOR (4096x4096 sRGB — Photoreal Oxide Red + Amber Stripes + Copper Core + Gunmetal!)
    #    Part IDs:
    #      0 = InnerChassis (deep matte dark recess)
    #      1 = CopperThermiteCore (burnished warm copper-bronze horizontal thermal ribs!)
    #      2 = RedArmorBarrel (brick/oxide terracotta-red military enamel + chipped bare steel chamfers!)
    #      3 = GunmetalCollars / BeveledShoulders / VentLouvers / Caps (dark parkerized charcoal steel)
    #      4 = CollarScrews / FuseGland (dark machined steel)
    #      5 = FuseHousing / Buttress / HingeEars (dark forged gunmetal)
    #      6 = HingeHexPin / SidePins (machined steel)
    #      7 = SafetySpoon (satin brushed gunmetal)
    #      8 = PinHexBoss (machined steel)
    #      9 = HexPullRing (brighter brushed CNC gunmetal)
    # -----------------------------------------------------------------------
    # Start with dark cool parkerized charcoal gunmetal matching M440_Ref heavy military steel!
    base_luma = np.full((RES, RES), 0.165, dtype=np.float32)
    base_luma[part_id == 0] = 0.088  # deep matte dark shadow chassis & armored dark louver bars
    base_luma[part_id == 3] = 0.158  # heavy dark gunmetal collars & beveled shoulders
    base_luma[part_id == 4] = 0.145  # micro-hex screws & circular fuse gland
    base_luma[part_id == 5] = 0.155  # fuse housing & hinge ears
    base_luma[part_id == 6] = 0.195  # hinge hex pin & side pins
    base_luma[part_id == 7] = 0.185  # safety spoon cap & lever (unified forged gunmetal!)
    base_luma[part_id == 8] = 0.205  # pin hex boss
    base_luma[part_id == 9] = 0.222  # symmetric CNC hex pull-ring

    patina = (mottle_coarse - 0.5) * 0.048 + (brushed - 0.5) * 0.028 + (z_norm - 0.48) * 0.018
    luma_steel = np.clip(base_luma + patina, 0.035, 0.48)
    wear_steel_val = 0.40 + 0.10 * mottle_fine
    luma_steel = luma_steel * (1.0 - edge_wear * 0.46) + wear_steel_val * (edge_wear * 0.46)
    luma_steel = np.clip(luma_steel + edge_ridge * 0.11 + scratch_vis * 0.11, 0.03, 0.72)

    bc_r = luma_steel * 0.978 + grime * 0.005
    bc_g = luma_steel * 0.992 + grime * 0.004
    bc_b = luma_steel * 1.010

    # --- Zone A: Deep Heat-Tempered Copper-Bronze Ribbed Thermite Core (PartID == 1) ---
    is_copper = (part_id == 1)
    cu_patina = (mottle_coarse - 0.5) * 0.09 + (brushed - 0.5) * 0.05
    cu_r = np.clip(0.58 + cu_patina + edge_wear * 0.11, 0.22, 0.74)
    cu_g = np.clip(0.30 + cu_patina * 0.62 + edge_wear * 0.07, 0.10, 0.46)
    cu_b = np.clip(0.085 + cu_patina * 0.25 + edge_wear * 0.03, 0.025, 0.20)
    bc_r = np.where(is_copper, cu_r, bc_r)
    bc_g = np.where(is_copper, cu_g, bc_g)
    bc_b = np.where(is_copper, cu_b, bc_b)

    # --- Zone B: Deep Rich Burnt Iron-Oxide Red Military Enamel Barrel (PartID == 2) ---
    # Deep crimson-terracotta oxide paint calibrated strictly in linear light for AgX (ZERO chalky salmon/pink!)
    is_red = (part_id == 2)
    enamel_var = (mottle_coarse - 0.5) * 0.075 + (mottle_fine - 0.5) * 0.030 + (brushed - 0.5) * 0.022
    red_r = np.clip(0.375 + enamel_var, 0.18, 0.52)
    red_g = np.clip(0.095 + enamel_var * 0.34, 0.038, 0.19)
    red_b = np.clip(0.056 + enamel_var * 0.22, 0.022, 0.12)

    # Hazard stripes & stencils on planar UV islands!
    hazard_raw, stencil_raw = render_hazard_and_stencils(meta)
    paint_chip_noise = np.clip(1.0 - scratch_vis * 0.52 - (1.0 - mottle_fine) * 0.09, 0.56, 1.0)
    hazard = np.clip(hazard_raw * paint_chip_noise, 0.0, 1.0) * is_red.astype(np.float32)

    # Rich burnt industrial amber-orange hazard stripes (deep high-contrast military warning orange, zero neon!)
    amb_r = np.clip(0.62 + enamel_var * 0.65, 0.38, 0.74)
    amb_g = np.clip(0.275 + enamel_var * 0.42, 0.14, 0.38)
    amb_b = np.clip(0.072 + enamel_var * 0.22, 0.028, 0.14)
    red_r = red_r * (1.0 - hazard) + amb_r * hazard
    red_g = red_g * (1.0 - hazard) + amb_g * hazard
    red_b = red_b * (1.0 - hazard) + amb_b * hazard

    # Crisp localized bare-steel edge chipping along red panel chamfers (matches M440_Ref metallic grey borders!)
    red_chip = np.clip((edge_wear - 0.24) * 1.18 + edge_ridge * 0.52 + scratch_vis * 0.36, 0.0, 0.88) * is_red.astype(np.float32)
    chip_steel = 0.31 + 0.10 * mottle_fine + edge_ridge * 0.09
    red_r = red_r * (1.0 - red_chip) + chip_steel * 0.98 * red_chip
    red_g = red_g * (1.0 - red_chip) + chip_steel * 0.99 * red_chip
    red_b = red_b * (1.0 - red_chip) + chip_steel * 1.01 * red_chip

    bc_r = np.where(is_red, red_r, bc_r)
    bc_g = np.where(is_red, red_g, bc_g)
    bc_b = np.where(is_red, red_b, bc_b)

    # Apply rich crevice AO & soot darkening (copper retains rich dark-recessed bronze depth!)
    ao_mul = np.where(is_copper, 0.24 + 0.76 * ao_crevice, 0.20 + 0.80 * ao_crevice)
    grime_mul = np.where(is_copper, 1.0 - grime * 0.34, 1.0 - grime * 0.42)
    bc_r = np.clip(bc_r * ao_mul * grime_mul, 0.018, 0.85)
    bc_g = np.clip(bc_g * ao_mul * grime_mul, 0.018, 0.85)
    bc_b = np.clip(bc_b * ao_mul * grime_mul, 0.018, 0.86)

    # Crisp off-white tactical stenciling popping cleanly against deep rust-oxide enamel!
    stencil_wear = np.clip(1.0 - scratch_vis * 0.36 - (1.0 - mottle_fine) * 0.05, 0.72, 1.0)
    stencil = np.clip(stencil_raw * stencil_wear, 0.0, 1.0) * is_red.astype(np.float32)
    bc_r = bc_r * (1.0 - stencil) + 0.84 * stencil
    bc_g = bc_g * (1.0 - stencil) + 0.84 * stencil
    bc_b = bc_b * (1.0 - stencil) + 0.81 * stencil

    # Quantitative linear-light calibration report (prop-color-contrast-standard.md gate!)
    bc_rgb = np.stack([bc_r, bc_g, bc_b], axis=-1)
    lin = np.power(np.clip(bc_rgb, 0.0, 1.0), 2.2)
    lin_luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    v_srgb = np.max(bc_rgb, axis=-1)
    print(
        f"M440_COLOR_GATE LinLuma_P50={np.percentile(lin_luma, 50):.3f} "
        f"LinLuma_P95={np.percentile(lin_luma, 95):.3f} "
        f"P98(V)={np.percentile(v_srgb, 98):.3f} "
        f"Red_Med={np.round(np.median(bc_rgb[is_red], axis=0), 3)} "
        f"Copper_Med={np.round(np.median(bc_rgb[is_copper], axis=0), 3)}",
        flush=True,
    )

    Image.fromarray(np.round(np.clip(bc_rgb, 0, 1) * 255.0).astype(np.uint8), mode="RGB").save(
        TEX_DIR / "T_M440_Incendiary_BaseColor.png"
    )
    print("SAVED BaseColor ->", TEX_DIR / "T_M440_Incendiary_BaseColor.png", flush=True)

    # -----------------------------------------------------------------------
    # 2. ORM (4096x4096 Linear: R=AO, G=Roughness, B=Metallic)
    # -----------------------------------------------------------------------
    rough = np.full((RES, RES), 0.42, dtype=np.float32)
    rough[part_id == 0] = 0.76  # deep matte dark cavity
    rough[part_id == 1] = 0.30  # gleaming metallic copper-bronze thermite core!
    rough[part_id == 2] = 0.46  # matte-satin tactical red oxide enamel
    rough[part_id == 3] = 0.41  # gunmetal collars, bevels & louvers
    rough[part_id == 7] = 0.34  # satin brushed safety spoon
    rough[part_id == 9] = 0.32  # crisp brushed CNC hex ring

    rough += (mottle_coarse - 0.5) * 0.13 + (brushed - 0.5) * 0.06
    # Exposed worn steel edges & scratches are smoother for crisp metallic highlights!
    rough = rough * (1.0 - edge_wear * 0.46) + 0.22 * (edge_wear * 0.46)
    rough = rough * (1.0 - red_chip * 0.55) + 0.25 * (red_chip * 0.55)
    rough = rough * (1.0 - scratch_vis * 0.40) + 0.22 * (scratch_vis * 0.40)
    rough = rough * (1.0 - grime * 0.52) + 0.76 * (grime * 0.52)
    rough = rough * (1.0 - stencil) + 0.56 * stencil
    rough = np.clip(rough, 0.16, 0.88)

    metal = np.full((RES, RES), 0.85, dtype=np.float32)
    metal[part_id == 0] = 0.72  # dark heat-blackened steel louvers & recess frame
    metal[part_id == 1] = 0.90  # bare copper-bronze metal!
    metal[part_id == 2] = 0.16  # painted red military enamel (dielectric!)
    metal[part_id == 7] = 0.88
    metal[part_id == 9] = 0.91
    # Chipped edges on red enamel reveal bare gunmetal steel (0.90 metallic)!
    metal = metal * (1.0 - red_chip) + 0.90 * red_chip
    metal = np.clip(metal + edge_wear * 0.08 + scratch_vis * 0.08, 0.0, 0.96)
    metal = metal * (1.0 - grime * 0.50) + 0.28 * (grime * 0.50)
    metal = metal * (1.0 - stencil) + 0.06 * stencil
    metal = np.clip(metal, 0.05, 0.96)

    ao_out = np.clip(0.18 + 0.82 * ao_crevice, 0.12, 1.0)
    orm_u8 = np.stack([ao_out, rough, metal], axis=-1)
    Image.fromarray(np.round(orm_u8 * 255.0).astype(np.uint8), mode="RGB").save(
        TEX_DIR / "T_M440_Incendiary_ORM.png"
    )
    print("SAVED ORM ->", TEX_DIR / "T_M440_Incendiary_ORM.png", flush=True)

    # -----------------------------------------------------------------------
    # 3. NORMAL MAP (4096x4096 OpenGL + DirectX: Cycles Bevel Normal + Fine Grain, Scratches & Paint Chip Step!)
    # -----------------------------------------------------------------------
    nx = nrm_raw[:, :, 0] * 2.0 - 1.0
    ny = nrm_raw[:, :, 1] * 2.0 - 1.0
    nz = np.clip(nrm_raw[:, :, 2] * 2.0 - 1.0, 0.05, 1.0)

    h_micro = brushed * 0.16 - scratch_vis * 0.52 - red_chip * 0.22 + stencil * 0.09 + hazard * 0.05
    gx = np.roll(h_micro, -1, axis=1) - np.roll(h_micro, 1, axis=1)
    gy = np.roll(h_micro, -1, axis=0) - np.roll(h_micro, 1, axis=0)

    strength = 0.24
    nx_f = nx - gx * strength
    ny_f = ny + gy * strength
    nz_f = nz
    nlen = np.sqrt(nx_f * nx_f + ny_f * ny_f + nz_f * nz_f) + 1e-6
    nx_f /= nlen
    ny_f /= nlen
    nz_f /= nlen

    n_gl = np.stack([nx_f * 0.5 + 0.5, ny_f * 0.5 + 0.5, nz_f * 0.5 + 0.5], axis=-1)
    n_dx = np.stack([nx_f * 0.5 + 0.5, (-ny_f) * 0.5 + 0.5, nz_f * 0.5 + 0.5], axis=-1)

    Image.fromarray(np.round(np.clip(n_gl, 0, 1) * 255.0).astype(np.uint8), mode="RGB").save(
        TEX_DIR / "T_M440_Incendiary_Normal_GL.png"
    )
    Image.fromarray(np.round(np.clip(n_dx, 0, 1) * 255.0).astype(np.uint8), mode="RGB").save(
        TEX_DIR / "T_M440_Incendiary_Normal_DX.png"
    )
    print("M440_4K_PBR_SYNTH_DONE", flush=True)


if __name__ == "__main__":
    main()
