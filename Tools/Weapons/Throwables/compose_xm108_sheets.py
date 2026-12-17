"""Compose XM-108 Frag Grenade review sheets (Hero vs Ref 1:1, 6-View + Modular Exploded, 1P In-Hand Fit)."""
from pathlib import Path
from PIL import Image, ImageDraw

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\XM108Frag")
REF_IMG = PROD_DIR / "Reference" / "XM108_Ref.jpg"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Throwables\XM108Frag_V1")
TMP_DIR = REVIEW_DIR / "_tmp"


def label_im(im: Image.Image, text: str, bar=(14, 18, 24), fg=(240, 245, 250)) -> Image.Image:
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    w, h = im.size
    d.rectangle([(0, 0), (w, 28)], fill=bar)
    d.text((10, 7), text, fill=fg)
    return im


def main():
    # 1. Sheet_01_Hero_Vs_Ref.png (Direct 1:1 comparison: Left = User Ref, Right = Our Cycles OptiX Hero)
    ref = Image.open(REF_IMG).convert("RGB").resize((1024, 768), Image.Resampling.LANCZOS)
    hero = Image.open(TMP_DIR / "Hero_RefMatch.png").convert("RGB").resize((1024, 768), Image.Resampling.LANCZOS)
    s1 = Image.new("RGB", (2048, 768), (10, 12, 16))
    s1.paste(label_im(ref, "USER REFERENCE: GRENADE, FRAG, XM-108", bar=(52, 24, 22), fg=(255, 224, 180)), (0, 0))
    s1.paste(label_im(hero, "OUR CNC CAD + 4K CYCLES OPTIX PBR (SYMMETRIC HEX RING, 7,822 TRIS)", bar=(16, 46, 28), fg=(190, 255, 215)), (1024, 0))
    s1.save(REVIEW_DIR / "Sheet_01_Hero_Vs_Ref.png")
    print("SAVED", REVIEW_DIR / "Sheet_01_Hero_Vs_Ref.png")

    # 2. Sheet_02_6View_And_Modular.png (3x2 grid @ 800x600)
    names = [
        ("V1_FrontLeft_Hero.png", "1. Front-Left Hero (Stencil + Diamond Bosses)"),
        ("V2_PullRing_Close.png", "2. CNC Hex Pull-Ring + Hex Boss Close-Up"),
        ("V3_RearRight_Spoon.png", "3. Rear-Right Safety Spoon Lever Profile"),
        ("V4_BackLeft_Hinge.png", "4. Back-Left Articulated Hinge + Hex Pivot Pin"),
        ("V5_Top_FuseNut.png", "5. Top-Down Fuse Cap, Hex Nut & 16 Shoulder Screws"),
        ("V6_Modular_Exploded.png", "6. 3-Part Modular Split (Body + Spoon + PinRing)"),
    ]
    tw, th = 800, 600
    s2 = Image.new("RGB", (3 * tw, 2 * th), (12, 14, 18))
    for idx, (fn, title) in enumerate(names):
        im = Image.open(TMP_DIR / fn).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, 3)
        s2.paste(label_im(im, title), (c * tw, r * th))
    s2.save(REVIEW_DIR / "Sheet_02_6View_And_Modular.png")
    print("SAVED", REVIEW_DIR / "Sheet_02_6View_And_Modular.png")

    # 3. Sheet_03_1P_InHand_Fit.png (3x2 grid @ 800x450)
    hnames = [
        ("H01_1P_Present_f04.png", "1P Present — Calibrated Right-Hand Grip (f04)"),
        ("H02_1P_PinHook_f09.png", "1P Left Index Hooks Symmetric Hex Ring (f09)"),
        ("H03_1P_PinYank_f13.png", "1P Real Symmetric Hex Ring Yanked Out (f13)"),
        ("H04_1P_CookIdle_f25.png", "1P Live Cook Idle Hold (f25)"),
        ("H05_Closeup_RightPalm_34.png", "3/4 Right-Hand Palm/Thumb Grip Close-Up"),
        ("H06_Closeup_RightTopFingers_34.png", "3/4 Right-Hand Front/Fingers Wrap Close-Up"),
    ]
    tw, th = 800, 450
    s3 = Image.new("RGB", (3 * tw, 2 * th), (12, 14, 18))
    for idx, (fn, title) in enumerate(hnames):
        im = Image.open(TMP_DIR / fn).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, 3)
        s3.paste(label_im(im, title), (c * tw, r * th))
    s3.save(REVIEW_DIR / "Sheet_03_1P_InHand_Fit.png")
    print("SAVED", REVIEW_DIR / "Sheet_03_1P_InHand_Fit.png")


if __name__ == "__main__":
    main()
