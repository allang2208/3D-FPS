"""Synthesize Photoreal 4K PBR Texture Suite (BaseColor, ORM, Normal_GL, Normal_DX) for GRENADE, FRAG, XM-108
from true 4K Cycles OptiX baked masks (AO, EdgeWear, BevelNormal, PartPos).

Outputs (F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/XM108Frag/Textures/):
  - T_XM108_Frag_BaseColor.png   (4096x4096 sRGB)
  - T_XM108_Frag_ORM.png         (4096x4096 Linear: R=AO, G=Roughness, B=Metallic)
  - T_XM108_Frag_Normal_GL.png   (4096x4096 OpenGL tangent-space normal for Blender)
  - T_XM108_Frag_Normal_DX.png   (4096x4096 DirectX tangent-space normal for UE 5.8)

Run:
  python -I D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/synth_xm108_pbr.py
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\XM108Frag")
BAKE_DIR = PROD_DIR / "Bake"
TEX_DIR = PROD_DIR / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

RES = 4096
rng = np.random.default_rng(1082026)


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
        acc += smooth_noise_2d(gs, seed_base + idx * 17) * w
        w_sum += w
    return acc / w_sum


def make_scratches_map(n_scratches: int = 2400) -> np.ndarray:
    """Generate crisp hairline CNC handling & battle scratches across the 4K atlas."""
    im = Image.new("L", (RES, RES), 0)
    draw = ImageDraw.Draw(im)
    r = np.random.default_rng(909108)
    for i in range(n_scratches):
        x0 = float(r.uniform(0, RES))
        y0 = float(r.uniform(0, RES))
        length = float(r.exponential(75.0) + 18.0)
        ang = float(r.uniform(0, 2.0 * math.pi))
        # Slight curve via 3-point polyline
        xm = x0 + math.cos(ang) * length * 0.5 + float(r.normal(0, 4.0))
        ym = y0 + math.sin(ang) * length * 0.5 + float(r.normal(0, 4.0))
        x1 = x0 + math.cos(ang) * length
        y1 = y0 + math.sin(ang) * length
        val = int(r.integers(75, 225))
        width = 1 if r.random() < 0.78 else 2
        draw.line([(x0, y0), (xm, ym), (x1, y1)], fill=val, width=width)
    # Soft micro-blur by 0.6 px for anti-aliased specular catch
    im = im.filter(ImageFilter.GaussianBlur(radius=0.65))
    return np.asarray(im, dtype=np.float32) / 255.0


def find_font(size: int):
    candidates = [
        r"C:\Windows\Fonts\bahnschrift.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def render_stencil_mask(meta: dict) -> np.ndarray:
    """Paint razor-sharp military tactical markings onto exact locked planar UV boxes of tier_2 & tier_1."""
    im = Image.new("L", (RES, RES), 0)
    draw = ImageDraw.Draw(im)

    def draw_centered_block(uv_box, lines, font_size: int, line_gap: float = 1.24, y_shift: float = 0.0):
        # Note: UV v=0 is BOTTOM of image -> PIL y = (1 - v) * RES!
        u0, u1, v0, v1 = uv_box
        x0 = u0 * RES
        x1 = u1 * RES
        y0 = (1.0 - v1) * RES
        y1 = (1.0 - v0) * RES
        cx = (x0 + x1) * 0.5
        cy = (y0 + y1) * 0.5 + y_shift * (y1 - y0)
        font = find_font(font_size)
        # Measure total height
        bboxes = [draw.textbbox((0, 0), ln, font=font) for ln in lines]
        heights = [bb[3] - bb[1] for bb in bboxes]
        step = int(max(heights) * line_gap)
        total_h = step * (len(lines) - 1) + heights[-1]
        cur_y = cy - total_h * 0.5
        for ln, bb in zip(lines, bboxes):
            w = bb[2] - bb[0]
            # Draw with slight horizontal breathing room (avoid clipped corners!)
            draw.text((cx - w * 0.5 - bb[0], cur_y - bb[1]), ln, fill=255, font=font)
            cur_y += step

    boxes = meta["stencil_uv_boxes"]
    # Exact 1:1 physical aspect UV boxes (~900 x 615 px at 4K!) — tall crisp tactical sans-serif matching XM108_Ref!
    draw_centered_block(boxes["tier_2"]["uv_box"], ["GRENADE,", "FRAG,", "XM-108"], font_size=114, line_gap=1.22, y_shift=0.01)
    draw_centered_block(boxes["tier_1"]["uv_box"], ["LOT 24-09A", "COMP-B-HEX"], font_size=84, line_gap=1.26, y_shift=-0.02)

    # Tiny subtle AA polish
    im = im.filter(ImageFilter.GaussianBlur(radius=0.5))
    return np.asarray(im, dtype=np.float32) / 255.0


def main():
    meta = json.loads((PROD_DIR / "xm108_cad_meta.json").read_text("utf-8"))
    print("Loading 4K Cycles OptiX bakes...", flush=True)
    ao_raw = load_gray(BAKE_DIR / "T_XM108_Bake_AO.png")
    edge_raw = load_gray(BAKE_DIR / "T_XM108_Bake_EdgeWear.png")
    nrm_raw = load_rgb(BAKE_DIR / "T_XM108_Bake_Normal.png")
    part_pos = load_rgb(BAKE_DIR / "T_XM108_Bake_PartPos.png")

    part_id = np.round(part_pos[:, :, 0] * 10.0).astype(np.int32)
    z_norm = part_pos[:, :, 1]

    print("Generating multi-scale CNC parkerized patina, edge wear & micro-scratches...", flush=True)
    mottle_coarse = fbm_noise(1081)
    mottle_fine = smooth_noise_2d(768, 2089)
    # Subtle brushed directional grain (slight horizontal CNC machining lines)
    grain_x = smooth_noise_2d(1024, 3077)
    grain_y = np.asarray(
        Image.fromarray((rng.random((256, 1024)) * 255).astype(np.uint8), mode="L").resize((RES, RES), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    brushed = 0.55 * grain_y + 0.45 * grain_x
    scratches = make_scratches_map(2600)

    # Cavity/AO shaping: deep crisp darkening inside grooves & crevices, clean open faces
    ao = np.clip(ao_raw, 0.0, 1.0)
    ao_crevice = np.clip((ao - 0.10) / 0.90, 0.0, 1.0) ** 1.18
    grime = np.clip(1.0 - ao_crevice, 0.0, 1.0) ** 1.45

    # Edge-wear mask: strong metallic polish on convex CNC chamfers, broken up organically by noise!
    wear_breakup = np.clip(0.58 + 0.65 * (mottle_coarse - 0.35) + 0.25 * (mottle_fine - 0.5), 0.25, 1.25)
    # Suppress wear inside deeply occluded crevices (real wear happens on EXPOSED edges!)
    exposed_mask = np.clip((ao - 0.32) / 0.48, 0.0, 1.0)
    edge_wear = np.clip(edge_raw * wear_breakup * (0.25 + 0.75 * exposed_mask), 0.0, 1.0)
    # Sharp secondary bright edge ridge right at the peak chamfer line
    edge_ridge = np.clip((edge_raw - 0.38) / 0.55, 0.0, 1.0) * exposed_mask

    # Fine bright hairline scratches (stronger on exposed armor & fuse flats)
    scratch_vis = np.clip(scratches * (0.35 + 0.65 * exposed_mask) * (0.55 + 0.65 * mottle_coarse), 0.0, 1.0)

    # -----------------------------------------------------------------------
    # 1. BASECOLOR (4096x4096 sRGB calibrated for photoreal dark CNC gunmetal!)
    #    Part IDs:
    #      0 = InnerCore (deep dark recessed grooves)
    #      1 = ArmorPanels (dark parkerized charcoal gunmetal)
    #      2 = DiamondBosses (slightly lighter brushed bevel facets)
    #      3 = ShoulderScrews / OctSeat (dark machined steel)
    #      4 = HexNut / FuseNeck (cool gunmetal steel)
    #      5 = FuseHousing (dark forged steel with slightly brighter top)
    #      6 = HingeHexPin / SidePins (machined steel)
    #      7 = SafetySpoon (slightly brighter matte-satin brushed gunmetal top & lever)
    #      8 = PinHexBoss (machined steel)
    #      9 = HexPullRing (brighter satin brushed gunmetal matching XM108_Ref!)
    # -----------------------------------------------------------------------
    # Dark brooding parkerized obsidian-gunmetal calibrated to XM108_Ref.jpg!
    base_luma = np.full((RES, RES), 0.165, dtype=np.float32)  # rich dark anodized charcoal steel
    base_luma[part_id == 0] = 0.052  # deep dark groove core
    base_luma[part_id == 2] = 0.180  # flush beveled diamond bosses
    base_luma[part_id == 3] = 0.155  # screws & oct seat
    base_luma[part_id == 4] = 0.175  # hex nut
    base_luma[part_id == 5] = 0.172  # fuse housing
    base_luma[part_id == 6] = 0.215  # hinge hex pin & cross pins
    base_luma[part_id == 7] = 0.215  # safety spoon cap & lever (crisp subtle satin sheen!)
    base_luma[part_id == 8] = 0.225  # pull-pin hex boss
    base_luma[part_id == 9] = 0.235  # iconic CNC hex pull-ring

    # Organic phosphate patina + brushed grain variation
    patina = (mottle_coarse - 0.5) * 0.055 + (brushed - 0.5) * 0.032 + (z_norm - 0.45) * 0.022
    luma = np.clip(base_luma + patina, 0.04, 0.55)

    # Crisp worn silver-steel CNC bevel edges + fine directional scratches (matching XM108_Ref!)
    wear_steel = 0.46 + 0.12 * mottle_fine
    luma = luma * (1.0 - edge_wear * 0.52) + wear_steel * (edge_wear * 0.52)
    luma = np.clip(luma + edge_ridge * 0.13 + scratch_vis * 0.14, 0.03, 0.78)

    # Rich deep crevice oil/grime AO
    luma = luma * (0.20 + 0.80 * ao_crevice) * (1.0 - grime * 0.42)

    # Cool neutral titanium-gunmetal tint
    col_r = np.clip(luma * 0.975 + grime * 0.008, 0.02, 0.90)
    col_g = np.clip(luma * 0.990 + grime * 0.005, 0.02, 0.91)
    col_b = np.clip(luma * 1.015, 0.02, 0.92)

    # Stamp razor-sharp weathered military stencil typography on tier_2 & tier_1!
    stencil_raw = render_stencil_mask(meta)
    stencil_wear = np.clip(1.0 - scratch_vis * 0.45 - (1.0 - mottle_fine) * 0.08, 0.62, 1.0)
    stencil = np.clip(stencil_raw * stencil_wear, 0.0, 1.0)

    bc_r = np.clip(col_r * 1.02 + 0.010, 0.02, 0.88)
    bc_g = np.clip(col_g * 1.02 + 0.011, 0.02, 0.89)
    bc_b = np.clip(col_b * 1.03 + 0.012, 0.02, 0.90)
    # Crisp light tactical grey-silver stencil ink (matches XM108_Ref contrast!)
    bc_r = bc_r * (1.0 - stencil) + 0.66 * stencil
    bc_g = bc_g * (1.0 - stencil) + 0.68 * stencil
    bc_b = bc_b * (1.0 - stencil) + 0.70 * stencil

    bc_u8 = np.stack([bc_r, bc_g, bc_b], axis=-1)
    Image.fromarray(np.round(bc_u8 * 255.0).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_XM108_Frag_BaseColor.png")
    print("SAVED BaseColor ->", TEX_DIR / "T_XM108_Frag_BaseColor.png", flush=True)

    # -----------------------------------------------------------------------
    # 2. ORM (4096x4096 Linear: R=AO, G=Roughness, B=Metallic)
    # -----------------------------------------------------------------------
    rough = np.full((RES, RES), 0.43, dtype=np.float32)
    rough[part_id == 0] = 0.72  # deep matte dark groove core
    rough[part_id == 7] = 0.34  # crisp brushed satin spoon top cap & lever
    rough[part_id == 9] = 0.33  # crisp brushed CNC hex ring
    # Organic handling smudge/oil roughness variation
    rough += (mottle_coarse - 0.5) * 0.14 + (brushed - 0.5) * 0.07
    # Worn metallic edges & bright scratches are significantly smoother (crisp specular catch!)
    rough = rough * (1.0 - edge_wear * 0.48) + 0.21 * (edge_wear * 0.48)
    rough = rough * (1.0 - scratch_vis * 0.42) + 0.22 * (scratch_vis * 0.42)
    # Crevice grime is rougher
    rough = rough * (1.0 - grime * 0.55) + 0.76 * (grime * 0.55)
    # Stencil ink is semi-matte paint
    rough = rough * (1.0 - stencil) + 0.58 * stencil
    rough = np.clip(rough, 0.16, 0.88)

    metal = np.full((RES, RES), 0.85, dtype=np.float32)
    metal[part_id == 0] = 0.45
    metal[part_id == 7] = 0.88
    metal[part_id == 9] = 0.90
    # Exposed worn edges & scratches = bare polished steel (0.96)
    metal = np.clip(metal + edge_wear * 0.11 + scratch_vis * 0.10, 0.0, 0.97)
    # Grime reduces metallicity inside deep crevices
    metal = metal * (1.0 - grime * 0.55) + 0.30 * (grime * 0.55)
    # Painted stencil ink is dielectric!
    metal = metal * (1.0 - stencil) + 0.08 * stencil
    metal = np.clip(metal, 0.05, 0.97)

    ao_out = np.clip(0.16 + 0.84 * ao_crevice, 0.12, 1.0)
    orm_u8 = np.stack([ao_out, rough, metal], axis=-1)
    Image.fromarray(np.round(orm_u8 * 255.0).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_XM108_Frag_ORM.png")
    print("SAVED ORM ->", TEX_DIR / "T_XM108_Frag_ORM.png", flush=True)

    # -----------------------------------------------------------------------
    # 3. NORMAL MAP (4096x4096 OpenGL + DirectX: Cycles Bevel Normal + Fine Grain & Scratches)
    # -----------------------------------------------------------------------
    # Unpack baked tangent-space normal [-1, 1]
    nx = nrm_raw[:, :, 0] * 2.0 - 1.0
    ny = nrm_raw[:, :, 1] * 2.0 - 1.0
    nz = np.clip(nrm_raw[:, :, 2] * 2.0 - 1.0, 0.05, 1.0)

    # Height field for micro-surface detail (brushed metal grain + carved micro-scratches + faint paint lip)
    h_micro = brushed * 0.18 - scratch_vis * 0.55 + stencil * 0.10
    gx = np.roll(h_micro, -1, axis=1) - np.roll(h_micro, 1, axis=1)
    gy = np.roll(h_micro, -1, axis=0) - np.roll(h_micro, 1, axis=0)

    # Combine micro-perturbation cleanly in tangent space (OpenGL: +Y = up in image = -gy!)
    strength = 0.24
    nx_f = nx - gx * strength
    ny_f = ny + gy * strength
    nz_f = nz
    nlen = np.sqrt(nx_f * nx_f + ny_f * ny_f + nz_f * nz_f) + 1e-6
    nx_f /= nlen; ny_f /= nlen; nz_f /= nlen

    n_gl = np.stack([nx_f * 0.5 + 0.5, ny_f * 0.5 + 0.5, nz_f * 0.5 + 0.5], axis=-1)
    n_dx = np.stack([nx_f * 0.5 + 0.5, (-ny_f) * 0.5 + 0.5, nz_f * 0.5 + 0.5], axis=-1)

    Image.fromarray(np.round(np.clip(n_gl, 0, 1) * 255.0).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_XM108_Frag_Normal_GL.png")
    Image.fromarray(np.round(np.clip(n_dx, 0, 1) * 255.0).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_XM108_Frag_Normal_DX.png")
    print("SAVED Normal_GL & Normal_DX ->", TEX_DIR, flush=True)
    print("XM108_4K_PBR_SYNTH_DONE", flush=True)


if __name__ == "__main__":
    main()
