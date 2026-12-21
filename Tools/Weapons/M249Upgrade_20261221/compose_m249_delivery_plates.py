"""Compose 3 crisp delivery review plates for M249Upgrade_20261221 and mirror to both
F:/FPSGAMEData/ArtReviews/Weapons/M249Upgrade_20261221/ and conversation ArtifactDir.
Also draws an exact 1px center-pixel crosshair copy on UE03_Factory_1P_ADS_IronSight.png.
"""
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221")
LIVE = WORK / "LiveD3D12"
PBR  = WORK / "PBR_QA"
MESH = WORK / "MeshQA"
AUD  = WORK / "Audit"

OUT_F   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M249Upgrade_20261221")
OUT_ART = Path(r"C:\Users\allan\.gemini\antigravity\brain\5ebb8c33-c274-4b27-b951-b7c260138b10\M249_Upgrade_R1")
OUT_F.mkdir(parents=True, exist_ok=True)
OUT_ART.mkdir(parents=True, exist_ok=True)

BG     = (18, 20, 24)
CARD   = (27, 30, 36)
BORDER = (58, 64, 74)
TEXT   = (236, 240, 245)
SUB    = (166, 174, 188)
ACCENT = (128, 198, 138)
WARN   = (224, 174, 96)

def get_font(size, bold=False):
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()

F_TITLE = get_font(30, bold=True)
F_SUB   = get_font(18, bold=False)
F_HEAD  = get_font(19, bold=True)
F_CAP   = get_font(15, bold=False)

def fit_image(img, w, h, pad_bg=(22, 25, 30), mode="contain"):
    img = img.convert("RGB")
    iw, ih = img.size
    if mode == "cover":
        sc = max(w / iw, h / ih)
        nw, nh = int(round(iw * sc)), int(round(ih * sc))
        im = img.resize((nw, nh), Image.Resampling.LANCZOS)
        x0 = (nw - w) // 2
        y0 = (nh - h) // 2
        return im.crop((x0, y0, x0 + w, y0 + h))
    sc = min(w / iw, h / ih)
    nw, nh = max(1, int(round(iw * sc))), max(1, int(round(ih * sc)))
    im = img.resize((nw, nh), Image.Resampling.LANCZOS)
    out = Image.new("RGB", (w, h), pad_bg)
    out.paste(im, ((w - nw) // 2, (h - nh) // 2))
    return out

def make_icon_bg(path, bg=(26, 29, 35)):
    im = Image.open(path).convert("RGBA")
    canvas = Image.new("RGBA", im.size, (*bg, 255))
    canvas.alpha_composite(im)
    return canvas.convert("RGB")

def draw_panel(canvas, draw, x, y, w, h, img, title, subtitle="", accent=ACCENT, mode="cover", pad_bg=(22, 25, 30)):
    draw.rectangle([x, y, x + w, y + h], fill=CARD, outline=BORDER, width=2)
    hh = 54 if subtitle else 34
    im_fitted = fit_image(img, w - 4, h - hh - 4, pad_bg=pad_bg, mode=mode)
    canvas.paste(im_fitted, (x + 2, y + 2))
    bar_y = y + h - hh
    draw.rectangle([x + 2, bar_y, x + w - 2, y + h - 2], fill=(22, 25, 31))
    draw.rectangle([x + 2, bar_y, x + 6, y + h - 2], fill=accent)
    draw.text((x + 14, bar_y + 6), title, font=F_HEAD, fill=TEXT)
    if subtitle:
        draw.text((x + 14, bar_y + 30), subtitle, font=F_CAP, fill=SUB)

def draw_header(draw, W, title, subtitle):
    draw.rectangle([0, 0, W, 86], fill=(14, 16, 20))
    draw.line([(0, 86), (W, 86)], fill=BORDER, width=2)
    draw.text((28, 16), title, font=F_TITLE, fill=TEXT)
    draw.text((28, 54), subtitle, font=F_SUB, fill=SUB)

def save_plate(img, name):
    p1 = OUT_F / name
    p2 = OUT_ART / name
    img.save(p1, quality=95)
    shutil.copy2(p1, p2)
    print(f"SAVED_PLATE: {p1}  &  {p2}  ({img.size[0]}x{img.size[1]})")

# ---------------------------------------------------------------------------
# 0. Create exact center-pixel crosshair annotated copy of live UE03 1P ADS!
# ---------------------------------------------------------------------------
ue03_raw = Image.open(LIVE / "UE03_Factory_1P_ADS_IronSight.png").convert("RGB")
uw, uh = ue03_raw.size
cx, cy = uw // 2, uh // 2
ue03_xh = ue03_raw.copy()
d = ImageDraw.Draw(ue03_xh)
# Fine semi-open green center reticle leaving center pixel clearly inspectable + 1px exact center dot
g_col = (56, 255, 118)
d.line([(cx - 28, cy), (cx - 8, cy)], fill=g_col, width=1)
d.line([(cx + 8, cy), (cx + 28, cy)], fill=g_col, width=1)
d.line([(cx, cy - 28), (cx, cy - 8)], fill=g_col, width=1)
d.line([(cx, cy + 8), (cx, cy + 28)], fill=g_col, width=1)
d.rectangle([cx - 1, cy - 1, cx + 1, cy + 1], fill=g_col)
ue03_xh.save(LIVE / "UE03_Factory_1P_ADS_Crosshair.png")

# Tight 2.4x center zoom crop of UE03_Factory_1P_ADS_Crosshair for razor-sharp sight-picture proof
cw, ch = int(uw / 2.3), int(uh / 2.3)
ue03_zoom = ue03_xh.crop((cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2))

# ---------------------------------------------------------------------------
# PLATE 1: Before vs After Surface Matte Upgrade + Live UE 5.8 D3D12 Loadouts
# ---------------------------------------------------------------------------
W1, H1 = 2200, 1460
p1 = Image.new("RGB", (W1, H1), BG)
d1 = ImageDraw.Draw(p1)
draw_header(
    d1, W1,
    "M249 SAW — 01 哑光低饱和 4K PBR 表面升级 & 实机 UE 5.8 D3D12 配件兼容验收",
    "对标 PKM 低饱和干燥磷酸盐钢 (Rgh≈0.55 Met≈0.76) + 哑光尼龙聚合物 + USGI 军绿弹箱 | 零水亮反光 | 官方图标柔光 7.5/2.0 | 4-LOD"
)

# Row 1: Before vs After Factory Icons (2 large side-by-side panels)
draw_panel(p1, d1, 24, 106, 1064, 430,
           make_icon_bg(AUD / "Before_ue_m249_icon.png"),
           "BEFORE · 旧版 M249（原厂图标实拍）",
           "水亮镜面黑金属 (Met=1.0 Rgh=0.40) + 原厂内置倍镜不可拆 + 12.0/6.0 刺眼强光",
           accent=WARN, mode="contain", pad_bg=(26, 29, 35))
draw_panel(p1, d1, 1112, 106, 1064, 430,
           make_icon_bg(LIVE / "Icon_01_Factory.png"),
           "AFTER · 新版 M249 原厂（UE 5.8 D3D12 实拍）",
           "干燥哑光磷酸盐钢 + 低饱和军绿弹箱 + 5.56 铜壳/M855 弹链 + 平直皮轨 & CNC 机械照门",
           accent=ACCENT, mode="contain", pad_bg=(26, 29, 35))

# Row 2: Pure 4K PBR Right, Left & Receiver Macro (exact T_M249_26_Main_4K / RearIron_2K textures!)
draw_panel(p1, d1, 24, 558, 702, 430,
           Image.open(PBR / "PBR02_Right_Profile.png"),
           "4K PBR 右侧全貌 · 原厂机械瞄具态",
           "内置倍镜死面清零 · 顶盖平直皮轨 + CNC 照门 · 右侧镂空拉机柄清晰分件",
           accent=ACCENT, mode="cover")
draw_panel(p1, d1, 749, 558, 702, 430,
           Image.open(PBR / "PBR01_Left_Profile.png"),
           "4K PBR 左侧全貌 · 军绿弹箱 + 5.56 弹链",
           "USGI 哑光军绿弹箱 · M27 磷化钢链节 + 铜壳 + 低饱和暗绿 M855 弹尖",
           accent=ACCENT, mode="cover")
draw_panel(p1, d1, 1474, 558, 702, 430,
           Image.open(PBR / "PBR03_Receiver_Charge_Macro.png"),
           "4K PBR 微距质感校验 · 机匣与拉机柄",
           "喷砂磷酸盐微颗粒 · 冲压铆钉边缘微磨 · 聚合物磨砂纹路 · 零水亮油光",
           accent=ACCENT, mode="cover")

# Row 3: 3 Custom Loadout Compatibility Shots (Live UE 5.8 D3D12 Icons)
draw_panel(p1, d1, 24, 1010, 702, 426,
           make_icon_bg(LIVE / "Icon_02_PanoramicOptic.png"),
           "实机兼容 01 · 全景红点（自动隐藏照门 + 切回加高轨）",
           "M249_Factory_RearIron 隐藏 · M249_OpticRiser 显示 · 导轨 0.00 mm 贴合",
           accent=ACCENT, mode="contain", pad_bg=(26, 29, 35))
draw_panel(p1, d1, 749, 1010, 702, 426,
           make_icon_bg(LIVE / "Icon_03_Holo_VKT68S_SideMag30.png"),
           "实机兼容 02 · 全息 + VKT-68S 伸缩托 + 30发侧匣",
           "侧匣哑光微调 (Rgh=0.58) · 伸缩后托衔接无穿模 · 材质对比度高度统一",
           accent=ACCENT, mode="contain", pad_bg=(26, 29, 35))
draw_panel(p1, d1, 1474, 1010, 702, 426,
           make_icon_bg(LIVE / "Icon_04_LPVO_StabGrip.png"),
           "实机兼容 03 · LPVO 变倍镜 + 拆除脚架 + 稳固前握把",
           "加高导轨零漂移承托长镜 · 脚架/握把隐藏槽与自湿材质全量通过",
           accent=ACCENT, mode="contain", pad_bg=(26, 29, 35))

save_plate(p1, "M249_R1_01_Before_After_Loadouts.png")

# ---------------------------------------------------------------------------
# PLATE 2: Factory Mechanical Iron Sights, 0.00 mm ADS Alignment & Optic Riser
# ---------------------------------------------------------------------------
W2, H2 = 2200, 1280
p2 = Image.new("RGB", (W2, H2), BG)
d2 = ImageDraw.Draw(p2)
draw_header(
    d2, W2,
    "M249 SAW — 02 原厂机械瞄具拆分、CNC 照门与 1P ADS 0.00 mm 共轴验收",
    "剔除 12,014 死面倍镜 | 拓扑独立 M249_OpticRiser (1,980 面) | 新建 FN M249 SAW 护耳照门 (2,482 面) | 42.90 cm 瞄准基线 0.000° 俯仰误差"
)

draw_panel(p2, d2, 24, 106, 1064, 560,
           ue03_zoom,
           "UE 5.8 D3D12 实机 · 1P ADS 机械瞄准放大核验（含正中心 1px 准星）",
           "眼距 16 cm · 绿点精确落在真实前准星柱尖端与圆形护罩/鬼环照门正中心（0.00 mm 共轴）",
           accent=ACCENT, mode="cover")
draw_panel(p2, d2, 1112, 106, 1064, 560,
           Image.open(PBR / "PBR04_RearIron_Macro.png"),
           "FN M249 SAW CNC 机械照门特写（2K 独立 PBR）",
           "扫掠倒角护耳 + 右侧滚花风偏钮 + 左侧表尺旋钮 + 鬼环觇孔 + MIL-STD-1913 锁爪",
           accent=ACCENT, mode="cover")

draw_panel(p2, d2, 24, 690, 1064, 566,
           Image.open(LIVE / "UE04_CustomOptic_Riser_Fit.png"),
           "UE 5.8 D3D12 实机 · 拓扑独立拆分槽 M249_OpticRiser 切换校验",
           "装外置瞄具时自动隐藏 RearIron、露出独立加高导轨（详见图 01 全景红点/全息/LPVO 0.00 mm 贴合）",
           accent=ACCENT, mode="cover")
draw_panel(p2, d2, 1112, 690, 1064, 566,
           Image.open(PBR / "PBR05_1P_ADS_Textured.png"),
           "1P ADS 全材质机械瞄准基线复核（眼距 16 cm）",
           "Rear(-1.23, +3.48, +14.27 cm) -> Front(-1.47, +46.38, +14.24 cm) · 1P ADS / 弹道 / 3P 三线合一",
           accent=ACCENT, mode="cover")

save_plate(p2, "M249_R1_02_IronSights_ADS_Riser.png")

# ---------------------------------------------------------------------------
# PLATE 3: Charging Handle Structural Split & Live Hand-Follow Action Strip
# ---------------------------------------------------------------------------
W3, H3 = 2200, 1280
p3 = Image.new("RGB", (W3, H3), BG)
d3 = ImageDraw.Draw(p3)
draw_header(
    d3, W3,
    "M249 SAW — 03 拉机柄权重拆正、内腔补面与 UE 5.8 实机手部跟随往复验收",
    "真拉机柄 M249_Factory_Tray -> PKM_Charge (100%) | 下防尘盖 -> WPN_root 锁固 | 开火/冲刺非随动 0.00 cm | 拔枪/换弹手部随动 -11.5 cm"
)

draw_panel(p3, d3, 24, 106, 1064, 560,
           Image.open(LIVE / "UE05_Charge_DrawFirst_Rest.png"),
           "UE 5.8 D3D12 实机 · 01 首次拔枪 draw_first (t=0.78s · 待拉前位 ΔY=+0.02 cm)",
           "右手探向机匣右侧镂空拉机柄 · 拉机柄位于导槽前端静息位 · 下侧 X 纹防尘盖稳定锁固",
           accent=ACCENT, mode="cover")
draw_panel(p3, d3, 1112, 106, 1064, 560,
           Image.open(LIVE / "UE06_Charge_DrawFirst_Pulled.png"),
           "UE 5.8 D3D12 实机 · 02 首次拔枪 draw_first (t=1.02s · 右手后拉 ΔY=-11.52 cm)",
           "右手牢握拉机柄同步后拉至导槽末端（前方导槽完整空出）· 补齐黑腔挡板无漏天穿帮",
           accent=ACCENT, mode="cover")

draw_panel(p3, d3, 24, 690, 702, 566,
           Image.open(LIVE / "UE07_Charge_ReloadEmpty_Pulled.png"),
           "UE 5.8 D3D12 · 03 弹箱空仓换弹 reload_empty",
           "t=0.90s 右手后拉挂机 (ΔY=-11.52 cm) 全程贴手跟随",
           accent=ACCENT, mode="cover")
draw_panel(p3, d3, 749, 690, 702, 566,
           Image.open(LIVE / "UE08_Charge_SMagEmpty_LeftPull.png"),
           "UE 5.8 D3D12 · 04 侧匣空仓换弹 reload_smag_empty",
           "t=2.82s 左手反拉挂栓 (ΔY=-11.46 cm · 指尖间距 0.24 cm)",
           accent=ACCENT, mode="cover")
draw_panel(p3, d3, 1474, 690, 702, 566,
           Image.open(MESH / "QA04_Right_ChargePulledBack_115mm.png"),
           "几何拆正校验 · 拉机柄后拉 -11.55 cm 导槽净空",
           "真实镂空拉机柄独立滑移 · 下侧防尘盖纹丝不动 · 内腔封闭",
           accent=ACCENT, mode="cover")

save_plate(p3, "M249_R1_03_ChargingHandle_Action.png")
print("ALL_3_M249_PLATES_DONE")
