"""Step 4b: Extract transparent A762 Amethyst receiver silhouette, composite native 1254x1254
Gunsmith FramedFirearms medallion icon, and compose D3D12 QA Contact Sheets."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

ROOT = Path(r"D:\FPS3D\FPSGAME")
RAW = ROOT / "Work/A762Amethyst_20261209/D3D12_QA"
REVIEWS = Path(r"F:\FPSGAMEData\ArtReviews\A762Amethyst_20261209")
REVIEWS.mkdir(parents=True, exist_ok=True)

CONCEPT_REF = Path(r"C:\Users\allan\.gemini\antigravity\brain\916c63e0-ff5d-437b-8118-2cf055618ac5\.user_uploaded\media_1796827663051_15146a5a.jpg")
ICON_BASE_DIR = ROOT / "Content/ColdSteelData/AttachmentIcons20260913"
ICON_FRAMED_DIR = ICON_BASE_DIR / "FramedFirearms"
TEMPLATE_FRAME = ICON_FRAMED_DIR / "ue_akm_receiver_iron_sturgeon_red_ridge.png"

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"


def load_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def fit_cover(im, w, h):
    return ImageOps.fit(im.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def draw_badge(draw, x, y, text, bg, fg=(255, 255, 255), font=None, pad_x=10, pad_y=5):
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.rounded_rectangle([x, y, x + tw + pad_x * 2, y + th + pad_y * 2], radius=5, fill=bg)
    draw.text((x + pad_x, y + pad_y - 1), text, fill=fg, font=font)


def build_medallion_icon():
    src = RAW / "12_am_receiver_chroma.png"
    if not src.exists():
        raise FileNotFoundError(f"Missing chroma icon render: {src}")
    im = Image.open(src).convert("RGBA")
    arr = np.array(im, dtype=np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]

    # Clean chroma-green key (porcelain white / violet / champagne gold / amethyst have zero green dominance!)
    green_excess = g - np.maximum(r, b)
    alpha = np.clip(1.0 - (green_excess - 22.0) / 30.0, 0.0, 1.0)
    alpha[-24:, :] = 0.0
    alpha[:20, :] = 0.0
    g_clean = np.where(green_excess > 8.0, np.minimum(g, np.maximum(r, b) + 4.0), g)
    rgba = Image.fromarray(np.stack([r, g_clean, b, alpha * 255.0], axis=-1).astype(np.uint8), "RGBA")

    ys, xs = np.nonzero(np.array(rgba)[..., 3] > 28)
    if len(xs) == 0:
        raise RuntimeError("Empty alpha mask on 12_am_receiver_chroma.png")
    pad = 12
    crop = rgba.crop((max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad),
                      min(rgba.width, int(xs.max()) + pad), min(rgba.height, int(ys.max()) + pad)))

    # Save raw transparent part icon (512x512)
    raw_canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    sc_r = min(470.0 / crop.width, 470.0 / crop.height)
    cw, ch = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
    raw_fit = crop.resize((cw, ch), Image.Resampling.LANCZOS)
    raw_canvas.paste(raw_fit, ((512 - cw) // 2, (512 - ch) // 2), raw_fit)
    raw_out = ICON_BASE_DIR / "ue_a762_receiver_a762_amethyst_energy_system.png"
    raw_canvas.save(raw_out)

    # Native 1254x1254 FramedFirearms medallion with dark royal-amethyst radial brushed plate!
    tpl = Image.open(TEMPLATE_FRAME).convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378

    plate = np.zeros((H, W, 4), dtype=np.float32)
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.35) * 2.5 + np.sin((xx - yy) * 0.12) * 1.5
    plate[..., 0] = np.clip(28.0 + (1.0 - t_rad ** 1.5) * 34.0 + diag, 12, 74)
    plate[..., 1] = np.clip(18.0 + (1.0 - t_rad ** 1.6) * 20.0 + diag, 8, 48)
    plate[..., 2] = np.clip(42.0 + (1.0 - t_rad ** 1.5) * 52.0 + diag, 18, 108)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_medallion = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_medallion, 0, 255).astype(np.uint8), "RGBA")

    target_w = int(inner_r * 1.82)
    sc_m = min(target_w / crop.width, (inner_r * 1.28) / crop.height)
    mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
    am_fit = crop.resize((mw, mh), Image.Resampling.LANCZOS).rotate(-4.0, resample=Image.Resampling.BICUBIC, expand=True)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = (W - am_fit.width) // 2
    py = (H - am_fit.height) // 2

    alpha_ch = am_fit.split()[3]
    aura = Image.new("RGBA", am_fit.size, (168, 85, 247, 130))
    aura.putalpha(alpha_ch.point(lambda v: int(v * 0.45)))
    aura = aura.filter(ImageFilter.GaussianBlur(radius=18))
    shadow = Image.new("RGBA", am_fit.size, (0, 0, 0, 210))
    shadow.putalpha(alpha_ch.point(lambda v: int(v * 0.72)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))

    layer.paste(aura, (px, py), aura)
    layer.paste(shadow, (px, py + 12), shadow)
    layer.paste(am_fit, (px, py), am_fit)

    la = np.array(layer, dtype=np.float32)
    la[..., 3] *= inside_mask[..., 0]
    layer_clipped = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")

    final_med = Image.alpha_composite(med_im, layer_clipped)
    framed_out = ICON_FRAMED_DIR / "ue_a762_receiver_a762_amethyst_energy_system.png"
    final_med.save(framed_out)
    final_med.save(REVIEWS / "ue_a762_receiver_a762_amethyst_energy_system.png")
    print(f"SAVED_MEDALLION_ICON: {framed_out} ({W}x{H}) & {raw_out}")
    return framed_out


def compose_grid(out_path, title, subtitle, panels, cols=2, cell_w=960, cell_h=540):
    rows = (len(panels) + cols - 1) // cols
    pad = 20
    hdr = 92
    W = cols * cell_w + (cols + 1) * pad
    H = hdr + rows * cell_h + (rows + 1) * pad
    canvas = Image.new("RGBA", (W, H), (14, 12, 22, 255))
    draw = ImageDraw.Draw(canvas, "RGBA")
    f_t = load_font(FONT_BOLD, 28)
    f_s = load_font(FONT_REG, 16)
    f_b = load_font(FONT_BOLD, 16)

    draw.rectangle([0, 0, W, hdr], fill=(22, 18, 34, 255))
    draw.rectangle([0, hdr - 3, W, hdr], fill=(168, 85, 247, 255))
    draw.text((26, 14), title, fill=(248, 244, 255), font=f_t)
    draw.text((26, 54), subtitle, fill=(192, 178, 214), font=f_s)

    for idx, (img_path, label, accent) in enumerate(panels):
        r = idx // cols
        c = idx % cols
        x = pad + c * (cell_w + pad)
        y = hdr + pad + r * (cell_h + pad)
        if Path(img_path).exists():
            src_im = Image.open(img_path)
            if src_im.mode == "RGBA" and "receiver" in Path(img_path).name.lower():
                bg = Image.new("RGBA", (cell_w, cell_h), (24, 20, 36, 255))
                fit = ImageOps.contain(src_im, (cell_w - 60, cell_h - 60), method=Image.Resampling.LANCZOS)
                bg.paste(fit, ((cell_w - fit.width) // 2, (cell_h - fit.height) // 2 + 8), fit)
                canvas.paste(bg.convert("RGB"), (x, y))
            else:
                canvas.paste(fit_cover(src_im, cell_w, cell_h), (x, y))
        else:
            draw.rectangle([x, y, x + cell_w, y + cell_h], fill=(30, 26, 42, 255))
        draw.rectangle([x, y, x + cell_w, y + cell_h], outline=accent, width=3)
        draw_badge(draw, x + 12, y + 12, label, (14, 11, 24, 232), fg=(248, 244, 255), font=f_b)

    canvas.convert("RGB").save(out_path, quality=94)
    print(f"SAVED_QA_SHEET: {out_path} ({W}x{H})")


def main():
    icon_p = build_medallion_icon()
    VIOLET = (168, 85, 247, 255)
    GOLD = (232, 190, 108, 255)
    GREEN = (52, 211, 153, 255)

    compose_grid(
        REVIEWS / "Sheet1_A762_Amethyst_Hero_Macros.png",
        "A762 传说级改造 V4.4 · 魔力紫水晶能量系统（UE 5.8 D3D12 实机验收 ①）",
        "高密五层多面体深皇家紫晶簇 + 提亮6P68暗紫阳极枪口 + 弹匣井紫晶导能环 + 双侧18K金拉机柄 + 全覆盖金网球拍 | 原厂槽2..5无损保留",
        [
            (RAW / "01_am_left_hero.png",           "01 左侧 3/4 主视图 · V4.4 瓷白暗紫枪机/护木/提亮6P68紫金枪口 × 原厂握把/托/弹匣", VIOLET),
            (RAW / "02_am_right_full.png",          "02 右侧全枪 · 45°斜切抛壳窗 + 沟槽钛紫枪机框 + 对称双侧18K金拉机柄", VIOLET),
            (RAW / "03_am_rear_1p_macro.png",       "03 机匣核心微距 · 高密切面深皇家紫晶核 + 18K金拉机柄 + 全覆盖双层金网球拍", GOLD),
            (RAW / "04_am_front_crystal_macro.png", "04 护木与枪口微距 · 高密多阶紫晶簇 + 提亮6P68准星导气座/金导气塞/5槽制退器", GOLD),
        ],
        cols=2, cell_w=960, cell_h=540,
    )

    compose_grid(
        REVIEWS / "Sheet2_A762_Amethyst_VFX_1P_ADS.png",
        "A762 魔力紫水晶能量系统（UE 5.8 D3D12 实机验收 ②：1P/ADS/过载/换弹传导/枪口焰/夜曝光）",
        "1P 持枪无穿模 | 机瞄 Z=11.104 cm 零遮挡 | 过载紫白电弧 + 上散热孔紫雾 | 换弹香槟金弹匣井流光传导 | 棱角紫金枪口能量焰 | 夜间防过曝",
        [
            (RAW / "05_am_1p_bare_arms.png",       "05 1P 裸手腰射 · 持枪贴合与可读性校验", VIOLET),
            (RAW / "06_am_1p_ads_irons.png",       "06 1P 机瞄 ADS (Z=11.104 cm) · 零遮挡通透准星", GREEN),
            (RAW / "07_am_overload_full.png",      "07 过载共振 (Overload=1.0) · 锐利紫白内部裂隙电弧 + 贴孔细缕冷紫雾（零发粉）", VIOLET),
            (RAW / "08_am_reload_conduction.png",  "08 换弹传导脉冲 · 弹匣井紫晶导能环点亮 + 聚焦紫电细流沿香槟金包边向上传导", GOLD),
            (RAW / "09_am_muzzle_flash.png",       "09 写实多层碎晶枪口焰 · 5槽制退器喷射焰 + 炽金内核 + 悬空棱晶火星", GOLD),
            (RAW / "10_am_night_exposure.png",     "10 暗场/夜间低曝光 · EyeAdaptationInverse 抑制晶簇过曝白死", GREEN),
        ],
        cols=2, cell_w=960, cell_h=540,
    )

    if CONCEPT_REF.exists():
        compose_grid(
            REVIEWS / "Sheet3_Amethyst_Concept_vs_D3D12_Compare.png",
            "A762 魔力紫水晶能量系统 · 概念图 vs UE 5.8 D3D12 同角度实机还原对照",
            "瓷白陶瓷外甲比例 / 暗紫阳极骨架 / 香槟金传导硬件 / 半透紫晶斜筋弹匣 / 护木与机匣紫晶簇 1:1 实机对照",
            [
                (CONCEPT_REF,                 "参考目标 · 审定魔力紫水晶能量系统概念图", GOLD),
                (RAW / "01_am_left_hero.png", "UE 5.8 D3D12 实机还原 · A762 平台全装配实拍", VIOLET),
            ],
            cols=2, cell_w=960, cell_h=580,
        )

    compose_grid(
        REVIEWS / "Sheet4_Amethyst_Seams_Loadout_Icon.png",
        "A762 魔力紫水晶能量系统 V4.4 · 衔接微距 / 全配件兼容 / 传说改枪台徽章图标",
        "香槟金弹匣井 + 紫晶导能环无缝对接原厂弹匣 | Y=+11.4 cm 纯平尾部直连原厂托与握把 | 全配件零穿模零悬空金环 | 1254×1254 V4.4 传说图标",
        [
            (RAW / "13_am_seam_magwell_gold.png", "13 弹匣井与紫晶导能环微距 · 香槟金包边 + 内口紫晶导能环无缝对接原厂弹匣", GOLD),
            (RAW / "14_am_seam_grip_stock.png",   "14 后握把与纯平尾板衔接微距 · Y=+11.4cm 平尾直连原厂托与握把", VIOLET),
            (RAW / "11_am_full_loadout.png",      "11 全套配件兼容校验 · 红点 + 消音器(槽6干净隐藏) + 弹鼓 + 前握把 + 折叠机瞄", GREEN),
            (icon_p,                              "12 改枪台传说配件图标 · 1254×1254 FramedFirearms V4.4 紫金徽章", GOLD),
        ],
        cols=2, cell_w=960, cell_h=540,
    )
    print("A762_AMETHYST_COMPOSE_ALL_DONE=1")


if __name__ == "__main__":
    main()
