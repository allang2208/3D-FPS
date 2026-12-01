"""Composite bespoke Cold Steel radiant-gold icons for Holy Light specialization:
  - Holy Light (holyLight): 7 spec icons (256x256)

Sources:
  - 2 generated 2x2 sheets archived to SourceAssets/HolySpecs20261129/Icons/Raw/
  - Content/ColdSteelData/Skills/fireball_ember_red.png (Cold Steel bezel frame geometry reference)
Outputs:
  - Content/ColdSteelData/Skills/Specs/holy_light_{radiant_mend,purify_aegis,searing_radiance,judgment_brand,beacon_reach,grace_overflow,martyr_aegis_core}.png (256x256)
  - F:/FPSGAMEData/ArtReviews/HolySpecs20261129/R1/holy_light_spec_icons_contact_sheet.png
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[3]
SKILLS_DIR = ROOT / "Content" / "ColdSteelData" / "Skills"
SPECS_DIR = SKILLS_DIR / "Specs"
OUT_DIR = Path(__file__).resolve().parent
RAW_DIR = OUT_DIR / "Raw"
REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/HolySpecs20261129/R1/holy_light_spec_icons_contact_sheet.png")

BRAIN_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\8cd584e2-1618-41bc-911f-89a677488169")
SHEETS = {
    "hl_a": (BRAIN_DIR / "holy_light_emblems_2x2_1795950642295.jpg", RAW_DIR / "holy_light_spec_a_raw.png"),
    "hl_b": (BRAIN_DIR / "holy_light_skill_emblems_grid_v3_1795950677782.jpg", RAW_DIR / "holy_light_spec_b_raw.png"),
}

# (output_rel_under_skills_dir, sheet_key, col, row, is_core, align_mode, out_size)
SPEC_MAP = [
    ("Specs/holy_light_radiant_mend.png", "hl_a", 0, 0, False, "center", 256),
    ("Specs/holy_light_purify_aegis.png", "hl_a", 1, 0, False, "center", 256),
    ("Specs/holy_light_searing_radiance.png", "hl_a", 0, 1, False, "center", 256),
    ("Specs/holy_light_judgment_brand.png", "hl_a", 1, 1, False, "center", 256),
    ("Specs/holy_light_beacon_reach.png", "hl_b", 0, 0, False, "center", 256),
    ("Specs/holy_light_grace_overflow.png", "hl_b", 1, 0, False, "center", 256),
    ("Specs/holy_light_martyr_aegis_core.png", "hl_b", 0, 1, True, "center", 256),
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

    rng = np.random.default_rng(20261160 if not gold_rim else 20261161)
    n1 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=62.0)
    n2 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=22.0)
    cloud = (n1 / (np.std(n1) + 1e-6)) * 4.5 + (n2 / (np.std(n2) + 1e-6)) * 2.4

    dist_top = np.hypot((xx - cx) / (w * 0.48), (yy - h * 0.34) / (h * 0.52))
    dome = np.clip(1.0 - dist_top * 0.78, 0.0, 1.0)
    edge_shadow = np.clip(-sdf / 72.0, 0.0, 1.0)
    base_l = np.clip((12.0 + 15.0 * dome + cloud) * (0.48 + 0.52 * edge_shadow), 6.0, 38.0)

    # Warm dark bronze-charcoal interior matching holy_light_cold_steel.png
    bg_rgb = np.stack([base_l * 1.12, base_l * 1.00, base_l * 0.84], axis=-1)
    bezel_rgb = ref[..., :3].copy()
    if gold_rim:
        rim_band = np.exp(-((sdf - 4.0) / 14.0) ** 2) * (1.0 - interior_mask)
        gold_tint = np.array([245.0, 206.0, 120.0], dtype=np.float32)
        bezel_rgb = bezel_rgb * (1.0 - 0.56 * rim_band[..., None]) + gold_tint * (0.56 * rim_band[..., None])

    plate_rgb = bg_rgb * interior_mask[..., None] + bezel_rgb * (1.0 - interior_mask[..., None])
    plate_rgba = np.concatenate([np.clip(plate_rgb, 0, 255), ref[..., 3:4]], axis=-1).astype(np.uint8)
    return Image.fromarray(plate_rgba, "RGBA"), interior_mask


def extract_emblem(quad: Image.Image) -> Image.Image:
    arr = np.asarray(quad.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    c = 18
    corners = np.concatenate([
        arr[:c, :c].reshape(-1, 3),
        arr[:c, -c:].reshape(-1, 3),
        arr[-c:, :c].reshape(-1, 3),
        arr[-c:, -c:].reshape(-1, 3),
    ], axis=0)
    bg = np.median(corners, axis=0)

    diff = np.maximum(0.0, arr - bg[None, None, :])
    warm_ex = np.maximum(0.0, arr[..., 0] - arr[..., 2] * 0.65)
    lum = 0.42 * diff[..., 0] + 0.38 * diff[..., 1] + 0.20 * diff[..., 2]
    sig = np.maximum(lum, warm_ex * 0.85)

    alpha = np.clip((sig - 4.5) / 22.0, 0.0, 1.0)
    alpha = np.power(alpha, 0.86)

    r, g, b = arr[..., 0] / 255.0, arr[..., 1] / 255.0, arr[..., 2] / 255.0
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    core = np.clip((luma - 0.65) / 0.35, 0.0, 1.0)
    # Radiant solar-gold & platinum-white polish
    r_out = np.clip(np.power(r, 0.92) * (1.04 + 0.06 * core), 0.0, 1.0)
    g_out = np.clip(np.power(g, 0.96) * (1.00 + 0.08 * core), 0.0, 1.0)
    b_out = np.clip(np.power(b, 1.02) * (0.94 + 0.14 * core), 0.0, 1.0)

    rgba = np.stack([r_out * 255.0, g_out * 255.0, b_out * 255.0, alpha * 255.0], axis=-1)
    img = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")
    mask = img.split()[3].point(lambda v: 255 if v > 36 else 0)
    bbox = mask.getbbox()
    if bbox:
        pad = 10
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(w, bbox[2] + pad)
        y1 = min(h, bbox[3] + pad)
        img = img.crop((x0, y0, x1, y1))
    return img


def composite_icon(emblem: Image.Image, plate: Image.Image, interior_mask: np.ndarray, is_core: bool, out_size: int = 256) -> Image.Image:
    w, h = plate.size
    canvas = plate.copy()

    # Warm radiant solar-gold underglow inside Cold Steel bezel
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w * 0.5, h * 0.5
    rr = np.hypot((xx - cx) / (w * 0.39), (yy - cy) / (h * 0.39))
    glow_strength = np.exp(-(rr ** 2) * (1.70 if is_core else 2.2)) * interior_mask
    glow_rgb = np.array([248.0, 188.0, 74.0] if not is_core else [255.0, 214.0, 112.0], dtype=np.float32)
    base_arr = np.asarray(canvas, dtype=np.float32)
    base_arr[..., :3] = np.clip(base_arr[..., :3] + glow_rgb * glow_strength[..., None] * (0.34 if is_core else 0.24), 0, 255)
    canvas = Image.fromarray(base_arr.astype(np.uint8), "RGBA")

    fw, fh = emblem.size
    max_span = 855.0 if is_core else 820.0
    scale = min(max_span / max(1, fw), max_span / max(1, fh))
    resized = emblem.resize((max(1, int(round(fw * scale))), max(1, int(round(fh * scale)))), Image.Resampling.LANCZOS)
    px = (w - resized.width) // 2
    py = (h - resized.height) // 2

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.alpha_composite(resized, (px, py))

    bloom = layer.filter(ImageFilter.GaussianBlur(radius=22))
    b_arr = np.asarray(bloom, dtype=np.float32)
    b_arr[..., 3] *= 0.42 * interior_mask
    l_arr = np.asarray(layer, dtype=np.float32)
    l_arr[..., 3] *= interior_mask

    canvas = Image.alpha_composite(canvas, Image.fromarray(np.clip(b_arr, 0, 255).astype(np.uint8), "RGBA"))
    canvas = Image.alpha_composite(canvas, Image.fromarray(np.clip(l_arr, 0, 255).astype(np.uint8), "RGBA"))
    return canvas.resize((out_size, out_size), Image.Resampling.LANCZOS)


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
    for rel_out, sheet_key, col, row, is_core, _align, out_size in SPEC_MAP:
        sheet = loaded_sheets[sheet_key]
        sw, sh = sheet.size
        qw, qh = sw // 2, sh // 2
        quad = sheet.crop((col * qw, row * qh, (col + 1) * qw, (row + 1) * qh))
        emblem = extract_emblem(quad)
        icon = composite_icon(emblem, core_plate if is_core else std_plate, core_mask if is_core else std_mask, is_core, out_size=out_size)
        out_path = SKILLS_DIR / rel_out
        out_path.parent.mkdir(parents=True, exist_ok=True)
        icon.save(out_path, "PNG")
        outputs.append(icon)
        print(f"HOLY_ICON_WRITTEN {out_path} ({out_size}x{out_size})")

    cell = 256
    pad = 16
    review = Image.new("RGBA", (len(outputs) * cell + (len(outputs) + 1) * pad, cell + 2 * pad), (18, 16, 14, 255))
    for c, icon in enumerate(outputs):
        review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    review.save(REVIEW_PATH, "PNG")
    print(f"HOLY_REVIEW_SHEET_WRITTEN {REVIEW_PATH} count={len(outputs)}")


if __name__ == "__main__":
    main()
