"""Compose Blender QA sheets & cold-steel riveted medallion icons for Lightweight Wrapped Grip."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerLightweightGrip20261206")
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


def composite_medallion_icon(medallion: Image.Image, raw_rgba_path: Path, out_path: Path, scale_frac: float = 0.78):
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
    p_arr[:, :, :3] = np.clip(p_arr[:, :, :3] * 1.26 + 8.0, 0, 255)
    part = Image.fromarray(p_arr.astype(np.uint8), "RGBA")

    canvas = medallion.copy()
    px = (1024 - nw) // 2
    py = (1024 - nh) // 2

    shadow = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    alpha = part.split()[3]
    shadow_layer = Image.new("RGBA", (nw, nh), (0, 0, 0, 195))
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
            ("_asm_back.png", "1. 背面正视 (去除小臂腕带 · 轻量化中握铁杆)"),
            ("_asm_back34.png", "2. 背面 3/4 视 (圆弧舌形座紧贴橡木背板 + 单铆钉)"),
            ("_asm_side.png", "3. 侧面轮廓 (中轴 X=-0.35cm 对齐原手部握点)"),
            ("_asm_closeup_back.png", "4. 握把特写 (螺旋斜缠深棕牛皮 + 上下裸露锻铁颈)"),
            ("_asm_front_lattice.png", "5. 搭配镂空网格盾芯透视 (正视清晰透见缠皮铁杆)"),
            ("_asm_compare.png", "6. 对比：左-原装腕带握把 / 右-轻型缠皮铁杆握把"),
        ],
        cols=3,
        rows=2,
        out_path=REVIEW_DIR / "lightweight_grip_assembled_6view_qa.png",
        title="木质小圆盾 · 绑带护手槽 #1 轻型缠皮铁杆握把 (lightweight_wrapped_grip) 全装 6 视角验收",
    )

    compose_grid(
        [
            ("_solo_back.png", "1. 单件背视 (对称圆弧舌形座 + 单穹顶铆钉)"),
            ("_solo_34.png", "2. 单件 3/4 视 (S形锻铁曲颈 + 螺旋缠皮立体层叠)"),
            ("_solo_side.png", "3. 单件侧视 (无腕带束缚 · 低风阻快举构型)"),
            ("_solo_closeup.png", "4. 缠皮与舌座近景 (牛皮斜缠压痕 + 裸铁颈过渡)"),
        ],
        cols=2,
        rows=2,
        out_path=REVIEW_DIR / "lightweight_grip_solo_4view_qa.png",
        title="SM_WoodenBuckler_GripStrap_Lightweight 单件 4 视角质检 (锻铁 + 熟牛皮双材质槽)",
    )

    medallion = build_clean_cold_steel_medallion()
    ic_fac = composite_medallion_icon(
        medallion,
        REVIEW_DIR / "icon_raw_grip_factory.png",
        ICON_OUT_DIR / "ue_wooden_buckler_grip_strap_false.png",
        scale_frac=0.78,
    )
    ic_lw = composite_medallion_icon(
        medallion,
        REVIEW_DIR / "icon_raw_grip_lightweight.png",
        ICON_OUT_DIR / "ue_wooden_buckler_grip_strap_lightweight_wrapped_grip.png",
        scale_frac=0.80,
    )

    qa = Image.new("RGB", (1120, 610), (18, 20, 24))
    draw = ImageDraw.Draw(qa)
    draw.text((24, 14), "铁匠改造台 · 绑带护手槽冷钢图标横向对比验收", fill=(235, 224, 196), font=get_font(24))
    for idx, (im, lbl, col) in enumerate([
        (ic_fac.convert("RGB"), "原装握把与小臂腕带 (false)", (210, 214, 220)),
        (ic_lw.convert("RGB"), "轻型缠皮铁杆握把 (lightweight_wrapped_grip)", (175, 235, 185)),
    ]):
        x = 34 + idx * 540
        qa.paste(im.resize((500, 500), Image.Resampling.LANCZOS), (x, 68))
        draw.text((x + 30, 574), lbl, fill=col, font=get_font(18))
    qa.save(REVIEW_DIR / "lightweight_grip_icons_qa.png")
    print("COMPOSE_LIGHTWEIGHT_GRIP_ALL_DONE")


if __name__ == "__main__":
    main()
