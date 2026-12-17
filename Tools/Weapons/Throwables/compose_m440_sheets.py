"""Compose 3 High-Res Blender Review Boards for M-440 INCENDIARY / THERMITE GRENADE.

Outputs (F:/FPSGAMEData/ArtReviews/Throwables/M440Incendiary_V1/):
  - Sheet_01_Ortho_Vs_Ref.png       (Top: User M440_Ref.jpg; Bottom: Exact 1:1 Cycles OptiX Front / Side / Top)
  - Sheet_02_Hero_6View_Modular.png (6-angle dark studio showcase + Copper Vent/Fuse macros + 3-part Exploded)
  - Sheet_03_1P_InHand_Fit.png      (6-frame 1P V9 bare-hand grip & pin-pull fit check)
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M440Incendiary")
REF_IMG = PROD_DIR / "Reference" / "M440_Ref.jpg"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Throwables\M440Incendiary_V1")
TMP_DIR = REVIEW_DIR / "_tmp"


def font(size: int):
    for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def fit_box(im: Image.Image, tw: int, th: int, bg=(22, 24, 28)):
    im = im.convert("RGB")
    s = min(tw / im.width, th / im.height)
    nw, nh = max(1, int(round(im.width * s))), max(1, int(round(im.height * s)))
    rs = im.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (tw, th), bg)
    canvas.paste(rs, ((tw - nw) // 2, (th - nh) // 2))
    return canvas


def main():
    f_title = font(26)
    f_sub = font(18)

    # -----------------------------------------------------------------------
    # Sheet 1: Top = Reference Sheet, Bottom = Our Exact 1:1 Front / Side / Top Renders!
    # -----------------------------------------------------------------------
    W1, H1 = 1920, 1460
    sh1 = Image.new("RGB", (W1, H1), (24, 26, 30))
    d1 = ImageDraw.Draw(sh1)
    d1.text((28, 16), "M-440 INCENDIARY / THERMITE GRENADE — 1:1 ORTHOGRAPHIC REF-MATCH (CYCLES OPTIX AgX)", fill=(238, 224, 188), font=f_title)

    # Top row: full reference sheet (1864 x 660)
    ref = Image.open(REF_IMG)
    d1.text((28, 56), "REFERENCE: M440_Ref.jpg (Front / Side / Top)", fill=(185, 195, 208), font=f_sub)
    sh1.paste(fit_box(ref, 1864, 640, bg=(226, 227, 226)), (28, 86))

    # Bottom row: our 3 exact orthographic views (Front, Side 45-deg, Top)
    d1.text((28, 742), "OUR BLENDER 5.1 CNC CAD + 4K PBR (Front -Y / Side -45 deg / Top +Z)", fill=(140, 228, 178), font=f_sub)
    ortho_items = [
        ("Ortho_Front.png", "OUR FRONT VIEW (前视图 -Y)"),
        ("Ortho_Side.png",  "OUR SIDE VIEW (侧视图 -45°)"),
        ("Ortho_Top.png",   "OUR TOP VIEW (俯视图 +Z)"),
    ]
    cw, ch = 608, 632
    for idx, (fn, cap) in enumerate(ortho_items):
        x = 28 + idx * (cw + 20)
        y = 774
        im = Image.open(TMP_DIR / fn)
        sh1.paste(fit_box(im, cw, ch, bg=(200, 202, 200)), (x, y))
        d1.rectangle([x, y + ch - 34, x + cw, y + ch], fill=(18, 20, 24))
        d1.text((x + 14, y + ch - 28), cap, fill=(232, 236, 242), font=f_sub)
    sh1.save(REVIEW_DIR / "Sheet_01_Ortho_Vs_Ref.png")
    print("WROTE Sheet_01_Ortho_Vs_Ref.png", flush=True)

    # -----------------------------------------------------------------------
    # Sheet 2: 6-Angle Dark Studio + Macro Copper Vents + Modular Exploded
    # -----------------------------------------------------------------------
    cols, rows = 3, 2
    cw2, ch2 = 640, 480
    pad = 16
    W2 = cols * cw2 + (cols + 1) * pad
    H2 = rows * ch2 + (rows + 1) * pad + 56
    sh2 = Image.new("RGB", (W2, H2), (16, 18, 22))
    d2 = ImageDraw.Draw(sh2)
    d2.text((pad, 14), "M-440 INCENDIARY / THERMITE — 6-VIEW DARK STUDIO, COPPER VENTS & 3-PART MODULAR EXPLODED", fill=(238, 224, 188), font=f_title)
    shots2 = [
        ("V1_Hero_FrontLeft.png",   "01. Hero 3/4 Front-Left (Stencil + Vents + Hex Ring)"),
        ("V2_Hero_FrontRight.png",  "02. Hero 3/4 Front-Right (Thermal Vent + Spoon)"),
        ("V3_Macro_CopperVent.png", "03. Macro: 7-Slot Vent Bay & Ribbed Copper Core"),
        ("V4_Macro_FuseRing.png",   "04. Macro: Fuse Block, Hinge & Symmetric Hex Ring"),
        ("V5_RearRight_Spoon.png",  "05. Rear-Right 3/4 (Safety Spoon & Rear Vents)"),
        ("V6_Modular_Exploded.png", "06. 3-Part Modular Split (Body + Spoon + PinRing)"),
    ]
    for i, (fn, cap) in enumerate(shots2):
        r, c = divmod(i, cols)
        x = pad + c * (cw2 + pad)
        y = 56 + pad + r * (ch2 + pad)
        im = Image.open(TMP_DIR / fn)
        sh2.paste(fit_box(im, cw2, ch2), (x, y))
        d2.rectangle([x, y + ch2 - 32, x + cw2, y + ch2], fill=(12, 14, 18))
        d2.text((x + 12, y + ch2 - 27), cap, fill=(228, 232, 238), font=f_sub)
    sh2.save(REVIEW_DIR / "Sheet_02_Hero_6View_Modular.png")
    print("WROTE Sheet_02_Hero_6View_Modular.png", flush=True)

    # -----------------------------------------------------------------------
    # Sheet 3: 6-Frame 1P In-Hand Fit Check on V9 Bare Hand
    # -----------------------------------------------------------------------
    cw3, ch3 = 640, 360
    W3 = cols * cw3 + (cols + 1) * pad
    H3 = rows * ch3 + (rows + 1) * pad + 56
    sh3 = Image.new("RGB", (W3, H3), (16, 18, 22))
    d3 = ImageDraw.Draw(sh3)
    d3.text((pad, 14), "M-440 INCENDIARY — 1P IN-HAND FIT ON V9 BARE HAND (SK_FrostSword_Arms / V16)", fill=(238, 224, 188), font=f_title)
    shots3 = [
        ("H01_1P_Present_f04.png",              "01. 1P Present (f04)"),
        ("H02_1P_PinHook_f09.png",              "02. 1P Left Index Pin-Hook (f09)"),
        ("H03_1P_PinYank_f13.png",              "03. 1P Hex Pull-Ring Yank (f13)"),
        ("H04_1P_CookIdle_f25.png",             "04. 1P Ready / Cook Hold (f25)"),
        ("H05_Closeup_RightPalm_34.png",        "05. 3/4 Macro: Right Palm & Thumb Wrap"),
        ("H06_Closeup_RightTopFingers_34.png",  "06. 3/4 Macro: Fingers & Spoon Clearance"),
    ]
    for i, (fn, cap) in enumerate(shots3):
        r, c = divmod(i, cols)
        x = pad + c * (cw3 + pad)
        y = 56 + pad + r * (ch3 + pad)
        im = Image.open(TMP_DIR / fn)
        sh3.paste(fit_box(im, cw3, ch3), (x, y))
        d3.rectangle([x, y + ch3 - 30, x + cw3, y + ch3], fill=(12, 14, 18))
        d3.text((x + 12, y + ch3 - 26), cap, fill=(228, 232, 238), font=f_sub)
    sh3.save(REVIEW_DIR / "Sheet_03_1P_InHand_Fit.png")
    print("WROTE Sheet_03_1P_InHand_Fit.png", flush=True)


if __name__ == "__main__":
    main()
