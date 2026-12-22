"""Compose the 3 High-Poly Sculpt V3 Cycles RTX review contact sheets."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HP_REV = Path("F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/HighPolyV3")
FRM = HP_REV / "frames"
ART_REV = Path("C:/Users/allan/.gemini/antigravity/brain/e6a82437-bb30-4b9a-bab4-6302470af524/pg_hp_v3_review")
ART_REV.mkdir(parents=True, exist_ok=True)


def load_f(sz):
    for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if Path(fp).is_file():
            return ImageFont.truetype(fp, sz)
    return ImageFont.load_default()


def main():
    ft, fl = load_f(28), load_f(22)

    def make_row(out_name, title, items, cw=640, ch=854):
        pad, hdr, lh = 16, 56, 36
        n = len(items)
        W, H = pad + n * (cw + pad), hdr + ch + lh + pad
        cv = Image.new("RGB", (W, H), (22, 24, 28))
        dr = ImageDraw.Draw(cv)
        dr.text((pad, 12), title, fill=(235, 238, 244), font=ft)
        for i, (fn, lb) in enumerate(items):
            im = Image.open(FRM / fn).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
            x = pad + i * (cw + pad)
            cv.paste(im, (x, hdr))
            dr.rectangle([x, hdr + ch, x + cw, hdr + ch + lh], fill=(32, 35, 42))
            dr.text((x + 12, hdr + ch + 6), lb, fill=(224, 228, 236), font=fl)
        for dst in (HP_REV / out_name, ART_REV / out_name):
            cv.save(dst, quality=95)
        print("SAVED_HP_SHEET", out_name, cv.size, flush=True)

    make_row(
        "HP_Sheet1_Turnaround_4View.png",
        "Priestess Guard Armor [High-Poly Sculpt V3] - Blender 5.1 Cycles RTX 4-View Turnaround",
        [
            ("01_hp_front.png", "Front View (1:1 Turnaround_V3)"),
            ("02_hp_hero3q.png", "Hero 3/4 View"),
            ("03_hp_side.png", "Side Profile (Plume + Winged Knees + Sabatons)"),
            ("04_hp_back.png", "Back View (2-Piece Backplate + X-Straps)"),
        ],
    )
    make_row(
        "HP_Sheet2_Macro_4Closeups.png",
        "Priestess Guard Armor [High-Poly Sculpt V3] - 4 Macro Detail Close-Ups",
        [
            ("05_hp_macro_helmet.png", "Helmet: Brow Plate, 6 Open Slots, 3D Maille & Plume"),
            ("06_hp_macro_chest.png", "Chest: 2-Piece Plackart, Bronze Chain, Crystal & Tassets"),
            ("07_hp_macro_gauntlet.png", "Gauntlet: Riveted Bronze Cuff, Knuckle Gadling & Fingers"),
            ("08_hp_macro_legs_boots.png", "Legs & Boots: Fluted Cuisses, Winged Knees & Sabatons"),
        ],
    )
    im5 = Image.open(FRM / "09_hp_5pieces_exploded.png").convert("RGB").resize((1568, 980), Image.Resampling.LANCZOS)
    c3 = Image.new("RGB", (1600, 1080), (22, 24, 28))
    d3 = ImageDraw.Draw(c3)
    d3.text((16, 12), "Priestess Guard Armor [High-Poly Sculpt V3] - 5 Independently Sculpted Modular Components", fill=(235, 238, 244), font=ft)
    c3.paste(im5, (16, 56))
    for lx, lb in zip((95, 395, 755, 1090, 1385), ("1. Helmet HP", "2. Cuirass + Surcoat HP", "3. Legs HP", "4. Gauntlets HP", "5. Boots HP")):
        d3.text((lx, 1042), lb, fill=(226, 214, 182), font=fl)
    for dst in (HP_REV / "HP_Sheet3_5Pieces_Exploded.png", ART_REV / "HP_Sheet3_5Pieces_Exploded.png"):
        c3.save(dst, quality=95)
    print("SAVED_HP_SHEET HP_Sheet3_5Pieces_Exploded.png", c3.size, flush=True)


if __name__ == "__main__":
    main()
