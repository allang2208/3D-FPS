"""Prepare 3 ultra-clean 1536x1536 head-only PNG reference inputs for Meshy 7.1 Web Image-to-3D.

Removes the wooden staff shaft cleanly right below each metal/leather collar bottom bevel,
interpolating the exact local studio background seamlessly so 100% of Meshy's 2K geometry
and 4K PBR texture budget focuses strictly on the sculptural staff head + collar.
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC_BRAIN = Path(r"C:\Users\allan\.gemini\antigravity\brain\4b457f0a-c005-44ff-8f26-aa5b0c70f296")
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206\MeshyWeb")
IN_DIR = OUT_ROOT / "Inputs"
DROP_DIR = OUT_ROOT / "Outputs"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ApprenticeStaff\HeadRedesign20261206")

IN_DIR.mkdir(parents=True, exist_ok=True)
DROP_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

# (out_stem, src_filename, display_title, y_top, y_cut_center, x_center, half_w_collar, curve_up_px)
SPECS = [
    ("01_white_quartz_head",   "concept_white_quartz_v3_1796531742084.jpg",         "01 White Quartz Head (SM_Staff_head_crystal_false)",       42, 622, 514, 52, 4.0),
    ("02_frozen_crystal_head", "concept_frozen_crystal_v2_compact_1796531436321.jpg", "02 Frozen Glacier Head (SM_Staff_head_crystal_frozen_crystal)", 58, 684, 512, 78, 4.5),
    ("03_lotus_head",          "concept_jade_lotus_staff_head_1796531752241.jpg",   "03 Lotus Head (SM_Staff_head_crystal_jade_spirit_crystal)", 96, 686, 512, 58, 3.5),
]


def clean_remove_shaft(arr: np.ndarray, y_cut_center: int, x_center: float, half_w: float, curve_up: float) -> np.ndarray:
    """Seamlessly paint out the wooden shaft below the curved collar bottom lip using exact row-wise studio backdrop."""
    h, w, _ = arr.shape
    out = arr.copy()
    xs = np.arange(w, dtype=np.float32)

    # Compute smooth per-row clean studio backdrop color from left/right margins away from shaft
    for y in range(max(0, y_cut_center - 16), h):
        left_bg = np.median(arr[y, 120:260], axis=0)
        right_bg = np.median(arr[y, 764:904], axis=0)
        # Linear horizontal gradient across x
        t_x = np.clip((xs - 190.0) / (834.0 - 190.0), 0.0, 1.0)[:, None]
        row_bg = left_bg[None, :] * (1.0 - t_x) + right_bg[None, :] * t_x

        # Smooth curved collar underside boundary y_bound(x)
        u = np.clip((xs - x_center) / max(half_w, 1.0), -1.0, 1.0)
        y_bound = y_cut_center - curve_up * (u * u)

        # Feather 2.5px transition below collar lip so bottom edge stays natural & anti-aliased
        alpha_erase = np.clip((float(y) - y_bound) / 2.5, 0.0, 1.0)
        # Only erase in the central shaft band (plus any rows completely below y_cut_center + 4)
        if y < y_cut_center + 6:
            band = np.clip(1.0 - np.maximum(0.0, np.abs(xs - x_center) - (half_w + 18.0)) / 12.0, 0.0, 1.0)
            alpha_erase *= band
        out[y] = out[y] * (1.0 - alpha_erase[:, None]) + row_bg * alpha_erase[:, None]
    return out


def make_square_1536(cleaned: np.ndarray, y_top: int, y_bot: int, x_center: float, fill_ratio: float = 0.82) -> Image.Image:
    """Center the head cleanly in a 1536x1536 studio square with seamless border extension."""
    h, w, _ = cleaned.shape
    obj_h = float(y_bot - y_top)
    crop_side = int(round(obj_h / fill_ratio))
    cy = 0.5 * (y_top + y_bot)
    cx = x_center

    x0 = int(round(cx - crop_side * 0.5))
    y0 = int(round(cy - crop_side * 0.5))
    x1 = x0 + crop_side
    y1 = y0 + crop_side

    # Sample corner/edge background color for any tiny out-of-bounds top/bottom pad
    pad_bg = np.median(
        np.concatenate(
            [cleaned[:40, :40].reshape(-1, 3), cleaned[:40, -40:].reshape(-1, 3)],
            axis=0,
        ),
        axis=0,
    )
    canvas = np.broadcast_to(pad_bg[None, None, :], (crop_side, crop_side, 3)).copy()

    sx0, sy0 = max(0, x0), max(0, y0)
    sx1, sy1 = min(w, x1), min(h, y1)
    dx0, dy0 = sx0 - x0, sy0 - y0
    dx1, dy1 = dx0 + (sx1 - sx0), dy0 + (sy1 - sy0)
    canvas[dy0:dy1, dx0:dx1] = cleaned[sy0:sy1, sx0:sx1]

    # Blend top/bottom padded strip smoothly if y0 < 0 or y1 > h
    if dy0 > 0:
        ref_row = cleaned[0, sx0:sx1]
        for r in range(dy0):
            canvas[r, dx0:dx1] = ref_row
    if dy1 < crop_side:
        ref_row = cleaned[h - 1, sx0:sx1]
        for r in range(dy1, crop_side):
            canvas[r, dx0:dx1] = ref_row

    im = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), mode="RGB")
    return im.resize((1536, 1536), Image.Resampling.LANCZOS)


def main():
    outputs = []
    panels = []
    for stem, src_fn, title, y_top, y_cut, xc, hw, curve in SPECS:
        src_p = SRC_BRAIN / src_fn
        arr = np.asarray(Image.open(src_p).convert("RGB"), dtype=np.float32)
        cleaned = clean_remove_shaft(arr, y_cut, xc, hw, curve)
        out_im = make_square_1536(cleaned, y_top, y_cut, xc, fill_ratio=0.82)
        out_p = IN_DIR / f"{stem}.png"
        out_im.save(out_p, "PNG", compress_level=3)
        outputs.append({"stem": stem, "source": str(src_p), "meshy_input_png": str(out_p), "size": list(out_im.size)})
        panels.append((title, out_im))
        print(f"MESHY_INPUT_SAVED {out_p} (1536x1536)", flush=True)

    # Stitch 3-up verification sheet
    cell = 600
    pad = 16
    lh = 32
    th = 46
    board = Image.new("RGB", (pad + 3 * (cell + pad), th + cell + lh + pad), (14, 16, 20))
    draw = ImageDraw.Draw(board)
    try:
        ft = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 22)
        fs = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 14)
    except Exception:
        ft = ImageFont.load_default()
        fs = ImageFont.load_default()
    draw.text((pad, 10), "Meshy 7.1 Web Image-to-3D Head-Only Inputs (1536x1536, Zero Shaft, 100% Detail Budget)", fill=(235, 238, 244), font=ft)
    for i, (title, im) in enumerate(panels):
        x0 = pad + i * (cell + pad)
        draw.text((x0 + 2, th + 6), title, fill=(205, 214, 224), font=fs)
        board.paste(im.resize((cell, cell), Image.Resampling.LANCZOS), (x0, th + lh))
    check_p = REVIEW_DIR / "MeshyWeb_01_ThreeInputs_Check.png"
    board.save(check_p, "PNG")
    print(f"CHECK_SHEET_SAVED {check_p}", flush=True)

    manifest = {
        "inputs_dir": str(IN_DIR),
        "expected_glb_drop_dir": str(DROP_DIR),
        "expected_glb_names": [
            "01_white_quartz_head.glb",
            "02_frozen_crystal_head.glb",
            "03_lotus_head.glb",
        ],
        "inputs": outputs,
    }
    (OUT_ROOT / "meshy_web_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
