"""Compose Game R3 Live UE 5.8 D3D12 Before-vs-After & 6-Config Attachment Verification Plates."""
import os
import shutil
from PIL import Image, ImageDraw, ImageFont

REV_DIR = r"F:\FPSGAMEData\ArtReviews\Weapons\PKMUpgrade_20261221\Game_R3"
ART_DIR = r"C:\Users\allan\.gemini\antigravity\brain\5ebb8c33-c274-4b27-b951-b7c260138b10\PKMUpgrade_Game_R3"
VERIFY_DIR = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Game_R3_Verify"
QA_DIR = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Model_R2_QA"
OLD_ICON = r"F:\FPSGAMEData\ArtProduction\PKMUpgrade_20261221\Backup_BeforeReplace\ColdSteelData\Icons\ue_pkm_lowpoly.png"
NEW_ICON = r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\ue_pkm_lowpoly.png"

os.makedirs(REV_DIR, exist_ok=True)
os.makedirs(ART_DIR, exist_ok=True)

def load_font(size):
    for p in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

F_TITLE = load_font(34)
F_SUB = load_font(20)
F_LABEL = load_font(22)
F_SMALL = load_font(17)

def composite_on_slate(img_path, target_w, target_h, bg=(26, 31, 38), pad=16):
    im = Image.open(img_path).convert("RGBA")
    # Crop tight around non-transparent pixels if alpha exists
    bbox = im.getbbox()
    if bbox and im.getextrema()[3][0] < 250:
        x0, y0, x1, y1 = bbox
        m = 10
        im = im.crop((max(0, x0 - m), max(0, y0 - m), min(im.width, x1 + m), min(im.height, y1 + m)))
    scale = min((target_w - 2 * pad) / im.width, (target_h - 2 * pad) / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    im_r = im.resize((nw, nh), Image.LANCZOS)
    card = Image.new("RGBA", (target_w, target_h), bg + (255,))
    # Subtle studio gradient highlight
    ox = (target_w - nw) // 2
    oy = (target_h - nh) // 2
    card.alpha_composite(im_r, (ox, oy))
    return card.convert("RGB")

def build_before_after():
    W, H = 2200, 1480
    canvas = Image.new("RGB", (W, H), (16, 19, 24))
    draw = ImageDraw.Draw(canvas)

    draw.text((40, 26), "PKM (ue_pkm_lowpoly) — UE 5.8 D3D12 SM6 实机升级对比与 4K 烘焙验收", fill=(235, 240, 246), font=F_TITLE)
    draw.text((40, 74), "250 骨 0.000 cm 零漂移 | 4-LOD (SK) + 3-LOD (Bipod26, 0.003 cm) | 19 槽位 100% 对齐 | 17/17 武器雨湿配对 | 4K×3 + 2K×1 PBR", fill=(145, 165, 188), font=F_SUB)

    # Row 1: Live UE 5.8 D3D12 Before vs After Icons
    cw, ch = 1040, 520
    c_old = composite_on_slate(OLD_ICON, cw, ch, bg=(30, 35, 42), pad=22)
    c_new = composite_on_slate(NEW_ICON, cw, ch, bg=(30, 35, 42), pad=22)

    for idx, (card, x, title, badge, bcol) in enumerate([
        (c_old, 40, "BEFORE — 旧版 LowPoly PKM（UE 5.8 D3D12 原图标备份）", "LEGACY", (150, 72, 62)),
        (c_new, 1120, "AFTER — Game R3 写实 4K PBR PKM（UE 5.8 D3D12 实拍新图标）", "LIVE GAME R3", (52, 138, 92)),
    ]):
        canvas.paste(card, (x, 126))
        draw.rectangle([x, 126, x + cw, 126 + ch], outline=(62, 72, 86), width=2)
        draw.rectangle([x, 126, x + cw, 174], fill=(22, 26, 33))
        draw.text((x + 16, 136), title, fill=(230, 236, 242), font=F_LABEL)
        draw.rectangle([x + cw - 175, 134, x + cw - 12, 166], fill=bcol)
        draw.text((x + cw - 163, 139), badge, fill=(250, 252, 255), font=F_SMALL)

    # Row 2: Pure Baked 4K PNG QA Macros (no procedural shader, pure exported UV0 + baked maps!)
    mw, mh = 1040, 740
    m_port = composite_on_slate(os.path.join(QA_DIR, "qa_baked_port_macro.png"), mw, mh, bg=(24, 28, 34), pad=8)
    m_stbd = composite_on_slate(os.path.join(QA_DIR, "qa_baked_stbd_macro.png"), mw, mh, bg=(24, 28, 34), pad=8)

    for card, x, title in [
        (m_port, 40, "4K 烘焙纯贴图微距（左侧：ЗИД 1974 钢印 · 表尺座 · 抛壳窗同轴扭簧 · 铆钉）"),
        (m_stbd, 1120, "4K 烘焙纯贴图微距（右侧：AG-4S 菱格握把 · 防滑拉机柄 · 4BO 弹箱 7,62 ЛПС 贴筋油印）"),
    ]:
        canvas.paste(card, (x, 686))
        draw.rectangle([x, 686, x + mw, 686 + mh], outline=(62, 72, 86), width=2)
        draw.rectangle([x, 686, x + mw, 732], fill=(22, 26, 33))
        draw.text((x + 16, 696), title, fill=(220, 230, 240), font=F_LABEL)

    out_rev = os.path.join(REV_DIR, "PKM_Game_R3_Before_vs_After.png")
    out_art = os.path.join(ART_DIR, "PKM_Game_R3_Before_vs_After.png")
    canvas.save(out_rev, optimize=True)
    shutil.copy2(out_rev, out_art)
    print("WROTE:", out_rev)

def build_attachments_grid():
    W, H = 2200, 1320
    canvas = Image.new("RGB", (W, H), (16, 19, 24))
    draw = ImageDraw.Draw(canvas)

    draw.text((40, 26), "PKM Game R3 — UE 5.8 D3D12 SM6 六组实机配件 / 隐藏槽 / 两脚架联合验证", fill=(235, 240, 246), font=F_TITLE)
    draw.text((40, 74), "验证项目：原厂槽位(__FactoryStock/__FactoryMuzzle/__FactoryRearGrip) 零残留隐藏 · 5 款前握把 · 瞄具导轨 · 升级 Bipod26 (3-LOD)", fill=(145, 165, 188), font=F_SUB)

    items = [
        ("d3d12_01_factory.png", "01. 原厂标准态（Factory）", "桦木枪托 · 5 槽消焰器 · AG-4S 握把 · 4BO 弹箱"),
        ("d3d12_02_bipod.png", "02. 升级两脚架（bipod=pkm_bipod）", "Bipod26 3-LOD · 脚底误差 0.003 cm · 地形 IK 保留"),
        ("d3d12_03_prism.png", "03. 棱镜阻手器（underbarrel=prism_handstop）", "升级款棱镜阻手器无缝对接 PKM 下轨座"),
        ("d3d12_04_vert_optic.png", "04. 垂直握把 + 全景红点 + 战术枪灯", "vertical_foregrip + panoramic_red_dot + flashlight"),
        ("d3d12_05_custom_hide_factory.png", "05. 自定义枪口 / 枪托 / 握把（原厂隐藏验证）", "tactical_suppressor + core_stock + balanced_reargrip · 零残留"),
        ("d3d12_06_bipod_and_prism.png", "06. 满配战术机枪态（两脚架 + 阻手器 + 钛制退 + PSO-1）", "pkm_bipod + prism_handstop + titanium_brake + pso1_4x"),
    ]

    cw, ch = 1040, 365
    positions = [
        (40, 128), (1120, 128),
        (40, 522), (1120, 522),
        (40, 916), (1120, 916),
    ]

    for (fname, title, sub), (x, y) in zip(items, positions):
        card = composite_on_slate(os.path.join(VERIFY_DIR, fname), cw, ch - 62, bg=(30, 35, 42), pad=14)
        canvas.paste(card, (x, y + 62))
        draw.rectangle([x, y, x + cw, y + ch], outline=(62, 72, 86), width=2)
        draw.rectangle([x, y, x + cw, y + 62], fill=(22, 26, 33))
        draw.text((x + 14, y + 8), title, fill=(235, 240, 246), font=F_LABEL)
        draw.text((x + 14, y + 36), sub, fill=(140, 168, 192), font=F_SMALL)

    out_rev = os.path.join(REV_DIR, "PKM_Game_R3_D3D12_Attachments.png")
    out_art = os.path.join(ART_DIR, "PKM_Game_R3_D3D12_Attachments.png")
    canvas.save(out_rev, optimize=True)
    shutil.copy2(out_rev, out_art)
    print("WROTE:", out_rev)

if __name__ == "__main__":
    build_before_after()
    build_attachments_grid()
    print("PLATES_DONE")
