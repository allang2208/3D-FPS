"""Composite 21 bespoke Cold Steel specialization icons for the 3 magic buff/armor skills:
  - Flame Armor (flameArmor): 7 Fire-amber spec icons (256x256)
  - Ice Armor (iceArmor): 7 Glacial-cyan spec icons (256x256)
  - Lightning Haste (lightningHaste): 7 Storm-violet-blue spec icons (256x256)

Sources:
  - 6 generated 2x2 sheets archived to SourceAssets/BuffArmorSpecs20261130/Icons/Raw/
  - Content/ColdSteelData/Skills/fireball_ember_red.png (Cold Steel bezel frame geometry reference)
Outputs:
  - Content/ColdSteelData/Skills/Specs/flame_armor_{blazing_edge,cinder_sunder,searing_ring,ember_mire,lasting_ember,flame_ward,cinder_detonate_core}.png
  - Content/ColdSteelData/Skills/Specs/ice_armor_{permafrost_plate,glacial_thorns,bitter_aura,frostbind_chill,enduring_frost,frost_recovery,shatter_aegis_core}.png
  - Content/ColdSteelData/Skills/Specs/lightning_haste_{volt_velocity,flash_step,static_weapon,thunder_momentum,sustained_current,phase_shield,blink_arc_core}.png
  - F:/FPSGAMEData/ArtReviews/BuffArmorSpecs20261130/R1/buff_armor_specs_contact_sheet.png
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[3]
SKILLS_DIR = ROOT / "Content" / "ColdSteelData" / "Skills"
SPECS_DIR = SKILLS_DIR / "Specs"
OUT_DIR = Path(__file__).resolve().parent
RAW_DIR = OUT_DIR / "Raw"
REVIEW_PATH = Path("F:/FPSGAMEData/ArtReviews/BuffArmorSpecs20261130/R1/buff_armor_specs_contact_sheet.png")

BRAIN_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\8cd584e2-1618-41bc-911f-89a677488169")
SHEETS = {
    "fa_a": (BRAIN_DIR / "fire_flame_armor_emblems_sheet_v3_1796016749992.jpg", RAW_DIR / "flame_armor_spec_a_raw.png"),
    "fa_b": (BRAIN_DIR / "fire_flame_armor_skill_emblems_2x2_clean_1796016737744.jpg", RAW_DIR / "flame_armor_spec_b_raw.png"),
    "ia_a": (BRAIN_DIR / "frost_armor_skill_emblems_2x2_1796016721394.jpg", RAW_DIR / "ice_armor_spec_a_raw.png"),
    "ia_b": (BRAIN_DIR / "frost_armor_skills_2x2_clean_1796016739543.jpg", RAW_DIR / "ice_armor_spec_b_raw.png"),
    "lh_a": (BRAIN_DIR / "storm_haste_emblems_2x2_clean_1796016744645.jpg", RAW_DIR / "lightning_haste_spec_a_raw.png"),
    "lh_b": (BRAIN_DIR / "storm_skill_emblems_2x2_final_1796016759319.jpg", RAW_DIR / "lightning_haste_spec_b_raw.png"),
}

# (filename, sheet_key, col, row, element, is_core, inset)
SPEC_MAP = [
    # Flame Armor (Fire)
    ("flame_armor_blazing_edge.png", "fa_a", 0, 0, "fire", False, 6),
    ("flame_armor_cinder_sunder.png", "fa_a", 1, 0, "fire", False, 6),
    ("flame_armor_searing_ring.png", "fa_a", 0, 1, "fire", False, 6),
    ("flame_armor_ember_mire.png", "fa_a", 1, 1, "fire", False, 6),
    ("flame_armor_lasting_ember.png", "fa_b", 0, 0, "fire", False, 6),
    ("flame_armor_flame_ward.png", "fa_b", 1, 0, "fire", False, 6),
    ("flame_armor_cinder_detonate_core.png", "fa_b", 0, 1, "fire", True, 6),
    # Ice Armor (Ice)
    ("ice_armor_permafrost_plate.png", "ia_a", 0, 0, "ice", False, 14),
    ("ice_armor_glacial_thorns.png", "ia_a", 1, 0, "ice", False, 14),
    ("ice_armor_bitter_aura.png", "ia_a", 0, 1, "ice", False, 14),
    ("ice_armor_frostbind_chill.png", "ia_a", 1, 1, "ice", False, 14),
    ("ice_armor_enduring_frost.png", "ia_b", 0, 0, "ice", False, 6),
    ("ice_armor_frost_recovery.png", "ia_b", 1, 0, "ice", False, 6),
    ("ice_armor_shatter_aegis_core.png", "ia_b", 0, 1, "ice", True, 6),
    # Lightning Haste (Storm)
    ("lightning_haste_volt_velocity.png", "lh_a", 0, 0, "storm", False, 6),
    ("lightning_haste_flash_step.png", "lh_a", 1, 0, "storm", False, 6),
    ("lightning_haste_static_weapon.png", "lh_a", 0, 1, "storm", False, 6),
    ("lightning_haste_thunder_momentum.png", "lh_a", 1, 1, "storm", False, 6),
    ("lightning_haste_sustained_current.png", "lh_b", 0, 0, "storm", False, 6),
    ("lightning_haste_phase_shield.png", "lh_b", 1, 0, "storm", False, 6),
    ("lightning_haste_blink_arc_core.png", "lh_b", 0, 1, "storm", True, 6),
]

PLATE_TINTS = {
    "fire": (0.99, 1.00, 1.03, 20261150),
    "ice": (0.90, 1.00, 1.12, 20261152),
    "storm": (0.94, 0.92, 1.15, 20261154),
}

UNDERGLOW = {
    "fire": (np.array([235.0, 96.0, 32.0], dtype=np.float32), np.array([255.0, 148.0, 56.0], dtype=np.float32)),
    "ice": (np.array([58.0, 182.0, 245.0], dtype=np.float32), np.array([115.0, 224.0, 255.0], dtype=np.float32)),
    "storm": (np.array([110.0, 96.0, 245.0], dtype=np.float32), np.array([152.0, 128.0, 255.0], dtype=np.float32)),
}


def build_clean_plate(element: str, gold_rim: bool = False) -> tuple[Image.Image, np.ndarray]:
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

    tr, tg, tb, seed = PLATE_TINTS[element]
    rng = np.random.default_rng(seed + (1 if gold_rim else 0))
    n1 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=62.0)
    n2 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=22.0)
    cloud = (n1 / (np.std(n1) + 1e-6)) * 4.5 + (n2 / (np.std(n2) + 1e-6)) * 2.4

    dist_top = np.hypot((xx - cx) / (w * 0.48), (yy - h * 0.34) / (h * 0.52))
    dome = np.clip(1.0 - dist_top * 0.78, 0.0, 1.0)
    edge_shadow = np.clip(-sdf / 72.0, 0.0, 1.0)
    base_l = np.clip((11.8 + 15.8 * dome + cloud) * (0.48 + 0.52 * edge_shadow), 6.0, 39.0)

    bg_rgb = np.stack([base_l * tr, base_l * tg, base_l * tb], axis=-1)
    bezel_rgb = ref[..., :3].copy()
    if gold_rim:
        rim_band = np.exp(-((sdf - 4.0) / 14.0) ** 2) * (1.0 - interior_mask)
        gold_tint = np.array([232.0, 198.0, 126.0], dtype=np.float32)
        bezel_rgb = bezel_rgb * (1.0 - 0.48 * rim_band[..., None]) + gold_tint * (0.48 * rim_band[..., None])

    plate_rgb = bg_rgb * interior_mask[..., None] + bezel_rgb * (1.0 - interior_mask[..., None])
    plate_rgba = np.concatenate([np.clip(plate_rgb, 0, 255), ref[..., 3:4]], axis=-1).astype(np.uint8)
    return Image.fromarray(plate_rgba, "RGBA"), interior_mask


def extract_emblem(quad: Image.Image, element: str) -> Image.Image:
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

    if element == "fire":
        ex = np.maximum(0.0, arr[..., 0] - np.maximum(arr[..., 1], arr[..., 2]))
        lum = 0.35 * diff[..., 0] + 0.50 * diff[..., 1] + 0.15 * diff[..., 2]
        sig = np.maximum(lum, ex * 1.15)
        alpha = np.power(np.clip((sig - 4.5) / 24.0, 0.0, 1.0), 0.85)
    elif element == "ice":
        ex = np.maximum(0.0, arr[..., 2] - arr[..., 0])
        lum = 0.22 * diff[..., 0] + 0.45 * diff[..., 1] + 0.33 * diff[..., 2]
        sig = np.maximum(lum, ex * 1.10)
        alpha = np.power(np.clip((sig - 4.5) / 22.0, 0.0, 1.0), 0.85)
    else:
        ex = np.maximum(0.0, arr[..., 2] - np.minimum(arr[..., 0], arr[..., 1]) * 0.75)
        lum = 0.26 * diff[..., 0] + 0.34 * diff[..., 1] + 0.40 * diff[..., 2]
        sig = np.maximum(lum, ex * 0.92)
        alpha = np.power(np.clip((sig - 4.5) / 22.0, 0.0, 1.0), 0.86)

    r, g, b = arr[..., 0] / 255.0, arr[..., 1] / 255.0, arr[..., 2] / 255.0
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    if element == "fire":
        core = np.clip((luma - 0.55) / 0.40, 0.0, 1.0)
        r_out = np.clip(np.power(r, 0.86) * 1.10, 0.0, 1.0)
        g_out = np.clip(np.power(g, 1.00) * (0.94 + 0.12 * core), 0.0, 1.0)
        b_out = np.clip(np.power(b, 1.14) * (0.72 + 0.32 * core), 0.0, 1.0)
    elif element == "ice":
        core = np.clip((luma - 0.58) / 0.38, 0.0, 1.0)
        r_out = np.clip(np.power(r, 1.04) * (0.90 + 0.14 * core), 0.0, 1.0)
        g_out = np.clip(np.power(g, 0.95) * (1.02 + 0.06 * core), 0.0, 1.0)
        b_out = np.clip(np.power(b, 0.88) * 1.08, 0.0, 1.0)
    else:
        core = np.clip((luma - 0.62) / 0.35, 0.0, 1.0)
        r_out = np.clip(np.power(r, 0.96) * (0.98 + 0.08 * core), 0.0, 1.0)
        g_out = np.clip(np.power(g, 1.00) * (0.95 + 0.08 * core), 0.0, 1.0)
        b_out = np.clip(np.power(b, 0.88) * 1.09, 0.0, 1.0)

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


def composite_icon(emblem: Image.Image, plate: Image.Image, interior_mask: np.ndarray, element: str, is_core: bool, out_size: int = 256) -> Image.Image:
    w, h = plate.size
    canvas = plate.copy()

    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w * 0.5, h * 0.5
    rr = np.hypot((xx - cx) / (w * 0.39), (yy - cy) / (h * 0.39))
    glow_strength = np.exp(-(rr ** 2) * (1.75 if is_core else 2.2)) * interior_mask
    glow_rgb = UNDERGLOW[element][1 if is_core else 0]
    base_arr = np.asarray(canvas, dtype=np.float32)
    base_arr[..., :3] = np.clip(base_arr[..., :3] + glow_rgb * glow_strength[..., None] * (0.32 if is_core else 0.22), 0, 255)
    canvas = Image.fromarray(base_arr.astype(np.uint8), "RGBA")

    fw, fh = emblem.size
    max_span = 845.0 if is_core else 815.0
    scale = min(max_span / max(1, fw), max_span / max(1, fh))
    resized = emblem.resize((max(1, int(round(fw * scale))), max(1, int(round(fh * scale)))), Image.Resampling.LANCZOS)
    px = (w - resized.width) // 2
    py = (h - resized.height) // 2

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.alpha_composite(resized, (px, py))

    bloom = layer.filter(ImageFilter.GaussianBlur(radius=22))
    b_arr = np.asarray(bloom, dtype=np.float32)
    b_arr[..., 3] *= 0.40 * interior_mask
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

    plates = {}
    for elem in ("fire", "ice", "storm"):
        plates[(elem, False)] = build_clean_plate(elem, gold_rim=False)
        plates[(elem, True)] = build_clean_plate(elem, gold_rim=True)

    outputs = []
    for fname, sheet_key, col, row, elem, is_core, inset in SPEC_MAP:
        sheet = loaded_sheets[sheet_key]
        sw, sh = sheet.size
        qw, qh = sw // 2, sh // 2
        x0 = col * qw + (inset if col == 1 else 0)
        y0 = row * qh + (inset if row == 1 else 0)
        x1 = (col + 1) * qw - (inset if col == 0 else 0)
        y1 = (row + 1) * qh - (inset if row == 0 else 0)
        quad = sheet.crop((x0, y0, x1, y1))
        emblem = extract_emblem(quad, elem)
        plate, mask = plates[(elem, is_core)]
        icon = composite_icon(emblem, plate, mask, elem, is_core, out_size=256)
        out_path = SPECS_DIR / fname
        icon.save(out_path, "PNG")
        outputs.append((fname.replace(".png", ""), icon))
        print(f"ICON_WRITTEN {out_path} (256x256)")

    # Build 3x7 contact sheet
    cols, rows = 7, 3
    cell, pad, label_h = 256, 18, 28
    sheet_w = pad + cols * (cell + pad)
    sheet_h = pad + rows * (cell + label_h + pad)
    contact = Image.new("RGB", (sheet_w, sheet_h), (14, 16, 20))
    draw = ImageDraw.Draw(contact)
    for idx, (label, im) in enumerate(outputs):
        r, c = divmod(idx, cols)
        x = pad + c * (cell + pad)
        y = pad + r * (cell + label_h + pad)
        contact.paste(im, (x, y), im)
        short = label.replace("flame_armor_", "FA: ").replace("ice_armor_", "IA: ").replace("lightning_haste_", "LH: ")
        draw.text((x + 6, y + cell + 6), short, fill=(210, 214, 224))
    contact.save(REVIEW_PATH, "PNG")
    print(f"CONTACT_SHEET_WRITTEN {REVIEW_PATH} ({sheet_w}x{sheet_h})")


if __name__ == "__main__":
    main()
