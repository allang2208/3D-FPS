"""Compose Blender QA contact sheets & cold-steel riveted medallion icon for Wooden Buckler Serrated Bladed Rim (锯刃旋锋包边)."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerSerratedRim20261206")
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


def composite_medallion_icon(medallion: Image.Image, raw_rgba_path: Path, out_path: Path, scale_frac: float = 0.88):
    raw = Image.open(raw_rgba_path).convert("RGBA")
    bbox = raw.getbbox()
    if not bbox:
        raise RuntimeError(f"Empty transparent icon render: {raw_rgba_path}")
    cropped = raw.crop(bbox)
    cw, ch = cropped.size
    target_box = int(700 * scale_frac)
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
    shadow_layer = Image.new("RGBA", (nw, nh), (0, 0, 0, 200))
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
            ("asm_front.png", "1. 正面正视 (12片顺时针锯齿钢刃 + 12道鞍形铆固箍)"),
            ("asm_front_34.png", "2. 正面 3/4 视 (暗锻铁U型槽/鞍箍 + 亮磨钢双斜刃口)"),
            ("asm_rear_strap.png", "3. 背面装锻钢握把与腕带 (背面铆卡净空零穿插)"),
            ("asm_blade_closeup.png", "4. 锯刃与鞍形铆卡微距特写 (磨刃界线与锤纹细节)"),
            ("asm_mat_ironwood.png", "5. 材质联动：铁木镶嵌 + 锯刃旋锋包边 (无缝兼容)"),
            ("asm_mat_silver.png", "6. 材质联动：导魔银纹胡桃木 + 锯刃旋锋包边 (无缝兼容)"),
        ],
        cols=3,
        rows=2,
        out_path=REVIEW_DIR / "serrated_rim_assembled_6view_qa.png",
        title="木质小圆盾 · 盾牌包边槽 锯刃旋锋包边 (serrated_bladed_rim) 全装 6 视角验收",
    )

    compose_grid(
        [
            ("solo_front.png", "1. 单件正视 (12片均匀30°旋向锯刃与铆固箍)"),
            ("solo_34.png", "2. 单件 3/4 视 (双面开刃楔形截面对称收敛)"),
            ("solo_rear.png", "3. 单件背视 (12枚背面铆舌与净空包络)"),
            ("solo_blade_closeup.png", "4. 锯刃与鞍形铁箍微距 (暗锻铁根 + 垂直磨石纹亮刃)"),
        ],
        cols=2,
        rows=2,
        out_path=REVIEW_DIR / "serrated_rim_solo_4view_qa.png",
        title="SM_WoodenBuckler_Rim_Serrated 单件 4 视角质检 (水密 bnd=0 non_man=0)",
    )

    compose_grid(
        [
            ("cull_front.png", "1. 单面背面剔除测试 · 正面 (亮青底色零透洞)"),
            ("cull_front_34.png", "2. 单面背面剔除测试 · 正面 3/4 (零翻转面)"),
            ("cull_rear.png", "3. 单面背面剔除测试 · 背面 (零漏空零破洞)"),
            ("cull_rear_blade.png", "4. 单面背面剔除测试 · 背面锯刃与鞍箍特写 (接缝严密)"),
        ],
        cols=2,
        rows=2,
        out_path=REVIEW_DIR / "serrated_rim_single_sided_cull_qa.png",
        title="UE5 单面材质模拟质检 (Geometry.Backfacing -> Transparent · 亮青背景零穿帮)",
    )

    medallion = build_clean_cold_steel_medallion()
    ic_serrated = composite_medallion_icon(
        medallion,
        REVIEW_DIR / "icon_raw_rim_serrated.png",
        ICON_OUT_DIR / "ue_wooden_buckler_rim_serrated_bladed_rim.png",
        scale_frac=0.88,
    )

    ic_fac = Image.open(ICON_OUT_DIR / "ue_wooden_buckler_rim_false.png").convert("RGB")
    ic_notched = Image.open(ICON_OUT_DIR / "ue_wooden_buckler_rim_notched_lightweight_rim.png").convert("RGB")

    qa = Image.new("RGB", (1660, 610), (18, 20, 24))
    draw = ImageDraw.Draw(qa)
    draw.text((24, 14), "铁匠改造台 · 盾牌包边槽三款冷钢图标横向区分对比", fill=(235, 224, 196), font=get_font(24))
    for idx, (im, lbl, col) in enumerate([
        (ic_fac, "原装锻铁包边 (false)", (210, 214, 220)),
        (ic_notched, "凹槽轻量包边 (notched_lightweight_rim)", (155, 210, 245)),
        (ic_serrated.convert("RGB"), "锯刃旋锋包边 (serrated_bladed_rim)", (245, 195, 130)),
    ]):
        x = 30 + idx * 540
        qa.paste(im.resize((500, 500), Image.Resampling.LANCZOS), (x, 68))
        draw.text((x + 18, 574), lbl, fill=col, font=get_font(18))
    qa.save(REVIEW_DIR / "serrated_rim_icons_qa.png")
    print("COMPOSE_SERRATED_RIM_ALL_DONE")


if __name__ == "__main__":
    main()
