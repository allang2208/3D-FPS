"""Compose 4 crisp annotated studio review plates for PKM Upgrade Concept R1 into F:\FPSGAMEData\ArtReviews\."""
import os
from PIL import Image, ImageDraw, ImageFont

IN_DIR = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Renders_R2"
OUT_DIR = r"F:\FPSGAMEData\ArtReviews\Weapons\PKMUpgrade_20261221\Concept_R2"
os.makedirs(OUT_DIR, exist_ok=True)

BG = (17, 20, 26)
PANEL_BG = (24, 28, 36)
BORDER = (54, 64, 80)
ACCENT = (224, 152, 58)    # Soviet ordnance amber-gold
ACCENT_G = (106, 178, 118) # 4BO olive highlight
TEXT_MAIN = (238, 241, 246)
TEXT_DIM = (156, 168, 184)


def load_font(size, bold=False):
    cands = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\bahnschrift.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for p in cands:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


F_TITLE = load_font(34, bold=True)
F_SUB = load_font(18, bold=False)
F_HEAD = load_font(20, bold=True)
F_CAP = load_font(16, bold=False)
F_TAG = load_font(15, bold=True)


def fit_image(path, target_w, target_h):
    im = Image.open(path).convert("RGB")
    sw, sh = im.size
    scale = min(target_w / sw, target_h / sh)
    nw, nh = max(1, int(sw * scale)), max(1, int(sh * scale))
    im = im.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGB", (target_w, target_h), (20, 24, 30))
    canvas.paste(im, ((target_w - nw) // 2, (target_h - nh) // 2))
    return canvas


def draw_header(canvas, title, subtitle, plate_code):
    d = ImageDraw.Draw(canvas)
    W, _ = canvas.size
    d.rectangle([0, 0, W, 92], fill=(12, 15, 20))
    d.rectangle([0, 89, W, 92], fill=ACCENT)
    d.text((34, 16), title, fill=TEXT_MAIN, font=F_TITLE)
    d.text((36, 58), subtitle, fill=TEXT_DIM, font=F_SUB)
    # Right badge (auto-sized to exact text width so zero clipping!)
    tw = int(d.textlength(plate_code, font=F_HEAD))
    bw = max(210, tw + 40)
    d.rounded_rectangle([W - bw - 32, 22, W - 32, 68], radius=6, fill=(32, 38, 48), outline=ACCENT, width=2)
    d.text((W - bw - 12, 33), plate_code, fill=ACCENT, font=F_HEAD)


def draw_panel(canvas, x, y, w, h, img_path, label, badge=None, badge_col=ACCENT, caption=None):
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([x, y, x + w, y + h], radius=8, fill=PANEL_BG, outline=BORDER, width=2)
    hdr_h = 40
    cap_h = 34 if caption else 0
    im_w = w - 8
    im_h = h - hdr_h - cap_h - 8
    im = fit_image(img_path, im_w, im_h)
    canvas.paste(im, (x + 4, y + hdr_h + 2))
    d.text((x + 16, y + 10), label, fill=TEXT_MAIN, font=F_HEAD)
    if badge:
        tw = int(d.textlength(badge, font=F_TAG))
        bw = max(120, tw + 26)
        d.rounded_rectangle([x + w - bw - 12, y + 7, x + w - 12, y + 33], radius=4, fill=(32, 38, 48), outline=badge_col, width=1)
        d.text((x + w - bw + 1, y + 11), badge, fill=badge_col, font=F_TAG)
    if caption:
        d.text((x + 16, y + h - cap_h + 7), caption, fill=TEXT_DIM, font=F_CAP)


def compose_plate_01():
    """PKM_01_Hero_DualAngle.png — Port & Starboard 3/4 Hero Showcase."""
    W, H = 2200, 1740
    c = Image.new("RGB", (W, H), BG)
    draw_header(
        c,
        "PKM 7.62×54mmR 通用机枪 · 写实细节升级概念方案 (Concept R2 精修版)",
        "全机匣铆钉BVH贴面零悬空 · 机匣盖线条与表尺座洁净化 · 同轴扭簧 · 贴合肋条油印 · 降饱和苏式真实军工色调",
        "PLATE 01 · HERO R2"
    )
    draw_panel(
        c, 32, 114, W - 64, 775,
        os.path.join(IN_DIR, "hero_port.png"),
        "左侧 (Port / 1P 主视角侧) 3/4 写实展示",
        badge="PORT · 1P HERO",
        caption="看点：冲压加强筋与满排圆头铆钉 · 科夫罗夫 ЗИД 钢印 ПКМ 1974 № АБ-4812 · 抛壳防尘盖扭簧 · 拨片保险 П/О · 棱纹提把 · 折叠肩托板与层压桦木"
    )
    draw_panel(
        c, 32, 912, W - 64, 775,
        os.path.join(IN_DIR, "hero_stbd.png"),
        "右侧 (Starboard / 供弹侧) 3/4 写实展示",
        badge="STARBOARD · BELT FEED",
        caption="看点：7.62×54R ЛПС 银尖钢芯铜弹链 · 4BO 军绿100发钢弹箱做旧掉漆+西里尔油印 · 防滑拉机柄与导轨磨亮痕 · 3档导气调节器 · 折叠冲压两脚架"
    )
    out = os.path.join(OUT_DIR, "PKM_01_Hero_DualAngle.png")
    c.save(out)
    print(f"SAVED: {out}")


def compose_plate_02():
    """PKM_02_Orthographic.png — 3-View Orthographic + 1P Gameplay Perspective."""
    W, H = 2200, 1760
    c = Image.new("RGB", (W, H), BG)
    draw_header(
        c,
        "PKM 升级版三视图与第一人称 (1P) 实机视角评估",
        "严格对齐 SK_PKM_Manny_Modular 静息坐标 (全长 120.9 cm · 枪管轴心 Z=7.785 cm) · 确保 MW19 换弹/提把/软弹链动画与全配件零穿模",
        "PLATE 02 · ORTHO + 1P"
    )
    # Left column: 3 ortho strips (W=1340); Right column: large 1P view + spec box (W=770)
    lx, lw = 32, 1340
    draw_panel(c, lx, 114, lw, 520, os.path.join(IN_DIR, "ortho_port.png"),
               "左侧正交视图 (Port Profile · 120.9 cm)", badge="1:1 SILHOUETTE")
    draw_panel(c, lx, 654, lw, 520, os.path.join(IN_DIR, "ortho_stbd.png"),
               "右侧正交视图 (Starboard Profile)", badge="BELT & GAS REG")
    draw_panel(c, lx, 1194, lw, 530, os.path.join(IN_DIR, "ortho_top.png"),
               "俯视正交视图 (Top Plan View)", badge="SIGHT & SHOULDER REST")

    rx, rw = lx + lw + 24, W - (lx + lw + 24) - 32
    draw_panel(c, rx, 114, rw, 860, os.path.join(IN_DIR, "fp_view.png"),
               "1P 第一人称实战视角预览", badge="1P GAMEPLAY VIEW", badge_col=ACCENT_G,
               caption="玩家视角高频聚焦：П/1-15 标尺+右侧风偏鼓、机匣盖划痕露银、棱纹提把")

    # Technical spec card at bottom-right
    sy, sh = 994, 730
    d = ImageDraw.Draw(c)
    d.rounded_rectangle([rx, sy, rx + rw, sy + sh], radius=8, fill=PANEL_BG, outline=BORDER, width=2)
    d.text((rx + 20, sy + 16), "真实苏式 PKM 结构与做旧升级清单", fill=ACCENT, font=F_HEAD)
    specs = [
        ("1. 机匣与铆接工艺", "1.5mm冲压钢加强筋 + 满排圆头冷铆钉 + 扳机组轴销 + 抛壳/供弹防尘盖3D螺旋扭簧 + 左侧 П/О 旋转保险拨片"),
        ("2. 苏联军工冷冲钢印", "机匣左壁冷冲压 科夫罗夫 ЗИД 箭徽 + ПКМ 1974 + № АБ-4812 + 7,62×54R 验枪戳记"),
        ("3. 精密表尺与照门", "П / 1-15 级齿状弧形表尺 (白漆刻度) + 双侧滚花游标 + PKM 标志性右侧滚花风偏调节鼓"),
        ("4. 枪管与导气系统", "重型枪管6道纵向散热凹槽 + 快拆锁环 + 5槽镂空PKM鸟笼消焰器(积碳/热蓝) + 1-2-3三档导气调节器 + 折叠冲压两脚架"),
        ("5. 层压桦木与肩托板", "平滑高模化镂空层压桦木托(可见多Ply胶合纹理与贴腮磨白划痕) + 冲压横纹钢底板 + 折叠式上翻钢肩托板 + 背带环"),
        ("6. AG-4S 胶木握把", "苏式红棕云纹酚醛胶木 (Bakelite) + 双侧60°菱形防滑纹 + 顶部烤蓝钢箍 + 掌心磨亮包浆"),
        ("7. 4BO 弹箱与银尖弹链", "100发冲压加强筋军绿弹箱 + 边角大面积掉漆露钢 + 磨损白油印 7,62 ЛПС / 100 ПАТР. + 银尖铜被甲7.62×54R弹链"),
        ("8. 动画与配件零破坏", "保留全部原部件拆件(WPN_root/Cover/Box/Belt/CarryHandle等)，后续 Model R2 可直接4K烘焙无缝替换入游"),
    ]
    cy = sy + 60
    for k, v in specs:
        d.text((rx + 22, cy), k, fill=TEXT_MAIN, font=F_TAG)
        # Word-wrap simple Chinese/English string
        line = ""
        lines = []
        for ch in v:
            line += ch
            if len(line) >= 34:
                lines.append(line)
                line = ""
        if line:
            lines.append(line)
        cy += 22
        for ln in lines:
            d.text((rx + 34, cy), ln, fill=TEXT_DIM, font=F_CAP)
            cy += 21
        cy += 8

    out = os.path.join(OUT_DIR, "PKM_02_Orthographic.png")
    c.save(out)
    print(f"SAVED: {out}")


def compose_plate_03():
    """PKM_03_Legacy_Comparison.png — 1:1 Same-Camera Legacy Low-Poly vs Upgraded PKM Comparison."""
    W, H = 2200, 1840
    c = Image.new("RGB", (W, H), BG)
    draw_header(
        c,
        "1:1 同机位同灯光对比：现行 Low-Poly PKM  vs  写实细节升级版 PKM",
        "左侧为游戏内现行 SK_PKM_Manny_Modular 原始模型，右侧为精修升级版 Concept R2 —— 零错位零悬空，低饱和实战旧化",
        "PLATE 03 · BEFORE / AFTER"
    )
    col_w = (W - 32 * 2 - 24) // 2
    rows = [
        ("左侧 3/4 视角对比 (Port Side)", "cmp_port_old.png", "cmp_port_new.png", 540),
        ("右侧 3/4 供弹侧对比 (Starboard Side)", "cmp_stbd_old.png", "cmp_stbd_new.png", 540),
        ("1P 第一人称后机匣与瞄具特写对比", "cmp_fp_old.png", "cmp_fp_new.png", 580),
    ]
    y = 114
    for title, old_f, new_f, rh in rows:
        draw_panel(c, 32, y, col_w, rh, os.path.join(IN_DIR, old_f),
                   f"现行旧版 · {title}", badge="LEGACY LOW-POLY", badge_col=(180, 100, 95))
        draw_panel(c, 32 + col_w + 24, y, col_w, rh, os.path.join(IN_DIR, new_f),
                   f"升级新版 · {title}", badge="UPGRADED R2", badge_col=ACCENT_G)
        y += rh + 22

    out = os.path.join(OUT_DIR, "PKM_03_Legacy_Comparison.png")
    c.save(out)
    print(f"SAVED: {out}")


def compose_plate_04():
    """PKM_04_Macro_Details.png — 4 Industrial Macro Detail Close-Ups."""
    W, H = 2200, 1660
    c = Image.new("RGB", (W, H), BG)
    draw_header(
        c,
        "PKM 升级版四组工业级微距细节与做旧磨损特写",
        "检验重点：金属烤蓝露银划痕 · 铆钉与冷冲西里尔钢印 · 5槽镂空消焰器与导气箍 · 掉漆弹箱与银尖弹链 · 层压桦木与胶木防滑纹",
        "PLATE 04 · MACRO DETAILS"
    )
    pw = (W - 32 * 2 - 24) // 2
    ph = 755
    draw_panel(
        c, 32, 114, pw, ph, os.path.join(IN_DIR, "macro_01_receiver.png"),
        "01 · 冲压铆钉机匣 · 苏联钢印 · 表尺与风偏鼓",
        badge="RECEIVER & SIGHT",
        caption="ЗИД 箭徽+ПКМ 1974钢印 · П/1-15表尺与风偏鼓 · 扭簧防尘盖 · 保险拨片 · 边缘磨银与划痕"
    )
    draw_panel(
        c, 32 + pw + 24, 114, pw, ph, os.path.join(IN_DIR, "macro_02_front_gas.png"),
        "02 · 5槽镂空消焰器 · 3档导气箍 · 散热槽枪管与两脚架",
        badge="BARREL & GAS BLOCK",
        caption="穿透式五槽鸟笼消焰器+枪口积碳 · 准星护耳/风偏鼓 · 1-2-3导气调节器 · 6道枪管凹槽与折叠脚架"
    )
    draw_panel(
        c, 32, 114 + ph + 24, pw, ph, os.path.join(IN_DIR, "macro_03_box_belt_grip.png"),
        "03 · 掉漆 4BO 军绿弹箱 · 银尖铜弹链 · AG-4S 菱格胶木握把",
        badge="BOX · BELT · BAKELITE",
        caption="冲压加强筋+边角大面积掉漆露钢 · 磨损 7,62 ЛПС 油印 · 银尖弹头 · 红棕云纹60°菱格胶木握把"
    )
    draw_panel(
        c, 32 + pw + 24, 114 + ph + 24, pw, ph, os.path.join(IN_DIR, "macro_04_stock_buttplate.png"),
        "04 · 多层胶合桦木镂空枪托 · 折叠钢肩托板与冲压底板",
        badge="LAMINATED STOCK",
        caption="平滑曲线无多边形折角 · 多层桦木胶合年轮 · 贴腮处磨白与实战磕碰划痕 · 上翻肩托板+附件盒盖+背带环"
    )

    out = os.path.join(OUT_DIR, "PKM_04_Macro_Details.png")
    c.save(out)
    print(f"SAVED: {out}")


if __name__ == "__main__":
    compose_plate_01()
    compose_plate_02()
    compose_plate_03()
    compose_plate_04()
    print("ALL_4_PKM_PLATES_COMPOSED")
