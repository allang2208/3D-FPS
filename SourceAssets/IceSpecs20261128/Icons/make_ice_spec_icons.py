"""Composite 28 bespoke Cold Steel frost-blue specialization icons (Ice Spike x7 + Ice Wall x7 + Blizzard x7 + Absolute Zero x7).

Sources:
  - 8 generated 2x2 sheets archived to SourceAssets/IceSpecs20261128/Icons/Raw/
  - Content/ColdSteelData/Skills/fireball_ember_red.png (Cold Steel bezel frame geometry reference)
Outputs:
  - Content/ColdSteelData/Skills/Specs/ice_spike_{frostbite,brittle_shatter,extra_shards,piercing_volley,glacial_rail,deadeye_frost,glacial_lance_core}.png (256x256)
  - Content/ColdSteelData/Skills/Specs/ice_wall_{glacier_crush,frost_shockwave,permafrost_bulwark,thorned_frost,bitter_fog,tactical_cover,shatter_bastion_core}.png (256x256)
  - Content/ColdSteelData/Skills/Specs/blizzard_{deep_freeze,hypothermia,expansive_front,heavy_hail,endless_winter,frost_reflux,eye_of_storm_core}.png (256x256)
  - Content/ColdSteelData/Skills/Specs/absolute_zero_{chill_amplify,shatter_execution,glacial_expanse,wall_barrage,rapid_condense,glacial_bastion,dual_collapse_core}.png (256x256)
  - F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R1/ice_spike_spec_icons_contact_sheet.png
  - F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R2/ice_wall_spec_icons_contact_sheet.png
  - F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R3/blizzard_spec_icons_contact_sheet.png
  - F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R4/absolute_zero_spec_icons_contact_sheet.png
  - F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R4/ice_all_spec_icons_contact_sheet.png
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
REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R1/ice_spike_spec_icons_contact_sheet.png")
WALL_REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R2/ice_wall_spec_icons_contact_sheet.png")
BLIZZARD_REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R3/blizzard_spec_icons_contact_sheet.png")
AZ_REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R4/absolute_zero_spec_icons_contact_sheet.png")
ALL_REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/IceSpecs20261128/R4/ice_all_spec_icons_contact_sheet.png")

BRAIN_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\41720802-a36a-4187-b6eb-fda1140c2b50")
SHEETS = {
    "is_a": (BRAIN_DIR / "frost_skill_icons_sheet_1795877433609.jpg", RAW_DIR / "ice_spike_spec_a_raw.png"),
    "is_b": (BRAIN_DIR / "frost_skill_emblems_grid_1795877434464.jpg", RAW_DIR / "ice_spike_spec_b_raw.png"),
    "iw_a": (BRAIN_DIR / "frost_skill_emblems_2x2_final_1795881737223.jpg", RAW_DIR / "ice_wall_spec_a_raw.png"),
    "iw_b": (BRAIN_DIR / "frost_skill_emblems_grid_1795881704859.jpg", RAW_DIR / "ice_wall_spec_b_raw.png"),
    "bz_a": (BRAIN_DIR / "ice_skill_emblems_2x2_v3_1795883050552.jpg", RAW_DIR / "blizzard_spec_a_raw.png"),
    "bz_b": (BRAIN_DIR / "frost_skill_emblems_2x2_v3_1795883059769.jpg", RAW_DIR / "blizzard_spec_b_raw.png"),
    "az_a": (BRAIN_DIR / "frost_skill_emblems_2x2_1795925106628.jpg", RAW_DIR / "absolute_zero_spec_a_raw.png"),
    "az_b": (BRAIN_DIR / "frost_skill_emblems_2x2_1795925107907.jpg", RAW_DIR / "absolute_zero_spec_b_raw.png"),
}

# (output_stem, sheet_key, col, row, is_core, edge_feather)
SPEC_MAP = [
    ("ice_spike_frostbite", "is_a", 0, 0, False, None),
    ("ice_spike_brittle_shatter", "is_a", 1, 0, False, None),
    ("ice_spike_extra_shards", "is_a", 0, 1, False, None),
    ("ice_spike_piercing_volley", "is_a", 1, 1, False, None),
    ("ice_spike_glacial_rail", "is_b", 0, 0, False, None),
    ("ice_spike_deadeye_frost", "is_b", 1, 0, False, None),
    ("ice_spike_glacial_lance_core", "is_b", 0, 1, True, None),
    ("ice_wall_glacier_crush", "iw_a", 0, 0, False, "top"),
    ("ice_wall_frost_shockwave", "iw_a", 1, 0, False, None),
    ("ice_wall_permafrost_bulwark", "iw_a", 0, 1, False, None),
    ("ice_wall_thorned_frost", "iw_a", 1, 1, False, None),
    ("ice_wall_bitter_fog", "iw_b", 0, 0, False, None),
    ("ice_wall_tactical_cover", "iw_b", 1, 0, False, None),
    ("ice_wall_shatter_bastion_core", "iw_b", 0, 1, True, None),
    ("blizzard_deep_freeze", "bz_a", 0, 0, False, None),
    ("blizzard_hypothermia", "bz_a", 1, 0, False, None),
    ("blizzard_expansive_front", "bz_a", 0, 1, False, None),
    ("blizzard_heavy_hail", "bz_a", 1, 1, False, None),
    ("blizzard_endless_winter", "bz_b", 0, 0, False, None),
    ("blizzard_frost_reflux", "bz_b", 1, 0, False, None),
    ("blizzard_eye_of_storm_core", "bz_b", 0, 1, True, None),
    ("absolute_zero_chill_amplify", "az_a", 0, 0, False, None),
    ("absolute_zero_shatter_execution", "az_a", 1, 0, False, None),
    ("absolute_zero_glacial_expanse", "az_a", 0, 1, False, None),
    ("absolute_zero_wall_barrage", "az_a", 1, 1, False, None),
    ("absolute_zero_rapid_condense", "az_b", 0, 0, False, None),
    ("absolute_zero_glacial_bastion", "az_b", 1, 0, False, None),
    ("absolute_zero_dual_collapse_core", "az_b", 0, 1, True, None),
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

    rng = np.random.default_rng(20261130 if not gold_rim else 20261131)
    n1 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=62.0)
    n2 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=22.0)
    cloud = (n1 / (np.std(n1) + 1e-6)) * 4.5 + (n2 / (np.std(n2) + 1e-6)) * 2.4

    dist_top = np.hypot((xx - cx) / (w * 0.48), (yy - h * 0.34) / (h * 0.52))
    dome = np.clip(1.0 - dist_top * 0.78, 0.0, 1.0)
    edge_shadow = np.clip(-sdf / 72.0, 0.0, 1.0)
    base_l = np.clip((12.0 + 16.0 * dome + cloud) * (0.48 + 0.52 * edge_shadow), 6.0, 40.0)

    # Cool midnight-slate interior matching Cold Steel frost theme
    bg_rgb = np.stack([base_l * 0.90, base_l * 1.00, base_l * 1.12], axis=-1)
    bezel_rgb = ref[..., :3].copy()
    if gold_rim:
        # Subtle warm pale-gold inner bezel highlight for Core keystones (parity with Fire Specs)
        rim_band = np.exp(-((sdf - 4.0) / 14.0) ** 2) * (1.0 - interior_mask)
        gold_tint = np.array([232.0, 198.0, 126.0], dtype=np.float32)
        bezel_rgb = bezel_rgb * (1.0 - 0.48 * rim_band[..., None]) + gold_tint * (0.48 * rim_band[..., None])

    plate_rgb = bg_rgb * interior_mask[..., None] + bezel_rgb * (1.0 - interior_mask[..., None])
    plate_rgba = np.concatenate([np.clip(plate_rgb, 0, 255), ref[..., 3:4]], axis=-1).astype(np.uint8)
    return Image.fromarray(plate_rgba, "RGBA"), interior_mask


def extract_emblem(quad: Image.Image, edge_feather: str | None = None) -> Image.Image:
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
    b_ex = np.maximum(0.0, arr[..., 2] - arr[..., 0])
    lum = 0.22 * diff[..., 0] + 0.45 * diff[..., 1] + 0.33 * diff[..., 2]
    sig = np.maximum(lum, b_ex * 1.10)

    alpha = np.clip((sig - 4.5) / 22.0, 0.0, 1.0)
    alpha = np.power(alpha, 0.85)
    if edge_feather == "top":
        yy, _ = np.mgrid[0:h, 0:w]
        f_top = np.clip(yy / (h * 0.14), 0.0, 1.0)
        f_top = f_top * f_top * (3.0 - 2.0 * f_top)
        alpha *= f_top

    r, g, b = arr[..., 0] / 255.0, arr[..., 1] / 255.0, arr[..., 2] / 255.0
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    core = np.clip((luma - 0.58) / 0.38, 0.0, 1.0)
    # Crisp glacial cyan-sapphire color polish with clean icy white highlights
    r_out = np.clip(np.power(r, 1.05) * (0.88 + 0.16 * core), 0.0, 1.0)
    g_out = np.clip(np.power(g, 0.94) * (1.02 + 0.06 * core), 0.0, 1.0)
    b_out = np.clip(np.power(b, 0.86) * 1.10, 0.0, 1.0)

    rgba = np.stack([r_out * 255.0, g_out * 255.0, b_out * 255.0, alpha * 255.0], axis=-1)
    img = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")
    mask = img.split()[3].point(lambda v: 255 if v > 38 else 0)
    bbox = mask.getbbox()
    if bbox:
        pad = 10
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(w, bbox[2] + pad)
        y1 = min(h, bbox[3] + pad)
        img = img.crop((x0, y0, x1, y1))
    return img


def composite_icon(emblem: Image.Image, plate: Image.Image, interior_mask: np.ndarray, is_core: bool) -> Image.Image:
    w, h = plate.size
    canvas = plate.copy()

    # Cool glacial-cyan radial underglow inside Cold Steel bezel
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w * 0.5, h * 0.5
    rr = np.hypot((xx - cx) / (w * 0.38), (yy - cy) / (h * 0.38))
    glow_strength = np.exp(-(rr ** 2) * (1.75 if is_core else 2.2)) * interior_mask
    glow_rgb = np.array([38.0, 148.0, 224.0] if not is_core else [86.0, 198.0, 248.0], dtype=np.float32)
    base_arr = np.asarray(canvas, dtype=np.float32)
    base_arr[..., :3] = np.clip(base_arr[..., :3] + glow_rgb * glow_strength[..., None] * (0.34 if is_core else 0.24), 0, 255)
    canvas = Image.fromarray(base_arr.astype(np.uint8), "RGBA")

    fw, fh = emblem.size
    max_span = 845.0 if is_core else 810.0
    scale = min(max_span / max(1, fw), max_span / max(1, fh))
    resized = emblem.resize((max(1, int(round(fw * scale))), max(1, int(round(fh * scale)))), Image.Resampling.LANCZOS)

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = (w - resized.width) // 2
    py = (h - resized.height) // 2
    layer.alpha_composite(resized, (px, py))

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
        icon.save(OUT_DIR / f"{stem}.png", "PNG")
        outputs.append((stem, icon))
        print(f"ICE_SPEC_ICON_WRITTEN {out_path}")

    cell = 256
    pad = 16
    spike_icons = [icon for stem, icon in outputs if stem.startswith("ice_spike_")]
    review = Image.new("RGBA", (7 * cell + 8 * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(spike_icons):
        review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    review.save(REVIEW_PATH, "PNG")

    WALL_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    wall_icons = [icon for stem, icon in outputs if stem.startswith("ice_wall_")]
    w_review = Image.new("RGBA", (7 * cell + 8 * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(wall_icons):
        w_review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    w_review.save(WALL_REVIEW_PATH, "PNG")

    BLIZZARD_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    bliz_icons = [icon for stem, icon in outputs if stem.startswith("blizzard_")]
    b_review = Image.new("RGBA", (7 * cell + 8 * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(bliz_icons):
        b_review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    b_review.save(BLIZZARD_REVIEW_PATH, "PNG")

    AZ_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    az_icons = [icon for stem, icon in outputs if stem.startswith("absolute_zero_")]
    az_review = Image.new("RGBA", (7 * cell + 8 * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(az_icons):
        az_review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    az_review.save(AZ_REVIEW_PATH, "PNG")

    ALL_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    rows = (len(outputs) + 6) // 7
    a_review = Image.new("RGBA", (7 * cell + 8 * pad, rows * cell + (rows + 1) * pad), (16, 18, 22, 255))
    for idx, (_, icon) in enumerate(outputs):
        r, c = divmod(idx, 7)
        a_review.alpha_composite(icon, (pad + c * (cell + pad), pad + r * (cell + pad)))
    a_review.save(ALL_REVIEW_PATH, "PNG")
    print(f"ICE_WALL_SHEET_WRITTEN {WALL_REVIEW_PATH} count={len(wall_icons)}")
    print(f"BLIZZARD_SHEET_WRITTEN {BLIZZARD_REVIEW_PATH} count={len(bliz_icons)}")
    print(f"AZ_SHEET_WRITTEN {AZ_REVIEW_PATH} count={len(az_icons)}")
    print(f"ICE_ALL_SHEET_WRITTEN {ALL_REVIEW_PATH} count={len(outputs)}")


if __name__ == "__main__":
    main()
