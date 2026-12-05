"""Composite all 8 Cold Steel 256x256 RGBA specialization icons for Avenger's Shield (shieldThrow).

Archives raw 2x2 sheets to SourceAssets/Weapons/Shields/WoodenBuckler/Icons/Raw/,
extracts the exact rounded brushed-steel & brass bezel frame from shield_slam_gale_blast_core.png,
composites 8 crisp 256x256 RGBA icons into Content/ColdSteelData/Skills/Specs/,
and renders a 4x2 QA contact sheet to F:/FPSGAMEData/ArtReviews/AvengerShield20261204/.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

ROOT = Path(r"D:\FPS3D\FPSGAME")
ICON_DIR = ROOT / "SourceAssets" / "Weapons" / "Shields" / "WoodenBuckler" / "Icons"
RAW_DIR = ICON_DIR / "Raw"
SPECS_DIR = ROOT / "Content" / "ColdSteelData" / "Skills" / "Specs"
TEMPLATE_STD = SPECS_DIR / "shield_slam_wide_sweep.png"
TEMPLATE_CORE = SPECS_DIR / "shield_slam_gale_blast_core.png"
REVIEW_PATH = Path(r"F:\FPSGAMEData\ArtReviews\AvengerShield20261204\shield_throw_specs_8icons_qa.png")

RAW_DIR.mkdir(parents=True, exist_ok=True)
SPECS_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)

SHEETS = {
    "a": (
        Path(r"C:\Users\allan\.gemini\antigravity\brain\1128040f-2a0b-4a23-9a85-984dc00d2b90\buckler_skill_icons_2x2_1796396858049.jpg"),
        RAW_DIR / "shield_throw_spec_a_raw.png",
    ),
    "b": (
        Path(r"C:\Users\allan\.gemini\antigravity\brain\1128040f-2a0b-4a23-9a85-984dc00d2b90\shield_skill_icons_2x2_grid_v3_1796396898982.jpg"),
        RAW_DIR / "shield_throw_spec_b_raw.png",
    ),
}

# (out_filename, sheet_key, col, row, is_core, scale)
SPEC_MAP = [
    ("shield_throw_chain_momentum.png", "a", 0, 0, False, 0.77),
    ("shield_throw_escalating_impact.png", "a", 1, 0, False, 0.78),
    ("shield_throw_returning_aegis.png", "a", 0, 1, False, 0.77),
    ("shield_throw_one_hand_synergy.png", "a", 1, 1, False, 0.77),
    ("shield_throw_hyper_spin.png", "b", 0, 0, False, 0.78),
    ("shield_throw_cyclone_reflux.png", "b", 1, 0, False, 0.78),
    ("shield_throw_judgment_vortex_core.png", "b", 0, 1, True, 0.79),
    ("shield_throw_boomerang_duelist_core.png", "b", 1, 1, True, 0.78),
]


def load_bezel_frame(path: Path):
    tpl = Image.open(path).convert("RGBA")
    W, H = tpl.size
    arr = np.array(tpl, dtype=np.float32)
    outer_alpha = arr[:, :, 3]

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = (W - 1) * 0.5, (H - 1) * 0.5
    # Inner rounded-square viewport matching the 256x256 brushed-steel spec bezel
    hx, hy, rad = W * 0.405, H * 0.405, W * 0.125
    qx = np.abs(xx - cx) - (hx - rad)
    qy = np.abs(yy - cy) - (hy - rad)
    sd = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - rad
    interior = np.clip(0.5 - sd / 3.0, 0.0, 1.0)
    return arr, outer_alpha, interior


def crop_quadrant(sheet: Image.Image, col: int, row: int) -> Image.Image:
    W, H = sheet.size
    hw, hh = W // 2, H // 2
    pad = int(round(W * 0.015))
    x0 = col * hw + pad
    y0 = row * hh + pad
    x1 = (col + 1) * hw - pad
    y1 = (row + 1) * hh - pad
    quad = sheet.crop((x0, y0, x1, y1)).convert("RGB")
    # Tightly center non-dark artwork bbox inside square canvas
    arr = np.array(quad, dtype=np.float32)
    bg = np.median(arr[:12, :12].reshape(-1, 3), axis=0)
    diff = np.linalg.norm(arr - bg[None, None, :], axis=-1)
    ys, xs = np.where(diff > 18.0)
    if len(xs) > 50:
        bx0, bx1 = max(0, int(xs.min()) - 10), min(quad.width, int(xs.max()) + 11)
        by0, by1 = max(0, int(ys.min()) - 10), min(quad.height, int(ys.max()) + 11)
        bw, bh = bx1 - bx0, by1 - by0
        side = max(bw, bh)
        cx, cy = (bx0 + bx1) // 2, (by0 + by1) // 2
        sq = Image.new("RGB", (side, side), (14, 17, 23))
        crop = quad.crop((bx0, by0, bx1, by1))
        sq.paste(crop, ((side - bw) // 2, (side - bh) // 2))
        quad = sq
    return quad


def composite_spec_icon(quad: Image.Image, tpl_arr: np.ndarray, outer_alpha: np.ndarray,
                        interior: np.ndarray, scale: float, is_core: bool) -> Image.Image:
    H, W = tpl_arr.shape[:2]
    # Match deep charcoal #0E1117 interior background of shield_slam/shield_charge icons
    src = ImageEnhance.Contrast(quad).enhance(1.06)
    arr = np.array(src, dtype=np.float32)
    # Gently lift pure #0A0C10 background up to match #0E1117 template plate seamlessly
    bg_weight = np.clip(1.0 - np.linalg.norm(arr - np.array([10.0, 12.0, 16.0]), axis=-1) / 20.0, 0.0, 1.0)
    plate_bg = np.array([14.0, 17.0, 23.0], dtype=np.float32)
    arr = arr * (1.0 - bg_weight[:, :, None]) + plate_bg[None, None, :] * bg_weight[:, :, None]
    src_fixed = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")

    canvas = Image.new("RGB", (W, H), (14, 17, 23))
    sw, sh = int(round(W * scale)), int(round(H * scale))
    resized = src_fixed.resize((sw, sh), Image.Resampling.LANCZOS)
    canvas.paste(resized, ((W - sw) // 2, (H - sh) // 2))

    c_arr = np.array(canvas, dtype=np.float32)
    m = interior[:, :, None]
    out_rgb = tpl_arr[:, :, :3] * (1.0 - m) + c_arr * m
    out_rgba = np.dstack([np.clip(out_rgb, 0, 255), outer_alpha]).astype(np.uint8)
    return Image.fromarray(out_rgba, mode="RGBA")


def main():
    loaded = {}
    for key, (src, raw_dst) in SHEETS.items():
        if src.exists():
            Image.open(src).convert("RGB").save(raw_dst)
        if not raw_dst.exists():
            raise FileNotFoundError(f"Missing raw sheet: {raw_dst}")
        loaded[key] = Image.open(raw_dst).convert("RGB")

    std_tpl = load_bezel_frame(TEMPLATE_STD)
    core_tpl = load_bezel_frame(TEMPLATE_CORE)

    qa_sheet = Image.new("RGBA", (4 * 280 + 24, 2 * 280 + 24), (22, 26, 33, 255))
    for idx, (fname, skey, col, row, is_core, scale) in enumerate(SPEC_MAP):
        quad = crop_quadrant(loaded[skey], col, row)
        tpl_arr, outer_alpha, interior = core_tpl if is_core else std_tpl
        icon = composite_spec_icon(quad, tpl_arr, outer_alpha, interior, scale, is_core)
        out_path = SPECS_DIR / fname
        icon.save(out_path, optimize=True)
        print("WROTE_SPEC_ICON", out_path, icon.size, icon.mode)
        qx = 24 + (idx % 4) * 280
        qy = 24 + (idx // 4) * 280
        qa_sheet.alpha_composite(icon, (qx, qy))

    qa_sheet.convert("RGB").save(REVIEW_PATH, optimize=True)
    print("WROTE_QA", REVIEW_PATH)


if __name__ == "__main__":
    main()
