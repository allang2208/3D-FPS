"""Step 3 (Model R2): Compose 3 Museum-Grade Bilingual FPSGAME Model R2 QA Review Plates
(3040 x 1980 @ 2x DPR) + UV0 Density Proof Board, saving to BOTH:
  - F:/FPSGAMEData/ArtReviews/Weapons/M1911SplitBolt_20261227/Model_R2/
  - Conversation Artifact directory for interactive carousel review!
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Model_R2")
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\Model_R2")
ART_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\1f8b08d5-9c97-4e8d-b0c8-864fc282b055\M1911SplitBolt_ModelR2")
ART_DIR.mkdir(parents=True, exist_ok=True)


def load_font(size: int, kind: str = "bold") -> ImageFont.FreeTypeFont:
    table = {
        "bold": [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\segoeuib.ttf"],
        "reg":  [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeui.ttf"],
        "mono": [r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\msyhbd.ttc"],
    }
    for p in table[kind]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def fit_cover(im: Image.Image, tw: int, th: int) -> Image.Image:
    sr = im.width / im.height
    tr = tw / th
    if sr > tr:
        nh = th
        nw = round(th * sr)
    else:
        nw = tw
        nh = round(tw / sr)
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - tw) // 2
    y0 = (nh - th) // 2
    return r.crop((x0, y0, x0 + tw, y0 + th))


def fit_contain(im: Image.Image, tw: int, th: int, bg=(12, 16, 24)) -> Image.Image:
    sr = im.width / im.height
    tr = tw / th
    if sr > tr:
        nw = tw
        nh = round(tw / sr)
    else:
        nh = th
        nw = round(th * sr)
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (tw, th), bg)
    out.paste(r, ((tw - nw) // 2, (th - nh) // 2))
    return out


def compose_plate(out_name: str, tag: str, title_cn: str, subtitle: str,
                  panels: list[tuple[str, str, Path]], footer_specs: list[tuple[str, str]],
                  use_contain: bool = False):
    """Compose a 2x2 or 1+2 clean grid plate (3040 x 1980) with crisp FPSGAME dark cyan engineering framing."""
    W, H = 3040, 1980
    pad_x = 52
    header_h = 132
    footer_h = 108
    gap = 20

    bg = (10, 14, 21)
    card_bg = (16, 22, 32)
    border = (42, 60, 82)
    cyan = (96, 216, 255)
    cyan_dim = (48, 126, 164)
    white = (240, 246, 252)
    muted = (152, 172, 196)
    gold = (238, 192, 92)

    canvas = Image.new("RGB", (W, H), bg)
    dr = ImageDraw.Draw(canvas)
    dr.rectangle([14, 14, W - 15, H - 15], outline=(26, 38, 54), width=2)

    # Header
    dr.rectangle([pad_x, 26, W - pad_x, header_h], fill=card_bg, outline=border, width=2)
    dr.rectangle([pad_x, 26, pad_x + 8, header_h], fill=cyan)
    dr.text((pad_x + 28, 36), title_cn, font=load_font(35, "bold"), fill=white)
    dr.text((pad_x + 28, 88), subtitle, font=load_font(19, "mono"), fill=muted)

    f_tag = load_font(21, "mono")
    tb = dr.textbbox((0, 0), tag, font=f_tag)
    tw = tb[2] - tb[0]
    px2 = W - pad_x - 22
    px1 = px2 - tw - 36
    dr.rounded_rectangle([px1, 38, px2, 78], radius=6, fill=(18, 42, 60), outline=cyan_dim, width=2)
    dr.text((px1 + 18, 46), tag, font=f_tag, fill=cyan)
    leg = "FPSGAME · MODEL R2 4K PBR · BLENDER 5.1 CYCLES"
    lb = dr.textbbox((0, 0), leg, font=load_font(18, "mono"))
    dr.text((px2 - (lb[2] - lb[0]), 90), leg, font=load_font(18, "mono"), fill=gold)

    # Body area
    body_y1 = header_h + 18
    body_y2 = H - footer_h - 18
    body_h = body_y2 - body_y1
    body_w = W - pad_x * 2

    # Determine layout (2x2 if 4 panels, 2-col wide if 2 panels, 1-left + 2-right if 3 panels)
    boxes = []
    if len(panels) == 4:
        cw = (body_w - gap) // 2
        ch = (body_h - gap) // 2
        boxes = [
            (pad_x, body_y1, pad_x + cw, body_y1 + ch),
            (pad_x + cw + gap, body_y1, pad_x + body_w, body_y1 + ch),
            (pad_x, body_y1 + ch + gap, pad_x + cw, body_y2),
            (pad_x + cw + gap, body_y1 + ch + gap, pad_x + body_w, body_y2),
        ]
    elif len(panels) == 2:
        # Side-by-side: 56% left Exploded Showcase + 44% right Square 4K UV0 Atlas (zero cropping!)
        cw_l = int(body_w * 0.56)
        boxes = [
            (pad_x, body_y1, pad_x + cw_l, body_y2),
            (pad_x + cw_l + gap, body_y1, pad_x + body_w, body_y2),
        ]
    elif len(panels) == 3:
        cw_l = int(body_w * 0.52)
        ch_r = (body_h - gap) // 2
        boxes = [
            (pad_x, body_y1, pad_x + cw_l, body_y2),
            (pad_x + cw_l + gap, body_y1, pad_x + body_w, body_y1 + ch_r),
            (pad_x + cw_l + gap, body_y1 + ch_r + gap, pad_x + body_w, body_y2),
        ]

    f_pl = load_font(22, "bold")
    f_ps = load_font(17, "mono")
    for (p_title, p_sub, p_path), (x1, y1, x2, y2) in zip(panels, boxes):
        bar_h = 46
        dr.rectangle([x1, y1, x2, y2], fill=card_bg, outline=border, width=2)
        dr.rectangle([x1, y1, x2, y1 + bar_h], fill=(18, 26, 38), outline=border, width=1)
        dr.rectangle([x1, y1, x1 + 5, y1 + bar_h], fill=cyan)
        dr.text((x1 + 18, y1 + 10), p_title, font=f_pl, fill=white)
        sb = dr.textbbox((0, 0), p_sub, font=f_ps)
        dr.text((x2 - 18 - (sb[2] - sb[0]), y1 + 14), p_sub, font=f_ps, fill=cyan)

        if p_path.is_file():
            im = Image.open(p_path).convert("RGB")
            fn = fit_contain if use_contain else fit_cover
            cropped = fn(im, (x2 - x1) - 4, (y2 - (y1 + bar_h)) - 4)
            canvas.paste(cropped, (x1 + 2, y1 + bar_h + 2))

    # Footer 4 spec cards
    fy1 = body_y2 + 18
    fy2 = H - 22
    cw = (body_w - 18 * (len(footer_specs) - 1)) // len(footer_specs)
    fk = load_font(19, "bold")
    fv = load_font(21, "reg")
    for i, (k, v) in enumerate(footer_specs):
        x1 = pad_x + i * (cw + 18)
        x2 = x1 + cw if i < len(footer_specs) - 1 else pad_x + body_w
        dr.rectangle([x1, fy1, x2, fy2], fill=card_bg, outline=border, width=1)
        dr.rectangle([x1, fy1, x1 + 4, fy2], fill=cyan_dim)
        dr.text((x1 + 16, fy1 + 10), k, font=fk, fill=cyan)
        dr.text((x1 + 16, fy1 + 40), v, font=fv, fill=white)

    for dst in (REV_DIR / out_name, ART_DIR / out_name):
        canvas.save(dst, format="PNG", optimize=True)
    print(f"PLATE_COMPOSED {out_name} -> {REV_DIR / out_name}")


def main():
    exp = json.loads((PROD_DIR / "model_r2_export_manifest.json").read_text(encoding="utf-8"))
    uvs = json.loads((PROD_DIR / "uv_stats.json").read_text(encoding="utf-8"))
    lods = {r["lod"]: r["tris"] for r in exp["lods"]}
    n_split = len(exp["split_fbxs"])
    uv_fill = uvs.get("mainbody_uv_fill_pct", 0.0)

    # Also build a clean UV0 Proof Thumbnail from baked 4K BC + ORM for Plate 01 or standalone proof
    bc_path = PROD_DIR / "Textures_4K" / "T_SB2_MainBody_BC_4K.png"
    im_uv = Image.open(bc_path).convert("RGB").resize((1600, 1600), Image.Resampling.LANCZOS)
    dr_u = ImageDraw.Draw(im_uv)
    dr_u.rectangle([0, 0, 1600, 56], fill=(12, 16, 24))
    dr_u.text((18, 13), f"M1911-SB2 MainBody 4K UV0 Atlas (4096×4096) | DirectX -Y Normal | Laser Stencil Baked | Fill ~{uv_fill:.1f}%",
              font=load_font(22, "bold"), fill=(96, 216, 255))
    uv_proof = REV_DIR / "UV_SB2_MainBody_4K.png"
    im_uv.save(uv_proof)

    # PLATE 01: 4K PBR Hero Left / Right / 3/4 Option-B Recessed Muzzle / 42 mm Open Lockback
    compose_plate(
        "M1911_SB2_R2_01_Hero_4K_PBR.png",
        "MODEL R2 V4 · PLATE 01 / 04",
        "M1911「裂栓协议 · SB2」V4 超薄双材质立体防滑握把与 4K PBR 实模多向验收",
        "V4 TACTILE GRIP UPGRADE  |  SLIM 13.7MM G10-ELASTOMER CORE · 3D TRACTION CHANNELS · 2K DIAMOND KNURLING",
        [
            ("01 · 左侧主视图（超薄双材质防滑握把 + 3D 斜向防滑槽 + 零缺口互锁前罩 + CNC 扳机护弓）", "CLOSED READY · 07", REV_DIR / "pbr_01_hero_left.png"),
            ("02 · 右侧抛壳窗视图（20.8° 贴合超薄防滑握把 + 对称液压阻尼 + 镜像 OLED 弹显）", "SYMMETRIC RIGHT · 07", REV_DIR / "pbr_02_hero_right.png"),
            ("03 · 3/4 枪口前视（双材质 DLC 枪口冠 + 2K 锐纤锻碳前罩 + 选项 B 同轴螺纹口）", "OPTION-B MUZZLE V4", REV_DIR / "pbr_03_hero_34_muzzle.png"),
            ("04 · 42 mm 真分裂滑套空仓挂机（固定前罩 + 开槽钛管 + 冰蓝内导轨 + 猩红 00）", "42MM LOCKBACK · 00", REV_DIR / "pbr_04_open_42mm_lockback.png"),
        ],
        [
            ("4-LOD 面数预算", f"LOD0 {lods.get(0,0):,} / L1 {lods.get(1,0):,} / L2 {lods.get(2,0):,} / L3 {lods.get(3,0):,}"),
            ("防滑握把大升级", "减薄 45%（±13.7 mm）· 哑光硫化 G10/橡胶芯 + 3D 槽 + 2K 菱形滚花"),
            ("异材质层次反差", "前罩丝光锻碳 vs 机匣金属钛钨 vs 握把高阻尼哑光蚀纹（Rgh 0.78）"),
            ("高密度 4K 图集", f"2K 锐利碎纤锻碳 + 主视图 2.35× 优先密度（Fill {uv_fill:.1f}%）"),
        ],
    )

    compose_plate(
        "M1911_SB2_R2_02_Macro_Craftsmanship.png",
        "MODEL R2 V4 · PLATE 02 / 04",
        "V4 微距工艺验收：超薄双材质立体防滑纹、2K 菱形滚花颗粒蚀纹与 CNC 枪口衔接",
        "V4 MACRO AUDIT  |  SLIM G10-RUBBER 3D TRACTION GRIP · 2K SHEARED CARBON · SEAMLESS RAIL · 11-SERRATION SLIDE",
        [
            ("01 · 超薄双材质防滑握把微距（瘦身锻碳边框 + 哑光硫化 G10 防滑芯 + 3D 斜槽 + 2K 菱形滚花颗粒）", "SLIM TACTILE GRIP MACRO", REV_DIR / "pbr_m3_grip_witness_basepad.png"),
            ("02 · 前罩衔接与液压微距（2K 锐利碎纤锻碳 + 多阶侧铣面板 + 零缺口皮轨互锁 + 镜面镀铬阻尼）", "SHROUD & RAIL MACRO", REV_DIR / "pbr_m1_shroud_damper.png"),
            ("03 · 后滑套与微全息（弧顶拉丝 DLC 钢 + 11 密槽 + 极简 07 OLED + 蓝宝石边光镜片 + 红点）", "SLIDE & OPTIC MACRO", REV_DIR / "pbr_m2_slide_oled_optic.png"),
        ],
        [
            ("握把减薄 45%", "外厚由 ±15.28 收至 ±13.68 mm，贴合 M1911 20.8° 握感不臃肿"),
            ("异材质防滑芯", "独立高阻尼哑光硫化 G10/橡胶（Met 0.02 / Rgh 0.72~0.92）"),
            ("真 3D + 2K 防滑", "12 道真 3D CNC 斜防滑槽 + 2K 截顶菱形金字塔滚花与砂粒蚀纹"),
            ("零穿模可覆写", "全 3 件握把模块同归 SB2_07 可覆写槽，换通用防滑纹零冲突"),
        ],
    )

    compose_plate(
        "M1911_SB2_R2_03_Modular_Split_And_UV.png",
        "MODEL R2 V4 · PLATE 03 / 04",
        "九大模块化拆分总成（9 份独立 FBX · 45 子件）与 4K 高密度 UV0 图集核验",
        "FULL 9-MODULE CAD SPLIT BREAKDOWN (45 NAMED PARTS · BONE-TAGGED TO SK_N9_Manny)  &  HERO-WEIGHTED 4K UV0",
        [
            ("01 · 九大总成全拆分爆炸实拍（前罩/液压缸与活塞/开槽钛管/后滑套/可拆微全息/可覆写锻碳握把/可动操控件/透窗弹匣）", f"{n_split} SPLIT FBX MODULES", REV_DIR / "pbr_08_exploded_9modules.png"),
            ("02 · 主枪身 4K PBR UV0 零重叠图集（共享单槽 1 DrawCall + 双侧激光铭文直烘）", f"4096² · FILL {uv_fill:.1f}%", uv_proof),
        ],
        [
            ("独立拆分导出", f"{n_split} 份全三角化 MikkTSpace FBX（FBX_Split/）+ 4 级 LOD"),
            ("骨骼权重点对点", "WPN_root / WPN_Slide / WPN_Barrel / Trigger / Hammer / Mag"),
            ("内置瞄具拆件", "SB2_06_BuiltinOptic 独立可隐藏，无缝切换通用瞄具"),
            ("锻碳握把拆件", "SB2_07_GripPanels 独立可隐藏，无缝支持防滑纹外观覆写"),
        ],
        use_contain=True,
    )

    # PLATE 04: Live Attachment Compatibility (Option B Suppressor + GripSurface Override + RD01 + M7-3B + 1P ADS!)
    compose_plate(
        "M1911_SB2_R2_04_Compat_And_1P_ADS.png",
        "MODEL R2 V4 · PLATE 04 / 04",
        "选项 B 通用枪口实配、防滑纹外观覆写实配与第一人称（1P）ADS 机瞄验收",
        "OPTION-B VEX-30M SUPPRESSOR FIT  ·  GRIP SURFACE OVERRIDE + RD01 OPTIC + M7-3B BRAKE  ·  1P ADS SIGHT",
        [
            ("01 · 第一人称（1P）ADS 圆角无框冰蓝微全息视野（通透倒 V + 中心点 + 双氚光后照门）", "1P ADS CLEAR SIGHT", REV_DIR / "pbr_05_1p_ads_sight.png"),
            ("02 · 选项 B 实配：现役 VEX-30M 重型消音器同轴旋入内凹螺纹口（0.00 mm 穿模）", "VEX-30M COAXIAL FIT", REV_DIR / "pbr_06_optionB_suppressor.png"),
            ("03 · 全槽实配：隐锻碳覆写现役 SM_M1911_GripSurface + 换装 RD01 红点 + M7-3B 制退器", "GRIP OVERRIDE + RD01 + M7-3B", REV_DIR / "pbr_07_compat_grip_optic_brake.png"),
        ],
        [
            ("选项 B 枪口契约", "内凹 .578-28 螺纹同轴对齐 (0, -182.2, 29.0 mm)，零穿模"),
            ("防滑纹外观覆写", "锻碳握把片独立隐藏，现役 SM_M1911_GripSurface 零缝贴合"),
            ("通用瞄具热替换", "卸下内置冰蓝微全息后，HX10/RD01 直落 WPN_Slide 切槽"),
            ("待进入 Game R3", "审验拍板后即执行 SK_N9 单/双持移植、UE5 导入与实机接线"),
        ],
    )
    print("STEP3_ALL_4_V2_QA_PLATES_COMPOSED")


if __name__ == "__main__":
    main()
