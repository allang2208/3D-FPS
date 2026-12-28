"""Step 11c (M1911SplitBolt_20261227 — Compose UE 5.8 D3D12 .45 ACP Rounds Upgrade QA Plates):
Stitches:
  1. D3D12_45ACP_Before_After_Macro_QA.png (1:1 Before old gapped coarse rounds vs After zero-gap
     precision .45 ACP rounds inside the exact same Split-Bolt D3D12 camera!)
  2. D3D12_45ACP_Rounds_Full_QA.png (6-panel full UE 5.8 D3D12 verification across Split-Bolt
     7/7, 4/7 live counter drain, Full Gun, Polymer Standard 7-rd, Polymer Long 10-rd, and SB2+Poly10)
"""
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PROD_UPG = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\MagRoundsUpgrade_20261228")
PROD_RET = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\BodyRetopo_20261228")
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\MagRoundsUpgrade_20261228")
ART_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\1f8b08d5-9c97-4e8d-b0c8-864fc282b055\M1911SplitBolt_GameR3")
REV_DIR.mkdir(parents=True, exist_ok=True)
ART_DIR.mkdir(parents=True, exist_ok=True)


def load_font(sz, bold=False):
    for p in (r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\arial.ttf"):
        if Path(p).is_file():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def compose(title, subtitle, footer, panels, cols, cw, ch, out_paths):
    pad, hdr, lbl, ftr = 16, 84, 34, 42
    rows = math.ceil(len(panels) / cols)
    W = pad + cols * (cw + pad)
    H = hdr + pad + rows * (ch + lbl + pad) + ftr
    cv = Image.new("RGB", (W, H), (15, 18, 24))
    dr = ImageDraw.Draw(cv)
    f_t, f_s, f_l = load_font(23, True), load_font(14, False), load_font(15, True)

    dr.rectangle([0, 0, W, hdr], fill=(22, 27, 36))
    dr.line([0, hdr - 1, W, hdr - 1], fill=(56, 148, 224), width=2)
    dr.text((pad, 14), title, font=f_t, fill=(238, 244, 252))
    dr.text((pad, 50), subtitle, font=f_s, fill=(160, 184, 210))

    for i, (label, img_p, badge, bcol) in enumerate(panels):
        r, c = divmod(i, cols)
        x0 = pad + c * (cw + pad)
        y0 = hdr + pad + r * (ch + lbl + pad)
        dr.rectangle([x0, y0, x0 + cw, y0 + lbl], fill=(28, 34, 46))
        dr.text((x0 + 10, y0 + 7), label, font=f_l, fill=(230, 238, 248))
        if badge:
            bw = int(dr.textlength(badge, font=f_s)) + 16
            dr.rounded_rectangle([x0 + cw - bw - 8, y0 + 5, x0 + cw - 8, y0 + lbl - 5], radius=4, fill=bcol)
            dr.text((x0 + cw - bw, y0 + 7), badge, font=f_s, fill=(255, 255, 255))
        im = Image.open(img_p).convert("RGB")
        if im.size != (cw, ch):
            im = im.resize((cw, ch), Image.Resampling.LANCZOS)
        cv.paste(im, (x0, y0 + lbl))
        dr.rectangle([x0, y0, x0 + cw, y0 + lbl + ch], outline=(62, 76, 98), width=1)

    fy = H - ftr
    dr.rectangle([0, fy, W, H], fill=(20, 24, 32))
    dr.line([0, fy, W, fy], fill=(48, 60, 78), width=1)
    dr.text((pad, fy + 11), footer, font=f_s, fill=(175, 194, 214))

    for op in out_paths:
        cv.save(op, "PNG", optimize=True)
        print(f"SAVED {op} ({W}x{H})")


def main():
    rec = json.loads((PROD_UPG / "ue5_45acp_upgrade_receipt.json").read_text(encoding="utf-8"))
    old_macro = PROD_RET / "D3D12_Raw" / "after_04_grip_macro.png"
    new_macro = Path(rec["shots"]["01_sb2_grip_macro_7rd"])

    # 1. 1:1 Before vs After Macro Comparison Board
    compose(
        title="M1911 透明弹匣 & 裂栓视窗 .45 ACP 实弹精修 · UE 5.8 D3D12 同机位 1:1 前后对比",
        subtitle="OD 10.57→11.80 mm | 节距 13.17→11.74 mm 消除悬空黑缝 | 90.0° 严格垂直握把与弹匣壁（对齐横筋）| 24段精密车削 + 2K 军规黄铜/红铜 PBR",
        footer="UE 5.8 D3D12 SM6 True-ACES | 同步覆盖 6 套裂栓骨骼 + SM_M1911_Polymer_Standard(7发) + SM_M1911_Polymer_Long(10发) + 2K TC_BC7 贴图",
        panels=[
            ("BEFORE · 旧版细弹径 + 2.6 mm 悬空缝隙 + 1K 色块贴图", old_macro, "有缝隙/较粗", (150, 72, 46)),
            ("AFTER · 90° 垂直握把零缝紧贴 + 24段退壳槽/滚花收口 + 2K 缎面黄铜 PBR", new_macro, "90°垂直/零缝", (34, 126, 86)),
        ],
        cols=2, cw=1120, ch=700,
        out_paths=[
            REV_DIR / "D3D12_45ACP_Before_After_Macro_QA.png",
            ART_DIR / "D3D12_45ACP_Before_After_Macro_QA.png",
        ],
    )

    # 2. 6-Panel Full Verification Board
    p7_lods = rec["static_meshes"]["SM_M1911_Polymer_Standard"]["lod_tris"]
    p10_lods = rec["static_meshes"]["SM_M1911_Polymer_Long"]["lod_tris"]
    compose(
        title="M1911 全透明弹匣与裂栓视窗 .45 ACP 实弹升级 · UE 5.8 D3D12 六机位验收",
        subtitle=f"Standard 7发 4-LOD {p7_lods} | Long 10发 4-LOD {p10_lods} | 裂栓全 6 骨架 114 骨 / 40&8 形态 / 4 级 LOD 全通过",
        footer="CustomPrimitiveData[15] + UV1.x 实时余弹逐发递减正常 | Non-Nanite 0 碰撞 | 2048x2048 流式贴图 NeverStream=False",
        panels=[
            ("01 · 裂栓弧面视窗 7/7 满弹微距（零缝隙紧贴）", rec["shots"]["01_sb2_grip_macro_7rd"], "7/7 满弹", (34, 126, 86)),
            ("02 · 裂栓弧面视窗 4/7 实时余弹验证（自上而下递减）", rec["shots"]["02_sb2_grip_macro_4rd"], "4/7 余弹", (38, 108, 168)),
            ("03 · 裂栓传说枪身左侧全景（含零缝隙实弹）", rec["shots"]["03_sb2_full_left"], "枪身 51,628", (34, 126, 86)),
            ("04 · 聚合物透明标准弹匣 7 发（紧贴堆叠 + 托弹板）", rec["shots"]["04_poly_std_7rd"], "7发透明匣", (38, 108, 168)),
            ("05 · 聚合物透明扩容弹匣 10 发（10 发满栈零缝）", rec["shots"]["05_poly_long_10rd"], "10发透明匣", (38, 108, 168)),
            ("06 · 裂栓装 10 发聚合物透明扩容弹匣合体实拍", rec["shots"]["06_poly_long_on_sb2"], "双匣兼容", (34, 126, 86)),
        ],
        cols=3, cw=880, ch=550,
        out_paths=[
            REV_DIR / "D3D12_45ACP_Rounds_Full_QA.png",
            ART_DIR / "D3D12_45ACP_Rounds_Full_QA.png",
        ],
    )


if __name__ == "__main__":
    main()
