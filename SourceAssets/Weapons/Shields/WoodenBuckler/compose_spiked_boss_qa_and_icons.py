"""Compose Blender QA sheets & cold-steel riveted medallion attachment icons for Spiked Iron Boss."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerSpikedBoss20261206")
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
    f_title = get_font(26)
    f_lbl = get_font(20)
    draw.text((pad + 6, 12), title, fill=(235, 224, 196), font=f_title)

    for idx, (fname, label) in enumerate(tiles):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = header + pad + r * (th + pad)
        img = Image.open(REVIEW_DIR / fname).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        canvas.paste(img, (x, y))
        draw.rectangle((x, y, x + tw, y + 36), fill=(12, 14, 18))
        draw.text((x + 12, y + 6), label, fill=(228, 232, 238), font=f_lbl)
    canvas.save(out_path)
    print(f"SAVED_SHEET {out_path}")


def build_clean_cold_steel_medallion() -> Image.Image:
    """Extract the project's exact 1024x1024 cold-steel riveted medallion frame with a 100% clean dark slate disc."""
    donor = Image.open(MEDALLION_DONOR).convert("RGBA").resize((1024, 1024), Image.Resampling.LANCZOS)
    arr = np.asarray(donor, dtype=np.float32)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.hypot(xx - 511.5, yy - 511.5)

    # Sample strictly inside the clean top dark-slate region (zero silver ring, zero kukri blade):
    # y in [220..360], x in [335..690] (355 x 140 px pure dark scratched slate)
    patch = arr[220:360, 335:690, :3]  # (140, 355, 3)
    # Mirror-tile (palindrome) both axes so there are zero tiling seams anywhere inside the disc!
    tile_x = np.concatenate([patch, patch[:, ::-1, :]], axis=1)      # (140, 710, 3)
    tile_xy = np.concatenate([tile_x, tile_x[::-1, :, :]], axis=0)   # (280, 710, 3)
    tiled = np.tile(tile_xy, (4, 2, 1))[:h, :w, :]

    # Inner dark scratched slate disc extends out to r=382px (where the dark bevel meets the bright silver ring).
    # Blend smoothly across r=376..384 so both the kukri tip (left) and tang end (right) are 100% erased while preserving the silver ring!
    slate_weight = np.clip((390.0 - dist) / 6.0, 0.0, 1.0)[:, :, None]
    clean = arr.copy()
    clean[:, :, :3] = arr[:, :, :3] * (1.0 - slate_weight) + tiled * slate_weight

    # Subtle radial forge vignette inside inner disc (r < 380) so steel part pops crisply
    vig = np.clip((dist - 210.0) / 172.0, 0.0, 1.0)
    darken = 1.0 - 0.28 * (vig[:, :, None] ** 1.6) * slate_weight
    clean[:, :, :3] = clean[:, :, :3] * darken
    return Image.fromarray(np.clip(clean, 0, 255).astype(np.uint8), "RGBA")


def composite_medallion_icon(medallion: Image.Image, raw_rgba_path: Path, out_path: Path, scale_frac: float = 0.72):
    raw = Image.open(raw_rgba_path).convert("RGBA")
    bbox = raw.getbbox()
    if not bbox:
        raise RuntimeError(f"Empty transparent icon render: {raw_rgba_path}")
    cropped = raw.crop(bbox)
    cw, ch = cropped.size
    target_box = int(680 * scale_frac)  # inner circle diameter ~700px
    scale = min(target_box / max(1, cw), target_box / max(1, ch))
    nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
    part = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    # Subtle bright metallic punch so forged iron reads crisply at small 64px workbench card size
    p_arr = np.asarray(part, dtype=np.float32)
    p_arr[:, :, :3] = np.clip(p_arr[:, :, :3] * 1.18 + 6.0, 0, 255)
    part = Image.fromarray(p_arr.astype(np.uint8), "RGBA")

    canvas = medallion.copy()
    px = (1024 - nw) // 2
    py = (1024 - nh) // 2

    # Soft grounded drop shadow
    shadow = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    alpha = part.split()[3]
    shadow_layer = Image.new("RGBA", (nw, nh), (0, 0, 0, 185))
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
            ("_asm_front.png", "1. 正面 Front (尖刺锻铁盾芯)"),
            ("_asm_34.png", "2. 正面 3/4 视角 (铁匠台默认构图)"),
            ("_asm_side.png", "3. 侧面轮廓 (尖刺探出 +5.9 cm)"),
            ("_asm_back.png", "4. 背面握柄/腕带 (原装凹腔零穿透)"),
            ("_asm_closeup.png", "5. 盾芯近景 (八棱尖刺 · 锻钢箍颈 · 八铆钉)"),
            ("_asm_compare.png", "6. 对比：原装圆球盾芯(左) vs 尖刺盾芯(右)"),
        ],
        cols=3,
        rows=2,
        out_path=REVIEW_DIR / "spiked_boss_assembled_6view_qa.png",
        title="木质小圆盾 · 盾芯改造件 #1 尖刺锻铁盾芯 (spiked_iron_boss) 全装 6 视角验收",
    )

    compose_grid(
        [
            ("_solo_front.png", "1. 单独正视 (八棱放射结构 + 八铆钉)"),
            ("_solo_34.png", "2. 单独 3/4 视 (锥裙 · 八角箍 · 凹槽尖刺)"),
            ("_solo_side.png", "3. 单独侧视 (底座与尖刺比例)"),
            ("_solo_rear.png", "4. 单独背视 (背面护指凹腔完整闭合)"),
        ],
        cols=2,
        rows=2,
        out_path=REVIEW_DIR / "spiked_boss_solo_4view_qa.png",
        title="SM_WoodenBuckler_Boss_Spiked 单件 4 视角质检 (同源 M_WoodenBuckler 锻铁材质)",
    )

    medallion = build_clean_cold_steel_medallion()
    ic_spiked = composite_medallion_icon(
        medallion,
        REVIEW_DIR / "icon_raw_boss_spiked.png",
        ICON_OUT_DIR / "ue_wooden_buckler_boss_spiked_iron_boss.png",
        scale_frac=0.76,
    )
    ic_factory = composite_medallion_icon(
        medallion,
        REVIEW_DIR / "icon_raw_boss_factory.png",
        ICON_OUT_DIR / "ue_wooden_buckler_boss_false.png",
        scale_frac=0.72,
    )

    # Save 2-up icon QA preview
    qa = Image.new("RGB", (1100, 600), (18, 20, 24))
    draw = ImageDraw.Draw(qa)
    f = get_font(22)
    draw.text((24, 14), "铁匠改造台 · 盾芯槽冷钢图标验收", fill=(235, 224, 196), font=f)
    qa.paste(ic_factory.resize((500, 500), Image.Resampling.LANCZOS).convert("RGB"), (30, 70))
    qa.paste(ic_spiked.resize((500, 500), Image.Resampling.LANCZOS).convert("RGB"), (570, 70))
    draw.text((130, 574), "原装锻铁盾芯 (false)", fill=(210, 214, 220), font=get_font(18))
    draw.text((640, 574), "尖刺锻铁盾芯 (spiked_iron_boss)", fill=(240, 210, 145), font=get_font(18))
    qa.save(REVIEW_DIR / "spiked_boss_icons_qa.png")
    print("COMPOSE_ALL_DONE")


if __name__ == "__main__":
    main()
