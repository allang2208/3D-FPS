"""Compose Blender QA sheets & cold-steel riveted medallion icon for Openwork Lattice Boss."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerLatticeBoss20261206")
ICON_OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913")
MEDALLION_DONOR = ICON_OUT_DIR / "ue_kukri_blade_1_false.png"


def get_font(size: int = 24):
    for p in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\segoeui.ttf",
    ):
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def compose_grid(tiles: list, cols: int, rows: int, out_path: Path, title: str):
    tw, th = 640, 640
    header = 54
    pad = 12
    canvas = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad + header), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad + 6, 12), title, fill=(235, 224, 196), font=get_font(26))

    for idx, (fname, label) in enumerate(tiles):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = header + pad + r * (th + pad)
        img = Image.open(REVIEW_DIR / fname).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        canvas.paste(img, (x, y))
        draw.rectangle((x, y, x + tw, y + 36), fill=(12, 14, 18))
        draw.text((x + 12, y + 6), label, fill=(228, 232, 238), font=get_font(20))
    canvas.save(out_path)
    print(f"SAVED_SHEET {out_path}")


def build_clean_cold_steel_medallion() -> Image.Image:
    donor = Image.open(MEDALLION_DONOR).convert("RGBA").resize((1024, 1024), Image.Resampling.LANCZOS)
    arr = np.asarray(donor, dtype=np.float32)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.hypot(xx - 511.5, yy - 511.5)

    patch = arr[220:360, 335:690, :3]
    tile_x = np.concatenate([patch, patch[:, ::-1, :]], axis=1)
    tile_xy = np.concatenate([tile_x, tile_x[::-1, :, :]], axis=0)
    tiled = np.tile(tile_xy, (4, 2, 1))[:h, :w, :]

    slate_weight = np.clip((390.0 - dist) / 6.0, 0.0, 1.0)[:, :, None]
    clean = arr.copy()
    clean[:, :, :3] = arr[:, :, :3] * (1.0 - slate_weight) + tiled * slate_weight

    vig = np.clip((dist - 210.0) / 172.0, 0.0, 1.0)
    darken = 1.0 - 0.28 * (vig[:, :, None] ** 1.6) * slate_weight
    clean[:, :, :3] = clean[:, :, :3] * darken
    return Image.fromarray(np.clip(clean, 0, 255).astype(np.uint8), "RGBA")


def composite_medallion_icon(medallion: Image.Image, raw_rgba_path: Path, out_path: Path, scale_frac: float = 0.74):
    raw = Image.open(raw_rgba_path).convert("RGBA")
    bbox = raw.getbbox()
    if not bbox:
        raise RuntimeError(f"Empty transparent icon render: {raw_rgba_path}")
    cropped = raw.crop(bbox)
    cw, ch = cropped.size
    target_box = int(680 * scale_frac)
    scale = min(target_box / max(1, cw), target_box / max(1, ch))
    nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
    part = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    p_arr = np.asarray(part, dtype=np.float32)
    p_arr[:, :, :3] = np.clip(p_arr[:, :, :3] * 1.24 + 8.0, 0, 255)
    part = Image.fromarray(p_arr.astype(np.uint8), "RGBA")

    canvas = medallion.copy()
    px = (1024 - nw) // 2
    py = (1024 - nh) // 2

    shadow = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    alpha = part.split()[3]
    shadow_layer = Image.new("RGBA", (nw, nh), (0, 0, 0, 190))
    shadow.paste(shadow_layer, (px + 10, py + 14), alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(part, (px, py))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"SAVED_ICON {out_path} ({nw}x{nh})")
    return canvas


def main():
    compose_grid(
        [
            ("_asm_front.png", "1. 正面 Front (镂空网格透见皮裹握柄)"),
            ("_asm_34.png", "2. 正面 3/4 视角 (拱形锻铁笼罩)"),
            ("_asm_side.png", "3. 侧面轮廓 (拱顶 X=13.6cm · 护指空间充足)"),
            ("_asm_back.png", "4. 背面握柄/腕带 (透空网笼无遮挡零穿插)"),
            ("_asm_closeup.png", "5. 盾芯近景 (锻铁纵横交错条带 + 节点铆钉)"),
            ("_asm_compare.png", "6. 四款对比：原装 / 尖刺 / 平面 / 镂空网格"),
        ],
        cols=3,
        rows=2,
        out_path=REVIEW_DIR / "lattice_boss_assembled_6view_qa.png",
        title="木质小圆盾 · 盾芯改造件 #3 镂空网格盾芯 (openwork_lattice_boss) 全装 6 视角验收",
    )

    compose_grid(
        [
            ("_solo_front.png", "1. 单独正视 (真穿透镂空网格 + 交点铆钉)"),
            ("_solo_34.png", "2. 单独 3/4 视 (拱形锻铁条带与八铆钉底盘)"),
            ("_solo_side.png", "3. 单独侧视 (拱顶弧度与套筒比例)"),
            ("_solo_rear.png", "4. 单独背视 (背面直通透视镂空内壁)"),
        ],
        cols=2,
        rows=2,
        out_path=REVIEW_DIR / "lattice_boss_solo_4view_qa.png",
        title="SM_WoodenBuckler_Boss_Lattice 单件 4 视角质检 (同源 M_WoodenBuckler 锻铁材质)",
    )

    medallion = build_clean_cold_steel_medallion()
    ic_lattice = composite_medallion_icon(
        medallion,
        REVIEW_DIR / "icon_raw_boss_lattice.png",
        ICON_OUT_DIR / "ue_wooden_buckler_boss_openwork_lattice_boss.png",
        scale_frac=0.74,
    )

    # 4-up Boss Slot Icon Lineup QA: Factory / Spiked / Flat / Lattice
    ic_factory = Image.open(ICON_OUT_DIR / "ue_wooden_buckler_boss_false.png").convert("RGB")
    ic_spiked = Image.open(ICON_OUT_DIR / "ue_wooden_buckler_boss_spiked_iron_boss.png").convert("RGB")
    ic_flat = Image.open(ICON_OUT_DIR / "ue_wooden_buckler_boss_lightweight_flat_boss.png").convert("RGB")

    qa = Image.new("RGB", (2150, 610), (18, 20, 24))
    draw = ImageDraw.Draw(qa)
    draw.text((24, 14), "铁匠改造台 · 盾芯槽四款冷钢图标横向对比验收", fill=(235, 224, 196), font=get_font(24))
    items = [
        (ic_factory, "原装锻铁盾芯 (false)", (210, 214, 220)),
        (ic_spiked, "尖刺锻铁盾芯 (spiked_iron_boss)", (240, 210, 145)),
        (ic_flat, "轻量化平面盾芯 (lightweight_flat_boss)", (165, 225, 240)),
        (ic_lattice.convert("RGB"), "镂空网格盾芯 (openwork_lattice_boss)", (175, 235, 185)),
    ]
    for idx, (im, lbl, col) in enumerate(items):
        x = 30 + idx * 530
        qa.paste(im.resize((500, 500), Image.Resampling.LANCZOS), (x, 68))
        draw.text((x + 35, 574), lbl, fill=col, font=get_font(18))
    qa.save(REVIEW_DIR / "lattice_boss_icons_qa.png")
    print("COMPOSE_LATTICE_ALL_DONE")


if __name__ == "__main__":
    main()
