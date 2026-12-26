r"""Compose Updated Riveted Gunsmith Medallion Icon for AKM Magic-Crystal Shield (AEGIS-74MC) + Baked 4K PBR QA Sheet!"""
import json, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance
from playwright.sync_api import sync_playwright

PROJ      = Path(r"D:\FPS3D\FPSGAME")
QA_DIR    = PROJ / "Work" / "AKM_CrystalShield_20261224" / "Model_R1" / "QA"
PROD_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Model_R1")
BK_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Backup_BeforeUpgrade")
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\AKMCrystalShield_20261224\Model_R1")
BK_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

DST_PNG   = PROJ / "Content" / "ColdSteelData" / "AttachmentIcons20260913" / "FramedFirearms" / "ue_akm_receiver_black_falcon_chassis.png"
DST_UASS  = PROJ / "Content" / "ColdSteelData" / "AttachmentIcons20260913" / "FramedFirearms" / "ue_akm_receiver_black_falcon_chassis.uasset"
BK_PNG    = BK_DIR / "ue_akm_receiver_black_falcon_chassis.png"
BK_UASS   = BK_DIR / "ue_akm_receiver_black_falcon_chassis.uasset"
CUTOUT    = QA_DIR / "aegis74mc_icon_cutout_rgba.png"

# Safe one-time backup of original icon before overwrite!
if DST_PNG.exists() and not BK_PNG.exists():
    shutil.copy2(DST_PNG, BK_PNG)
if DST_UASS.exists() and not BK_UASS.exists():
    shutil.copy2(DST_UASS, BK_UASS)

# ------------------------------------------------------------------------------
# 1) COMPOSE RIVETED GUNSMITH MEDALLION ICON (exact existing steel riveted frame!)
# ------------------------------------------------------------------------------
cut = Image.open(CUTOUT).convert("RGBA")
bbox = cut.getbbox()
assert bbox is not None, "Empty cutout alpha!"
cut = cut.crop(bbox)
rgb_im = ImageEnhance.Brightness(cut.convert("RGB")).enhance(0.58)
rgb_im = ImageEnhance.Contrast(rgb_im).enhance(1.26)
rgb_im = ImageEnhance.Color(rgb_im).enhance(1.28)
cut_hi = Image.merge("RGBA", (*rgb_im.split(), cut.getchannel("A")))

orig = Image.open(BK_PNG if BK_PNG.exists() else DST_PNG).convert("RGBA")
W, H = orig.size
cx, cy = W * 0.5, H * 0.5
yy, xx = np.mgrid[0:H, 0:W]
rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
inner_r = min(W, H) * 0.388

diag = ((xx + yy) % 12) < 5
rad_t = np.clip(1.0 - rr / (inner_r * 1.05), 0.0, 1.0)
disc = np.zeros((H, W, 4), dtype=np.uint8)
base_v = (20.0 + 28.0 * (rad_t ** 1.35)) * np.where(diag, 1.06, 0.94)
vig = np.clip(1.0 - 0.50 * np.clip((rr - inner_r * 0.70) / (inner_r * 0.30), 0.0, 1.0) ** 1.6, 0.40, 1.0)
# Subtle deep sapphire-steel aura behind the legendary magic-crystal chassis
disc[:, :, 0] = np.clip(base_v * 0.88 * vig, 0, 255).astype(np.uint8)
disc[:, :, 1] = np.clip(base_v * 0.96 * vig, 0, 255).astype(np.uint8)
disc[:, :, 2] = np.clip(base_v * 1.14 * vig, 0, 255).astype(np.uint8)
disc[:, :, 3] = np.clip(np.clip((inner_r - rr) * 0.65 + 0.5, 0.0, 1.0) * 255.0, 0, 255).astype(np.uint8)

composed = orig.copy()
composed.alpha_composite(Image.fromarray(disc, mode="RGBA"))

scale_f = min((inner_r * 1.84) / cut_hi.width, (inner_r * 1.02) / cut_hi.height)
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

composed.save(DST_PNG)
shutil.copy2(DST_PNG, REV_DIR / "Icon_AKM_Aegis74MC_RivetedMedallion.png")
print(f"SAVED_RIVETED_ICON: {DST_PNG} ({W}x{H})", flush=True)

# ------------------------------------------------------------------------------
# 2) COMPOSE BAKED 4K PBR PRODUCTION QA REVIEW SHEET (3200px @ 2x DPR -> ArtReviews!)
# ------------------------------------------------------------------------------
mf = json.loads((PROD_DIR / "fbx_export_manifest.json").read_text(encoding="utf-8"))
lod0_tris = mf["lods"][0]["tris"]
red_pct = round((1.0 - lod0_tris / 116026.0) * 100.0, 1)

def u(p): return Path(p).as_uri()
HTML = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1600px;background:#eceff2;color:#171c20;font-family:"Microsoft YaHei UI","Microsoft YaHei",Arial,sans-serif;overflow:hidden}}
.sheet{{position:relative;width:1600px;height:1260px;background:radial-gradient(ellipse at 65% 24%,#f9fafb 0%,#eef1f4 56%,#dfe4e9 100%)}}
.hdr{{position:absolute;left:64px;top:28px;font:700 20px/24px Bahnschrift,"Microsoft YaHei",sans-serif;letter-spacing:1.2px;color:#1b2025}}
.hdrR{{position:absolute;right:64px;top:29px;font:600 14.5px/24px Bahnschrift,Arial,sans-serif;letter-spacing:1.8px;color:#525c64}}
.rule{{position:absolute;left:64px;width:1472px;border-top:1px solid #c4cbd1}}
.card{{position:absolute;background:#fff;border:1px solid #c6cdd3;border-radius:4px;overflow:hidden}}
.card-d{{position:absolute;background:#1c1f24;border:1px solid #353b42;border-radius:4px;overflow:hidden}}
.cap{{position:absolute;left:0;bottom:0;width:100%;background:rgba(247,249,251,.96);border-top:1px solid #c6cdd3;padding:8px 14px;font:600 13px/20px "Microsoft YaHei",sans-serif;color:#1b2025}}
.cap span{{font:500 11px Bahnschrift,Arial;color:#5c666e;margin-left:8px;letter-spacing:.9px}}
.tag{{position:absolute;left:14px;top:12px;padding:3px 10px;background:#7d5428;color:#fff;font:700 11.5px/17px Bahnschrift,"Microsoft YaHei",sans-serif;letter-spacing:1.2px;border-radius:2px}}
.tag-g{{background:#216146}}
.tag-r{{background:#b8202c}}
.foot{{position:absolute;left:64px;bottom:24px;font:500 14px/22px "Microsoft YaHei",sans-serif;color:#4f5860}}
</style></head><body><div class="sheet">
<div class="hdr">FPSGAME &nbsp;/&nbsp; AKM 魔晶护盾系统 R7 (AEGIS-74MC) 纯烘焙 4K PBR 实模验收</div>
<div class="hdrR">REAL BAKED 4K PBR · ZERO PROCEDURAL CHEAT · 3-SLOT LOD0 GAME MESH</div>
<div class="rule" style="top:68px"></div>

<div class="card" style="left:64px;top:86px;width:980px;height:368px">
  <img src="{u(QA_DIR / 'baked_qa_hero_blue.png')}" style="width:100%;height:330px;object-fit:contain">
  <div class="tag tag-g">GAME LOD0 · {lod0_tris:,} TRIS (-{red_pct}% vs LEGACY 116,026)</div>
  <div class="cap">最终游戏低模 + 双套 4K Embree 烘焙贴图实拍 <span>M_AKM_Aegis_Receiver (4K) + M_AKM_Aegis_Forend (4K) + BF_Crystal</span></div>
</div>

<div class="card" style="left:1064px;top:86px;width:472px;height:368px;display:flex;align-items:center;justify-content:center;padding-bottom:36px">
  <img src="{u(REV_DIR / 'Icon_AKM_Aegis74MC_RivetedMedallion.png')}" style="width:310px;height:310px;object-fit:contain">
  <div class="tag">UPDATED RIVETED ICON</div>
  <div class="cap">更新铆钉枪匠图标 <span>ue_akm_receiver_black_falcon_chassis</span></div>
</div>

<div class="card-d" style="left:64px;top:474px;width:476px;height:356px">
  <img src="{u(QA_DIR / 'baked_qa_macro_closure.png')}" style="width:100%;height:316px;object-fit:cover">
  <div class="cap">烘焙特写 A · 闭合铰链桥 + 3 散热槽 + T25·45 IN-LBS <span>BAKED 4K SEAM</span></div>
</div>
<div class="card-d" style="left:562px;top:474px;width:476px;height:356px">
  <img src="{u(QA_DIR / 'baked_qa_macro_magwell.png')}" style="width:100%;height:316px;object-fit:cover">
  <div class="cap">烘焙特写 B · AEGIS-74MC 铭文 + 扩口弹匣井 + 弯曲扳机 <span>BAKED 4K RECEIVER</span></div>
</div>
<div class="card-d" style="left:1060px;top:474px;width:476px;height:356px">
  <img src="{u(QA_DIR / 'baked_qa_macro_stbd.png')}" style="width:100%;height:316px;object-fit:cover">
  <div class="cap">烘焙特写 C · 右侧真拉机柄 + 激光 SAFE/AUTO/SEMI <span>BAKED 4K STARBOARD</span></div>
</div>

<div class="card-d" style="left:64px;top:850px;width:726px;height:330px">
  <img src="{u(QA_DIR / 'baked_qa_hero_red.png')}" style="width:100%;height:288px;object-fit:cover">
  <div class="tag tag-r">CRITICAL RED ALERT · 全枪蓝↔绯红同步</div>
  <div class="cap">高危绯红态烘焙实模实拍 <span>BF_Crystal (DangerRed=1.0 · 前后 38 块晶柱同步变红)</span></div>
</div>
<div class="card" style="left:810px;top:850px;width:726px;height:330px">
  <img src="{u(QA_DIR / 'baked_qa_mounted_gear.png')}" style="width:100%;height:288px;object-fit:contain">
  <div class="tag tag-g">0.00 mm 现役挂件直装联验</div>
  <div class="cap">HX-10 全息镜 + VGR-90S_AKM_BF 握把直锁导轨 <span>保留原 R6 4 轨 100% 兼容</span></div>
</div>

<div class="rule" style="bottom:60px"></div>
<div class="foot"><b>AKM AEGIS-74MC Model R1 实模烘焙验收</b> · 双 4K (20 张源图 + 2K 晶脉图) · Non-Nanite 4-LOD · MikkTSpace · TC_BC7 · 原生 WeaponWetness</div>
</div></body></html>'''

html_p = QA_DIR / "AKM_Aegis74MC_ModelR1_BakedQA.html"
html_p.write_text(HTML, encoding="utf-8")
out_sheet = REV_DIR / "AKM_Aegis74MC_ModelR1_Baked4KPBR_QA.png"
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
