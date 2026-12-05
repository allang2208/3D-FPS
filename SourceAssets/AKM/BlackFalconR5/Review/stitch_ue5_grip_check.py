"""Stitch UE 5.8 D3D12 verification renders into two compact contact sheets."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(r"F:\FPSGAMEData\ArtReviews\AKMBlackFalcon\R5_PhotoMatch\R5_6_GripsAndHands")
CASES = [
    ("base", "base (bare handguard, untouched) + lower/right tactical"),
    ("vertical", "vertical (SM_AKM_BF_vertical, DA_BF_vertical)"),
    ("tactical_vertical", "tactical_vertical (SM_AKM_BF_tactical_vertical, DA_BF_vertical)"),
    ("canted", "canted (SM_AKM_BF_canted, DA_BF_canted)"),
    ("prism", "prism (SM_AKM_BF_prism, DA_BF_prism)"),
    ("angled", "angled (SM_ResonanceGrip -2.14cm, DA_BF_angled)"),
]
VIEWS = ("right", "left", "fpv")


def stitch(rows, dst):
    tw, th = 600, 400
    sheet = Image.new("RGB", (tw * 3, th * len(rows)), (18, 18, 22))
    draw = ImageDraw.Draw(sheet)
    for r, (cid, label) in enumerate(rows):
        for c, vn in enumerate(VIEWS):
            im = Image.open(OUT / f"ue5_{cid}_{vn}.png").resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(im, (c * tw, r * th))
            draw.rectangle([c * tw, r * th, c * tw + 598, r * th + 24], fill=(0, 0, 0))
            draw.text((c * tw + 8, r * th + 5), f"UE5 D3D12 | {label} [{vn}]", fill=(255, 232, 130))
    sheet.save(dst, quality=92)


stitch(CASES[:3], OUT / "ue5_grip_sheet_1.jpg")
stitch(CASES[3:], OUT / "ue5_grip_sheet_2.jpg")
print("UE5_STITCH_DONE")
