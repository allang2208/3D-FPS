"""Step 9e (M1911SplitBolt_20261227 — SB2 Grip V2 Retopo QA Plates):
Composes two UE 5.8 D3D12 SM6 QA review boards after re-importing the curvature-adaptive
3,058-tri LowPoly SM_M1911_SB2_GripSurface + re-baked 4K Embree 4 PBR maps:
  1. D3D12_SB2_GripV2_Fit_QA.png (6-panel 3-body + macro + 1P hands)
  2. D3D12_SB2_GripV2_Retopo_Compare_QA.png (2x2 1:1 Before 17,150 tris vs After 3,058 tris -82.2% + pixel PSNR/MAE)
"""
import json
import math
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROD_GRIP = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\GripV2_20261228")
RAW_DIR   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Game_R3\D3D12_SB2Grip_Raw")
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\GripV2_20261228")
ART_DIR   = Path(r"C:\Users\allan\.gemini\antigravity\brain\1f8b08d5-9c97-4e8d-b0c8-864fc282b055\M1911SplitBolt_GameR3")
REV_DIR.mkdir(parents=True, exist_ok=True)
ART_DIR.mkdir(parents=True, exist_ok=True)


def load_font(size: int, bold: bool = False):
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for p in candidates:
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def calc_diff_metrics(img_a: Image.Image, img_b: Image.Image):
    a = np.asarray(img_a.convert("RGB"), dtype=np.float32)
    b = np.asarray(img_b.convert("RGB"), dtype=np.float32)
    if a.shape != b.shape:
        b = np.asarray(img_b.convert("RGB").resize((a.shape[1], a.shape[0]), Image.Resampling.LANCZOS), dtype=np.float32)
    diff = np.abs(a - b)
    mae = float(diff.mean())
    mse = float(np.mean((a - b) ** 2))
    psnr = 99.9 if mse < 1e-6 else float(20.0 * math.log10(255.0 / math.sqrt(mse)))
    return mae, psnr


def compose_board(title: str, subtitle: str, footer: str, panels, cols: int, cell_w: int, cell_h: int, out_paths):
    pad = 18
    hdr_h = 84
    lbl_h = 34
    ftr_h = 42
    rows = math.ceil(len(panels) / cols)
    W = pad + cols * (cell_w + pad)
    H = hdr_h + pad + rows * (cell_h + lbl_h + pad) + ftr_h

    canvas = Image.new("RGB", (W, H), (16, 19, 25))
    draw = ImageDraw.Draw(canvas)

    f_title = load_font(26, bold=True)
    f_sub   = load_font(15, bold=False)
    f_lbl   = load_font(16, bold=True)
    f_ftr   = load_font(14, bold=False)

    draw.rectangle([0, 0, W, hdr_h], fill=(22, 27, 36))
    draw.line([0, hdr_h - 1, W, hdr_h - 1], fill=(56, 148, 224), width=2)
    draw.text((pad, 14), title, font=f_title, fill=(238, 244, 252))
    draw.text((pad, 52), subtitle, font=f_sub, fill=(160, 184, 210))

    for idx, (label, img_path, badge, badge_col) in enumerate(panels):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (cell_w + pad)
        y0 = hdr_h + pad + r * (cell_h + lbl_h + pad)

        draw.rectangle([x0, y0, x0 + cell_w, y0 + lbl_h], fill=(28, 34, 46))
        draw.text((x0 + 10, y0 + 7), label, font=f_lbl, fill=(230, 238, 248))
        if badge:
            bw = int(draw.textlength(badge, font=f_ftr)) + 18
            bx = x0 + cell_w - bw - 8
            draw.rounded_rectangle([bx, y0 + 5, bx + bw, y0 + lbl_h - 5], radius=4, fill=badge_col)
            draw.text((bx + 9, y0 + 7), badge, font=f_ftr, fill=(255, 255, 255))

        im = Image.open(img_path).convert("RGB")
        if im.size != (cell_w, cell_h):
            im = im.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        canvas.paste(im, (x0, y0 + lbl_h))
        draw.rectangle([x0, y0, x0 + cell_w, y0 + lbl_h + cell_h], outline=(62, 76, 98), width=1)

    fy = H - ftr_h
    draw.rectangle([0, fy, W, H], fill=(20, 24, 32))
    draw.line([0, fy, W, fy], fill=(48, 60, 78), width=1)
    draw.text((pad, fy + 12), footer, font=f_ftr, fill=(175, 194, 214))

    for out_p in out_paths:
        canvas.save(out_p, "PNG", optimize=True)
        print(f"SAVED {out_p} ({W}x{H})")


def main():
    rec = json.loads((PROD_GRIP / "grip_v2_import_receipt.json").read_text(encoding="utf-8"))
    lods = rec["mesh"]["lods"]
    lod_str = " / ".join(f"{x:,}" for x in lods)
    red_pct = (1.0 - lods[0] / 17150.0) * 100.0

    # 1. Updated 6-panel Fit QA board
    fit_panels = [
        ("01 · 原厂 M1911 左侧（减面后 3,058 tris）", RAW_DIR / "grip_01_factory_left.png", "LOD0 3,058", (34, 126, 86)),
        ("02 · 原厂 M1911 右侧（非对称轮廓贴合）",    RAW_DIR / "grip_02_factory_right.png", "3.000mm 等宽", (38, 108, 168)),
        ("03 · 4K 微距（包边 / 隔离槽 / 24段 Torx 螺钉）", RAW_DIR / "grip_03_factory_macro.png", "4K 法线重烘", (34, 126, 86)),
        ("04 · 死眼赏金（象牙/金星隐藏，零穿插）",    RAW_DIR / "grip_04_deadeye_left.png", "全兼容", (38, 108, 168)),
        ("05 · 智能子弹追踪系统（视窗隐藏，零穿模）", RAW_DIR / "grip_05_splitbolt_left.png", "净距 0.91mm", (38, 108, 168)),
        ("06 · Manny 1P 持握待机（手部零穿模）",      RAW_DIR / "grip_06_factory_hands.png", "1P 贴合", (34, 126, 86)),
    ]
    compose_board(
        title=f"SB2 锻碳防滑纹 V2 · 拓扑减面精修版（LOD0 {lods[0]:,} tris，-{red_pct:.1f}%）UE 5.8 D3D12 实拍",
        subtitle=f"SM_M1911_SB2_GripSurface | Non-Nanite 4-LOD [{lod_str}] | 0 碰撞 | 1 槽 MI_SB2_GripSurface_V2_4K | 保留 47,165 面高模重烘 4K 法线",
        footer=f"UE 5.8 D3D12 SM6 True-ACES | 减面前 17,150 → 减面后 {lods[0]:,} tris (-{red_pct:.1f}%) | 包边 3.000±0.000 mm | non_manifold=0 | 视窗净距 0.908 mm",
        panels=fit_panels,
        cols=3,
        cell_w=900,
        cell_h=600,
        out_paths=[
            REV_DIR / "D3D12_SB2_GripV2_Fit_QA.png",
            ART_DIR / "D3D12_SB2_GripV2_Fit_QA.png",
        ],
    )

    # 2. 1:1 Before (17,150 tris) vs After (3,058 tris) Comparison Board
    before_left  = PROD_GRIP / "Before_17150tris_left.png"
    after_left   = RAW_DIR / "grip_01_factory_left.png"
    before_macro = PROD_GRIP / "Before_17150tris_macro.png"
    after_macro  = RAW_DIR / "grip_03_factory_macro.png"

    mae_left, psnr_left   = calc_diff_metrics(Image.open(before_left),  Image.open(after_left))
    mae_macro, psnr_macro = calc_diff_metrics(Image.open(before_macro), Image.open(after_macro))
    print(f"DIFF_METRICS left: MAE={mae_left:.3f}, PSNR={psnr_left:.2f} dB | macro: MAE={mae_macro:.3f}, PSNR={psnr_macro:.2f} dB")

    cmp_panels = [
        ("BEFORE · 原版未减面 17,150 tris（8,801 顶点）— 原厂左侧", before_left,  "17,150 tris", (130, 82, 46)),
        (f"AFTER · 曲率自适应拓扑 {lods[0]:,} tris（1,591 顶点）— 原厂左侧", after_left, f"-{red_pct:.1f}%", (34, 126, 86)),
        ("BEFORE · 原版未减面 17,150 tris — 4K 微距细节",             before_macro, "17,150 tris", (130, 82, 46)),
        (f"AFTER · 减面重烘 {lods[0]:,} tris — 4K 微距（同机位 1:1 对比）",  after_macro,  f"PSNR {psnr_macro:.1f} dB", (34, 126, 86)),
    ]
    compose_board(
        title=f"SB2 锻碳防滑纹 V2 · 拓扑减面前后 1:1 实拍对比（17,150 → {lods[0]:,} tris，-{red_pct:.1f}%）",
        subtitle=f"同 47,165 面高模 + 4K Embree 4 切线法线重烘 | 4-LOD: [17,150/8,575/4,115/1,714] → [{lod_str}]",
        footer=f"UE 5.8 D3D12 SM6 同机位客观误差: 左侧全景 MAE={mae_left:.2f}/255 (PSNR {psnr_left:.2f} dB) | 4K 微距 MAE={mae_macro:.2f}/255 (PSNR {psnr_macro:.2f} dB)",
        panels=cmp_panels,
        cols=2,
        cell_w=1080,
        cell_h=720,
        out_paths=[
            REV_DIR / "D3D12_SB2_GripV2_Retopo_Compare_QA.png",
            ART_DIR / "D3D12_SB2_GripV2_Retopo_Compare_QA.png",
        ],
    )


if __name__ == "__main__":
    main()
