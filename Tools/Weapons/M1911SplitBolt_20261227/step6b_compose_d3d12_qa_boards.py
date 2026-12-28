"""Step 6b (Game R3): Stitch the 10 raw UE 5.8 D3D12 SM6 captures into 2 labeled 2K QA review plates."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Game_R3")
RAW  = PROD / "D3D12_Raw"
REV  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\Game_R3")
REV.mkdir(parents=True, exist_ok=True)

try:
    font_h = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 24)
    font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 17)
except Exception:
    font_h = font_s = ImageFont.load_default()

def compose_board(out_name, title, subtitle, cols, rows, tiles):
    W, H = 920, 552
    PAD = 18
    TOP = 82
    cw = cols * W + (cols + 1) * PAD
    ch = TOP + rows * (H + 34) + (rows + 1) * PAD
    im = Image.new("RGB", (cw, ch), (13, 17, 23))
    dr = ImageDraw.Draw(im)
    dr.text((PAD, 14), title, fill=(96, 224, 255), font=font_h)
    dr.text((PAD, 48), subtitle, fill=(175, 192, 208), font=font_s)
    for idx, (fname, lbl) in enumerate(tiles):
        r, c = divmod(idx, cols)
        x0 = PAD + c * (W + PAD)
        y0 = TOP + PAD + r * (H + 34 + PAD)
        dr.text((x0 + 4, y0), lbl, fill=(238, 208, 120), font=font_s)
        tile = Image.open(RAW / fname).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        im.paste(tile, (x0, y0 + 28))
    out_path = REV / out_name
    im.save(out_path)
    print(f"BOARD_SAVED {out_path}")
    return str(out_path)

b1 = compose_board(
    "D3D12_QA_01_Hands_Anims_And_OpticADS.png",
    "M1911 裂栓协议 · UE 5.8 D3D12 SM6 实机验收（01 · 手部匹配 / 动作 / 独立瞄具无视差全息准星 / 双持）",
    "4 套骨架 114/114 骨骼零偏差 · 40/40 & 8/8 MorphTarget · 无数值/无特效纯本体与独立瞄具验收",
    3, 2,
    [
        ("p1_01_idle_hands.png",         "01 · 1P Idle 实机握持（手部贴合 + 独立瞄具）"),
        ("p1_02_lockback_42mm.png",      "02 · 42mm 空仓挂机裂栓（固定前罩 + OLED 00）"),
        ("p1_03_reload_hands.png",       "03 · 1P 空仓换弹动作（双手/弹匣无缝贴合）"),
        ("p1_04_ads_center_reticle.png", "04 · 1P ADS 正瞄（蓝宝石玻璃 + 冰蓝尖顶准星对齐靶点）"),
        ("p1_05_ads_parallax_shift.png", "05 · 1P ADS 偏轴无视差全息偏移检验"),
        ("p1_06_akimbo_dual.png",        "06 · 双持 Akimbo 左右手实机姿态（MW19 骨骼一致）"),
    ],
)
b2 = compose_board(
    "D3D12_QA_02_Compat_Wetness_And_FactoryOptic.png",
    "M1911 裂栓协议 · UE 5.8 D3D12 SM6 实机验收（02 · 原厂兼容 / 选项 B 消音器 / 握把覆写 / 雨湿水珠）",
    "独立瞄具兼容原厂 M1911 · 选项 B +2.95cm 枪口零穿模 · 通用防滑纹隐藏 M_N9_Walnut · SM6 WeaponWetness",
    2, 2,
    [
        ("p2_01_factory_with_sb2_optic.png",    "01 · 原厂 M1911 单独挂载 SB2 无框蓝宝石反射镜"),
        ("p2_02_optionB_vex30m_suppressor.png", "02 · 裂栓枪身 选项 B 续挂 VEX-30M 消音器（+2.95cm）"),
        ("p2_03_grip_surface_override.png",     "03 · 通用握把防滑纹覆写（隐藏原片 M_N9_Walnut）"),
        ("p2_04_wetness_085_macro.png",         "04 · 实机雨湿微距（WeaponWetness = 0.85 水珠折射）"),
    ],
)

rec_p = PROD / "cold_audit_receipt.json"
if rec_p.is_file():
    rec = json.loads(rec_p.read_text(encoding="utf-8"))
    rec["boards"] = [b1, b2]
    rec_p.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
print("STEP6B_BOARDS_OK")
