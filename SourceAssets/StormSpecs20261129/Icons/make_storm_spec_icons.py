"""Composite bespoke Cold Steel electric-violet-blue icons for Storm skills:
  - Lightning Strike (lightningStrike): 7 spec icons (256x256)
  - Thunder Judgment (thunderJudgment): 1 main skill icon (512x512) + 7 spec icons (256x256)
  - Thunder Lance (thunderLance): 7 spec icons (256x256)
  - Storm Domain (stormDomain): 8 spec icons (256x256, 6 regular + 2 exclusive cores)

Sources:
  - 8 generated 2x2 sheets archived to SourceAssets/StormSpecs20261129/Icons/Raw/
  - Content/ColdSteelData/Skills/fireball_ember_red.png (Cold Steel bezel frame geometry reference)
Outputs:
  - Content/ColdSteelData/Skills/Specs/lightning_strike_{arc_relay,surge_conduct,high_voltage,superconduct,far_reach,static_reflux,voltaic_bounce_core}.png (256x256)
  - Content/ColdSteelData/Skills/thunder_judgment_cold_steel.png (512x512)
  - Content/ColdSteelData/Skills/Specs/thunder_judgment_{sky_web,storm_barrage,conduit_detonation,divine_sunder,swift_tempest,storm_reflux,eternal_core}.png (256x256)
  - Content/ColdSteelData/Skills/Specs/thunder_lance_{wide_rail,pierce_surge,volt_amplify,rail_sunder,rapid_capacitor,arc_reflux,mobile_overcharge_core}.png (256x256)
  - Content/ColdSteelData/Skills/Specs/storm_domain_{tempest_canopy,forked_squall,static_pressure,overload_catalyst,storm_stride,eye_of_storm,conduit_resonance_core,storm_beacon_core}.png (256x256)
  - F:/FPSGAMEData/ArtReviews/StormSpecs20261129/R1/lightning_strike_spec_icons_contact_sheet.png
  - F:/FPSGAMEData/ArtReviews/StormSpecs20261129/R2/thunder_judgment_icons_contact_sheet.png
  - F:/FPSGAMEData/ArtReviews/StormSpecs20261129/R3/thunder_lance_spec_icons_contact_sheet.png
  - F:/FPSGAMEData/ArtReviews/StormSpecs20261129/R4/storm_domain_spec_icons_contact_sheet.png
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
REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/StormSpecs20261129/R1/lightning_strike_spec_icons_contact_sheet.png")
TJ_REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/StormSpecs20261129/R2/thunder_judgment_icons_contact_sheet.png")
TL_REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/StormSpecs20261129/R3/thunder_lance_spec_icons_contact_sheet.png")
SD_REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/StormSpecs20261129/R4/storm_domain_spec_icons_contact_sheet.png")

BRAIN_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\8cd584e2-1618-41bc-911f-89a677488169")
SHEETS = {
    "ls_a": (BRAIN_DIR / "lightning_skill_emblems_2x2_v3_1795930691461.jpg", RAW_DIR / "lightning_strike_spec_a_raw.png"),
    "ls_b": (BRAIN_DIR / "lightning_skill_emblems_grid_v3_1795930696893.jpg", RAW_DIR / "lightning_strike_spec_b_raw.png"),
    "tj_a": (BRAIN_DIR / "thunder_magic_skill_emblems_2x2_final_1795940795612.jpg", RAW_DIR / "thunder_judgment_spec_a_raw.png"),
    "tj_b": (BRAIN_DIR / "lightning_skill_emblems_2x2_final_1795940798253.jpg", RAW_DIR / "thunder_judgment_spec_b_raw.png"),
    "tl_a": (BRAIN_DIR / "storm_railgun_skills_2x2_v3_1795945874299.jpg", RAW_DIR / "thunder_lance_spec_a_raw.png"),
    "tl_b": (BRAIN_DIR / "storm_railgun_skills_2x2_refined_1795945866883.jpg", RAW_DIR / "thunder_lance_spec_b_raw.png"),
    "sd_a": (BRAIN_DIR / "storm_magic_icons_2x2_v3_1795957928267.jpg", RAW_DIR / "storm_domain_spec_a_raw.png"),
    "sd_b": (BRAIN_DIR / "storm_skill_icons_sheet_clean_1795957910120.jpg", RAW_DIR / "storm_domain_spec_b_raw.png"),
}

# (output_rel_under_skills_dir, sheet_key, col, row, is_core, align_mode, out_size)
SPEC_MAP = [
    ("Specs/lightning_strike_arc_relay.png", "ls_a", 0, 0, False, "center", 256),
    ("Specs/lightning_strike_surge_conduct.png", "ls_a", 1, 0, False, "center", 256),
    ("Specs/lightning_strike_high_voltage.png", "ls_a", 0, 1, False, "center", 256),
    ("Specs/lightning_strike_superconduct.png", "ls_a", 1, 1, False, "center", 256),
    ("Specs/lightning_strike_far_reach.png", "ls_b", 0, 0, False, "center", 256),
    ("Specs/lightning_strike_static_reflux.png", "ls_b", 1, 0, False, "center", 256),
    ("Specs/lightning_strike_voltaic_bounce_core.png", "ls_b", 0, 1, True, "sky_top", 256),
    ("thunder_judgment_cold_steel.png", "tj_a", 0, 0, False, "center", 512),
    ("Specs/thunder_judgment_sky_web.png", "tj_a", 1, 0, False, "center", 256),
    ("Specs/thunder_judgment_storm_barrage.png", "tj_a", 0, 1, False, "center", 256),
    ("Specs/thunder_judgment_conduit_detonation.png", "tj_a", 1, 1, False, "center", 256),
    ("Specs/thunder_judgment_divine_sunder.png", "tj_b", 0, 0, False, "center", 256),
    ("Specs/thunder_judgment_swift_tempest.png", "tj_b", 1, 0, False, "center", 256),
    ("Specs/thunder_judgment_storm_reflux.png", "tj_b", 0, 1, False, "center", 256),
    ("Specs/thunder_judgment_eternal_core.png", "tj_b", 1, 1, True, "center", 256),
    ("Specs/thunder_lance_wide_rail.png", "tl_a", 0, 0, False, "rail_right", 256),
    ("Specs/thunder_lance_pierce_surge.png", "tl_a", 1, 0, False, "center", 256),
    ("Specs/thunder_lance_volt_amplify.png", "tl_a", 0, 1, False, "center", 256),
    ("Specs/thunder_lance_rail_sunder.png", "tl_a", 1, 1, False, "center", 256),
    ("Specs/thunder_lance_rapid_capacitor.png", "tl_b", 0, 0, False, "center", 256),
    ("Specs/thunder_lance_arc_reflux.png", "tl_b", 1, 0, False, "center", 256),
    ("Specs/thunder_lance_mobile_overcharge_core.png", "tl_b", 0, 1, True, "center", 256),
    ("Specs/storm_domain_tempest_canopy.png", "sd_a", 0, 0, False, "center", 256),
    ("Specs/storm_domain_forked_squall.png", "sd_a", 1, 0, False, "center", 256),
    ("Specs/storm_domain_static_pressure.png", "sd_a", 0, 1, False, "center", 256),
    ("Specs/storm_domain_overload_catalyst.png", "sd_a", 1, 1, False, "center", 256),
    ("Specs/storm_domain_storm_stride.png", "sd_b", 0, 0, False, "center", 256),
    ("Specs/storm_domain_eye_of_storm.png", "sd_b", 1, 0, False, "center", 256),
    ("Specs/storm_domain_conduit_resonance_core.png", "sd_b", 0, 1, True, "center", 256),
    ("Specs/storm_domain_storm_beacon_core.png", "sd_b", 1, 1, True, "center", 256),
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

    rng = np.random.default_rng(20261140 if not gold_rim else 20261141)
    n1 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=62.0)
    n2 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=22.0)
    cloud = (n1 / (np.std(n1) + 1e-6)) * 4.5 + (n2 / (np.std(n2) + 1e-6)) * 2.4

    dist_top = np.hypot((xx - cx) / (w * 0.48), (yy - h * 0.34) / (h * 0.52))
    dome = np.clip(1.0 - dist_top * 0.78, 0.0, 1.0)
    edge_shadow = np.clip(-sdf / 72.0, 0.0, 1.0)
    base_l = np.clip((11.5 + 15.5 * dome + cloud) * (0.48 + 0.52 * edge_shadow), 6.0, 38.0)

    # Deep graphite-indigo interior matching Cold Steel Storm / Lightning palette
    bg_rgb = np.stack([base_l * 0.94, base_l * 0.92, base_l * 1.15], axis=-1)
    bezel_rgb = ref[..., :3].copy()
    if gold_rim:
        # Subtle warm pale-gold inner bezel highlight for Core keystones (parity with Fire & Ice Specs)
        rim_band = np.exp(-((sdf - 4.0) / 14.0) ** 2) * (1.0 - interior_mask)
        gold_tint = np.array([232.0, 198.0, 126.0], dtype=np.float32)
        bezel_rgb = bezel_rgb * (1.0 - 0.48 * rim_band[..., None]) + gold_tint * (0.48 * rim_band[..., None])

    plate_rgb = bg_rgb * interior_mask[..., None] + bezel_rgb * (1.0 - interior_mask[..., None])
    plate_rgba = np.concatenate([np.clip(plate_rgb, 0, 255), ref[..., 3:4]], axis=-1).astype(np.uint8)
    return Image.fromarray(plate_rgba, "RGBA"), interior_mask


def extract_emblem(quad: Image.Image, sky_top: bool = False) -> Image.Image:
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
    b_ex = np.maximum(0.0, arr[..., 2] - np.minimum(arr[..., 0], arr[..., 1]) * 0.75)
    lum = 0.26 * diff[..., 0] + 0.34 * diff[..., 1] + 0.40 * diff[..., 2]
    sig = np.maximum(lum, b_ex * 0.92)

    alpha = np.clip((sig - 4.5) / 22.0, 0.0, 1.0)
    alpha = np.power(alpha, 0.86)

    r, g, b = arr[..., 0] / 255.0, arr[..., 1] / 255.0, arr[..., 2] / 255.0
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    core = np.clip((luma - 0.62) / 0.35, 0.0, 1.0)
    # Crisp electric cobalt-indigo-violet polish preserving blinding white-hot cores
    r_out = np.clip(np.power(r, 0.96) * (0.98 + 0.08 * core), 0.0, 1.0)
    g_out = np.clip(np.power(g, 1.00) * (0.95 + 0.08 * core), 0.0, 1.0)
    b_out = np.clip(np.power(b, 0.87) * 1.10, 0.0, 1.0)

    rgba = np.stack([r_out * 255.0, g_out * 255.0, b_out * 255.0, alpha * 255.0], axis=-1)
    img = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")
    mask = img.split()[3].point(lambda v: 255 if v > 38 else 0)
    bbox = mask.getbbox()
    if bbox:
        pad = 10
        x0 = max(0, bbox[0] - pad)
        y0 = bbox[1] if sky_top else max(0, bbox[1] - pad)
        x1 = min(w, bbox[2] + pad)
        y1 = min(h, bbox[3] + pad)
        img = img.crop((x0, y0, x1, y1))
    return img


def composite_icon(emblem: Image.Image, plate: Image.Image, interior_mask: np.ndarray, is_core: bool, align_mode: str, out_size: int = 256) -> Image.Image:
    w, h = plate.size
    canvas = plate.copy()

    # Electric royal-violet-cobalt radial underglow inside Cold Steel bezel
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w * 0.5, h * 0.5
    rr = np.hypot((xx - cx) / (w * 0.39), (yy - cy) / (h * 0.39))
    glow_strength = np.exp(-(rr ** 2) * (1.75 if is_core else 2.2)) * interior_mask
    glow_rgb = np.array([110.0, 96.0, 245.0] if not is_core else [152.0, 128.0, 255.0], dtype=np.float32)
    base_arr = np.asarray(canvas, dtype=np.float32)
    base_arr[..., :3] = np.clip(base_arr[..., :3] + glow_rgb * glow_strength[..., None] * (0.34 if is_core else 0.24), 0, 255)
    canvas = Image.fromarray(base_arr.astype(np.uint8), "RGBA")

    fw, fh = emblem.size
    if align_mode == "sky_top":
        # Anchor the vertical thunderbolt seamlessly under the upper bezel with balanced vertical fill
        scale = min(840.0 / max(1, fw), 820.0 / max(1, fh))
        rw = max(1, int(round(fw * scale)))
        rh = max(1, int(round(fh * scale * 1.14)))
        resized = emblem.resize((rw, rh), Image.Resampling.LANCZOS)
        px = (w - resized.width) // 2
        py = 96
    elif align_mode == "rail_right":
        # Flush the exiting electromagnetic beam seamlessly into the right Cold Steel bezel
        scale = min(840.0 / max(1, fw), 760.0 / max(1, fh))
        rw = max(1, int(round(fw * scale)))
        rh = max(1, int(round(fh * scale)))
        resized = emblem.resize((rw, rh), Image.Resampling.LANCZOS)
        px = w - resized.width - 96
        py = (h - resized.height) // 2
    else:
        max_span = 845.0 if is_core else 815.0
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
    TJ_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    TL_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    SD_REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)

    loaded_sheets = {}
    for key, (src, dst) in SHEETS.items():
        if src.is_file():
            Image.open(src).convert("RGB").save(dst, "PNG")
        assert dst.is_file(), f"Missing raw sheet: {dst}"
        loaded_sheets[key] = Image.open(dst).convert("RGB")

    std_plate, std_mask = build_clean_plate(gold_rim=False)
    core_plate, core_mask = build_clean_plate(gold_rim=True)

    outputs = []
    for rel_out, sheet_key, col, row, is_core, align_mode, out_size in SPEC_MAP:
        sheet = loaded_sheets[sheet_key]
        sw, sh = sheet.size
        qw, qh = sw // 2, sh // 2
        inset = 14 if sheet_key == "tl_a" else 0
        x0 = col * qw + (inset if col == 1 else 0)
        y0 = row * qh + (inset if row == 1 else 0)
        x1 = (col + 1) * qw - (inset if col == 0 else 0)
        y1 = (row + 1) * qh - (inset if row == 0 else 0)
        quad = sheet.crop((x0, y0, x1, y1))
        emblem = extract_emblem(quad, sky_top=(align_mode == "sky_top"))
        icon = composite_icon(emblem, core_plate if is_core else std_plate, core_mask if is_core else std_mask, is_core, align_mode, out_size=out_size)
        out_path = SKILLS_DIR / rel_out
        out_path.parent.mkdir(parents=True, exist_ok=True)
        icon.save(out_path, "PNG")
        outputs.append((rel_out, icon.resize((256, 256), Image.Resampling.LANCZOS)))
        print(f"STORM_ICON_WRITTEN {out_path} ({out_size}x{out_size})")

    cell = 256
    pad = 16
    ls_icons = [icon for rel, icon in outputs if "lightning_strike_" in rel]
    review = Image.new("RGBA", (len(ls_icons) * cell + (len(ls_icons) + 1) * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(ls_icons):
        review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    review.save(REVIEW_PATH, "PNG")

    tj_icons = [icon for rel, icon in outputs if "thunder_judgment" in rel]
    tj_review = Image.new("RGBA", (len(tj_icons) * cell + (len(tj_icons) + 1) * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(tj_icons):
        tj_review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    tj_review.save(TJ_REVIEW_PATH, "PNG")
    print(f"STORM_REVIEW_SHEET_WRITTEN {TJ_REVIEW_PATH} count={len(tj_icons)}")

    tl_icons = [icon for rel, icon in outputs if "thunder_lance_" in rel]
    tl_review = Image.new("RGBA", (len(tl_icons) * cell + (len(tl_icons) + 1) * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(tl_icons):
        tl_review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    tl_review.save(TL_REVIEW_PATH, "PNG")
    print(f"STORM_REVIEW_SHEET_WRITTEN {TL_REVIEW_PATH} count={len(tl_icons)}")

    sd_icons = [icon for rel, icon in outputs if "storm_domain_" in rel]
    sd_review = Image.new("RGBA", (len(sd_icons) * cell + (len(sd_icons) + 1) * pad, cell + 2 * pad), (16, 18, 22, 255))
    for c, icon in enumerate(sd_icons):
        sd_review.alpha_composite(icon, (pad + c * (cell + pad), pad))
    sd_review.save(SD_REVIEW_PATH, "PNG")
    print(f"STORM_REVIEW_SHEET_WRITTEN {SD_REVIEW_PATH} count={len(sd_icons)}")


if __name__ == "__main__":
    main()
