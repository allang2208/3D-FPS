"""Build 1254x1254 cold-steel ember-red icon for Fire Tornado (火龙卷).

Sources:
  SourceAssets/FireTornado20261128/Icons/fire_tornado_raw.png
  Content/ColdSteelData/Skills/fireball_ember_red.png (bezel frame reference)
Outputs:
  SourceAssets/FireTornado20261128/Icons/fire_tornado_cold_steel.png
  Content/ColdSteelData/Skills/fire_tornado_cold_steel.png
"""
from pathlib import Path
import shutil
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[3]
SKILLS_DIR = ROOT / "Content" / "ColdSteelData" / "Skills"
OUT_DIR = Path(__file__).resolve().parent
RAW_SRC = Path(r"C:\Users\allan\.gemini\antigravity\brain\41720802-a36a-4187-b6eb-fda1140c2b50\fire_tornado_raw_v2_1795838887889.jpg")
RAW_ARCHIVE = OUT_DIR / "fire_tornado_raw.png"
ICON_NAME = "fire_tornado_cold_steel.png"


def build_clean_plate() -> tuple[Image.Image, np.ndarray]:
    """Extract brushed-steel rounded square bezel from fireball_ember_red.png with clean charcoal interior."""
    ref = np.asarray(Image.open(SKILLS_DIR / "fireball_ember_red.png").convert("RGBA"), dtype=np.float32)
    h, w, _ = ref.shape
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5

    # Exact interior rounded-square SDF inside the steel bezel
    half = w * 0.5 - 103.0
    rad = 176.0
    qx = np.abs(xx - cx) - (half - rad)
    qy = np.abs(yy - cy) - (half - rad)
    sdf = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - rad
    interior_mask = np.clip(-sdf / 5.5, 0.0, 1.0)

    rng = np.random.default_rng(20261128)
    n1 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=62.0)
    n2 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=22.0)
    n3 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=6.5)
    n4 = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=1.6)
    cloud = (
        (n1 / (np.std(n1) + 1e-6)) * 5.0
        + (n2 / (np.std(n2) + 1e-6)) * 2.9
        + (n3 / (np.std(n3) + 1e-6)) * 1.3
        + (n4 / (np.std(n4) + 1e-6)) * 0.6
    )

    dist_top = np.hypot((xx - cx) / (w * 0.48), (yy - h * 0.34) / (h * 0.52))
    dome = np.clip(1.0 - dist_top * 0.78, 0.0, 1.0)
    edge_shadow = np.clip(-sdf / 68.0, 0.0, 1.0)
    base_l = np.clip((13.0 + 17.0 * dome + cloud) * (0.48 + 0.52 * edge_shadow), 6.0, 42.0)

    bg_rgb = np.stack([base_l * 0.99, base_l * 1.00, base_l * 1.03], axis=-1)
    plate_rgb = bg_rgb * interior_mask[..., None] + ref[..., :3] * (1.0 - interior_mask[..., None])
    plate_rgba = np.concatenate([np.clip(plate_rgb, 0, 255), ref[..., 3:4]], axis=-1).astype(np.uint8)
    return Image.fromarray(plate_rgba, "RGBA"), interior_mask


def extract_and_grade_tornado(raw_img: Image.Image) -> Image.Image:
    """Key out uniform dark background and match ember-red vibrancy of fireball_ember_red.png."""
    arr = np.asarray(raw_img.convert("RGB"), dtype=np.float32)
    # Sample corner pixels for exact background RGB
    corners = np.concatenate([
        arr[:40, :40].reshape(-1, 3),
        arr[:40, -40:].reshape(-1, 3),
        arr[-40:, :40].reshape(-1, 3),
        arr[-40:, -40:].reshape(-1, 3),
    ], axis=0)
    bg = np.median(corners, axis=0)

    diff = np.maximum(0.0, arr - bg[None, None, :])
    r_excess = np.maximum(0.0, arr[..., 0] - np.maximum(arr[..., 1], arr[..., 2]))
    lum_diff = 0.35 * diff[..., 0] + 0.50 * diff[..., 1] + 0.15 * diff[..., 2]
    signal = np.maximum(lum_diff, r_excess * 1.15)

    # Smooth key so thin crimson wisps and sparks stay intact with zero grey halo
    alpha = np.clip((signal - 5.5) / 26.0, 0.0, 1.0)
    alpha = np.power(alpha, 0.88)

    # Un-premultiply color slightly where semi-transparent, and push vivid ember-red/orange grade
    # matching fireball_ember_red.png & meteor_hex.png
    r, g, b = arr[..., 0] / 255.0, arr[..., 1] / 255.0, arr[..., 2] / 255.0
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    # Boost red/orange saturation in midtones & dark crimson outer tongues, keep hot gold-white core crisp
    core_mask = np.clip((lum - 0.55) / 0.40, 0.0, 1.0)
    r_out = np.clip(np.power(r, 0.82) * 1.14 + 0.06 * (1.0 - core_mask) * np.clip(r * 2.5, 0.0, 1.0), 0.0, 1.0)
    g_out = np.clip(np.power(g, 1.02) * (0.90 + 0.18 * core_mask), 0.0, 1.0)
    b_out = np.clip(np.power(b, 1.25) * (0.62 + 0.42 * core_mask), 0.0, 1.0)

    rgba = np.stack([r_out * 255.0, g_out * 255.0, b_out * 255.0, alpha * 255.0], axis=-1)
    img = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")
    # Crop tight around visible tornado
    alpha_mask = img.split()[3].point(lambda v: 255 if v > 14 else 0)
    bbox = alpha_mask.getbbox()
    if bbox:
        img = img.crop(bbox)
    return img


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if RAW_SRC.is_file():
        Image.open(RAW_SRC).convert("RGB").save(RAW_ARCHIVE, "PNG")
    assert RAW_ARCHIVE.is_file(), f"Missing raw tornado source: {RAW_ARCHIVE}"

    plate, interior_mask = build_clean_plate()
    w, h = plate.size

    raw_img = Image.open(RAW_ARCHIVE).convert("RGB")
    fg = extract_and_grade_tornado(raw_img)

    # Fit cleanly inside interior (max dim ~875 px on 1254 px canvas)
    fw, fh = fg.size
    scale = min(840.0 / fw, 885.0 / fh)
    fg = fg.resize((int(round(fw * scale)), int(round(fh * scale))), Image.Resampling.LANCZOS)

    fg_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = (w - fg.width) // 2 + 8
    py = (h - fg.height) // 2 + 8
    fg_layer.paste(fg, (px, py), fg)

    # Clip to interior
    fg_arr = np.asarray(fg_layer, dtype=np.float32)
    fg_arr[..., 3] *= interior_mask
    fg_layer = Image.fromarray(np.clip(fg_arr, 0, 255).astype(np.uint8), "RGBA")

    # Subtle warm ember ambient glow on charcoal interior behind the flame vortex
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow_arr = np.zeros((h, w, 4), dtype=np.float32)
    glow_arr[..., 0] = 255.0
    glow_arr[..., 1] = 88.0
    glow_arr[..., 2] = 18.0
    glow_arr[..., 3] = fg_arr[..., 3] * 0.42
    glow = Image.fromarray(np.clip(glow_arr, 0, 255).astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(radius=42))
    g_arr = np.asarray(glow, dtype=np.float32)
    g_arr[..., 3] *= interior_mask
    glow = Image.fromarray(np.clip(g_arr, 0, 255).astype(np.uint8), "RGBA")

    # Crisp dark drop shadow under flames for depth
    sh_arr = np.zeros((h, w, 4), dtype=np.float32)
    sh_arr[..., 3] = fg_arr[..., 3] * 0.65
    shadow = Image.fromarray(np.clip(sh_arr, 0, 255).astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(radius=14))
    shadow_shifted = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow_shifted.paste(shadow, (8, 12))
    s_arr = np.asarray(shadow_shifted, dtype=np.float32)
    s_arr[..., 3] *= interior_mask
    shadow_shifted = Image.fromarray(np.clip(s_arr, 0, 255).astype(np.uint8), "RGBA")

    canvas = Image.alpha_composite(plate, glow)
    canvas = Image.alpha_composite(canvas, shadow_shifted)
    canvas = Image.alpha_composite(canvas, fg_layer)

    # Restore exact brushed-steel bezel pixels outside interior
    c = np.asarray(canvas, dtype=np.float32)
    p = np.asarray(plate, dtype=np.float32)
    m = interior_mask[..., None]
    out_rgb = c[..., :3] * m + p[..., :3] * (1.0 - m)
    out_rgba = np.concatenate([np.clip(out_rgb, 0, 255), p[..., 3:4]], axis=-1).astype(np.uint8)
    final_img = Image.fromarray(out_rgba, "RGBA")

    src_out = OUT_DIR / ICON_NAME
    dst_out = SKILLS_DIR / ICON_NAME
    final_img.save(src_out, "PNG")
    shutil.copy2(src_out, dst_out)
    print(f"FIRE_TORNADO_ICON_SAVED {final_img.size} {final_img.mode} -> {dst_out}")


if __name__ == "__main__":
    main()
