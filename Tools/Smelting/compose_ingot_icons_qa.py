"""Compose Before/After QA contact sheet for Unified Top-Down 2x1 Metal Ingot Inventory Icons."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

CONTENT_ICONS = Path(r"F:/FPSGAMEData/Content/ColdSteelData/Icons")
NEW_ICONS = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/IngotIcons20261220/Icons")
REVIEW_OUT = Path(r"F:/FPSGAMEData/ArtReviews/IngotIcons20261220/IngotIcons_Unified_QA.png")
ARTIFACT_OUT = Path(r"C:/Users/allan/.gemini/antigravity/brain/0ccd5dc9-d68d-4827-ab91-eab32fab6401/IngotIcons_Unified_QA.png")

# (id, label_cn, tier_tag, rarity_hex, old_rel_path, old_note, new_path)
ITEMS = [
    ("ironIngot", "T1 铁锭", "普通 +2%", "#9aa3b2",
     CONTENT_ICONS / "ironIngot.png", "旧软渲染 + 运行时3D双套", NEW_ICONS / "ironIngot.png"),
    ("copperIngot", "T2 铜锭", "优质 +4%", "#4cc47c",
     CONTENT_ICONS / "copperIngot.png", "旧软渲染 + 运行时3D双套", NEW_ICONS / "copperIngot.png"),
    ("silverIngot", "T3 银锭", "稀有 +6%", "#4da3ff",
     CONTENT_ICONS / "silverIngot.png", "旧白底破损 + 运行时3D双套", NEW_ICONS / "silverIngot.png"),
    ("platinumIngot", "T4 铂金锭", "史诗 +8%", "#b36bff",
     CONTENT_ICONS / "CraftingMaterialTiers20261026/platinumIngot.png", "旧低角灰白版 (待剔除)", NEW_ICONS / "platinumIngot.png"),
    ("goldIngot", "T5 金锭", "神话 +10%", "#ffae36",
     CONTENT_ICONS / "goldIngot.png", "旧软渲染 + 运行时3D双套", NEW_ICONS / "goldIngot.png"),
    ("magicCrystalIngot", "特例 魔晶锭", "史诗 基准", "#b36bff",
     CONTENT_ICONS / "magicCrystalIngot.png", "已认可俯视角基准 (保留)", CONTENT_ICONS / "magicCrystalIngot.png"),
    ("steelIngot", "兼容 钢锭", "隐藏兼容", "#7c8799",
     CONTENT_ICONS / "CraftingMaterialTiers20261026/steelIngot.png", "旧低角旧版 (待剔除)", NEW_ICONS / "steelIngot.png"),
]


def load_font(size: int):
    for p in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def hex_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def paste_fit(canvas: Image.Image, img_path: Path, box: tuple[int, int, int, int], pad: int = 8):
    if not img_path.exists():
        return
    im = Image.open(img_path).convert("RGBA")
    x0, y0, x1, y1 = box
    bw = max(1, (x1 - x0) - pad * 2)
    bh = max(1, (y1 - y0) - pad * 2)
    scale = min(bw / im.width, bh / im.height)
    nw = max(1, int(round(im.width * scale)))
    nh = max(1, int(round(im.height * scale)))
    im_r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    px = x0 + (x1 - x0 - nw) // 2
    py = y0 + (y1 - y0 - nh) // 2
    canvas.alpha_composite(im_r, (px, py))


def draw_checker(canvas: Image.Image, box: tuple[int, int, int, int], cell: int = 12):
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(canvas)
    c1 = (38, 42, 49, 255)
    c2 = (46, 51, 60, 255)
    for y in range(y0, y1, cell):
        for x in range(x0, x1, cell):
            col = c1 if ((x // cell) + (y // cell)) % 2 == 0 else c2
            draw.rectangle([x, y, min(x + cell, x1), min(y + cell, y1)], fill=col)


def main():
    f_title = load_font(28)
    f_sub = load_font(16)
    f_col = load_font(20)
    f_tag = load_font(15)
    f_small = load_font(13)
    f_row = load_font(19)

    n = len(ITEMS)
    left_label_w = 190
    col_w = 276
    col_gap = 14
    margin_x = 26
    W = margin_x * 2 + left_label_w + n * col_w + (n - 1) * col_gap

    header_h = 94
    col_head_h = 56
    row1_h = 178  # Old icons
    row2_h = 186  # New unified in 2x1 ColdSteel inventory slot
    row3_h = 192  # New unified large neutral showcase
    row_gap = 18
    footer_h = 34
    H = header_h + col_head_h + row1_h + row2_h + row3_h + row_gap * 2 + footer_h

    img = Image.new("RGBA", (W, H), (17, 20, 26, 255))
    draw = ImageDraw.Draw(img)

    # Header
    draw.rectangle([0, 0, W, header_h], fill=(22, 26, 34, 255))
    draw.line([(0, header_h - 1), (W, header_h - 1)], fill=(52, 60, 74, 255), width=2)
    draw.text((margin_x, 18), "FPSGAME 金属锭背包栏图标统一俯视角验收图 (2x1 / 768x384 / AgX)", font=f_title, fill=(242, 245, 250, 255))
    draw.text(
        (margin_x, 56),
        "基准对齐: magicCrystalIngot.png (azim=-68 deg, elev=32 deg, fill=0.89) | 彻底取消运行时 3D SceneCapture 双套切换 | 旧版不合格 PNG/UASSET 全部剔除入回收站",
        font=f_sub, fill=(166, 178, 198, 255),
    )

    y_col_head = header_h + 6
    y_r1 = y_col_head + col_head_h
    y_r2 = y_r1 + row1_h + row_gap
    y_r3 = y_r2 + row2_h + row_gap

    # Row labels
    row_specs = [
        (y_r1, row1_h, "BEFORE\n旧版现状", "双套冲突 / 低角度\n白底破损 / 不统一", (226, 108, 102, 255)),
        (y_r2, row2_h, "AFTER\n背包 2x1 实景", "深色背包格子\n稀有度描边 + 叠层数", (102, 212, 146, 255)),
        (y_r3, row3_h, "AFTER\n高清材质特写", "768x384 透明底\n俯视凹槽与金属光泽", (118, 184, 255, 255)),
    ]
    for ry, rh, title, desc, accent in row_specs:
        draw.rounded_rectangle([margin_x, ry, margin_x + left_label_w - 14, ry + rh], radius=10, fill=(25, 29, 38, 255), outline=(50, 58, 72, 255), width=1)
        draw.rectangle([margin_x, ry + 12, margin_x + 5, ry + rh - 12], fill=accent)
        draw.text((margin_x + 18, ry + 24), title, font=f_row, fill=accent)
        draw.text((margin_x + 18, ry + 92), desc, font=f_small, fill=(170, 180, 196, 255))

    for idx, (def_id, label_cn, tier_tag, rhex, old_p, old_note, new_p) in enumerate(ITEMS):
        x0 = margin_x + left_label_w + idx * (col_w + col_gap)
        x1 = x0 + col_w
        rcol = hex_rgb(rhex) + (255,)

        # Column header
        draw.rounded_rectangle([x0, y_col_head, x1, y_col_head + col_head_h - 8], radius=8, fill=(26, 31, 40, 255), outline=(48, 56, 70, 255))
        draw.text((x0 + 12, y_col_head + 6), label_cn, font=f_col, fill=(242, 246, 252, 255))
        draw.text((x0 + 12, y_col_head + 30), f"{def_id} · {tier_tag}", font=f_small, fill=rcol)

        # Row 1: BEFORE
        b1 = (x0, y_r1, x1, y_r1 + row1_h)
        draw.rounded_rectangle(b1, radius=10, fill=(28, 31, 38, 255), outline=(92, 54, 54, 255), width=1)
        slot1 = (x0 + 16, y_r1 + 14, x1 - 16, y_r1 + 136)
        draw.rounded_rectangle(slot1, radius=6, fill=(20, 23, 29, 255), outline=(66, 72, 84, 255), width=1)
        paste_fit(img, old_p, slot1, pad=6)
        draw.text((x0 + 14, y_r1 + 146), old_note, font=f_small, fill=(224, 146, 140, 255))

        # Row 2: AFTER in 2x1 ColdSteel inventory slot
        b2 = (x0, y_r2, x1, y_r2 + row2_h)
        draw.rounded_rectangle(b2, radius=10, fill=(22, 26, 33, 255), outline=(56, 74, 66, 255), width=1)
        # 2x1 slot: 244 x 122
        sx0, sy0 = x0 + 16, y_r2 + 22
        sx1, sy1 = sx0 + 244, sy0 + 122
        draw.rounded_rectangle((sx0, sy0, sx1, sy1), radius=6, fill=(28, 33, 42, 255), outline=rcol, width=2)
        # Subtle inner grid divider simulating 2x1 backpack cells
        mid_x = (sx0 + sx1) // 2
        draw.line([(mid_x, sy0 + 4), (mid_x, sy1 - 4)], fill=(42, 48, 60, 255), width=1)
        paste_fit(img, new_p, (sx0, sy0, sx1, sy1), pad=6)
        # Quantity pill
        draw.rounded_rectangle((sx1 - 44, sy1 - 24, sx1 - 6, sy1 - 5), radius=4, fill=(14, 17, 22, 210))
        draw.text((sx1 - 38, sy1 - 22), "x10", font=f_small, fill=(238, 242, 248, 255))
        # Caption
        tag_txt = "基准保留 (未修改)" if def_id == "magicCrystalIngot" else "统一俯视 768x384 PNG"
        draw.text((x0 + 14, y_r2 + 154), tag_txt, font=f_small, fill=(134, 224, 166, 255))

        # Row 3: AFTER Large showcase on neutral slate checker
        b3 = (x0, y_r3, x1, y_r3 + row3_h)
        draw.rounded_rectangle(b3, radius=10, fill=(32, 36, 44, 255), outline=(66, 78, 96, 255), width=1)
        chk = (x0 + 10, y_r3 + 12, x1 - 10, y_r3 + 150)
        draw_checker(img, chk, cell=12)
        paste_fit(img, new_p, chk, pad=4)
        # File size badge
        kb = (new_p.stat().st_size / 1024.0) if new_p.exists() else 0.0
        draw.text((x0 + 14, y_r3 + 160), f"{new_p.name} ({kb:.0f} KB)", font=f_small, fill=(182, 202, 228, 255))

    draw.text(
        (margin_x, H - 26),
        "Source: F:/FPSGAMEData/ArtProduction/SourceAssets/Items/IngotIcons20261220/UnifiedIngotIcons_Master.blend",
        font=f_small, fill=(122, 134, 152, 255),
    )

    REVIEW_OUT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT_OUT.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(REVIEW_OUT, optimize=True)
    img.convert("RGB").save(ARTIFACT_OUT, optimize=True)
    print(f"[QA-SHEET-OK] {REVIEW_OUT} ({W}x{H})", flush=True)


if __name__ == "__main__":
    main()
