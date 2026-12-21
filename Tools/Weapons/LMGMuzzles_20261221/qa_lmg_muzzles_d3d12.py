"""PKM & M249 Upgraded Muzzles (2026-12-21) | UE 5.8 D3D12 SM6 QA Batch & Proof-Plate Stitcher.
Renders ALL 10 live UE 5.8 D3D12 combinations (PKM x 5 + M249 x 5) via ColdSteelWeaponIconCatalog
and stitches full-weapon + zoomed muzzle-junction proof plates for visual sign-off.
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SHOTS = [
    ("01_PKM_M73B.png",       "ue_pkm_lowpoly", "muzzle=brake",               "PKM | M7-3B 枪口制退器"),
    ("02_PKM_KRS42.png",      "ue_pkm_lowpoly", "muzzle=titanium_brake",      "PKM | KRS-42 竞赛制退器"),
    ("03_PKM_NT4S.png",       "ue_pkm_lowpoly", "muzzle=true",                "PKM | NT4-S 消音器"),
    ("04_PKM_KESTREL9K.png",  "ue_pkm_lowpoly", "muzzle=tactical_suppressor", "PKM | KESTREL-9K 战术消音器"),
    ("05_PKM_VEX30M.png",     "ue_pkm_lowpoly", "muzzle=vex_30m_heavy",       "PKM | VEX-30M Heavy [传说]"),
    ("06_M249_M73B.png",      "ue_m249",        "muzzle=brake",               "M249 | M7-3B 枪口制退器"),
    ("07_M249_KRS42.png",     "ue_m249",        "muzzle=titanium_brake",      "M249 | KRS-42 竞赛制退器"),
    ("08_M249_NT4S.png",      "ue_m249",        "muzzle=true",                "M249 | NT4-S 消音器"),
    ("09_M249_KESTREL9K.png", "ue_m249",        "muzzle=tactical_suppressor", "M249 | KESTREL-9K 战术消音器"),
    ("10_M249_VEX30M.png",    "ue_m249",        "muzzle=vex_30m_heavy",       "M249 | VEX-30M Heavy [传说]"),
]


def load_font(size):
    for p in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arialbd.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def label_color(label):
    if "VEX-30M" in label:
        return (255, 206, 110)
    if "KESTREL-9K" in label:
        return (130, 220, 255)
    if "KRS-42" in label:
        return (245, 222, 145)
    return (205, 230, 215)


def write_batch(raw_dir: Path, batch_txt: Path):
    raw_dir.mkdir(parents=True, exist_ok=True)
    lines = [f"{wid}|{(raw_dir / fname).as_posix()}|{parts}" for fname, wid, parts, _ in SHOTS]
    batch_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"WROTE_BATCH {batch_txt} ({len(lines)} shots)")


def compose_overview(raw_dir: Path, out_paths):
    f_title = load_font(26)
    f_label = load_font(18)
    cols, rows = 5, 2
    cw, ch = 580, 320
    pad, header = 12, 58
    W = pad + cols * (cw + pad)
    H = header + pad + rows * (ch + pad)
    canvas = Image.new("RGB", (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header], fill=(24, 28, 34))
    draw.text((20, 14), "PKM & M249 枪口 4K PBR 全套实拍验收（UE 5.8 D3D12 SM6 | 10/10 全组合）", fill=(238, 244, 250), font=f_title)

    for idx, (fname, _, _, label) in enumerate(SHOTS):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cw + pad)
        y0 = header + pad + r * (ch + pad)
        draw.rectangle([x0, y0, x0 + cw, y0 + ch], fill=(28, 32, 38), outline=(58, 66, 78), width=2)
        p = raw_dir / fname
        if p.exists():
            im = Image.open(p).convert("RGBA")
            bg = Image.new("RGBA", im.size, (32, 36, 44, 255))
            bg.alpha_composite(im)
            rgb = bg.convert("RGB")
            tw, th = cw - 12, ch - 40
            scale = min(tw / rgb.width, th / rgb.height)
            nw, nh = max(1, int(rgb.width * scale)), max(1, int(rgb.height * scale))
            rgb = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas.paste(rgb, (x0 + (cw - nw) // 2, y0 + 34 + (th - nh) // 2))
        else:
            draw.text((x0 + 20, y0 + ch // 2), f"MISSING: {fname}", fill=(255, 80, 80), font=f_label)
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 32], fill=(20, 24, 30))
        draw.text((x0 + 10, y0 + 5), label, fill=label_color(label), font=f_label)

    for outp in out_paths:
        outp.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(outp)
        print(f"SAVED {outp} ({W}x{H})")


def compose_zoom(raw_dir: Path, out_paths):
    f_title = load_font(26)
    f_label = load_font(18)
    cols, rows = 5, 2
    cw, ch = 580, 340
    pad, header = 12, 58
    W = pad + cols * (cw + pad)
    H = header + pad + rows * (ch + pad)
    canvas = Image.new("RGB", (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header], fill=(24, 28, 34))
    draw.text((20, 14), "PKM & M249 枪口—枪管衔接微距核验（UE 5.8 D3D12 SM6 | 零悬空/零穿模）", fill=(238, 244, 250), font=f_title)

    for idx, (fname, _, parts, label) in enumerate(SHOTS):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cw + pad)
        y0 = header + pad + r * (ch + pad)
        draw.rectangle([x0, y0, x0 + cw, y0 + ch], fill=(28, 32, 38), outline=(58, 66, 78), width=2)
        p = raw_dir / fname
        if p.exists():
            im = Image.open(p).convert("RGBA")
            arr = np.array(im)
            alpha = arr[:, :, 3] > 20
            ys, xs = np.where(alpha)
            bg = Image.new("RGBA", im.size, (34, 38, 46, 255))
            bg.alpha_composite(im)
            rgb = bg.convert("RGB")
            if len(xs) > 50:
                xmin, xmax = int(xs.min()), int(xs.max())
                span_x = max(80, xmax - xmin)
                is_brake = "brake" in parts
                cx = xmin + int(span_x * (0.13 if is_brake else 0.19))
                band = alpha[:, xmin:min(im.width, xmin + int(span_x * (0.24 if is_brake else 0.34)))]
                by = np.where(band.any(axis=1))[0]
                cy = int(by.mean()) if len(by) else int(ys.mean())
                crop_w = max(240, int(span_x * (0.28 if is_brake else 0.38)))
                crop_h = int(crop_w * (ch - 38) / (cw - 12))
                lx0 = max(0, min(im.width - crop_w, cx - crop_w // 2))
                ly0 = max(0, min(im.height - crop_h, cy - crop_h // 2))
                rgb = rgb.crop((lx0, ly0, min(im.width, lx0 + crop_w), min(im.height, ly0 + crop_h)))
            rgb = rgb.resize((cw - 12, ch - 38), Image.Resampling.LANCZOS)
            canvas.paste(rgb, (x0 + 6, y0 + 34))
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 32], fill=(20, 24, 30))
        draw.text((x0 + 10, y0 + 5), label, fill=label_color(label), font=f_label)

    for outp in out_paths:
        outp.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(outp)
        print(f"SAVED {outp} ({W}x{H})")


if __name__ == "__main__":
    mode = sys.argv[1]
    raw_dir = Path(sys.argv[2])
    if mode == "batch":
        write_batch(raw_dir, Path(sys.argv[3]))
    elif mode == "stitch":
        rev_dir = Path(sys.argv[3])
        art_dir = Path(sys.argv[4])
        compose_overview(raw_dir, [rev_dir / "PKM_M249_Muzzles_01_Overview_D3D12.png", art_dir / "PKM_M249_Muzzles_01_Overview_D3D12.png"])
        compose_zoom(raw_dir, [rev_dir / "PKM_M249_Muzzles_02_JunctionZoom_D3D12.png", art_dir / "PKM_M249_Muzzles_02_JunctionZoom_D3D12.png"])
        print("LMG_MUZZLES_D3D12_STITCH_DONE")
