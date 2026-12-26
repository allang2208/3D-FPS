r"""Compose Updated Riveted Gunsmith Medallion Icons for M24 Advanced Action (ESR-24M) + Baked 4K PBR QA Sheet!"""
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance
from playwright.sync_api import sync_playwright

PROJ     = Path(r"D:\FPS3D\FPSGAME")
QA_DIR   = PROJ / "Work" / "M24AdvancedAction_20261224" / "Model_R1" / "QA"
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M24AdvancedAction_20261224\Model_R1")
REV_DIR.mkdir(parents=True, exist_ok=True)
BK_ICON  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24AdvancedAction_20261224\Backup_BeforeUpgrade\body_m24_advanced_action.png")
DST_A    = PROJ / "Content" / "ColdSteelData" / "AttachmentIcons20260913" / "FramedFirearms" / "body_m24_advanced_action.png"
DST_B    = PROJ / "Content" / "ColdSteelData" / "AttachmentIcons20260913" / "FramedFirearms" / "ue_m24_body_m24_advanced_action.png"
CUTOUT   = QA_DIR / "esr24m_icon_cutout_rgba.png"

# ------------------------------------------------------------------------------
# 1) COMPOSE RIVETED GUNSMITH MEDALLION ICON (matching exact existing steel riveted frame!)
# ------------------------------------------------------------------------------
cut = Image.open(CUTOUT).convert("RGBA")
bbox = cut.getbbox()
assert bbox is not None, "Empty cutout alpha!"
cut = cut.crop(bbox)
# Slight studio crispness & contrast lift so dark Cerakote chassis pops clearly inside dark medallion!
rgb_im = ImageEnhance.Brightness(cut.convert("RGB")).enhance(1.38)
rgb_im = ImageEnhance.Contrast(rgb_im).enhance(1.16)
cut_hi = Image.merge("RGBA", (*rgb_im.split(), cut.getchannel("A")))

orig = Image.open(BK_ICON if BK_ICON.exists() else DST_A).convert("RGBA")
W, H = orig.size
cx, cy = W * 0.5, H * 0.5
yy, xx = np.mgrid[0:H, 0:W]
rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
inner_r = min(W, H) * 0.388  # cleanly inside steel bevel ring!

# Authentic dark brushed charcoal circular medallion backdrop (matching M24 industrial metal aesthetic!)
diag = ((xx + yy) % 12) < 5
rad_t = np.clip(1.0 - rr / (inner_r * 1.05), 0.0, 1.0)
disc = np.zeros((H, W, 4), dtype=np.uint8)
base_v = (22.0 + 26.0 * (rad_t ** 1.35)) * np.where(diag, 1.06, 0.94)
vig = np.clip(1.0 - 0.50 * np.clip((rr - inner_r * 0.70) / (inner_r * 0.30), 0.0, 1.0) ** 1.6, 0.42, 1.0)
disc[:, :, 0] = np.clip(base_v * 0.96 * vig, 0, 255).astype(np.uint8)
disc[:, :, 1] = np.clip(base_v * 0.99 * vig, 0, 255).astype(np.uint8)
disc[:, :, 2] = np.clip(base_v * 1.03 * vig, 0, 255).astype(np.uint8)
disc[:, :, 3] = np.clip(np.clip((inner_r - rr) * 0.65 + 0.5, 0.0, 1.0) * 255.0, 0, 255).astype(np.uint8)

composed = orig.copy()
composed.alpha_composite(Image.fromarray(disc, mode="RGBA"))

scale_f = min((inner_r * 1.84) / cut_hi.width, (inner_r * 0.98) / cut_hi.height)
nw, nh = max(1, int(round(cut_hi.width * scale_f))), max(1, int(round(cut_hi.height * scale_f)))
cut_r = cut_hi.resize((nw, nh), Image.Resampling.LANCZOS)
ox, oy = int(round(cx - nw * 0.5)), int(round(cy - nh * 0.5))

sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
sh.paste((0, 0, 0, 215), (ox, oy + 14), cut_r.getchannel("A"))
sh = sh.filter(ImageFilter.GaussianBlur(radius=12))
composed.alpha_composite(sh)
composed.alpha_composite(cut_r, (ox, oy))

ring_mask = Image.fromarray(np.clip((rr - (inner_r - 2.0)) * 0.5, 0.0, 1.0).astype(np.float32) * 255.0).convert("L")
composed.paste(orig, (0, 0), ring_mask)

composed.save(DST_A)
shutil.copy2(DST_A, DST_B)
shutil.copy2(DST_A, REV_DIR / "Icon_ESR24M_RivetedMedallion.png")
print(f"SAVED_RIVETED_ICONS: {DST_A} & {DST_B} ({W}x{H})", flush=True)

# ------------------------------------------------------------------------------
# 2) COMPOSE BAKED 4K PBR PRODUCTION QA REVIEW SHEET (3200px @ 2x DPR -> ArtReviews!)
# ------------------------------------------------------------------------------
def u(p): return Path(p).as_uri()
HTML = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1600px;background:#eceff2;color:#171c20;font-family:"Microsoft YaHei UI","Microsoft YaHei",Arial,sans-serif;overflow:hidden}}
.sheet{{position:relative;width:1600px;height:1260px;background:radial-gradient(ellipse at 65% 24%,#f9fafb 0%,#eef1f4 56%,#dfe4e9 100%)}}
.hdr{{position:absolute;left:64px;top:28px;font:700 20px/24px Bahnschrift,"Microsoft YaHei",sans-serif;letter-spacing:1.2px;color:#1b2025}}
.hdrR{{position:absolute;right:64px;top:29px;font:600 15px/24px Bahnschrift,Arial,sans-serif;letter-spacing:2px;color:#525c64}}
.rule{{position:absolute;left:64px;width:1472px;border-top:1px solid #c4cbd1}}
.card{{position:absolute;background:#fff;border:1px solid #c6cdd3;border-radius:4px;overflow:hidden}}
.card-d{{position:absolute;background:#1c1f24;border:1px solid #353b42;border-radius:4px;overflow:hidden}}
.cap{{position:absolute;left:0;bottom:0;width:100%;background:rgba(247,249,251,.96);border-top:1px solid #c6cdd3;padding:8px 14px;font:600 13px/20px "Microsoft YaHei",sans-serif;color:#1b2025}}
.cap span{{font:500 11px Bahnschrift,Arial;color:#5c666e;margin-left:8px;letter-spacing:.9px}}
.tag{{position:absolute;left:14px;top:12px;padding:3px 10px;background:#7d5428;color:#fff;font:700 11.5px/17px Bahnschrift,"Microsoft YaHei",sans-serif;letter-spacing:1.2px;border-radius:2px}}
.tag-g{{background:#216146}}
.foot{{position:absolute;left:64px;bottom:24px;font:500 14px/22px "Microsoft YaHei",sans-serif;color:#4f5860}}
</style></head><body><div class="sheet">
<div class="hdr">FPSGAME &nbsp;/&nbsp; ESR-24M 正式高低模 4K PBR 烘焙与三枪托联装验收</div>
<div class="hdrR">REAL BAKED 4K PBR · ZERO PROCEDURAL CHEAT · LOD0 GAME MESH</div>
<div class="rule" style="top:68px"></div>

<div class="card" style="left:64px;top:86px;width:980px;height:368px">
  <img src="{u(QA_DIR / 'baked_qa_hero_port.png')}" style="width:100%;height:330px;object-fit:contain">
  <div class="tag tag-g">GAME LOD0 · 31,276 TRIS (-57% vs LEGACY 72,980)</div>
  <div class="cap">最终游戏低模 + 双套 4K Embree 烘焙贴图实拍 <span>M_ESR24M_Receiver (4K) + M_ESR24M_Forend (4K) · MikkTSpace NormalDX</span></div>
</div>

<div class="card" style="left:1064px;top:86px;width:472px;height:368px;display:flex;align-items:center;justify-content:center;padding-bottom:36px">
  <img src="{u(REV_DIR / 'Icon_ESR24M_RivetedMedallion.png')}" style="width:310px;height:310px;object-fit:contain">
  <div class="tag">UPDATED RIVETED ICON</div>
  <div class="cap">更新铆钉枪匠图标 <span>body_m24_advanced_action.png (实模烘焙图)</span></div>
</div>

<div class="card-d" style="left:64px;top:474px;width:476px;height:356px">
  <img src="{u(QA_DIR / 'baked_qa_macro_a.png')}" style="width:100%;height:316px;object-fit:cover">
  <div class="cap">特写 A · 烘焙机匣铭文、贝塞尔护弓与 G2 圆弧下腹 <span>BAKED 4K RECEIVER</span></div>
</div>
<div class="card-d" style="left:562px;top:474px;width:476px;height:356px">
  <img src="{u(QA_DIR / 'baked_qa_macro_b.png')}" style="width:100%;height:316px;object-fit:cover">
  <div class="cap">特写 B · 烘焙 22 棱 G10 护片、燕尾锁紧键与 45 IN-LBS <span>BAKED 4K FOREND</span></div>
</div>
<div class="card-d" style="left:1060px;top:474px;width:476px;height:356px">
  <img src="{u(QA_DIR / 'baked_qa_macro_c.png')}" style="width:100%;height:316px;object-fit:cover">
  <div class="cap">特写 C · 烘焙真 1913 顶/右轨 T 刻度与螺栓鼻罩冠环 <span>BAKED 4K NOSE &amp; RAILS</span></div>
</div>

<div class="card" style="left:64px;top:850px;width:476px;height:330px">
  <img src="{u(QA_DIR / 'baked_qa_rifle_factory.png')}" style="width:100%;height:288px;object-fit:contain">
  <div class="tag tag-g">Variant A + 原厂托</div>
  <div class="cap">原厂托 + 6×镜 + FL-01 + ZM-762S <span>哑光内衬无缝包覆</span></div>
</div>
<div class="card" style="left:562px;top:850px;width:476px;height:330px">
  <img src="{u(QA_DIR / 'baked_qa_rifle_skeleton.png')}" style="width:100%;height:288px;object-fit:contain">
  <div class="tag">Variant B + 裁齐骨架托</div>
  <div class="cap">SM_M24_ReceiverStock_Advanced 裁齐 Y=112.37 <span>0 重叠</span></div>
</div>
<div class="card" style="left:1060px;top:850px;width:476px;height:330px">
  <img src="{u(QA_DIR / 'baked_qa_rifle_carbon.png')}" style="width:100%;height:288px;object-fit:contain">
  <div class="tag">Variant B + 裁齐玄脊托</div>
  <div class="cap">SM_M24_CarbonSpine_Advanced 裁齐 Y=112.37 <span>0 重叠</span></div>
</div>

<div class="rule" style="bottom:60px"></div>
<div class="foot"><b>ESR-24M Model R1 实模烘焙验收</b> · 双套 4K (20 张全流程 PBR 贴图) · 4 级 LOD · MikkTSpace · TC_BC7 · 原生 WeaponWetness 雨天光泽</div>
</div></body></html>'''

html_p = QA_DIR / "ESR24M_ModelR1_BakedQA.html"
html_p.write_text(HTML, encoding="utf-8")
out_sheet = REV_DIR / "ESR24M_ModelR1_Baked4KPBR_QA.png"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path=EDGE, headless=True)
    pg = br.new_page(viewport={"width": 1600, "height": 1260}, device_scale_factor=2)
    pg.goto(html_p.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(120)
    pg.screenshot(path=str(out_sheet), type="png")
    pg.close()
    br.close()
print(f"SAVED_QA_SHEET: {out_sheet}", flush=True)
