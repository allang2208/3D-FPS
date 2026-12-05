"""Compose 3x2 labeled visual QA contact sheet + glare/clip metrics for Sanctuary Domain VFX."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

OUT_ROOT = Path("F:/FPSGAMEData/ArtReviews/SanctuaryDomain20261205")
MANIFEST = OUT_ROOT / "capture-manifest.json"


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    metrics = []
    imgs = []
    for item in manifest:
        p = Path(item["file"])
        im = Image.open(p).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
        glare = float((luma > 240.0).mean() * 100.0)
        clip = float((luma > 250.0).mean() * 100.0)
        m = {
            "name": item["name"],
            "title": item["title"],
            "mean_luma": round(float(luma.mean()), 2),
            "p95_luma": round(float(np.percentile(luma, 95)), 2),
            "max_luma": round(float(luma.max()), 1),
            "glare_gt240_pct": round(glare, 3),
            "clip_gt250_pct": round(clip, 3),
        }
        metrics.append(m)
        imgs.append((im, m))

    tw, th = 840, 472
    pad = 16
    hdr = 34
    sheet_w = pad + 3 * (tw + pad)
    sheet_h = pad + 2 * (th + hdr + pad)
    sheet = Image.new("RGB", (sheet_w, sheet_h), (14, 15, 18))
    draw = ImageDraw.Draw(sheet)

    for i, (im, m) in enumerate(imgs):
        col = i % 3
        row = i // 3
        x = pad + col * (tw + pad)
        y = pad + row * (th + hdr + pad)
        thumb = im.resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(thumb, (x, y + hdr))
        draw.rectangle([x - 1, y + hdr - 1, x + tw, y + hdr + th], outline=(195, 158, 72), width=1)
        lbl = f"{m['title']}  |  mean={m['mean_luma']} p95={m['p95_luma']} glare={m['glare_gt240_pct']}% clip={m['clip_gt250_pct']}%"
        draw.text((x + 4, y + 8), lbl, fill=(248, 224, 162))

    sheet_path = OUT_ROOT / "sanctuary_domain_vfx_6view_sheet.png"
    sheet.save(sheet_path, optimize=True)
    (OUT_ROOT / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SANCTUARY_QA_SHEET_SAVED", str(sheet_path), flush=True)
    for m in metrics:
        print("SANCTUARY_QA_METRIC", json.dumps(m, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
