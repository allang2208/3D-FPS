"""Post-process supersampled 1024x2048 bolete icon into 512x1024 RGBA game icon + review sheet."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance

REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/MineCavernBoleteMushrooms_20261210")
RAW_RENDER = REVIEW_DIR / "bolete_mushroom_icon_raw_1024x2048.png"
FINAL_ICON = Path("D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/bolete_mushroom.png")
PREVIEW_SHEET = REVIEW_DIR / "bolete_mushroom_icon_preview.png"


def main() -> None:
    raw = Image.open(RAW_RENDER).convert("RGBA")
    alpha = raw.getchannel("A")
    bbox = alpha.getbbox()
    if bbox is None:
        raise RuntimeError("Icon render produced an empty alpha image!")

    cropped = raw.crop(bbox)
    cw, ch = cropped.size
    target_w, target_h = 512, 1024
    usable_w = int(target_w * 0.86)
    usable_h = int(target_h * 0.89)
    scale = min(usable_w / cw, usable_h / ch)
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    rgb = resized.convert("RGB")
    rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
    rgb = ImageEnhance.Color(rgb).enhance(1.08)
    r, g, b = rgb.split()
    a = resized.getchannel("A")
    polished = Image.merge("RGBA", (r, g, b, a))

    canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    px = (target_w - nw) // 2
    py = (target_h - nh) // 2 + 4
    py = min(max(py, 12), target_h - nh - 12)
    canvas.paste(polished, (px, py), polished)

    FINAL_ICON.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(FINAL_ICON, "PNG", optimize=True)
    print(f"SAVED_1X2_ICON: {FINAL_ICON} ({canvas.size}, fill={nw/target_w:.2f}x{nh/target_h:.2f})", flush=True)

    # Visual QA sheet: ColdSteel 1x2 slot + alpha checker + small-grid thumbnails
    sheet = Image.new("RGB", (1280, 1080), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)

    slot_x, slot_y = 60, 28
    draw.rectangle([slot_x - 4, slot_y - 4, slot_x + 516, slot_y + 1028], fill=(32, 35, 42), outline=(145, 150, 158), width=3)
    draw.line([(slot_x + 6, slot_y + 512), (slot_x + 506, slot_y + 512)], fill=(52, 56, 66), width=2)
    slot_bg = Image.new("RGBA", (512, 1024), (32, 35, 42, 255))
    sheet.paste(Image.alpha_composite(slot_bg, canvas).convert("RGB"), (slot_x, slot_y))

    ck_x, ck_y = 630, 28
    ck = Image.new("RGBA", (256, 512), (200, 200, 200, 255))
    ck_d = ImageDraw.Draw(ck)
    for yy in range(0, 512, 16):
        for xx in range(0, 256, 16):
            if ((xx // 16) + (yy // 16)) % 2 == 1:
                ck_d.rectangle([xx, yy, xx + 15, yy + 15], fill=(155, 155, 155, 255))
    half = canvas.resize((256, 512), Image.Resampling.LANCZOS)
    sheet.paste(Image.alpha_composite(ck, half).convert("RGB"), (ck_x, ck_y))

    for tw, th, ox in [(128, 256, 940), (64, 128, 1110)]:
        ty = 28
        draw.rectangle([ox - 2, ty - 2, ox + tw + 2, ty + th + 2], fill=(32, 35, 42), outline=(145, 150, 158), width=2)
        bg_t = Image.new("RGBA", (tw, th), (32, 35, 42, 255))
        sm = canvas.resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(Image.alpha_composite(bg_t, sm).convert("RGB"), (ox, ty))

    draw.text((slot_x + 410, slot_y + 985), "x10", fill=(235, 238, 245))
    draw.text((630, 560), "bolete_mushroom.png | 512x1024 RGBA (1x2 vertical)", fill=(225, 230, 238))
    draw.text((630, 590), "Name: Bolete Mushroom | Quality: Common | MaxStack: 10", fill=(180, 188, 200))
    draw.text((630, 620), f"Silhouette Fill: W={nw/target_w*100:.1f}% H={nh/target_h*100:.1f}%", fill=(155, 215, 165))

    PREVIEW_SHEET.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(PREVIEW_SHEET, "PNG")
    print(f"SAVED_ICON_PREVIEW: {PREVIEW_SHEET}", flush=True)


if __name__ == "__main__":
    main()
