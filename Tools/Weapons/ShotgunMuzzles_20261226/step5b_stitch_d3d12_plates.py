r"""FPSGAME | ShotgunMuzzles_20261226 — Step 5b: Stitch 16 Real UE 5.8 D3D12 Captures into 3 Labeled QA Plates on F: ArtReviews"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

IN_DIR  = Path(r"D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\LiveD3D12")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\ShotgunMuzzles_20261226\Game_R3_D3D12")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_font(sz):
    for p in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/arialbd.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def make_grid(out_name, title, cards, cols=3, cw=880, ch=528):
    rows = (len(cards) + cols - 1) // cols
    pad, hdr, lbl_h = 20, 74, 34
    sheet = Image.new("RGB", (cols * cw + (cols + 1) * pad, hdr + rows * (ch + lbl_h + pad) + pad), (15, 18, 24))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 18), title, fill=(238, 232, 218), font=load_font(30))
    fl = load_font(20)
    for idx, (fn, label) in enumerate(cards):
        c, r = idx % cols, idx // cols
        x = pad + c * (cw + pad)
        y = hdr + r * (ch + lbl_h + pad)
        dr.text((x + 4, y + 4), label, fill=(214, 224, 236), font=fl)
        im = Image.open(IN_DIR / fn).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y + lbl_h))
    out_p = OUT_DIR / out_name
    sheet.save(out_p)
    print(f"STITCHED_D3D12_PLATE: {out_p}", flush=True)


def main():
    make_grid(
        "SG_MZ_R3_01_Standalone_4K_Wetness.png",
        "UE 5.8 D3D12 SM6 | Standalone 4K Streaming PBR Macros (5 Meshes, 1 Draw Call) + Live WeaponWetness=0.85",
        [
            ("D01_CK12F_Dry.png",   "SM_CK12F_Choke (Dry · 4K PBR · 4-LOD)"),
            ("D02_BC12V_Dry.png",   "SM_BC12V_Birdcage (Dry · Burnt-Ti Diffuser)"),
            ("D03_SV12X_Dry.png",   "SM_SV12X_Suppressor (Dry · Modular Salvo-12)"),
            ("D04_SV12XLP_Dry.png", "SM_SV12XLP_Suppressor (Dry · Extended-Tube Fit)"),
            ("D05_DB12W_Dry.png",   "SM_DB12W_Duckbill (Dry · Internal Splitters)"),
            ("D06_CK12F_Wet85.png", "SM_CK12F_Choke (LIVE WeaponWetness = 0.85 Rain!)"),
        ],
        cols=3,
    )
    make_grid(
        "SG_MZ_R3_02_Super90_Factory_And_ExtTube.png",
        "UE 5.8 D3D12 SM6 | M4 Super90 (Factory & Extended-Tube) x All 4 Upgraded Muzzles (+0.38 mm Clearance)",
        [
            ("D07_S90_Fac_CK12F.png",   "Super90 Factory + CK-12F Choke"),
            ("D08_S90_Ext_CK12F.png",   "Super90 ExtendedTube + CK-12F (Zero Clipping!)"),
            ("D09_S90_Ext_BC12V.png",   "Super90 ExtendedTube + BC-12V Birdcage (Fixed!)"),
            ("D10_S90_Fac_SV12X.png",   "Super90 Factory + SV-12X Salvo-12 Suppressor"),
            ("D11_S90_Ext_SV12XLP.png", "Super90 ExtendedTube + SV-12X-LP Tube-Fit"),
            ("D12_S90_Ext_DB12W.png",   "Super90 ExtendedTube + DB-12W Duckbill (Fixed!)"),
        ],
        cols=3,
    )
    make_grid(
        "SG_MZ_R3_03_Saiga12K_All4_Muzzles.png",
        "UE 5.8 D3D12 SM6 | Saiga-12K x All 4 Upgraded Shotgun Muzzles (Barrel-Junction Verification)",
        [
            ("D13_S12K_CK12F.png", "Saiga-12K + CK-12F Choke"),
            ("D14_S12K_BC12V.png", "Saiga-12K + BC-12V Birdcage"),
            ("D15_S12K_SV12X.png", "Saiga-12K + SV-12X Modular Suppressor"),
            ("D16_S12K_DB12W.png", "Saiga-12K + DB-12W Flared Duckbill"),
        ],
        cols=2, cw=1040, ch=624,
    )


if __name__ == "__main__":
    main()
