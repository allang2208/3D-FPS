"""Compose V3 high-res contact sheets, 1:1 Bilibili Side-by-Side Comparison Sheet, and 30fps preview GIFs."""
from pathlib import Path
from PIL import Image, ImageDraw

REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Throwables\V13_FinalMaster")
FRAMES_TMP = REVIEW_DIR / "_frames_tmp"
REF_SHOTS = Path(r"C:\Users\allan\.gemini\antigravity\brain\dd330ea0-ac27-4079-81e2-e53e23d043e7\browser_sandbox\screenshots")


def annotate_tile(im: Image.Image, label: str, draw_crosshair: bool = True, bar_color=(12, 14, 18), txt_color=(242, 245, 250)) -> Image.Image:
    im = im.convert("RGB")
    draw = ImageDraw.Draw(im)
    w, h = im.size
    if draw_crosshair:
        cx, cy = w // 2, h // 2
        draw.line([(cx - 10, cy), (cx - 3, cy)], fill=(80, 255, 140), width=1)
        draw.line([(cx + 3, cy), (cx + 10, cy)], fill=(80, 255, 140), width=1)
        draw.line([(cx, cy - 10), (cx, cy - 3)], fill=(80, 255, 140), width=1)
        draw.line([(cx, cy + 3), (cx, cy + 10)], fill=(80, 255, 140), width=1)
    draw.rectangle([(0, 0), (w, 24)], fill=bar_color)
    draw.text((8, 5), label, fill=txt_color)
    return im


def make_sheet(prefix: str, out_name: str, cols: int, rows: int, draw_crosshair: bool = True):
    imgs = sorted(FRAMES_TMP.glob(f"{prefix}*.png"))
    if not imgs:
        return
    tw, th = 640, 360
    sheet = Image.new("RGB", (cols * tw, rows * th), (16, 18, 22))
    for idx, p in enumerate(imgs[: cols * rows]):
        im = annotate_tile(Image.open(p).resize((tw, th)), p.stem, draw_crosshair=draw_crosshair)
        r, c = divmod(idx, cols)
        sheet.paste(im, (c * tw, r * th))
    out_path = REVIEW_DIR / out_name
    sheet.save(out_path)
    print("SHEET_SAVED", out_path)


def make_sheet_list(prefixes, out_name: str, cols: int, rows: int):
    imgs = []
    for pref in prefixes:
        imgs.extend(sorted(FRAMES_TMP.glob(f"{pref}*.png")))
    tw, th = 640, 360
    sheet = Image.new("RGB", (cols * tw, rows * th), (16, 18, 22))
    for idx, p in enumerate(imgs[: cols * rows]):
        im = annotate_tile(Image.open(p).resize((tw, th)), p.stem, draw_crosshair=True)
        r, c = divmod(idx, cols)
        sheet.paste(im, (c * tw, r * th))
    out_path = REVIEW_DIR / out_name
    sheet.save(out_path)
    print("SHEET_SAVED", out_path)


REF_SHEETS = Path(r"C:\Users\allan\.gemini\antigravity\brain\0accaf96-6947-4460-b05f-73aa12a8135f\scratch\ref_sheets")


def load_ref_tile(spec, tw, th):
    """Load either a live screenshot file or crop a specific (col,row) tile from a saved 480x300 scratch ref sheet."""
    if isinstance(spec, str):
        p = REF_SHOTS / spec
        if not p.exists():
            return None
        return Image.open(p).convert("RGB").crop((0, 0, 1280, 720)).resize((tw, th))
    sheet_name, col, row = spec
    p = REF_SHEETS / sheet_name
    if not p.exists():
        return None
    im = Image.open(p).convert("RGB")
    x0, y0 = col * 480, row * 300 + 22
    return im.crop((x0, y0, x0 + 480, y0 + 258)).resize((tw, th))


def make_side_by_side():
    """8-pair direct visual comparison: Left = Actual Bilibili Video Frame, Right = Our V4 Blender Render."""
    pairs = [
        ("1. BO6 Frag Present", "step_380_shot_4_bo6_t2_draw_a_3.png", "SBS01_FragPresent.png"),
        ("2. Over-Top Left Pin Hook", "step_380_shot_5_bo6_t2_draw_a_4.png", "SBS02_FragPinHook.png"),
        ("3. Pin Yank + Ring Pull", "step_380_shot_6_bo6_t2_draw_a_5.png", "SBS03_FragPinYank.png"),
        ("4. BO6 Cook Idle (Aim+Hold)", "step_376_shot_4_bo6_t1_a_3.png", "SBS04_FragCookIdle.png"),
        ("5. Crosshair Release Whip", "step_458_shot_3_imp_mir_d_2.png", "SBS05_CrosshairWhip.png"),
        ("6. Low Follow-Through Sweep", "step_458_shot_11_imp_mir_d_10.png", "SBS06_LowSweep.png"),
        ("7. Molotov Upright Hold", ("Ref_Molotov.png", 1, 5), "SBS07_MolotovHold.png"),
        ("8. Spear Ear-Side Horizontal", ("Ref_Spear.png", 0, 3), "SBS08_SpearEarHold.png"),
    ]
    tw, th = 560, 315
    sheet = Image.new("RGB", (4 * tw, 4 * th), (10, 12, 16))
    for idx, (title, ref_spec, our_name) in enumerate(pairs):
        row = idx // 2
        col_pair = (idx % 2) * 2
        rim = load_ref_tile(ref_spec, tw, th)
        if rim is not None:
            rim = annotate_tile(rim, f"REF: {title}", draw_crosshair=False, bar_color=(48, 20, 20), txt_color=(255, 220, 160))
            sheet.paste(rim, (col_pair * tw, row * th))
        our_p = FRAMES_TMP / our_name
        if our_p.exists():
            oim = Image.open(our_p).convert("RGB").resize((tw, th))
            oim = annotate_tile(oim, f"V13 FINAL: {title}", draw_crosshair=True, bar_color=(16, 42, 28), txt_color=(180, 255, 210))
            sheet.paste(oim, ((col_pair + 1) * tw, row * th))
    out_path = REVIEW_DIR / "Sheet_00_SideBySide_Vs_Bilibili.png"
    sheet.save(out_path)
    print("SBS_SAVED", out_path)


def make_gifs():
    for gdir in sorted(FRAMES_TMP.glob("GIF_*")):
        if not gdir.is_dir():
            continue
        fpaths = sorted(gdir.glob("f_*.png"))
        if not fpaths:
            continue
        frames = []
        for idx, p in enumerate(fpaths):
            im = annotate_tile(Image.open(p), f"{gdir.name}  ({idx / 30.0:.2f}s)", draw_crosshair=True)
            frames.append(im.convert("P", palette=Image.Palette.ADAPTIVE, colors=256))
        out_gif = REVIEW_DIR / f"{gdir.name}.gif"
        frames[0].save(out_gif, save_all=True, append_images=frames[1:], duration=33, loop=0, optimize=False)
        print("GIF_SAVED", out_gif, f"({len(frames)} frames)")


def main():
    make_side_by_side()
    make_sheet("A", "Sheet_01_BO6Frag_Master12.png", cols=4, rows=3)
    make_sheet_list(["B", "C"], "Sheet_02_UprightAndSpear_12.png", cols=4, rows=3)
    make_sheet("CU", "Sheet_03_Anatomical34Audit.png", cols=3, rows=2, draw_crosshair=False)
    make_gifs()


if __name__ == "__main__":
    main()
