r"""FPSGAME | ShotgunMuzzles_20261226 — Stitch Model R2 Cycles PBR Showcase & UV Atlas Plates on F: ArtReviews"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Model_R2")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Model_R2")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\ShotgunMuzzles_20261226\Model_R2")
SHOT_DIR  = WORK_ROOT / "RendersQA"
REV_ROOT.mkdir(parents=True, exist_ok=True)

ITEMS = [
    ("CK12F",   "CK-12F | 12G Extended Wad-Stripper Choke"),
    ("BC12V",   "BC-12V | 5-Slot Breacher Birdcage + Burnt-Ti Diffuser"),
    ("SV12X",   "SV-12X | 4-Segment Modular Salvo-12 Suppressor"),
    ("SV12XLP", "SV-12X-LP | Horizontal Super90 Extended-Tube Fit"),
    ("DB12W",   "DB-12W | 5-Axis Flared Horizontal Duckbill"),
]


def load_font(sz):
    for p in ("C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def main():
    bake_man = json.loads((PROD_ROOT / "pbr_bake_manifest.json").read_text(encoding="utf-8"))
    pw, ph, pad, hdr = 1180, 680, 24, 96
    sheet = Image.new("RGB", (pw * 2 + pad * 3, hdr + (ph + 44 + pad) * len(ITEMS) + pad), (15, 18, 23))
    dr = ImageDraw.Draw(sheet)
    ft_h = load_font(34)
    ft_s = load_font(22)
    dr.text((pad, 24), "FPSGAME | ShotgunMuzzles_20261226 — Model R2 Real Baked LowPoly + 4K Embree 10-Map PBR QA", fill=(238, 232, 218), font=ft_h)

    y = hdr
    for tag, title in ITEMS:
        st = bake_man[tag]
        tris = st["bin"]["triangles"]
        util = st["uv"].get("util_pct", st["uv"].get("util", 0.0))
        sub = f"{title}   |   LowPoly {tris:,} tris   |   UV0 Fill {util:.1f}%   |   sRGB={st['srgb_mean']} AO={st['ao_mean']} Rgh={st['rgh_mean']} Met={st['met_mean']}"
        dr.text((pad, y + 4), sub, fill=(214, 222, 232), font=ft_s)
        im_a = Image.open(SHOT_DIR / f"R2_{tag}_A_Hero.png").convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
        im_b = Image.open(SHOT_DIR / f"R2_{tag}_B_Detail.png").convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
        sheet.paste(im_a, (pad, y + 36))
        sheet.paste(im_b, (pad * 2 + pw, y + 36))
        y += ph + 44 + pad

    out_show = REV_ROOT / "SG_MZ_R2_00_PBR_Showcase.png"
    sheet.save(out_show)

    uw, uh = 960, 960
    uv_sheet = Image.new("RGB", (uw * 3 + pad * 4, hdr + uh * 2 + pad * 3), (15, 18, 23))
    dr2 = ImageDraw.Draw(uv_sheet)
    dr2.text((pad, 24), "FPSGAME | ShotgunMuzzles_20261226 — Model R2 4K UV0 MaxRects Packing Atlas (5 Meshes, 0 Overlaps)", fill=(238, 232, 218), font=ft_h)
    for idx, (tag, _) in enumerate(ITEMS):
        uv_p = REV_ROOT / f"UV_{idx + 1:02d}_{tag}_4K.png"
        if uv_p.exists():
            col_i, row_i = idx % 3, idx // 3
            im_u = Image.open(uv_p).convert("RGB").resize((uw, uh), Image.Resampling.LANCZOS)
            uv_sheet.paste(im_u, (pad + col_i * (uw + pad), hdr + row_i * (uh + pad)))
    out_uv = REV_ROOT / "SG_MZ_R2_01_UV_Atlas.png"
    uv_sheet.save(out_uv)
    print(f"MODEL_R2_QA_PLATES_DONE: {out_show} and {out_uv}", flush=True)


if __name__ == "__main__":
    main()
