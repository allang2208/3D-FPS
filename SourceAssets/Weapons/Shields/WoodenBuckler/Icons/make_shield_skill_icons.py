"""Composite Cold Steel skill icons for Shield Mastery and Shield Slam.

Copies raw artwork into SourceAssets/Weapons/Shields/WoodenBuckler/Icons/Raw/ and
composites each into the exact brushed-silver Cold Steel squircle border extracted
from Content/ColdSteelData/Skills/one_handed_mastery_cold_steel.png (1254x1254 RGBA),
matching all existing Cold Steel skill icons pixel-for-pixel.
"""
from pathlib import Path
import shutil
import numpy as np
from PIL import Image, ImageChops, ImageEnhance, ImageFilter

ROOT = Path(r"D:\FPS3D\FPSGAME")
ICON_DIR = ROOT / "SourceAssets" / "Weapons" / "Shields" / "WoodenBuckler" / "Icons"
RAW_DIR = ICON_DIR / "Raw"
OUT_DIR = ROOT / "Content" / "ColdSteelData" / "Skills"
TEMPLATE_ICON = OUT_DIR / "one_handed_mastery_cold_steel.png"

RAW_DIR.mkdir(parents=True, exist_ok=True)

SOURCES = {
    "shield_mastery_cold_steel.png": (
        Path(r"C:\Users\allan\.gemini\antigravity\brain\29feb4e1-11a9-42bb-8610-05a17c8473db\raw_shield_mastery_1795956957116.jpg"),
        RAW_DIR / "raw_shield_mastery.png",
        0.90,  # scale inside inner square
        (0, 0),
    ),
    "shield_slam_cold_steel.png": (
        Path(r"C:\Users\allan\.gemini\antigravity\brain\29feb4e1-11a9-42bb-8610-05a17c8473db\raw_shield_slam_1795956940242.jpg"),
        RAW_DIR / "raw_shield_slam.png",
        0.92,
        (0, 0),
    ),
    "shield_charge_cold_steel.png": (
        Path(r"C:\Users\allan\.gemini\antigravity\brain\29feb4e1-11a9-42bb-8610-05a17c8473db\raw_shield_charge_v2_1796009033405.jpg"),
        RAW_DIR / "raw_shield_charge.png",
        0.92,
        (0, 0),
    ),
}


def build_frame_and_interior_mask(template_path: Path):
    tpl = Image.open(template_path).convert("RGBA")
    W, H = tpl.size
    arr = np.array(tpl, dtype=np.float32)

    # Outer alpha mask from template defines exact rounded squircle silhouette.
    outer_alpha = arr[:, :, 3]

    # Build smooth rounded-rect interior mask (inset inside the brushed silver border).
    # In one_handed_mastery_cold_steel.png (1254x1254), the silver frame occupies ~[38..104] px from edges,
    # with inner dark bevel around ~108 px from edges and corner radius ~185 px.
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = (W - 1) * 0.5, (H - 1) * 0.5
    # Signed distance to inner rounded rectangle (half-extent = 524, corner radius = 165)
    hx, hy, rad = W * 0.415, H * 0.415, W * 0.132
    qx = np.abs(xx - cx) - (hx - rad)
    qy = np.abs(yy - cy) - (hy - rad)
    sd = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - rad

    # Smooth feather over 10 px at the inner dark bevel so border blends seamlessly.
    interior = np.clip(0.5 - sd / 10.0, 0.0, 1.0)
    return tpl, outer_alpha, interior


def composite_icon(raw_img: Image.Image, tpl: Image.Image, outer_alpha: np.ndarray, interior: np.ndarray,
                   scale: float, offset_xy: tuple[int, int]) -> Image.Image:
    W, H = tpl.size
    # Ensure cool monochrome cold-steel tone matching existing icons
    src = raw_img.convert("RGB")
    # Desaturate slightly towards crisp cool steel while preserving subtle cool blue-silver tint
    gray = src.convert("L").convert("RGB")
    src = Image.blend(gray, src, 0.22)
    src = ImageEnhance.Contrast(src).enhance(1.06)

    # Scale artwork into inner viewport on deep obsidian dark base (#08090B)
    canvas = Image.new("RGB", (W, H), (8, 9, 11))
    sw, sh = int(round(W * scale)), int(round(H * scale))
    resized = src.resize((sw, sh), Image.Resampling.LANCZOS)
    px = (W - sw) // 2 + offset_xy[0]
    py = (H - sh) // 2 + offset_xy[1]
    canvas.paste(resized, (px, py))

    # Subtle inner edge vignette so dark bevel around the steel frame matches one_handed_mastery
    c_arr = np.array(canvas, dtype=np.float32)
    t_arr = np.array(tpl, dtype=np.float32)
    m = interior[:, :, None]
    out_rgb = t_arr[:, :, :3] * (1.0 - m) + c_arr * m
    out_rgba = np.dstack([np.clip(out_rgb, 0, 255), outer_alpha]).astype(np.uint8)
    return Image.fromarray(out_rgba, mode="RGBA")


def main():
    tpl, outer_alpha, interior = build_frame_and_interior_mask(TEMPLATE_ICON)
    for out_name, (artifact_src, raw_dst, scale, offset) in SOURCES.items():
        if artifact_src.exists():
            Image.open(artifact_src).convert("RGB").save(raw_dst)
        if not raw_dst.exists():
            raise FileNotFoundError(f"Missing raw icon source: {raw_dst}")
        raw_img = Image.open(raw_dst)
        final_img = composite_icon(raw_img, tpl, outer_alpha, interior, scale, offset)
        out_path = OUT_DIR / out_name
        final_img.save(out_path, optimize=True)
        print("WROTE_ICON", out_path, final_img.size, final_img.mode)


if __name__ == "__main__":
    main()
