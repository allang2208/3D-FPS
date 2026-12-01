"""Compose D3D12 neck-seam & work-pose verification contact sheets for all 6 workers (3 Lumber Mill + 3 Quarry)."""

from __future__ import annotations

import pathlib
import sys
from PIL import Image, ImageDraw, ImageFont

TAG = sys.argv[1] if len(sys.argv) > 1 else "test_v1"
SRC = pathlib.Path(f"F:/FPSGAMEData/ArtReviews/WorkerHeadSwap20261201/{TAG}")
REV = pathlib.Path("F:/FPSGAMEData/ArtReviews/WorkerHeadSwap20261201")

WORKERS = [
    ("lm0_feller_p13", "伐木场 R0 伐木工 · #13 赤焰骑士 (木工服)"),
    ("lm1_sawyer_p09", "伐木场 R1 锯木工 · #09 优雅绅士 (V领工坊服)"),
    ("lm2_driver_p16", "伐木场 R2 运木车夫 · #16 白霜指挥 (铁匠皮围裙)"),
    ("qr0_miner_p15", "采石场 R0 采矿工 · #15 铁血拳王 (铁匠皮围裙)"),
    ("qr1_mason_p07", "采石场 R1 石匠 · #07 温润书生 (V领工坊服)"),
    ("qr2_driver_p08", "采石场 R2 运石车夫 · #08 桀骜浪客 (木工服)"),
]


def load_font(sz: int):
    for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arialbd.ttf"):
        if pathlib.Path(fp).exists():
            return ImageFont.truetype(fp, sz)
    return ImageFont.load_default()


def compose_grid(tiles, cols, tw, th, out_path, title):
    rows = (len(tiles) + cols - 1) // cols
    pad, hdr, cap = 12, 48, 34
    W = pad + cols * (tw + pad)
    H = hdr + pad + rows * (th + cap + pad)
    canvas = Image.new("RGB", (W, H), (14, 17, 24))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 10), title, fill=(228, 206, 152), font=load_font(22))
    f_cap = load_font(14)
    for idx, (fname, label) in enumerate(tiles):
        im = Image.open(SRC / f"{fname}.png").convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + cap + pad)
        canvas.paste(im, (x, y))
        draw.rectangle([x, y + th, x + tw, y + th + cap], fill=(22, 27, 36))
        draw.text((x + 8, y + th + 8), label, fill=(230, 234, 242), font=f_cap)
    canvas.save(out_path, optimize=True)
    print(f"SAVED {out_path} ({W}x{H})")


def main():
    if (SRC / "ab_vneck_slot5_visible.png").exists():
        compose_grid([
            ("ab_vneck_slot5_visible", "BEFORE: CollarTuck=0.0 (Clavicle Pokes + Hem Graze)"),
            ("ab_vneck_slot5_hidden", "AFTER: CollarTuck=1.0 (0mm Clip + Clean V-Neck)"),
            ("ab_vneck_back_slot5_hidden", "AFTER: Back Collar Macro (0mm Gap + 0mm Clip)"),
        ], 3, 480, 480, REV / f"ab_vneck_seam_{TAG}.png", f"MFC_WorkerCollarTuck A/B Verification ({TAG})")

    # Sheet 1: All 6 Workers 3/4 Portrait (3x2)
    compose_grid([(f"{w}_idle_34", lbl) for w, lbl in WORKERS], 3, 480, 480, REV / f"workers_6_portraits_{TAG}.png",
                 f"Lumber Mill (Row 1) & Quarry (Row 2) — 6 New Worker Heads ({TAG})")

    # Sheet 2: All 6 Workers Neck Seam Matrix (6 rows x 3 cols: Front Macro, Back Macro, Work Pose)
    tiles = []
    for w, lbl in WORKERS:
        short = lbl.split("·")[0].strip()
        tiles.append((f"{w}_neck_close", f"{short} · 前侧领口微距"))
        tiles.append((f"{w}_neck_back", f"{short} · 后颈领口微距"))
        tiles.append((f"{w}_work_pose", f"{short} · 上身与手部肤色核验"))
    compose_grid(tiles, 3, 420, 420, REV / f"workers_6_seam_matrix_{TAG}.png",
                 f"6 Workers 360° Collar Seam & Action Pose Check ({TAG})")


if __name__ == "__main__":
    main()
