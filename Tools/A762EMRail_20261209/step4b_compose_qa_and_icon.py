"""Step 4b: Extract transparent A762 EM-Rail receiver silhouette, composite native 1254x1254
Gunsmith FramedFirearms medallion icon, and compose D3D12 QA Contact Sheets."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

ROOT = Path(r"D:\FPS3D\FPSGAME")
RAW = ROOT / "Work/A762EMRail_20261209/D3D12_QA"
REVIEWS = Path(r"F:\FPSGAMEData\ArtReviews\A762EMRail_20261209")
REVIEWS.mkdir(parents=True, exist_ok=True)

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
    src = RAW / "10_em_receiver_chroma.png"
    if not src.exists():
        raise FileNotFoundError(f"Missing chroma icon render: {src}")
    im = Image.open(src).convert("RGBA")
    arr = np.array(im, dtype=np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]

    # Careful chroma key that preserves electric cyan glow (high G AND high B) while removing pure chroma green (high G, low R & B)!
    # Pure chroma green has g >> max(r, b); electric cyan has b >= g * 0.75!
    green_excess = g - np.maximum(r, b)
    alpha = np.clip(1.0 - (green_excess - 26.0) / 34.0, 0.0, 1.0)
    alpha[-32:, :] = 0.0
    alpha[:20, :] = 0.0
    # Gentle edge despill only where green dominates both red and blue
    g_clean = np.where((green_excess > 12.0) & (b < g * 0.72), np.minimum(g, np.maximum(r, b) + 6.0), g)
    rgba = Image.fromarray(np.stack([r, g_clean, b, alpha * 255.0], axis=-1).astype(np.uint8), "RGBA")

    ys, xs = np.nonzero(np.array(rgba)[..., 3] > 28)
    if len(xs) == 0:
        raise RuntimeError("Empty alpha mask on 10_em_receiver_chroma.png")
    pad = 12
    crop = rgba.crop((max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad),
                      min(rgba.width, int(xs.max()) + pad), min(rgba.height, int(ys.max()) + pad)))

    # Save raw transparent part icon (512x512)
    raw_canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    sc_r = min(470.0 / crop.width, 470.0 / crop.height)
    cw, ch = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
    raw_fit = crop.resize((cw, ch), Image.Resampling.LANCZOS)
    raw_canvas.paste(raw_fit, ((512 - cw) // 2, (512 - ch) // 2), raw_fit)
    raw_out = ICON_BASE_DIR / "ue_a762_receiver_a762_em_rail_system.png"
    raw_canvas.save(raw_out)

    # Build native 1254x1254 FramedFirearms metallic riveted medallion matching ue_akm_receiver_iron_sturgeon_red_ridge.png!
    tpl = Image.open(TEMPLATE_FRAME).convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378

    # Clean dark brushed radial carbon-slate plate inside the metallic medallion ring
    plate = np.zeros((H, W, 4), dtype=np.float32)
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    # Subtle diagonal brushed grain + radial dark steel lighting with faint cyan ambient core
    diag = np.sin((xx + yy) * 0.35) * 2.5 + np.sin((xx - yy) * 0.12) * 1.5
    plate[..., 0] = np.clip(20.0 + (1.0 - t_rad ** 1.6) * 18.0 + diag, 8, 52)
    plate[..., 1] = np.clip(26.0 + (1.0 - t_rad ** 1.6) * 26.0 + diag, 10, 68)
    plate[..., 2] = np.clip(34.0 + (1.0 - t_rad ** 1.6) * 38.0 + diag, 14, 92)
    plate[..., 3] = 255.0

    # Preserve outer metallic riveted frame + smooth anti-aliased inner ring edge
    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_medallion = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_medallion, 0, 255).astype(np.uint8), "RGBA")

    # Place EM-Rail receiver cleanly across the inner medallion circle (slight dynamic +4 deg tilt, crisp drop shadow + faint cyan energy aura!)
    target_w = int(inner_r * 1.92)
    sc_m = min(target_w / crop.width, (inner_r * 1.30) / crop.height)
    mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
    em_fit = crop.resize((mw, mh), Image.Resampling.LANCZOS).rotate(4.0, resample=Image.Resampling.BICUBIC, expand=True)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = (W - em_fit.width) // 2
    py = (H - em_fit.height) // 2

    # Soft cyan aura + dark grounding drop-shadow behind receiver
    alpha_ch = em_fit.split()[3]
    aura = Image.new("RGBA", em_fit.size, (38, 196, 255, 115))
    aura.putalpha(alpha_ch.point(lambda v: int(v * 0.42)))
    aura = aura.filter(ImageFilter.GaussianBlur(radius=18))
    shadow = Image.new("RGBA", em_fit.size, (0, 0, 0, 210))
    shadow.putalpha(alpha_ch.point(lambda v: int(v * 0.72)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))

    layer.paste(aura, (px, py), aura)
    layer.paste(shadow, (px, py + 12), shadow)
    layer.paste(em_fit, (px, py), em_fit)

    # Clip receiver layer cleanly inside the inner medallion ring so metallic bevel overlaps edges naturally!
    la = np.array(layer, dtype=np.float32)
    la[..., 3] *= inside_mask[..., 0]
    layer_clipped = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")

    final_med = Image.alpha_composite(med_im, layer_clipped)
    framed_out = ICON_FRAMED_DIR / "ue_a762_receiver_a762_em_rail_system.png"
    final_med.save(framed_out)
    final_med.save(REVIEWS / "ue_a762_receiver_a762_em_rail_system.png")
    print(f"SAVED_MEDALLION_ICON: {framed_out} ({W}x{H}) & {raw_out}")
    return framed_out


def compose_grid(out_path, title, subtitle, panels, cols=2, cell_w=960, cell_h=540):
    rows = (len(panels) + cols - 1) // cols
    pad = 20
    hdr = 92
    W = cols * cell_w + (cols + 1) * pad
    H = hdr + rows * cell_h + (rows + 1) * pad
    canvas = Image.new("RGBA", (W, H), (14, 18, 26, 255))
    draw = ImageDraw.Draw(canvas, "RGBA")
    f_t = load_font(FONT_BOLD, 28)
    f_s = load_font(FONT_REG, 16)
    f_b = load_font(FONT_BOLD, 16)

    draw.rectangle([0, 0, W, hdr], fill=(20, 25, 34, 255))
    draw.rectangle([0, hdr - 3, W, hdr], fill=(56, 189, 248, 255))
    draw.text((26, 14), title, fill=(244, 248, 255), font=f_t)
    draw.text((26, 54), subtitle, fill=(160, 178, 200), font=f_s)

    for idx, (img_path, label, accent) in enumerate(panels):
        r = idx // cols
        c = idx % cols
        x = pad + c * (cell_w + pad)
        y = hdr + pad + r * (cell_h + pad)
        if Path(img_path).exists():
            src_im = Image.open(img_path)
            if src_im.mode == "RGBA" and "receiver" in Path(img_path).name.lower():
                bg = Image.new("RGBA", (cell_w, cell_h), (24, 30, 40, 255))
                fit = ImageOps.contain(src_im, (cell_w - 60, cell_h - 60), method=Image.Resampling.LANCZOS)
                bg.paste(fit, ((cell_w - fit.width) // 2, (cell_h - fit.height) // 2 + 8), fit)
                canvas.paste(bg.convert("RGB"), (x, y))
            else:
                canvas.paste(fit_cover(src_im, cell_w, cell_h), (x, y))
        else:
            draw.rectangle([x, y, x + cell_w, y + cell_h], fill=(30, 35, 44, 255))
        draw.rectangle([x, y, x + cell_w, y + cell_h], outline=accent, width=3)
        draw_badge(draw, x + 12, y + 12, label, (12, 16, 24, 228), fg=(244, 248, 255), font=f_b)

    canvas.convert("RGB").save(out_path, quality=94)
    print(f"SAVED_QA_SHEET: {out_path} ({W}x{H})")


def main():
    icon_p = build_medallion_icon()
    CYAN = (56, 189, 248, 255)
    AMBER = (245, 158, 11, 255)
    GREEN = (52, 211, 153, 255)

    compose_grid(
        REVIEWS / "Sheet1_A762_EMRail_Hero_Macros.png",
        "A762 传说级改造 · 电磁加速导轨枪机系统（UE 5.8 D3D12 实机验收 ①）",
        "全无外露线缆 CNC 钛钢叠甲 | 2×2 碳纤维骨架 + 四组独立金属铜线圈 (Metallic=0.94) | 原厂五槽消焰器 | 嵌入式 OLED + 三联状态灯",
        [
            (RAW / "01_em_right_full.png",        "01 右侧全枪 · 零电线整块 CNC 叠甲 + 原厂消焰器", CYAN),
            (RAW / "02_em_left_full.png",         "02 左侧全枪 · 对称散热百叶窗 + 导轨一体衔接", CYAN),
            (RAW / "03_em_rear_1p_macro.png",     "03 1P 后部特写 · 6П68-EM OLED 遥测屏 + 3 琥珀灯 + 钴蓝拉机柄", AMBER),
            (RAW / "04_em_front_coils_macro.png", "04 前段特写 · 4 组裸铜感应线圈 + 碳纤维斜纹 + 原厂五槽消焰器", AMBER),
        ],
        cols=2, cell_w=960, cell_h=540,
    )

    compose_grid(
        REVIEWS / "Sheet2_A762_EMRail_1P_ADS_VFX_Loadout.png",
        "A762 电磁加速导轨枪机系统 V2（UE 5.8 D3D12 实机验收 ②：1P/ADS/特效/夜曝光/全配件/图标）",
        "1P 持枪无穿模 | 机瞄 Z=11.104 cm 零遮挡 | 枪管电弧环绕 | EyeAdaptationInverse 夜间防刺眼 | 全套配件兼容 | 改枪台传说徽章图标",
        [
            (RAW / "05_em_1p_bare_arms.png",     "05 1P 裸手腰射视角 · 持枪贴合与视觉可读性", CYAN),
            (RAW / "06_em_1p_ads_irons.png",     "06 1P 机瞄 ADS (Z=11.104 cm) · 零遮挡准星通透", GREEN),
            (RAW / "07_em_barrel_vfx.png",       "07 枪管电弧特效 · 复用 OrbitV2 + 青蓝局域点光", CYAN),
            (RAW / "08_em_night_exposure.png",   "08 暗场/夜间低曝光 · EyeAdaptationInverse 防过曝刺眼", AMBER),
            (RAW / "09_em_full_loadout.png",     "09 全配件兼容 · 红点+折叠机瞄", GREEN),
            (icon_p,                             "10 改枪台传说配件图标 · 1254×1254 FramedFirearms 徽章", AMBER),
        ],
        cols=2, cell_w=960, cell_h=540,
    )

    concept_1p = REVIEWS / "Concept_V2_02_1P_Macro_NoWires.png"
    if concept_1p.exists():
        compose_grid(
            REVIEWS / "Sheet3_V2_Concept_vs_D3D12_Compare.png",
            "A762 电磁导轨 V2.3 精修 · 概念图 vs UE 5.8 D3D12 同角度实拍对照",
            "流线 CNC 过渡衔接件 + 弹匣井/握把/枪托无缝收口 + 整枪暗钛碳纤统一材质 | 上窄下宽一体护木 + 硬朗矩形散热孔",
            [
                (concept_1p,                   "参考目标 · 审定 V2 无电线概念图（1P 3/4 视角）", AMBER),
                (RAW / "03_em_rear_1p_macro.png", "V2.3 实机还原 · 流线中段过渡 + 暗钛统一色调 + 精雕弹匣井", CYAN),
            ],
            cols=2, cell_w=960, cell_h=580,
        )

    compose_grid(
        REVIEWS / "Sheet4_V23_Seams_And_Material_Unity.png",
        "A762 电磁导轨 V2.3 衔接与材质统一专项验收（UE 5.8 D3D12 微距实拍）",
        "CNC 喇叭口弹匣井 + 斜拉加强筋 | 握把榫槽 + 弧形海狸尾 + 流线枪托尾座 + 双导杆套筒 | 多截面放样中段过渡桥 | 全枪暗钛碳纤色温统一",
        [
            (RAW / "11_seam_magwell.png",         "11 弹匣插入衔接 · 20° 贴合 CNC 喇叭口弹匣井 + 拨片卡榫 + 暗碳统一弹匣", CYAN),
            (RAW / "12_seam_grip_stock.png",      "12 后握把与后枪托衔接（右侧）· 榫槽/海狸尾零缝 + 流线尾座 + 双导杆套筒", GREEN),
            (RAW / "13_seam_mid_bridge.png",      "13 机匣→碳纤护木过渡桥 · 六截面放样无缝过渡（零僵硬方块）", AMBER),
            (RAW / "14_seam_left_rear_unity.png", "14 后部与整枪材质统一（左侧）· 暗钛机匣/枪托/握把/弹匣一体化校准", GREEN),
        ],
        cols=2, cell_w=960, cell_h=540,
    )
    print("A762_EM_COMPOSE_ALL_DONE=1")


if __name__ == "__main__":
    main()
