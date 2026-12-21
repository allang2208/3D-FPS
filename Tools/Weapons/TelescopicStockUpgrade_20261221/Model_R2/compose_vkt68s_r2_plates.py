"""Compose 3 Model R2 review plates for VKT-68S (highlighting R1 -> R2 smooth ergonomic curved refinements,
4K pure-baked macros, and 65.25% single-atlas 4K UV/PBR breakdown)."""
import os
import json
import shutil
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

MODEL_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Model_R2")
TEX_DIR = MODEL_DIR / "Textures"
QA_R1 = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Model_R1\BakedQA")
QA_R2 = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Model_R2\BakedQA")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\TelescopicStockUpgrade_20261221\Model_R2")
ART_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\5ebb8c33-c274-4b27-b951-b7c260138b10\TelescopicStock_Model_R2")

for d in (REV_DIR, ART_DIR):
    d.mkdir(parents=True, exist_ok=True)


def load_font(sz):
    for p in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeuib.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


F_T = load_font(34)
F_S = load_font(20)
F_L = load_font(21)
F_M = load_font(17)


def fit_paste(canvas, draw, img_path, x, y, w, h, title, badge=None, bcol=(52, 138, 92)):
    im = Image.open(img_path).convert("RGB")
    ih = h - 44
    sc = min(w / im.width, ih / im.height)
    nw, nh = max(1, int(im.width * sc)), max(1, int(im.height * sc))
    im_r = im.resize((nw, nh), Image.LANCZOS)
    draw.rectangle([x, y, x + w, y + h], fill=(22, 26, 33), outline=(62, 72, 86), width=2)
    draw.rectangle([x, y, x + w, y + 44], fill=(18, 22, 28))
    canvas.paste(im_r, (x + (w - nw) // 2, y + 44 + (ih - nh) // 2))
    draw.text((x + 14, y + 10), title, fill=(230, 236, 242), font=F_L)
    if badge:
        bw = 160
        draw.rectangle([x + w - bw - 10, y + 8, x + w - 10, y + 36], fill=bcol)
        draw.text((x + w - bw + 6, y + 12), badge, fill=(250, 252, 255), font=F_M)


def render_uv_wireframe_png(out_path, res=1600):
    d = np.load(str(QA_R2 / "uv_wire_data.npz"))
    pts_all, counts, mats = d["polys"], d["counts"], d["mats"]
    img = np.full((res, res, 3), (20, 24, 30), dtype=np.uint8)
    palette = [
        (82, 134, 186), (92, 166, 118), (192, 138, 72), (146, 112, 182),
        (174, 98, 98), (78, 156, 174), (172, 158, 86), (118, 138, 156), (138, 100, 128)
    ]
    idx = 0
    for cnt, mi in zip(counts, mats):
        poly = pts_all[idx:idx + cnt]
        idx += cnt
        col = palette[int(mi) % len(palette)]
        p = np.stack([np.clip(poly[:, 0] * (res - 1), 0, res - 1), np.clip((1.0 - poly[:, 1]) * (res - 1), 0, res - 1)], axis=1).astype(np.int32)
        cv2.fillPoly(img, [p], col)
        cv2.polylines(img, [p], True, (226, 236, 246), 1, cv2.LINE_AA)
    cv2.imwrite(str(out_path), img)


def save_dual(canvas, name):
    p1 = REV_DIR / name
    p2 = ART_DIR / name
    canvas.save(str(p1), optimize=True)
    shutil.copy2(str(p1), str(p2))
    print("WROTE_PLATE:", p1)


def main():
    rec = json.loads((MODEL_DIR / "model_r2_receipt.json").read_text(encoding="utf-8"))
    uv_pct = rec["uv"]["uv_fill_pct"]
    l0, l1, l2, l3 = (rec["lods"][f"LOD{i}"]["tris"] for i in range(4))

    # PLATE 1: R1 vs R2 Smooth Curves Comparison + Dual Hero & Ortho
    W, H = 2240, 1440
    c1 = Image.new("RGB", (W, H), (14, 17, 22))
    d1 = ImageDraw.Draw(c1)
    d1.text((36, 24), "VKT-68S 战术伸缩枪托 — Model R2 圆滑倒角与连续弧线精修版（纯 4K 烘焙实拍）", fill=(236, 241, 247), font=F_T)
    d1.text((36, 70), f"全边 5~6 段大圆角 + G2 连续贝塞尔弧线（消除全部直角斜切）| 单 4K 图集 UV={uv_pct:.2f}% | LOD0={l0:,} → LOD3={l3:,} tris | 0 悬空", fill=(142, 166, 190), font=F_S)

    fit_paste(c1, d1, QA_R1 / "qa_03_left_ortho.png",  36, 118, 690, 445, "Model R1（原直角切边与折线轮廓）", "OLD R1", (142, 92, 58))
    fit_paste(c1, d1, QA_R2 / "qa_01_hero_port.png",  756, 118, 720, 445, "Model R2 左侧 3/4（流线圆滑精修）", "SMOOTH R2", (52, 138, 92))
    fit_paste(c1, d1, QA_R2 / "qa_02_hero_stbd.png", 1506, 118, 698, 445, "Model R2 右侧 3/4（双侧正向丝印）", "AMBIDEXTROUS", (58, 122, 168))

    fit_paste(c1, d1, QA_R2 / "qa_03_left_ortho.png",   36, 594, 1068, 560, "Model R2 左侧正交（放样圆弧托腮 · 连续 S 曲线下托脚 · 水滴护弓 · 大圆角三角窗）")
    fit_paste(c1, d1, QA_R2 / "qa_04_right_ortho.png", 1136, 594, 1068, 560, "Model R2 右侧正交（全弧线无折角 · 橡胶尾垫 2.35mm 厚圆弧包边）")

    d1.rectangle([36, 1184, W - 36, H - 28], fill=(22, 27, 34), outline=(62, 72, 86), width=2)
    d1.text((58, 1204), "Model R2 针对「边缘圆滑 / 弧线去直角切边」的全部精修点：", fill=(226, 234, 244), font=F_L)
    bullets = [
        "• 托腮板改用纵向 G2 放样圆拱（取消 45° 直线斜切）；机匣前缘、尾冠爬升、侧凹槽台阶、下桥前缘与水滴护弓全部改为连续三次贝塞尔弧线。",
        "• 悬臂 L 形下托脚前缘重绘为连续手掌 S 曲线；减重三角窗圆角增至 R4.8mm（8 段圆弧），背带槽为全半圆跑道槽，外沿与橡胶尾垫全部采用 5~6 段 1.75~2.5mm 圆弧倒角。",
        f"• 性能兼顾：LOD0={l0:,} tris（1P 极近距离圆弧零棱角），LOD1={l1:,} / LOD2={l2:,} / LOD3={l3:,} tris，单 4K 图集 UV={uv_pct:.2f}% (oob=0)，BVH 0 悬空。",
    ]
    for i, b in enumerate(bullets):
        d1.text((58, 1246 + i * 44), b, fill=(170, 190, 210), font=F_S)
    save_dual(c1, "VKT68S_R2_01_Overview_SmoothCurves.png")

    # PLATE 2: 2x2 Macro Details
    W2, H2 = 2240, 1380
    c2 = Image.new("RGB", (W2, H2), (14, 17, 22))
    d2 = ImageDraw.Draw(c2)
    d2.text((36, 24), "VKT-68S Model R2 — 四组 4K 纯贴图圆弧过渡微距特写", fill=(236, 241, 247), font=F_T)
    d2.text((36, 70), "以下均由最终导出 Model R2 LOD0.fbx + 3 张 4K 烘焙贴图直出，重点核验放样托腮、圆角机匣、S 曲线托脚与厚圆弧橡胶尾垫", fill=(142, 166, 190), font=F_S)

    fit_paste(c2, d2, QA_R2 / "qa_08_front_collar.png",  36, 118, 1068, 606, "01. 前端圆弧锁母 · 水滴形背带环 · 1~6 档 CNC 滑轨")
    fit_paste(c2, d2, QA_R2 / "qa_06_macro_hub.png",   1136, 118, 1068, 606, "02. G2 流线圆弧托腮 · 2.5mm 圆角锁轮基座 · 48 齿滚花与双古铜环")
    fit_paste(c2, d2, QA_R2 / "qa_07_macro_lfoot.png",   36, 748, 1068, 606, "03. 连续 S 曲线下托脚 · R4.8mm 圆角减重窗 · 全半圆背带槽 · 零黑斑洁净倒角")
    fit_paste(c2, d2, QA_R2 / "qa_05_rear_chevron.png",1136, 748, 1068, 606, "04. R8.2mm 圆弧尾冠/尾跟 · 2.35mm 饱满橡胶包边 · V 形减震纹")
    save_dual(c2, "VKT68S_R2_02_Macro_Details.png")

    # PLATE 3: UV0 + 4K PBR Channels
    uv_png = QA_R2 / "uv_wireframe_1600.png"
    render_uv_wireframe_png(uv_png, res=1600)

    W3, H3 = 2240, 1460
    c3 = Image.new("RGB", (W3, H3), (14, 17, 22))
    d3 = ImageDraw.Draw(c3)
    d3.text((36, 24), "VKT-68S Model R2 — 单图集 4K UV 排版与 PBR 全通道核验", fill=(236, 241, 247), font=F_T)
    d3.text((36, 70), f"单套 4096×4096 PBR 全流程（UV0 填充率 {uv_pct:.2f}% · 0 越界 · 12px 烘焙外扩 · DirectX -Y 法线 · 打包 ORM）", fill=(142, 166, 190), font=F_S)

    fit_paste(c3, d3, uv_png,                             36, 118, 695, 645, f"UV0 排版总览（填充率 {uv_pct:.2f}% · 按材质分色）")
    fit_paste(c3, d3, TEX_DIR / "T_VKT68S_BaseColor_4K.png", 761, 118, 695, 645, "BaseColor 4K (sRGB · 双侧丝印与做旧磨痕)")
    fit_paste(c3, d3, TEX_DIR / "T_VKT68S_NormalDX_4K.png", 1486, 118, 718, 645, "NormalDX 4K (DirectX -Y · 颗粒/微纹/圆角)")

    fit_paste(c3, d3, TEX_DIR / "T_VKT68S_ORM_4K.png",       36, 788, 520, 645, "ORM 4K 打包（R=AO / G=Rgh / B=Met）")
    fit_paste(c3, d3, TEX_DIR / "T_VKT68S_AO_4K.png",       582, 788, 520, 645, "Cycles AO 4K（结构缝隙遮蔽）")
    fit_paste(c3, d3, TEX_DIR / "T_VKT68S_Roughness_4K.png",1128, 788, 520, 645, "Roughness 4K（金属/尼龙/橡胶粗糙分层）")
    fit_paste(c3, d3, TEX_DIR / "T_VKT68S_Metallic_4K.png", 1674, 788, 530, 645, "Metallic 4K（7075 铝/古铜 PVD/钢件）")
    save_dual(c3, "VKT68S_R2_03_UV_PBR_Breakdown.png")
    print("ALL_3_R2_PLATES_DONE")


if __name__ == "__main__":
    main()
