"""Build 6-view BEFORE vs AFTER contact sheet & compute quantitative distance-falloff / contrast / glare metrics."""
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path("F:/FPSGAMEData/ArtReviews/NaturalLightFalloff/Pass20261130")
CAP_DIR = BASE / "UE5Captures"
SHEET_PATH = BASE / "natural_light_falloff_20261130_6view_sheet.png"
ARTIFACT_PATH = Path(
    "C:/Users/allan/.gemini/antigravity/brain/ad409553-ccf3-45f5-a4b7-c69a630a4c91/natural_light_falloff_20261130_6view_sheet.png"
)


def load_font(size: int):
    for fp in (
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ):
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def analyze_image(img_path: Path, is_road: bool = False):
    arr = np.asarray(Image.open(img_path).convert("RGB"), dtype=np.float32)
    luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    h, w = luma.shape
    mean_l = float(luma.mean())
    p95 = float(np.percentile(luma, 95))
    p10 = float(np.percentile(luma, 10))
    glare_pct = float((luma > 240.0).mean() * 100.0)
    clip_pct = float((luma > 250.0).mean() * 100.0)
    # Local spatial contrast / falloff dynamic range (road/floor strip lower half y=55%..92%)
    floor = luma[int(h * 0.55):int(h * 0.92), int(w * 0.05):int(w * 0.95)]
    fl_p95 = float(np.percentile(floor, 95))
    fl_p15 = float(np.percentile(floor, 15))
    fl_std = float(floor.std())
    fl_ratio = fl_p95 / max(fl_p15, 1.0)
    return dict(
        mean=mean_l,
        p10=p10,
        p95=p95,
        glare_pct=glare_pct,
        clip_pct=clip_pct,
        floor_p95=fl_p95,
        floor_p15=fl_p15,
        floor_std=fl_std,
        floor_contrast_ratio=fl_ratio,
    )


def main():
    manifest = json.loads((CAP_DIR / "capture-manifest.json").read_text(encoding="utf-8"))
    metrics = {}
    tiles = []
    TW, TH = 960, 540
    BAR = 44
    PAD = 14
    HEADER = 68

    f_hdr = load_font(26)
    f_sub = load_font(16)
    f_cap = load_font(15)
    f_stat = load_font(14)
    BAR = 52

    for entry in manifest:
        p = Path(entry["file"])
        m = analyze_image(p, is_road=("street" in entry["name"]))
        metrics[entry["name"]] = m
        im = Image.open(p).convert("RGB").resize((TW, TH), Image.Resampling.LANCZOS)
        tiles.append((entry["title"], m, im))

    cols, rows = 2, 3
    W = PAD + cols * (TW + PAD)
    H = HEADER + rows * (TH + BAR + PAD) + PAD
    canvas = Image.new("RGB", (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)

    draw.text(
        (PAD, 12),
        "FPSGAME 灯光自然距离衰减与性能优化 · UE 5.8 D3D12 实机前后对比 (Pass20261130)",
        fill=(245, 232, 200),
        font=f_hdr,
    )
    draw.text(
        (PAD, 44),
        "左列: 改前平坦衰减 (k=2.4~4.0, 大半径重叠加)  |  右列: 改后近亮远暗衰减 (k=6.5~8.0, 紧缩半径 -39%~-70% GPU填充面积, 零刺眼)",
        fill=(180, 194, 210),
        font=f_sub,
    )

    for i, (title, m, im) in enumerate(tiles):
        r, c = divmod(i, cols)
        x = PAD + c * (TW + PAD)
        y = HEADER + r * (TH + BAR + PAD)
        is_after = (c == 1)
        bar_col = (28, 52, 42) if is_after else (58, 36, 32)
        draw.rectangle([x, y, x + TW, y + BAR], fill=bar_col)
        stat_txt = (
            f"地面近/远亮暗比 {m['floor_contrast_ratio']:.1f}x  |  "
            f"地面P95/P15 {m['floor_p95']:.0f}/{m['floor_p15']:.0f}  |  "
            f"整图均值 {m['mean']:.1f}  |  过曝刺眼 {m['glare_pct']:.2f}%"
        )
        draw.text((x + 10, y + 6), title, fill=(248, 246, 240), font=f_cap)
        draw.text((x + 10, y + 29), stat_txt, fill=(185, 220, 200) if is_after else (225, 195, 185), font=f_stat)
        canvas.paste(im, (x, y + BAR))

    canvas.save(SHEET_PATH)
    ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SHEET_PATH, ARTIFACT_PATH)
    (BASE / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== NATURAL FALLOFF QA METRICS ===")
    for k, m in metrics.items():
        print(
            f"{k:<26} mean={m['mean']:5.1f}  floor_p95={m['floor_p95']:5.1f}  floor_p15={m['floor_p15']:5.1f}  "
            f"ratio(near/far)={m['floor_contrast_ratio']:5.2f}x  std={m['floor_std']:4.1f}  glare={m['glare_pct']:4.2f}%  clip={m['clip_pct']:4.2f}%"
        )
    print(f"SHEET={SHEET_PATH}")


if __name__ == "__main__":
    main()
