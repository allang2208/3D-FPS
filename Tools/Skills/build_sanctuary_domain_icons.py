"""Build Cold Steel framed main & specialization icons for sanctuaryDomain (圣辉领域)."""
from pathlib import Path
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PROJECT = Path("D:/FPS3D/FPSGAME")
BRAIN = Path("C:/Users/allan/.gemini/antigravity/brain/1128040f-2a0b-4a23-9a85-984dc00d2b90")

MAIN_SRC = BRAIN / "sanctuary_domain_icon_v2_1796435841470.jpg"
SHEET_A = BRAIN / "paladin_skill_spec_icons_grid_1796435829392.jpg"
SHEET_B = BRAIN / "sanctuary_spec_icons_2x2_1796435829570.jpg"

REF_MAIN = PROJECT / "Content/ColdSteelData/Skills/holy_light_cold_steel.png"
REF_SPEC_STD = PROJECT / "Content/ColdSteelData/Skills/Specs/holy_light_radiant_mend.png"
REF_SPEC_CORE = PROJECT / "Content/ColdSteelData/Skills/Specs/holy_light_martyr_aegis_core.png"

OUT_MAIN = PROJECT / "Content/ColdSteelData/Skills/sanctuary_domain_cold_steel.png"
OUT_SPECS = PROJECT / "Content/ColdSteelData/Skills/Specs"
ARCHIVE_SRC = Path("F:/FPSGAMEData/ArtProduction/SanctuaryDomain20261205/Sources")
QA_SHEET = Path("F:/FPSGAMEData/ArtReviews/SanctuaryDomain20261205/sanctuary_domain_icons_qa.png")


def rounded_rect_mask(size: int, inset: int, radius: int, feather: float = 1.5) -> Image.Image:
    ss = 4
    w = size * ss
    m = Image.new("L", (w, w), 0)
    d = ImageDraw.Draw(m)
    x0 = inset * ss
    x1 = w - inset * ss - 1
    d.rounded_rectangle([x0, x0, x1, x1], radius=radius * ss, fill=255)
    m = m.resize((size, size), Image.Resampling.LANCZOS)
    if feather > 0:
        m = m.filter(ImageFilter.GaussianBlur(feather))
    return m


def composite_with_cold_steel_frame(art: Image.Image, ref_path: Path, inner_inset_ratio: float, inner_radius_ratio: float, art_crop_margin: float = 0.0) -> Image.Image:
    ref = Image.open(ref_path).convert("RGBA")
    size = ref.size[0]
    w, h = art.size
    if art_crop_margin > 0:
        mx = int(round(w * art_crop_margin))
        my = int(round(h * art_crop_margin))
        art = art.crop((mx, my, w - mx, h - my))
    inner_inset = int(round(size * inner_inset_ratio))
    inner_radius = int(round(size * inner_radius_ratio))
    inner_w = size - inner_inset * 2
    art_resized = art.convert("RGBA").resize((inner_w, inner_w), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(art_resized, (inner_inset, inner_inset))

    # Build smooth mask: 255 inside interior art window, 0 outside where Cold Steel metallic bevel frame lives
    inner_mask = rounded_rect_mask(size, inset=inner_inset + max(1, size // 128), radius=max(4, inner_radius - max(1, size // 128)), feather=max(0.8, size / 512.0))
    canvas_arr = np.array(canvas, dtype=np.float32)
    ref_arr = np.array(ref, dtype=np.float32)
    m = (np.array(inner_mask, dtype=np.float32) / 255.0)[..., None]

    # Blend RGB from new art inside inner_mask, authentic Cold Steel frame outside; keep exact ref alpha
    out_rgb = canvas_arr[..., :3] * m + ref_arr[..., :3] * (1.0 - m)
    out = np.concatenate([np.clip(out_rgb, 0, 255), ref_arr[..., 3:4]], axis=-1).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def slice_quad(sheet: Image.Image, col: int, row: int, trim_ratio: float = 0.03) -> Image.Image:
    w, h = sheet.size
    hw, hh = w // 2, h // 2
    x0, y0 = col * hw, row * hh
    x1, y1 = x0 + hw, y0 + hh
    mx = int(round(hw * trim_ratio))
    my = int(round(hh * trim_ratio))
    return sheet.crop((x0 + mx, y0 + my, x1 - mx, y1 - my))


def main():
    ARCHIVE_SRC.mkdir(parents=True, exist_ok=True)
    QA_SHEET.parent.mkdir(parents=True, exist_ok=True)
    OUT_SPECS.mkdir(parents=True, exist_ok=True)

    for src in (MAIN_SRC, SHEET_A, SHEET_B):
        shutil.copy2(src, ARCHIVE_SRC / src.name)

    # 1. Main icon (1254x1254 matching holy_light_cold_steel.png)
    main_art = Image.open(MAIN_SRC).convert("RGB")
    # Crop inside the AI-generated thin square border (~5.5% margin) so it sits cleanly inside the Cold Steel rounded frame
    main_icon = composite_with_cold_steel_frame(
        main_art,
        REF_MAIN,
        inner_inset_ratio=0.078,
        inner_radius_ratio=0.115,
        art_crop_margin=0.055,
    )
    main_icon.save(OUT_MAIN, "PNG")
    print(f"Wrote {OUT_MAIN} {main_icon.size}")

    # 2. 8 Specialization icons (256x256 matching holy_light_*.png)
    sheet_a = Image.open(SHEET_A).convert("RGB")
    sheet_b = Image.open(SHEET_B).convert("RGB")

    specs = [
        ("sanctuary_domain_mend.png", slice_quad(sheet_a, 0, 0, 0.025), REF_SPEC_STD),
        ("sanctuary_domain_purify.png", slice_quad(sheet_a, 1, 0, 0.025), REF_SPEC_STD),
        ("sanctuary_domain_ground.png", slice_quad(sheet_a, 0, 1, 0.025), REF_SPEC_STD),
        ("sanctuary_domain_pulse.png", slice_quad(sheet_a, 1, 1, 0.025), REF_SPEC_STD),
        ("sanctuary_domain_extend.png", slice_quad(sheet_b, 0, 0, 0.025), REF_SPEC_STD),
        ("sanctuary_domain_reflux.png", slice_quad(sheet_b, 1, 0, 0.025), REF_SPEC_STD),
        ("sanctuary_domain_citadel_core.png", slice_quad(sheet_b, 0, 1, 0.025), REF_SPEC_CORE),
        ("sanctuary_domain_blazing_core.png", slice_quad(sheet_b, 1, 1, 0.025), REF_SPEC_CORE),
    ]

    qa_tiles = [("MAIN", main_icon.resize((256, 256), Image.Resampling.LANCZOS))]
    for filename, cell, ref_path in specs:
        out_img = composite_with_cold_steel_frame(
            cell,
            ref_path,
            inner_inset_ratio=0.086,
            inner_radius_ratio=0.115,
            art_crop_margin=0.0,
        )
        out_path = OUT_SPECS / filename
        out_img.save(out_path, "PNG")
        qa_tiles.append((filename.replace("sanctuary_domain_", "").replace(".png", ""), out_img))
        print(f"Wrote {out_path} {out_img.size}")

    # 3. Render 3x3 QA contact sheet
    pad = 24
    tile = 256
    label_h = 28
    cols, rows = 3, 3
    W = pad + cols * (tile + pad)
    H = pad + rows * (tile + label_h + pad)
    sheet = Image.new("RGBA", (W, H), (22, 24, 28, 255))
    draw = ImageDraw.Draw(sheet)
    for idx, (label, img) in enumerate(qa_tiles):
        r, c = divmod(idx, cols)
        x = pad + c * (tile + pad)
        y = pad + r * (tile + label_h + pad)
        sheet.alpha_composite(img, (x, y))
        draw.text((x + 6, y + tile + 6), label, fill=(230, 215, 175, 255))
    sheet.convert("RGB").save(QA_SHEET, "PNG")
    print(f"Wrote QA sheet {QA_SHEET}")


if __name__ == "__main__":
    main()
