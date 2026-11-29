"""Assemble 2x2 visual review sheet from BlizzardVisualCaptureCommandlet frames."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

def main():
    out_png = Path(sys.argv[1])
    dir_low = Path(sys.argv[2])
    dir_high = Path(sys.argv[3])
    out_png.parent.mkdir(parents=True, exist_ok=True)

    picks = [
        (dir_low / "frame-0018.png", "FPS Ground View (t=0.9s, EyeZ=220)"),
        (dir_low / "frame-0048.png", "FPS Ground View (t=2.4s, EyeZ=220)"),
        (dir_high / "frame-0018.png", "High Oblique Typhoon Eye (t=0.9s, EyeZ=1350)"),
        (dir_high / "frame-0048.png", "High Oblique Typhoon Eye (t=2.4s, EyeZ=1350)"),
    ]
    imgs = []
    for p, label in picks:
        im = Image.open(p).convert("RGB")
        draw = ImageDraw.Draw(im)
        draw.rectangle([10, 10, 440, 38], fill=(12, 16, 22))
        draw.text((18, 16), label, fill=(220, 240, 255))
        imgs.append(im)

    w, h = imgs[0].size
    sheet = Image.new("RGB", (w * 2 + 12, h * 2 + 12), (10, 14, 18))
    coords = [(4, 4), (w + 8, 4), (4, h + 8), (w + 8, h + 8)]
    for im, xy in zip(imgs, coords):
        sheet.paste(im, xy)
    sheet.save(out_png, "PNG")
    print(f"TYPHOON_REVIEW_SHEET_SAVED {out_png}")

if __name__ == "__main__":
    main()
