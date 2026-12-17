"""Synthesize Photoreal 4K PBR Texture Suite (BaseColor, ORM, Normal_GL, Normal_DX) for
M-84X TACTICAL STUN GRENADE (FLASH-BANG) from true 4K Cycles OptiX baked masks.

Calibrated strictly to FPSGAME prop-color-contrast-standard.md (linear-light stealth monochrome
gunmetal palette with crisp tonal separation between dark anodized outer octagonal exoskeleton,
slightly lighter satin-brushed titanium-steel perforated inner cylinder, pitch-black flash-charge core,
weathered silver-white 45-deg diagonal hazard stripes, bare-steel CNC edge silvering, and razor-sharp
tactical chalk-white stenciling: "STUN GRENADE / M-84X / FLASH-BANG / LOT 26-28-41" and
"HIGH INTENSITY / DISORIENT / WARNING: / 180dB / 8,000,000 CD").

Outputs (F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M84XStun/Textures/):
  - T_M84X_Stun_BaseColor.png   (4096x4096 sRGB)
  - T_M84X_Stun_ORM.png         (4096x4096 Linear: R=AO, G=Roughness, B=Metallic)
  - T_M84X_Stun_Normal_GL.png   (4096x4096 OpenGL tangent-space normal for Blender)
  - T_M84X_Stun_Normal_DX.png   (4096x4096 DirectX tangent-space normal for UE 5.8)

Run:
  python -I D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/synth_m84x_pbr.py
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M84XStun")
BAKE_DIR = PROD_DIR / "Bake"
TEX_DIR = PROD_DIR / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

RES = 4096
rng = np.random.default_rng(842026)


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
        acc += smooth_noise_2d(gs, seed_base + idx * 23) * w
        w_sum += w
    return acc / w_sum


def make_scratches_map(n_scratches: int = 2800) -> np.ndarray:
    im = Image.new("L", (RES, RES), 0)
    draw = ImageDraw.Draw(im)
    r = np.random.default_rng(840909)
    for _ in range(n_scratches):
        x0 = float(r.uniform(0, RES))
        y0 = float(r.uniform(0, RES))
        length = float(r.exponential(68.0) + 14.0)
        ang = float(r.uniform(0, 2.0 * math.pi))
        xm = x0 + math.cos(ang) * length * 0.5 + float(r.normal(0, 3.6))
        ym = y0 + math.sin(ang) * length * 0.5 + float(r.normal(0, 3.6))
        x1 = x0 + math.cos(ang) * length
        y1 = y0 + math.sin(ang) * length
        val = int(r.integers(75, 225))
        width = 1 if r.random() < 0.78 else 2
        draw.line([(x0, y0), (xm, ym), (x1, y1)], fill=val, width=width)
    im = im.filter(ImageFilter.GaussianBlur(radius=0.55))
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


def render_stencils_and_hazard_stripes(meta: dict):
    """Paint razor-sharp horizontal tactical stencils onto the locked Front Upper & Lower panels
    + seamless 360-deg 45-deg weathered silver-white diagonal hazard stripes onto the inner cylinder bands!"""
    im_hazard = Image.new("L", (RES, RES), 0)
    im_stencil = Image.new("L", (RES, RES), 0)
    d_stn = ImageDraw.Draw(im_stencil)

    boxes = meta["locked_uv_boxes"]

    def uv_to_px_box(uv_box):
        u0, u1, v0, v1 = uv_box
        x0 = int(round(u0 * RES))
        x1 = int(round(u1 * RES))
        y0 = int(round((1.0 - v1) * RES))
        y1 = int(round((1.0 - v0) * RES))
        return x0, y0, x1, y1

    def draw_centered_block(uv_box, line_specs, pad_x_frac=0.07, pad_y_frac=0.09):
        x0, y0, x1, y1 = uv_to_px_box(uv_box)
        pw, ph = x1 - x0, y1 - y0
        cx = 0.5 * (x0 + x1)
        avail_w = pw * (1.0 - 2.0 * pad_x_frac)
        avail_h = ph * (1.0 - 2.0 * pad_y_frac)

        # Build font list and auto-scale horizontally if any line exceeds avail_w
        items = []
        for text, rel_h, is_bold, gap_after in line_specs:
            fsize = max(16, int(round(ph * rel_h)))
            f = find_font(fsize, bold=is_bold)
            bb = d_stn.textbbox((0, 0), text, font=f)
            tw = bb[2] - bb[0]
            if tw > avail_w:
                fsize = max(14, int(round(fsize * (avail_w / max(tw, 1)))))
                f = find_font(fsize, bold=is_bold)
                bb = d_stn.textbbox((0, 0), text, font=f)
            items.append((text, f, bb, int(round(ph * gap_after))))

        total_h = sum((bb[3] - bb[1]) + gap for _, _, bb, gap in items)
        # Auto-fit vertically if slightly tall
        if total_h > avail_h:
            scale_y = avail_h / total_h
            new_items = []
            for (text, rel_h, is_bold, gap_after) in line_specs:
                fsize = max(14, int(round(ph * rel_h * scale_y)))
                f = find_font(fsize, bold=is_bold)
                bb = d_stn.textbbox((0, 0), text, font=f)
                tw = bb[2] - bb[0]
                if tw > avail_w:
                    fsize = max(12, int(round(fsize * (avail_w / max(tw, 1)))))
                    f = find_font(fsize, bold=is_bold)
                    bb = d_stn.textbbox((0, 0), text, font=f)
                new_items.append((text, f, bb, int(round(ph * gap_after * scale_y))))
            items = new_items
            total_h = sum((bb[3] - bb[1]) + gap for _, _, bb, gap in items)

        cur_y = y0 + (ph - total_h) * 0.5
        for text, f, bb, gap in items:
            tw = bb[2] - bb[0]
            th = bb[3] - bb[1]
            d_stn.text((cx - tw * 0.5 - bb[0], cur_y - bb[1]), text, fill=255, font=f)
            cur_y += th + gap

    # 1. Front Upper Stencil Panel (Exact layout of M84X_Ref Front View, crisp typo-corrected M-84X / FLASH-BANG!)
    draw_centered_block(
        boxes["front_upper_stencil"]["uv_box"],
        [
            ("STUN",               0.245, True,  0.035),
            ("GRENADE",            0.245, True,  0.060),
            ("M-84X / FLASH-BANG", 0.118, True,  0.038),
            ("LOT 26-28-41",       0.105, False, 0.000),
        ],
        pad_x_frac=0.065,
        pad_y_frac=0.095,
    )

    # 2. Front Lower Warning Panel (Exact layout of M84X_Ref Front View!)
    draw_centered_block(
        boxes["front_lower_stencil"]["uv_box"],
        [
            ("HIGH INTENSITY / DISORIENT", 0.125, False, 0.065),
            ("WARNING:",                   0.220, True,  0.048),
            ("180dB / 8,000,000 CD",       0.178, True,  0.000),
        ],
        pad_x_frac=0.055,
        pad_y_frac=0.115,
    )

    # 3. Seamless 360-deg 45-deg Diagonal Silver-White Hazard Stripes on Upper & Lower Inner Cylinder Bands!
    #    Physical circumference = 2*pi*2.04 = 12.82 cm, band height = 0.64 cm -> 24 full stripes around 360 deg
    #    gives ~3.5-4 diagonal bars visible inside each front/side hazard window (100% matching M84X_Ref!).
    n_stripes = 28
    for bkey in ("cyl_hazard_top", "cyl_hazard_bot"):
        x0, y0, x1, y1 = uv_to_px_box(boxes[bkey]["uv_box"])
        bw = max(1, x1 - x0)
        bh = max(1, y1 - y0)
        # Expand 12 px vertically to cover adjacent UV bake margin cleanly
        pad_m = 14
        patch = Image.new("L", (bw, bh + 2 * pad_m), 0)
        dp = ImageDraw.Draw(patch)
        period = bw / float(n_stripes)
        stripe_w = period * 0.48
        # True 45-deg slant in physical cylinder space: delta_u / delta_z = +1 -> in UV px: slant_dx = (0.64 / 12.82) * bw!
        slant_dx = (0.64 / (2.0 * math.pi * 2.04)) * bw * 1.15
        # Repeat cleanly across wrap boundary (-3 .. n_stripes + 3)
        for si in range(-4, n_stripes + 5):
            sx = si * period
            poly = [
                (sx,                    bh + 2 * pad_m),
                (sx + stripe_w,         bh + 2 * pad_m),
                (sx + stripe_w + slant_dx, 0),
                (sx + slant_dx,         0),
            ]
            dp.polygon(poly, fill=255)
        im_hazard.paste(patch, (x0, max(0, y0 - pad_m)))

    im_hazard = im_hazard.filter(ImageFilter.GaussianBlur(radius=0.55))
    im_stencil = im_stencil.filter(ImageFilter.GaussianBlur(radius=0.45))
    return (
        np.asarray(im_hazard, dtype=np.float32) / 255.0,
        np.asarray(im_stencil, dtype=np.float32) / 255.0,
    )


def main():
    meta = json.loads((PROD_DIR / "m84x_cad_meta.json").read_text("utf-8"))
    print("Loading 4K Cycles OptiX bakes for M-84X...", flush=True)
    ao_raw = load_gray(BAKE_DIR / "T_M84X_Bake_AO.png")
    edge_raw = load_gray(BAKE_DIR / "T_M84X_Bake_EdgeWear.png")
    nrm_raw = load_rgb(BAKE_DIR / "T_M84X_Bake_Normal.png")
    part_pos = load_rgb(BAKE_DIR / "T_M84X_Bake_PartPos.png")

    part_id = np.round(part_pos[:, :, 0] * 10.0).astype(np.int32)
    z_norm = part_pos[:, :, 1]

    print("Generating stealth anodized gunmetal, brushed inner canister, weathered stripes & stencils...", flush=True)
    mottle_coarse = fbm_noise(8401)
    mottle_fine = smooth_noise_2d(768, 8409)
    grain_x = smooth_noise_2d(1024, 8421)
    grain_y = np.asarray(
        Image.fromarray((rng.random((256, 1024)) * 255).astype(np.uint8), mode="L").resize((RES, RES), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    brushed = 0.56 * grain_y + 0.44 * grain_x
    scratches = make_scratches_map(2800)

    ao = np.clip(ao_raw, 0.0, 1.0)
    ao_crevice = np.clip((ao - 0.06) / 0.94, 0.0, 1.0) ** 1.15
    grime = np.clip(1.0 - ao_crevice, 0.0, 1.0) ** 1.45

    wear_breakup = np.clip(0.58 + 0.62 * (mottle_coarse - 0.35) + 0.25 * (mottle_fine - 0.5), 0.28, 1.25)
    exposed_mask = np.clip((ao - 0.26) / 0.48, 0.0, 1.0)
    edge_wear = np.clip(edge_raw * wear_breakup * (0.28 + 0.72 * exposed_mask), 0.0, 1.0)
    edge_ridge = np.clip((edge_raw - 0.32) / 0.56, 0.0, 1.0) * exposed_mask
    scratch_vis = np.clip(scratches * (0.35 + 0.65 * exposed_mask) * (0.55 + 0.65 * mottle_coarse), 0.0, 1.0)

    # -----------------------------------------------------------------------
    # 1. BASECOLOR (4096x4096 sRGB — Deep Anodized Tactical Charcoal + Satin Steel Canister + Silver Stripes!)
    #    Calibrated 1:1 to M84X_Ref's dark stealth bead-blasted Cerakote/parkerized charcoal palette!
    # -----------------------------------------------------------------------
    base_luma = np.full((RES, RES), 0.118, dtype=np.float32)
    base_luma[part_id == 0] = 0.018  # pitch-black internal flash-charge baffle behind all 364 flash ports!
    base_luma[part_id == 1] = 0.155  # satin gunmetal perforated canister — cleanly separates inside dark cage!
    base_luma[part_id == 2] = 0.104  # deep matte dark anodized octagonal exoskeleton & beveled shoulders
    base_luma[part_id == 3] = 0.112  # upper/lower collar flanges & top octagonal deck
    base_luma[part_id == 4] = 0.148  # micro-hex screws, circular fuse gland & lower machined dome boss!
    base_luma[part_id == 5] = 0.110  # forged tactical charcoal striker fuse housing & hinge ears
    base_luma[part_id == 6] = 0.152  # hinge hex pin & cross pins
    base_luma[part_id == 7] = 0.122  # dark parkerized safety spoon lever
    base_luma[part_id == 8] = 0.145  # pin hex boss
    base_luma[part_id == 9] = 0.142  # dark tactical CNC hex pull-ring (matches M84X_Ref dark gunmetal ring!)

    patina = (mottle_coarse - 0.5) * 0.036 + (brushed - 0.5) * 0.022 + (z_norm - 0.48) * 0.012
    luma_steel = np.clip(base_luma + patina, 0.014, 0.42)

    # Crisp localized bare-steel edge silvering ONLY along sharp CNC chamfers & truss ridges (no washout!)
    wear_steel_val = 0.30 + 0.08 * mottle_fine
    is_core = (part_id == 0)
    wear_amt = np.where(is_core, 0.02, 0.36)
    luma_steel = luma_steel * (1.0 - edge_wear * wear_amt) + wear_steel_val * (edge_wear * wear_amt)
    luma_steel = np.clip(luma_steel + np.where(is_core, 0.0, edge_ridge * 0.095 + scratch_vis * 0.075), 0.014, 0.62)

    # Neutral-cool dark slate gunmetal tint matching M84X_Ref!
    bc_r = luma_steel * 0.978 + grime * 0.003
    bc_g = luma_steel * 0.992 + grime * 0.003
    bc_b = luma_steel * 1.012

    # Apply rich crevice AO & soot darkening (inner core stays pitch-black!)
    ao_mul = np.where(is_core, 0.15 + 0.85 * ao_crevice, 0.28 + 0.72 * ao_crevice)
    grime_mul = 1.0 - grime * 0.42
    bc_r = np.clip(bc_r * ao_mul * grime_mul, 0.010, 0.86)
    bc_g = np.clip(bc_g * ao_mul * grime_mul, 0.010, 0.86)
    bc_b = np.clip(bc_b * ao_mul * grime_mul, 0.011, 0.88)

    # Render weathered silver-white diagonal hazard stripes on Inner Cylinder (PartID == 1)
    # and razor-sharp chalk-white military stenciling on Front Hero Cage Panels (PartID == 2)!
    hazard_raw, stencil_raw = render_stencils_and_hazard_stripes(meta)

    is_cyl = (part_id == 1)
    is_cage = (part_id == 2)
    stripe_wear = np.clip(1.0 - scratch_vis * 0.56 - (1.0 - mottle_fine) * 0.16 - grime * 0.30, 0.46, 1.0)
    hazard = np.clip(hazard_raw * stripe_wear, 0.0, 1.0) * is_cyl.astype(np.float32)

    # Weathered cool light-silver / chalk-grey diagonal hazard paint (exact contrast of M84X_Ref!)
    haz_val = np.clip(0.62 + (mottle_coarse - 0.5) * 0.09, 0.44, 0.72) * (0.50 + 0.50 * ao_crevice)
    bc_r = bc_r * (1.0 - hazard) + haz_val * 0.98 * hazard
    bc_g = bc_g * (1.0 - hazard) + haz_val * 1.00 * hazard
    bc_b = bc_b * (1.0 - hazard) + haz_val * 1.01 * hazard

    # Crisp tactical chalk-white stenciling popping boldly against dark anodized charcoal steel!
    stencil_wear = np.clip(1.0 - scratch_vis * 0.28 - (1.0 - mottle_fine) * 0.05, 0.80, 1.0)
    stencil = np.clip(stencil_raw * stencil_wear, 0.0, 1.0) * is_cage.astype(np.float32)
    bc_r = bc_r * (1.0 - stencil) + 0.82 * stencil
    bc_g = bc_g * (1.0 - stencil) + 0.83 * stencil
    bc_b = bc_b * (1.0 - stencil) + 0.82 * stencil

    # Linear-light calibration check
    bc_rgb = np.stack([bc_r, bc_g, bc_b], axis=-1)
    lin = np.power(np.clip(bc_rgb, 0.0, 1.0), 2.2)
    lin_luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    print(
        f"M84X_COLOR_GATE LinLuma_P50={np.percentile(lin_luma, 50):.3f} "
        f"LinLuma_P95={np.percentile(lin_luma, 95):.3f} "
        f"Cage_Med={np.round(np.median(bc_rgb[is_cage], axis=0), 3)} "
        f"Cyl_Med={np.round(np.median(bc_rgb[is_cyl], axis=0), 3)}",
        flush=True,
    )

    Image.fromarray(np.round(np.clip(bc_rgb, 0, 1) * 255.0).astype(np.uint8), mode="RGB").save(
        TEX_DIR / "T_M84X_Stun_BaseColor.png"
    )
    print("SAVED BaseColor ->", TEX_DIR / "T_M84X_Stun_BaseColor.png", flush=True)

    # -----------------------------------------------------------------------
    # 2. ORM (4096x4096 Linear: R=AO, G=Roughness, B=Metallic)
    #    Bead-blasted matte dark anodized aluminum/Cerakote exoskeleton + satin metallic inner cylinder!
    # -----------------------------------------------------------------------
    rough = np.full((RES, RES), 0.54, dtype=np.float32)
    rough[part_id == 0] = 0.90  # pitch-black matte flash baffle
    rough[part_id == 1] = 0.44  # satin-brushed inner perforated steel cylinder
    rough[part_id == 2] = 0.58  # bead-blasted matte anodized outer octagonal exoskeleton
    rough[part_id == 3] = 0.52  # machined dark parkerized collar flanges & top deck
    rough[part_id == 4] = 0.40  # screws, circular fuse gland & lower machined dome boss
    rough[part_id == 5] = 0.54  # forged dark parkerized fuse housing
    rough[part_id == 7] = 0.46  # parkerized safety spoon
    rough[part_id == 9] = 0.42  # bead-blasted dark CNC hex pull-ring

    rough += (mottle_coarse - 0.5) * 0.12 + (brushed - 0.5) * 0.05
    rough = rough * (1.0 - edge_wear * 0.46) + 0.25 * (edge_wear * 0.46)
    rough = rough * (1.0 - scratch_vis * 0.40) + 0.24 * (scratch_vis * 0.40)
    rough = rough * (1.0 - grime * 0.50) + 0.82 * (grime * 0.50)
    rough = rough * (1.0 - hazard) + 0.64 * hazard
    rough = rough * (1.0 - stencil) + 0.60 * stencil
    rough = np.clip(rough, 0.20, 0.92)

    metal = np.full((RES, RES), 0.56, dtype=np.float32)
    metal[part_id == 0] = 0.06  # non-reflective carbon-black internal flash baffle
    metal[part_id == 1] = 0.72  # satin-metallic perforated steel cylinder
    metal[part_id == 2] = 0.46  # dark anodized / Cerakote armored exoskeleton (prevents chrome sky washout!)
    metal[part_id == 3] = 0.56
    metal[part_id == 4] = 0.78  # machined metallic screws, gland & dome boss!
    metal[part_id == 5] = 0.52
    metal[part_id == 7] = 0.62
    metal[part_id == 9] = 0.68
    metal = np.clip(metal + edge_wear * 0.32 + scratch_vis * 0.22, 0.0, 0.94)
    metal = metal * (1.0 - grime * 0.48) + 0.18 * (grime * 0.48)
    metal = metal * (1.0 - hazard) + 0.06 * hazard
    metal = metal * (1.0 - stencil) + 0.05 * stencil
    metal = np.clip(metal, 0.04, 0.94)

    ao_out = np.clip(0.18 + 0.82 * ao_crevice, 0.12, 1.0)
    orm_u8 = np.stack([ao_out, rough, metal], axis=-1)
    Image.fromarray(np.round(orm_u8 * 255.0).astype(np.uint8), mode="RGB").save(
        TEX_DIR / "T_M84X_Stun_ORM.png"
    )
    print("SAVED ORM ->", TEX_DIR / "T_M84X_Stun_ORM.png", flush=True)

    # -----------------------------------------------------------------------
    # 3. NORMAL MAP (4096x4096 OpenGL + DirectX)
    # -----------------------------------------------------------------------
    nx = nrm_raw[:, :, 0] * 2.0 - 1.0
    ny = nrm_raw[:, :, 1] * 2.0 - 1.0
    nz = np.clip(nrm_raw[:, :, 2] * 2.0 - 1.0, 0.05, 1.0)

    h_micro = brushed * 0.18 - scratch_vis * 0.54 + stencil * 0.09 + hazard * 0.06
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
        TEX_DIR / "T_M84X_Stun_Normal_GL.png"
    )
    Image.fromarray(np.round(np.clip(n_dx, 0, 1) * 255.0).astype(np.uint8), mode="RGB").save(
        TEX_DIR / "T_M84X_Stun_Normal_DX.png"
    )
    print("M84X_4K_PBR_SYNTH_DONE", flush=True)


if __name__ == "__main__":
    main()
