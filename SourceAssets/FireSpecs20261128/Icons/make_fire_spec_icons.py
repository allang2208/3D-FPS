"""Composite 28 bespoke Cold Steel specialization icons (Fireball x7 + Fire Tornado x7 + Meteor x7 + Dragon Breath x7).

Sources:
  - 8 generated 2x2 sheets archived to SourceAssets/FireSpecs20261128/Icons/Raw/
  - Content/ColdSteelData/Skills/fireball_ember_red.png (Cold Steel bezel frame reference)
Outputs:
  - Content/ColdSteelData/Skills/Specs/fireball_{spread,quake,ignite,wildfire,flat,far,core}.png (256x256)
  - Content/ColdSteelData/Skills/Specs/fire_tornado_{cinder_stack,searing_heat,heat_drag,vortex_pull,end_blast,blast_shock,inferno_core}.png (256x256)
  - Content/ColdSteelData/Skills/Specs/meteor_{cataclysm_blast,armor_shatter,scorched_earth,magma_mire,swift_orbit,astral_reflux,starfall_core}.png (256x256)
  - Content/ColdSteelData/Skills/Specs/dragon_breath_{thermal_ramp,armor_melt,wide_sweeping,dragon_pressure,deep_breath,dragon_scale,focused_core}.png (256x256)
  - F:/FPSGAMEData/ArtReviews/FireSpecs20261128/R1/spec_icons_contact_sheet.png
  - F:/FPSGAMEData/ArtReviews/FireSpecs20261128/R2/meteor_spec_icons_contact_sheet.png
  - F:/FPSGAMEData/ArtReviews/FireSpecs20261128/R3/dragon_breath_spec_icons_contact_sheet.png
"""
from pathlib import Path
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[3]
SKILLS_DIR = ROOT / "Content" / "ColdSteelData" / "Skills"
SPECS_DIR = SKILLS_DIR / "Specs"
OUT_DIR = Path(__file__).resolve().parent
RAW_DIR = OUT_DIR / "Raw"
REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/FireSpecs20261128/R1/spec_icons_contact_sheet.png")
METEOR_REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/FireSpecs20261128/R2/meteor_spec_icons_contact_sheet.png")
DRAGON_REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/FireSpecs20261128/R3/dragon_breath_spec_icons_contact_sheet.png")

BRAIN_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\41720802-a36a-4187-b6eb-fda1140c2b50")
SHEETS = {
    "fb_a": (BRAIN_DIR / "fire_spell_icons_2x2_final_1795852424795.jpg", RAW_DIR / "fireball_spec_a_raw.png"),
    "fb_b": (BRAIN_DIR / "fire_spell_icons_2x2_sheet_v2_1795852400003.jpg", RAW_DIR / "fireball_spec_b_raw.png"),
    "ft_a": (BRAIN_DIR / "fire_magic_icons_2x2_final_1795852418636.jpg", RAW_DIR / "fire_tornado_spec_a_raw.png"),
    "ft_b": (BRAIN_DIR / "fire_magic_icons_2x2_compact_1795852422965.jpg", RAW_DIR / "fire_tornado_spec_b_raw.png"),
    "mt_a": (BRAIN_DIR / "fire_magic_skill_emblems_2x2_1795858987989.jpg", RAW_DIR / "meteor_spec_a_raw.png"),
    "mt_b": (BRAIN_DIR / "fire_skill_emblems_2x2_v3_1795859025363.jpg", RAW_DIR / "meteor_spec_b_raw.png"),
    "db_a": (BRAIN_DIR / "fire_skill_icons_sheet_1795875912178.jpg", RAW_DIR / "dragon_breath_spec_a_raw.png"),
    "db_b": (BRAIN_DIR / "fire_magic_emblems_2x2_final_1795875949293.jpg", RAW_DIR / "dragon_breath_spec_b_raw.png"),
}

# (output_stem, sheet_key, col, row, is_core, edge_feather_mode: None | "top_right" | "top")
SPEC_MAP = [
    ("fireball_spread", "fb_a", 0, 0, False, None),
    ("fireball_quake", "fb_a", 1, 0, False, None),
    ("fireball_ignite", "fb_a", 0, 1, False, None),
    ("fireball_wildfire", "fb_a", 1, 1, False, None),
    ("fireball_flat", "fb_b", 0, 0, False, None),
    ("fireball_far", "fb_b", 1, 0, False, None),
    ("fireball_core", "fb_b", 0, 1, True, None),
    ("fire_tornado_cinder_stack", "ft_a", 0, 0, False, None),
    ("fire_tornado_searing_heat", "ft_a", 1, 0, False, None),
    ("fire_tornado_heat_drag", "ft_a", 0, 1, False, None),
    ("fire_tornado_vortex_pull", "ft_a", 1, 1, False, None),
    ("fire_tornado_end_blast", "ft_b", 0, 0, False, None),
    ("fire_tornado_blast_shock", "ft_b", 1, 0, False, None),
    ("fire_tornado_inferno_core", "ft_b", 0, 1, True, None),
    ("meteor_cataclysm_blast", "mt_a", 0, 0, False, None),
    ("meteor_armor_shatter", "mt_a", 1, 0, False, None),
    ("meteor_scorched_earth", "mt_a", 0, 1, False, None),
    ("meteor_magma_mire", "mt_a", 1, 1, False, None),
    ("meteor_swift_orbit", "mt_b", 0, 0, False, "top_right"),
    ("meteor_astral_reflux", "mt_b", 1, 0, False, None),
    ("meteor_starfall_core", "mt_b", 0, 1, True, "top_right"),
    ("dragon_breath_thermal_ramp", "db_a", 0, 0, False, None),
    ("dragon_breath_armor_melt", "db_a", 1, 0, False, None),
    ("dragon_breath_wide_sweeping", "db_a", 0, 1, False, None),
    ("dragon_breath_dragon_pressure", "db_a", 1, 1, False, None),
    ("dragon_breath_deep_breath", "db_b", 0, 0, False, None),
    ("dragon_breath_dragon_scale", "db_b", 1, 0, False, None),
    ("dragon_breath_focused_core", "db_b", 0, 1, True, "top"),
]


def build_clean_plate(gold_rim: bool = False) -> tuple[Image.Image, np.ndarray]:
    ref = np.asarray(Image.open(SKILLS_DIR / "fireball_ember_red.png").convert("RGBA"), dtype=np.float32)
    h, w, _ = ref.shape
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5

    half = w * 0.5 - 103.0
    rad = 176.0
    qx = np.abs(xx - cx) - (half - rad)
    qy = np.abs(yy - cy) - (half - rad)
    sdf = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - rad
    interior_mask = np.clip(-sdf / 5.5, 0.0, 1.0)

    rng = np.random.default_rng(20261128 if not gold_rim else 20261129)
    n1 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=62.0)
    n2 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=22.0)
    cloud = (n1 / (np.std(n1) + 1e-6)) * 4.5 + (n2 / (np.std(n2) + 1e-6)) * 2.4

    dist_top = np.hypot((xx - cx) / (w * 0.48), (yy - h * 0.34) / (h * 0.52))
    dome = np.clip(1.0 - dist_top * 0.78, 0.0, 1.0)
    edge_shadow = np.clip(-sdf / 72.0, 0.0, 1.0)
    base_l = np.clip((12.0 + 16.0 * dome + cloud) * (0.48 + 0.52 * edge_shadow), 6.0, 40.0)

    bg_rgb = np.stack([base_l * 0.99, base_l * 1.00, base_l * 1.03], axis=-1)
    bezel_rgb = ref[..., :3].copy()
    if gold_rim:
        # Subtle warm pale-gold highlight along inner bezel for Core keystones
        rim_band = np.exp(-((sdf - 4.0) / 14.0) ** 2) * (1.0 - interior_mask)
        gold_tint = np.array([232.0, 198.0, 126.0], dtype=np.float32)
        bezel_rgb = bezel_rgb * (1.0 - 0.48 * rim_band[..., None]) + gold_tint * (0.48 * rim_band[..., None])

    plate_rgb = bg_rgb * interior_mask[..., None] + bezel_rgb * (1.0 - interior_mask[..., None])
    plate_rgba = np.concatenate([np.clip(plate_rgb, 0, 255), ref[..., 3:4]], axis=-1).astype(np.uint8)
    return Image.fromarray(plate_rgba, "RGBA"), interior_mask


def extract_emblem(quad: Image.Image, edge_feather: str | None = None) -> Image.Image:
    arr = np.asarray(quad.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    # Sample 18px corners of quadrant for true background floor
    c = 18
    corners = np.concatenate([
        arr[:c, :c].reshape(-1, 3),
        arr[:c, -c:].reshape(-1, 3),
        arr[-c:, :c].reshape(-1, 3),
        arr[-c:, -c:].reshape(-1, 3),
    ], axis=0)
    bg = np.median(corners, axis=0)

    diff = np.maximum(0.0, arr - bg[None, None, :])
    r_ex = np.maximum(0.0, arr[..., 0] - np.maximum(arr[..., 1], arr[..., 2]))
    lum = 0.35 * diff[..., 0] + 0.50 * diff[..., 1] + 0.15 * diff[..., 2]
    sig = np.maximum(lum, r_ex * 1.15)

    alpha = np.clip((sig - 4.5) / 24.0, 0.0, 1.0)
    alpha = np.power(alpha, 0.85)
    if edge_feather == "top_right":
        # Smoothly taper trailing comet tails near top/right quadrant borders so zero hard cut remains
        yy, xx = np.mgrid[0:h, 0:w]
        f_top = np.clip(yy / (h * 0.14), 0.0, 1.0)
        f_right = np.clip((w - 1 - xx) / (w * 0.14), 0.0, 1.0)
        f_top = f_top * f_top * (3.0 - 2.0 * f_top)
        f_right = f_right * f_right * (3.0 - 2.0 * f_right)
        alpha *= f_top * f_right
    elif edge_feather == "top":
        # Smoothly taper vertical plasma beam near top quadrant border so zero hard cut remains
        yy, _ = np.mgrid[0:h, 0:w]
        f_top = np.clip(yy / (h * 0.16), 0.0, 1.0)
        f_top = f_top * f_top * (3.0 - 2.0 * f_top)
        alpha *= f_top

    r, g, b = arr[..., 0] / 255.0, arr[..., 1] / 255.0, arr[..., 2] / 255.0
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    core = np.clip((luma - 0.55) / 0.40, 0.0, 1.0)
    r_out = np.clip(np.power(r, 0.84) * 1.12, 0.0, 1.0)
    g_out = np.clip(np.power(g, 1.00) * (0.93 + 0.14 * core), 0.0, 1.0)
    b_out = np.clip(np.power(b, 1.18) * (0.68 + 0.35 * core), 0.0, 1.0)

    rgba = np.stack([r_out * 255.0, g_out * 255.0, b_out * 255.0, alpha * 255.0], axis=-1)
    img = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")
    mask = img.split()[3].point(lambda v: 255 if v > 16 else 0)
    bbox = mask.getbbox()
    if bbox:
        img = img.crop(bbox)
    return img


def composite_icon(emblem: Image.Image, plate: Image.Image, interior_mask: np.ndarray, is_core: bool) -> Image.Image:
    w, h = plate.size
    canvas = plate.copy()

    # Warm crimson-amber radial underglow inside bezel
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w * 0.5, h * 0.5
    rr = np.hypot((xx - cx) / (w * 0.38), (yy - cy) / (h * 0.38))
    glow_strength = np.exp(-(rr ** 2) * (1.75 if is_core else 2.2)) * interior_mask
    glow_rgb = np.array([210.0, 78.0, 16.0] if not is_core else [245.0, 128.0, 32.0], dtype=np.float32)
    base_arr = np.asarray(canvas, dtype=np.float32)
    base_arr[..., :3] = np.clip(base_arr[..., :3] + glow_rgb * glow_strength[..., None] * (0.34 if is_core else 0.24), 0, 255)
    canvas = Image.fromarray(base_arr.astype(np.uint8), "RGBA")

    # Fit emblem comfortably inside cold-steel interior (max 820px on 1254px plate)
    fw, fh = emblem.size
    max_span = 840.0 if is_core else 805.0
    scale = min(max_span / max(1, fw), max_span / max(1, fh))
    resized = emblem.resize((max(1, int(round(fw * scale))), max(1, int(round(fh * scale)))), Image.Resampling.LANCZOS)

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = (w - resized.width) // 2
    py = (h - resized.height) // 2
    layer.alpha_composite(resized, (px, py))

    # Subtle bloom halo behind emblem clipped cleanly to interior
    bloom = layer.filter(ImageFilter.GaussianBlur(radius=22))
    b_arr = np.asarray(bloom, dtype=np.float32)
    b_arr[..., 3] *= 0.42 * interior_mask
    l_arr = np.asarray(layer, dtype=np.float32)
    l_arr[..., 3] *= interior_mask

    canvas = Image.alpha_composite(canvas, Image.fromarray(np.clip(b_arr, 0, 255).astype(np.uint8), "RGBA"))
    canvas = Image.alpha_composite(canvas, Image.fromarray(np.clip(l_arr, 0, 255).astype(np.uint8), "RGBA"))
    return canvas.resize((256, 256), Image.Resampling.LANCZOS)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    SPECS_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)

    loaded_sheets = {}
    for key, (src, dst) in SHEETS.items():
        if src.is_file():
            Image.open(src).convert("RGB").save(dst, "PNG")
        assert dst.is_file(), f"Missing raw sheet: {dst}"
        loaded_sheets[key] = Image.open(dst).convert("RGB")

    std_plate, std_mask = build_clean_plate(gold_rim=False)
    core_plate, core_mask = build_clean_plate(gold_rim=True)

    outputs = []
    for stem, sheet_key, col, row, is_core, edge_feather in SPEC_MAP:
        sheet = loaded_sheets[sheet_key]
        sw, sh = sheet.size
        qw, qh = sw // 2, sh // 2
        quad = sheet.crop((col * qw, row * qh, (col + 1) * qw, (row + 1) * qh))
        emblem = extract_emblem(quad, edge_feather=edge_feather)
        icon = composite_icon(emblem, core_plate if is_core else std_plate, core_mask if is_core else std_mask, is_core)
        out_path = SPECS_DIR / f"{stem}.png"
        icon.save(out_path, "PNG")
        # Keep archive copy in SourceAssets as well
        icon.save(OUT_DIR / f"{stem}.png", "PNG")
        outputs.append((stem, icon))
        print(f"SPEC_ICON_WRITTEN {out_path}")

    # Build 7x3 full review contact sheet (row 1 = Fireball 7, row 2 = Fire Tornado 7, row 3 = Meteor 7)
    cell = 256
    pad = 16
    rows = (len(outputs) + 6) // 7
    sheet_w = 7 * cell + 8 * pad
    sheet_h = rows * cell + (rows + 1) * pad
    review = Image.new("RGBA", (sheet_w, sheet_h), (16, 18, 22, 255))
    for idx, (stem, icon) in enumerate(outputs):
        r, c = divmod(idx, 7)
        x = pad + c * (cell + pad)
        y = pad + r * (cell + pad)
        review.alpha_composite(icon, (x, y))
    review.save(REVIEW_PATH, "PNG")

    # Dedicated 7x1 Meteor contact sheet in R2
    METEOR_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    meteor_icons = [icon for stem, icon in outputs if stem.startswith("meteor_")]
    m_review = Image.new("RGBA", (7 * cell + 8 * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(meteor_icons):
        m_review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    m_review.save(METEOR_REVIEW_PATH, "PNG")

    # Dedicated 7x1 Dragon Breath contact sheet in R3
    DRAGON_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    dragon_icons = [icon for stem, icon in outputs if stem.startswith("dragon_breath_")]
    d_review = Image.new("RGBA", (7 * cell + 8 * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(dragon_icons):
        d_review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    d_review.save(DRAGON_REVIEW_PATH, "PNG")
    print(f"CONTACT_SHEET_WRITTEN {REVIEW_PATH} count={len(outputs)}")
    print(f"METEOR_SHEET_WRITTEN {METEOR_REVIEW_PATH} count={len(meteor_icons)}")
    print(f"DRAGON_SHEET_WRITTEN {DRAGON_REVIEW_PATH} count={len(dragon_icons)}")


if __name__ == "__main__":
    main()
