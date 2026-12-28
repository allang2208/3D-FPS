r"""Step 5b — Stitch all 8 UE 5.8 D3D12 SM6 Real-Engine Captures into a crisp 4x2 Final QA Contact Sheet
(`UE58_D3D12_SHS338_FinalQA.png`) on F:\FPSGAMEData\ArtReviews\Weapons\SniperHeavySuppressor_20261227\!
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

IN_DIR  = Path(r"D:\FPS3D\FPSGAME\Work\SniperHeavySuppressor_20261227\LiveD3D12")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\SniperHeavySuppressor_20261227")
REV_DIR.mkdir(parents=True, exist_ok=True)

PANELS = [
    ("01_OldVsNew_1to1.png",   "1. Legacy SM_SniperHeavySuppressor (Top) vs Upgraded KRS-338H (Bottom) 1:1"),
    ("02_Hero_Dry.png",        "2. KRS-338H Real UE 5.8 D3D12 SM6 — Dry (1 DrawCall / 4K Streaming PBR)"),
    ("03_Hero_Wet085.png",     "3. KRS-338H Real UE 5.8 D3D12 SM6 — WeaponWetness=0.85 Live Rain Sheen"),
    ("04_Macro_Crown.png",     "4. Macro: Tapered Ballistic Crown, 6 Bleed Ports, Deep Bore & Laser Bays"),
    ("05_SVD_Full.png",        "5. Mounted on SK_SVD_ModularStock (0.00° Upright, Exact C++ Transform)"),
    ("06_SVD_CrownMacro.png",  "6. Macro SVD Crown: +1.35 mm Front-Sight Gap, Zero Clipping & QD Latch"),
    ("07_SVCH_Full.png",       "7. Mounted on SK_SVCH_RealFoldingSights (Exact C++ Bare-Crown Mount)"),
    ("08_SVCH_CrownMacro.png", "8. Macro SVCh Crown: Zero Air Gap, Titanium QD Ratchet & Heat Inconel Core"),
]


def load_font(sz):
    for p in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/arialbd.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def main():
    imgs = []
    for fn, title in PANELS:
        p = IN_DIR / fn
        assert p.exists(), f"Missing D3D12 capture: {p}"
        imgs.append((title, Image.open(p).convert("RGB")))

    PW, PH = 960, 570
    pad = 22
    hdr = 74
    lbl_h = 34
    cols, rows = 2, 4
    W = cols * PW + (cols + 1) * pad
    H = hdr + rows * (PH + lbl_h + pad) + pad

    board = Image.new("RGB", (W, H), (16, 20, 26))
    dr = ImageDraw.Draw(board)
    dr.text(
        (pad, 18),
        "FPSGAME | 大口径狙击消音器 (KRS-338H / SM_SniperHeavySuppressor) — UE 5.8 D3D12 SM6 Final QA",
        fill=(238, 232, 218), font=load_font(28),
    )
    ft_l = load_font(19)
    for idx, (title, im) in enumerate(imgs):
        r, c = divmod(idx, cols)
        x = pad + c * (PW + pad)
        y = hdr + r * (PH + lbl_h + pad)
        dr.text((x + 4, y + 4), title, fill=(214, 222, 232), font=ft_l)
        board.paste(im.resize((PW, PH), Image.Resampling.LANCZOS), (x, y + lbl_h))

    out_p = REV_DIR / "UE58_D3D12_SHS338_FinalQA.png"
    board.save(out_p)
    print(f"STITCHED_D3D12_QA -> {out_p}", flush=True)


if __name__ == "__main__":
    main()
