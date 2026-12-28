"""FPSGAME | 12-Gauge Shotgun Exclusive Muzzles Concept R1 — Deluxe 4-Plate Review Composer.
Composites transparent Cycles studio renders onto pearl-neutral industrial sheets and renders
4 crisp 2x-DPI (3200x2240) HTML/Playwright engineering review plates to:
  F:\FPSGAMEData\ArtReviews\Weapons\ShotgunMuzzles_20261226\Concept_R1\
"""
import json
import os
import sys
from pathlib import Path
import cv2
import numpy as np
from playwright.sync_api import sync_playwright

sys.dont_write_bytecode = True
work_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(r'D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Concept_R1')
src_dir = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Concept_R1')
review_dir = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else Path(r'F:\FPSGAMEData\ArtReviews\Weapons\ShotgunMuzzles_20261226\Concept_R1')

render_dir = work_dir / 'Renders'
comp_dir = work_dir / 'Comp'
html_dir = work_dir / 'HTML'
comp_dir.mkdir(parents=True, exist_ok=True)
html_dir.mkdir(parents=True, exist_ok=True)
review_dir.mkdir(parents=True, exist_ok=True)

meta = json.loads((src_dir / 'concept_r1_meta.json').read_text(encoding='utf-8'))

def make_bg(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.48, h * 0.36
    rx, ry = w * 0.74, h * 0.80
    d = np.clip(np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2), 0.0, 1.0)
    top_c = np.array([247, 245, 242], dtype=np.float32)
    edge_c = np.array([224, 220, 215], dtype=np.float32)
    return top_c[None, None, :] * (1.0 - d[:, :, None]) + edge_c[None, None, :] * d[:, :, None]

def comp_shot(name, shadow=False):
    src = render_dir / f'{name}.png'
    rgba = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
    if rgba is None:
        raise FileNotFoundError(src)
    h, w = rgba.shape[:2]
    bg = make_bg(w, h)
    if shadow:
        alpha_m = (rgba[:, :, 3] > 16).astype(np.uint8)
        ys, xs = np.where(alpha_m > 0)
        if len(xs):
            cx_o = int((xs.min() + xs.max()) * 0.5)
            cy_o = int(ys.max() + h * 0.022)
            rw = max(20, int((xs.max() - xs.min()) * 0.43))
            rh = max(12, int((ys.max() - ys.min()) * 0.10))
            sh = np.zeros((h, w), dtype=np.float32)
            cv2.ellipse(sh, (cx_o, min(h - 1, cy_o)), (rw, rh), -3, 0, 360, 0.19, -1)
            sh = cv2.GaussianBlur(sh, (0, 0), max(17, int(w * 0.020)))
            bg *= (1.0 - sh[:, :, None])
    a = rgba[:, :, 3:4].astype(np.float32) / 255.0
    comp = np.clip(rgba[:, :, :3].astype(np.float32) * a + bg * (1.0 - a), 0, 255).astype(np.uint8)
    out = comp_dir / f'{name}.png'
    cv2.imwrite(str(out), comp, [cv2.IMWRITE_PNG_COMPRESSION, 4])
    return out.as_uri()

U = {}
for k, sh in [
    ('ck_hero', True), ('bc_hero', True), ('sv_hero', True), ('db_hero', True),
    ('svlp_hero', True),
    ('leg_ck', True), ('leg_bc', True), ('leg_sv', True), ('leg_db', True),
    ('ck_side', False), ('ck_top', False), ('ck_front', False),
    ('bc_side', False), ('bc_top', False), ('bc_front', False),
    ('sv_side', False), ('sv_top', False), ('sv_front', False),
    ('db_side', False), ('db_top', False), ('db_front', False),
    ('mac_ck', False), ('mac_bc', False), ('mac_sv', False), ('mac_db', False),
]:
    U[k] = comp_shot(k, sh)

def fmt_sz(key):
    s = meta[key]['size_mm']
    return f'{s[0]:.1f} × {s[1]:.1f} × {s[2]:.1f} mm'

def fmt_zmin(key):
    return f"{meta[key]['min_mm'][2]:+.1f} mm"

BASE_CSS = '''
*{margin:0;padding:0;box-sizing:border-box}
body{width:1600px;height:1120px;background:#f0f2f4;font-family:"Microsoft YaHei UI","Microsoft YaHei",sans-serif;color:#1a2024;padding:24px 44px;overflow:hidden;position:relative}
.top{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #b6bdc2;padding-bottom:11px;margin-bottom:14px;position:relative}
.top:after{content:"";position:absolute;left:0;bottom:-2px;width:58px;height:3px;background:#c2272d}
.brand{display:flex;align-items:center;gap:14px;font-size:17.5px;font-weight:700;letter-spacing:1.1px}
.strike{display:inline-block;width:8px;height:18px;background:#242a2f;box-shadow:-12px 0 #242a2f,-24px 0 #c2272d;transform:skew(-25deg);margin-left:24px}
.meta{font:600 12.5px Bahnschrift,Arial;letter-spacing:1.5px;color:#556068}
.card{background:#fff;border:1px solid #c6cdd3;padding:9px;border-radius:3px}
.foot{position:absolute;left:44px;right:44px;bottom:16px;border-top:1px solid #b6bdc2;padding-top:8px;display:flex;justify-content:space-between;font-size:12px;color:#414c54}
.foot b{color:#c2272d;font-family:Bahnschrift,"Microsoft YaHei",Arial}
.tag{display:inline-block;padding:2px 8px;font:700 11px Bahnschrift,"Microsoft YaHei",Arial;letter-spacing:.7px;border-radius:2px;color:#fff;white-space:nowrap}
.tag-sp{background:#9b7024}
.tag-old{background:#6f7a84}
.tag-new{background:#c2272d}
.tag-ok{background:#216146}
code{font-family:Consolas,"JetBrains Mono",monospace;font-size:11px;background:#eef2f5;padding:1px 4px;border-radius:2px;color:#1e3a5f}
'''

# ------------------------------------------------------------------------------
# PLATE 01: 4-Muzzle Hero Quartet Overview + Calibrated Special-Tier Material Bar
# ------------------------------------------------------------------------------
p1_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>{BASE_CSS}
.grid4{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}
.mcard{{display:grid;grid-template-columns:1.18fr 1fr;gap:12px;align-items:stretch;height:430px}}
.mcard img{{width:100%;height:100%;object-fit:contain;background:#ece9e5;border:1px solid #d9dfe3;border-radius:2px}}
.info{{display:flex;flex-direction:column;justify-content:space-between;padding:2px 2px}}
.ihdr{{display:flex;justify-content:space-between;align-items:flex-start;gap:6px;margin-bottom:5px}}
.ihdr h2{{font-size:16.5px;line-height:1.25;letter-spacing:.4px}}
.ihdr small{{display:block;font:600 11.5px Bahnschrift,Consolas;color:#62707a;margin-top:2px}}
.idesc{{font-size:12px;color:#3d4850;line-height:1.52;margin-bottom:7px}}
.spbox{{display:grid;grid-template-columns:1fr;gap:5px}}
.sp{{background:#f6f8fa;border:1px solid #d7dde2;padding:5px 8px;border-radius:2px}}
.sp b{{display:block;font-size:10.5px;color:#64717b;letter-spacing:.4px}}
.sp span{{font:700 12.2px Bahnschrift,"Microsoft YaHei";color:#1a2024}}
.pts{{margin-top:6px;padding-left:14px;font-size:11.5px;color:#2f3940;line-height:1.48}}
.matbar{{margin-top:12px;background:#fff;border:1px solid #c6cdd3;border-radius:3px;padding:9px 14px;display:flex;align-items:center;justify-content:space-between;gap:16px}}
.mat-t{{font:700 12.5px "Microsoft YaHei";color:#1a2024;white-space:nowrap}}
.sws{{display:flex;gap:12px;flex:1;justify-content:space-between}}
.sw{{display:flex;align-items:center;gap:6px;font-size:11px;color:#3d4850}}
.sw i{{display:inline-block;width:16px;height:16px;border-radius:2px;border:1px solid rgba(0,0,0,.22);flex-shrink:0}}
.sw b{{display:block;font-size:11px;color:#1a2024}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / 霰弹枪四款专属枪口改造件升级（Concept R1 · 造型与材质总览 01/04）</div>
  <div class="meta">12-GAUGE SPECIAL TIER FAMILY &nbsp;/&nbsp; CK-12F · BC-12V · SV-12X · DB-12W</div>
</div>

<div class="grid4">
  <div class="card mcard">
    <img src="{U['ck_hero']}">
    <div class="info">
      <div>
        <div class="ihdr"><h2>01 · CK-12F 精密收束器<small>shotgun_choke · 取代旧版大方砖</small></h2><span class="tag tag-sp">特殊改造</span></div>
        <div class="idesc">彻底告别旧版 250 mm 撞脸消音器的素灰铁盒！升级为 12G 精密 CNC 延伸收束筒：三圈 18 孔斜向剥杯泄压孔、香槟金 TiN 缩口校准环、4 槽扳手缩口冠与镜面渐缩内喉，轮廓干练犀利。</div>
        <div class="spbox">
          <div class="sp"><b>外包络 / 扩容管净空</b><span>{fmt_sz('CK12F')} · Z底 {fmt_zmin('CK12F')} (净空+0.38mm)</span></div>
          <div class="sp"><b>最新平衡数值（2026-12-26）</b><span>物伤+6% / 弹丸散布-35% / 射程+15% / 开镜+5%</span></div>
        </div>
      </div>
      <ul class="pts">
        <li><b>切角工业字</b>：前斜面 <code>/// CK-12F</code> + 顶脊 <code>FULL • 18.0MM • 12GA</code>。</li>
        <li><b>直通双枪</b>：天然避让 Super90 扩容弹仓，无需压扁变体。</li>
      </ul>
    </div>
  </div>

  <div class="card mcard">
    <img src="{U['bc_hero']}">
    <div class="info">
      <div>
        <div class="ihdr"><h2>02 · BC-12V 破门鸟笼消焰器<small>shotgun_birdcage_flash_hider</small></h2><span class="tag tag-sp">特殊改造</span></div>
        <div class="idesc">告别旧版光秃圆筒+4椭圆洞，升级双层笼式战术破门结构：5 道上/侧向 CNC 导流消焰槽、内嵌热回火烤钛涡旋消焰分散核、6 齿斜切破门锯齿冠，6 点钟真实封闭防尘平底设计。</div>
        <div class="spbox">
          <div class="sp"><b>外包络 / 扩容管净空</b><span>{fmt_sz('BC12V')} · Z底 {fmt_zmin('BC12V')} (净空+0.38mm)</span></div>
          <div class="sp"><b>最新平衡数值 + 机制</b><span>物伤+6% / 后坐-15% / 腰射-15% / 开镜+5% · 消焰</span></div>
        </div>
      </div>
      <ul class="pts">
        <li><b>双层视觉深度</b>：透过 5 道鸟笼槽直视内层烤钛开孔分散核。</li>
        <li><b>后端锁具</b>：六棱扳手座 + TiN 止动垫环 + 32 齿滚花环。</li>
      </ul>
    </div>
  </div>

  <div class="card mcard">
    <img src="{U['sv_hero']}">
    <div class="info">
      <div>
        <div class="ihdr"><h2>03 · SV-12X 模块化霰弹消音器<small>shotgun_suppressor · Salvo-12 基因</small></h2><span class="tag tag-sp">特殊改造</span></div>
        <div class="idesc">保留标志性「上膛口、下扩展主腔」偏心防遮挡结构并精修为紧凑 242 mm 比例：4 段咬合 Ti-6Al-4V 钛灰骨节 + DLC 散热凹槽装甲、双不锈钢贯通拉杆、6 孔前泄压槽与烤钛 12G 导流口。</div>
        <div class="spbox">
          <div class="sp"><b>外包络（标准 / LP避让版）</b><span>{fmt_sz('SV12X')}（LP版 242×66×27.2 mm）</span></div>
          <div class="sp"><b>最新平衡数值 + 机制</b><span>物伤+6% / 弹丸-25% / 后坐-15% / 稳+20% / 消音</span></div>
        </div>
      </div>
      <ul class="pts">
        <li><b>细节锚点</b>：前端 4 枚香槟金 TiN 内六角螺栓 + 后端 TiN HUB 滚花环。</li>
        <li><b>工业铭文</b>：四段装甲分区蚀刻 <code>/// SV-12X</code> / <code>SALVO-12</code> / <code>12GA • TI</code>。</li>
      </ul>
    </div>
  </div>

  <div class="card mcard">
    <img src="{U['db_hero']}">
    <div class="info">
      <div>
        <div class="ihdr"><h2>04 · DB-12W 五轴 CNC 鸭舌收束器<small>shotgun_duckbill · 水平扇形扩散</small></h2><span class="tag tag-sp">特殊改造</span></div>
        <div class="idesc">由 Ø26.2 mm 12G 接口平滑渐扩至 68 mm 宽扁六角鸭舌翼腔：内置双烤钛水平导流楔齿清晰诠释横扇散布原理，两侧包覆 Ti-6Al-4V 加强夹板、6 组侧翼泄气窗、DLC 前防撞唇与 8 枚 TiN 内六角螺栓。</div>
        <div class="spbox">
          <div class="sp"><b>外包络 / 扩容管净空</b><span>{fmt_sz('DB12W')} · Z底 {fmt_zmin('DB12W')} (净空+0.38mm)</span></div>
          <div class="sp"><b>最新平衡数值 + 机制</b><span>物伤+6% / 腰射-20% / 射程+10% · 水平扇形展开</span></div>
        </div>
      </div>
      <ul class="pts">
        <li><b>顶面铭文</b>：拉丝钛中心脊梁深蚀 <code>/// DB-12W • WIDE • 12GA</code>。</li>
        <li><b>零穿模</b>：严格收紧厚至 27.2 mm，消除旧版与扩容管 1.3 mm 擦碰。</li>
      </ul>
    </div>
  </div>
</div>

<div class="matbar">
  <div class="mat-t">统一 Special 级线性光 PBR 材质分区</div>
  <div class="sws">
    <div class="sw"><i style="background:#2b3036"></i><div><b>4140 氮化石墨钢</b>M=1.0 · R=0.37</div></div>
    <div class="sw"><i style="background:#171a20"></i><div><b>DLC 碳黑装甲</b>M=1.0 · R=0.34</div></div>
    <div class="sw"><i style="background:#7d838b"></i><div><b>Ti-6Al-4V 缎面钛</b>M=1.0 · R=0.31</div></div>
    <div class="sw"><i style="background:#c49b4e"></i><div><b>TiN 香槟金锁具</b>M=1.0 · R=0.20</div></div>
    <div class="sw"><i style="background:linear-gradient(135deg,#2e466e,#a87c3c)"></i><div><b>热回火烤钛内腔</b>M=1.0 · R=0.24</div></div>
    <div class="sw"><i style="background:#b82220"></i><div><b>绯红 12 点标</b>M=0.25 · R=0.28</div></div>
  </div>
</div>

<div class="foot">
  <div><b>设计阶段声明</b>：本图集为 <code>Concept R1</code> 概念拍板方案（覆盖 <code>M4 Super90</code> &amp; <code>Saiga 12K</code> 全部 4 款特殊改造散弹枪口，沿用 <code>M7-3B / KRS-42 / VEX-30M</code> 工艺基线），尚未修改正式 <code>.uasset</code> 或 C++。</div>
  <div>Shotgun Muzzles Concept R1 &nbsp;/&nbsp; Plate 01 of 04</div>
</div>
</body></html>'''

# ------------------------------------------------------------------------------
# PLATE 02: Precision Engineering Orthographic Views + Super90 Extended Tube Clearance
# ------------------------------------------------------------------------------
p2_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>{BASE_CSS}
.rows{{display:flex;flex-direction:column;gap:8px}}
.orow{{display:grid;grid-template-columns:230px 1.45fr 1.45fr 0.72fr;gap:8px;align-items:stretch;height:192px}}
.olbl{{background:#fff;border:1px solid #c6cdd3;border-radius:3px;padding:10px 12px;display:flex;flex-direction:column;justify-content:space-between}}
.olbl h3{{font-size:14px;color:#1a2024;margin-bottom:3px}}
.olbl .oid{{font:700 11px Bahnschrift,Consolas;color:#c2272d}}
.olbl .odim{{font:700 11.5px Bahnschrift,"Microsoft YaHei";color:#2c3740;line-height:1.5}}
.ocard{{background:#fff;border:1px solid #c6cdd3;border-radius:3px;padding:4px 6px;display:flex;flex-direction:column}}
.ocard img{{width:100%;height:156px;object-fit:contain;background:#e8e5e0;display:block}}
.ocap{{font-size:11px;font-weight:700;color:#2c363e;display:flex;justify-content:space-between;margin-top:4px}}
.ocap span{{font:600 10.5px Bahnschrift,Arial;color:#62707a}}
.lpbox{{margin-top:10px;background:#fff;border:1px solid #c6cdd3;border-left:4px solid #216146;border-radius:3px;padding:8px 12px;display:grid;grid-template-columns:360px 1fr;gap:16px;align-items:center;height:166px}}
.lpbox img{{width:100%;height:146px;object-fit:contain;background:#ece9e5;border:1px solid #d9dfe3;border-radius:2px}}
.lpinfo h3{{font-size:14px;color:#1a2024;margin-bottom:5px;display:flex;align-items:center;gap:8px}}
.lpinfo p{{font-size:12px;color:#3d4850;line-height:1.58}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / 四款散弹枪口正交工程三视图与 Super90 扩容弹仓净空契约（02/04）</div>
  <div class="meta">ORTHOGRAPHIC BLUEPRINT &nbsp;/&nbsp; 12GA Ø26.2mm INTERFACE · EXTENDED TUBE CLEARANCE Z ≥ -13.6mm</div>
</div>

<div class="rows">
  <div class="orow">
    <div class="olbl"><div><div class="oid">01 · CK-12F</div><h3>精密收束器</h3></div><div class="odim">尺寸：{fmt_sz('CK12F')}<br>前伸：116.0 mm<br>Z底：{fmt_zmin('CK12F')} <span class="tag tag-ok">零穿管</span></div></div>
    <div class="ocard"><img src="{U['ck_side']}"><div class="ocap">左视（Port Side）<span>18 孔斜向剥杯泄压 + TiN 环</span></div></div>
    <div class="ocard"><img src="{U['ck_top']}"><div class="ocap">俯视（Top Plan）<span>对称八棱骨 + 12 点绯红标</span></div></div>
    <div class="ocard"><img src="{U['ck_front']}"><div class="ocap">正视<span>4 槽冠 + 渐缩内喉</span></div></div>
  </div>
  <div class="orow">
    <div class="olbl"><div><div class="oid">02 · BC-12V</div><h3>破门鸟笼消焰器</h3></div><div class="odim">尺寸：{fmt_sz('BC12V')}<br>前伸：76.0 mm<br>Z底：{fmt_zmin('BC12V')} <span class="tag tag-ok">零穿管</span></div></div>
    <div class="ocard"><img src="{U['bc_side']}"><div class="ocap">左视（Port Side）<span>双层鸟笼 + 6 齿破门冠 + 底部平切</span></div></div>
    <div class="ocard"><img src="{U['bc_top']}"><div class="ocap">俯视（Top Plan）<span>3 孔顶置抑跳 + 6 棱锁座</span></div></div>
    <div class="ocard"><img src="{U['bc_front']}"><div class="ocap">正视<span>烤钛内分散核</span></div></div>
  </div>
  <div class="orow">
    <div class="olbl"><div><div class="oid">03 · SV-12X</div><h3>散弹枪消音器（标准）</h3></div><div class="odim">尺寸：{fmt_sz('SV12X')}<br>前伸：240.0 mm<br>偏心：Z ∈ [-52, +18] mm</div></div>
    <div class="ocard"><img src="{U['sv_side']}"><div class="ocap">左视（Port Side）<span>4 段模块化钛灰/DLC + 不锈钢贯通拉杆</span></div></div>
    <div class="ocard"><img src="{U['sv_top']}"><div class="ocap">俯视（Top Plan）<span>防反光顶脊（绝不遮挡机瞄/红点）</span></div></div>
    <div class="ocard"><img src="{U['sv_front']}"><div class="ocap">正视<span>上口烤钛 + 6 泄压孔</span></div></div>
  </div>
  <div class="orow">
    <div class="olbl"><div><div class="oid">04 · DB-12W</div><h3>鸭舌收束器</h3></div><div class="odim">尺寸：{fmt_sz('DB12W')}<br>前伸：108.0 mm<br>Z底：{fmt_zmin('DB12W')} <span class="tag tag-ok">零穿管</span></div></div>
    <div class="ocard"><img src="{U['db_side']}"><div class="ocap">左视（Port Side）<span>27.2 mm 纤薄轮廓 + 侧翼 3 泄气窗</span></div></div>
    <div class="ocard"><img src="{U['db_top']}"><div class="ocap">俯视（Top Plan）<span>68 mm 双翼渐扩 + 4 枚 TiN 内六角栓</span></div></div>
    <div class="ocard"><img src="{U['db_front']}"><div class="ocap">正视<span>水平导流楔齿</span></div></div>
  </div>
</div>

<div class="lpbox">
  <img src="{U['svlp_hero']}">
  <div class="lpinfo">
    <h3>Super90 扩容弹仓专项避让方案：SV-12X-LP 横置低剖面消音器 <span class="tag tag-ok">全 4 款 0.38 mm+ 严格零穿模</span></h3>
    <p>实测现役 <code>SM_Super90_ExtendedTube</code> 顶缘位于枪管轴线下方 <code>Z = -13.98 mm</code> 且向前探出 <code>164.6 mm</code>（旧版鸟笼与鸭舌分别存在 <code>3.5 mm</code> 与 <code>1.3 mm</code> 擦碰）。本次升级将 <code>CK-12F</code>、<code>BC-12V</code>（真实 6 点钟封闭防尘平底）与 <code>DB-12W</code> 底面统一精确收束在 <code>Z = -13.60 mm</code>，<b>单网格天然通吃 Super90 原厂/扩容管与 Saiga-12K</b>；仅 <code>SV-12X</code> 在 Super90 装备扩容弹仓时自动切换为同源 4 节模块化横置双腔版 <b><code>SV-12X-LP</code>（{fmt_sz('SV12X_LP')}，<code>Z底 = {fmt_zmin('SV12X_LP')}</code>）</b>，彻底兼顾经典 Salvo-12 垂挂气势与扩容管绝对零穿模。</p>
  </div>
</div>

<div class="foot">
  <div><b>接口与挂点契约</b>：后端统一对齐 12G 枪管外径 <code>Ø26.2 mm</code>（后重叠 <code>-0.2 cm</code>），前端内建 <code>Muzzle</code> / <code>AimGuide</code> 双挂点由 <code>M4MuzzleVisual.cpp</code> 自动读取，联机 3P 与枪匠棚拍一致。</div>
  <div>Shotgun Muzzles Concept R1 &nbsp;/&nbsp; Plate 02 of 04</div>
</div>
</body></html>'''

# ------------------------------------------------------------------------------
# PLATE 03: Same-Camera 1:1 Legacy UE Assets vs Upgraded Concept R1 (2x2 Split)
# ------------------------------------------------------------------------------
p3_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>{BASE_CSS}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}
.ccard{{height:482px;display:flex;flex-direction:column;justify-content:space-between}}
.chdr{{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}}
.chdr h3{{font-size:15px;letter-spacing:.3px}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:8px;height:352px}}
.pane{{position:relative;border:1px solid #d5dce0;background:#ece9e5;overflow:hidden;border-radius:2px}}
.pane img{{width:100%;height:100%;object-fit:contain;display:block}}
.pane .badge{{position:absolute;left:8px;top:8px}}
.cdiff{{margin-top:7px;background:#f6f8fa;border:1px solid #d8dee3;padding:7px 10px;border-radius:2px;font-size:11.8px;color:#343f47;line-height:1.5}}
.cdiff b{{color:#1a2024}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / 现役 UE 旧版资产 vs 升级方案 1:1 实寸对比（03/04）</div>
  <div class="meta">REAL UE5 LEGACY FBX EXPORT vs CONCEPT R1 &nbsp;/&nbsp; SILHOUETTE · PROPORTION · CNC FIDELITY</div>
</div>

<div class="grid2">
  <div class="card ccard">
    <div class="chdr"><h3>01 · 收束器（<code>shotgun_choke</code>）</h3><span class="tag tag-new">根治撞脸消音器！</span></div>
    <div class="pair">
      <div class="pane"><img src="{U['leg_ck']}"><span class="badge tag tag-old">现役旧版 · 250×46×64 mm</span></div>
      <div class="pane"><img src="{U['ck_hero']}"><span class="badge tag tag-new">升级 CK-12F · 118×31×29 mm</span></div>
    </div>
    <div class="cdiff"><b>跃升点</b>：旧版 25 cm 素灰方盒与霰弹消音器几乎完全撞脸（仅靠 3 条竖缝区分）；新版 <code>CK-12F</code> 回归真实 12G 精密延伸收束筒，18 孔剥杯泄压 + 金色缩口环 + 4 槽扳手冠，第一眼即知是高精度收束器。</div>
  </div>

  <div class="card ccard">
    <div class="chdr"><h3>02 · 鸟笼消焰器（<code>shotgun_birdcage_flash_hider</code>）</h3><span class="tag tag-new">双层破门鸟笼重构</span></div>
    <div class="pair">
      <div class="pane"><img src="{U['leg_bc']}"><span class="badge tag tag-old">现役旧版 · 76×35×35 mm</span></div>
      <div class="pane"><img src="{U['bc_hero']}"><span class="badge tag tag-new">升级 BC-12V · 78×34×31 mm</span></div>
    </div>
    <div class="cdiff"><b>跃升点</b>：旧版为单层光秃圆筒开 4 个单调椭圆洞且底部擦碰 Super90 扩容管；新版 <code>BC-12V</code> 增设内嵌烤钛分散核、6 齿斜切破门冠、六棱座+TiN 环+32 齿滚花与 6 点钟封闭防尘平底，细节密度飙升。</div>
  </div>

  <div class="card ccard">
    <div class="chdr"><h3>03 · 散弹枪消音器（<code>shotgun_suppressor</code>）</h3><span class="tag tag-new">模块化 Salvo-12 装甲化</span></div>
    <div class="pair">
      <div class="pane"><img src="{U['leg_sv']}"><span class="badge tag tag-old">现役旧版 · 280×59×82 mm</span></div>
      <div class="pane"><img src="{U['sv_hero']}"><span class="badge tag tag-new">升级 SV-12X · 242×48×70 mm</span></div>
    </div>
    <div class="cdiff"><b>跃升点</b>：旧版 280×82 mm 过度臃肿且通体平滑仅 3 条浅筋；新版 <code>SV-12X</code> 收紧至更协调的 242×70 mm，升级 4 段咬合 Ti-6Al-4V 钛骨 + DLC 散热凹槽装甲 + 双不锈钢外拉杆 + 烤钛枪口 + 6 前泄压槽 + 4 枚 TiN 栓。</div>
  </div>

  <div class="card ccard">
    <div class="chdr"><h3>04 · 鸭舌收束器（<code>shotgun_duckbill</code>）</h3><span class="tag tag-new">五轴 CNC 双翼导流</span></div>
    <div class="pair">
      <div class="pane"><img src="{U['leg_db']}"><span class="badge tag tag-old">现役旧版 · 109×70×31 mm</span></div>
      <div class="pane"><img src="{U['db_hero']}"><span class="badge tag tag-new">升级 DB-12W · 110×68×27 mm</span></div>
    </div>
    <div class="cdiff"><b>跃升点</b>：旧版仅素面单色铁铲加顶部 2 条浅印；新版 <code>DB-12W</code> 升级双侧钛合金加强夹板 + 6 组侧翼泄气窗 + DLC 防撞前唇 + 8 枚 TiN 内六角螺栓 + 腔内烤钛水平导流楔齿，从正面直观解释横向扇形散布。</div>
  </div>
</div>

<div class="foot">
  <div><b>对照来源</b>：左侧全部 4 份现役模型直接经 UE 5.8 无头导出自正式包（<code>SM_ShotgunChoke_Box01 / SM_ShotgunBirdcage01 / SM_ShotgunSuppressor01 / SM_ShotgunDuckbillV2</code>），同棚拍灯光 1:1 真实对比。</div>
  <div>Shotgun Muzzles Concept R1 &nbsp;/&nbsp; Plate 03 of 04</div>
</div>
</body></html>'''

# ------------------------------------------------------------------------------
# PLATE 04: 4-Quadrant Macro Craftsmanship & Cut-Stencil Typography Details
# ------------------------------------------------------------------------------
p4_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>{BASE_CSS}
.mac{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
.mitem{{height:480px;display:flex;flex-direction:column;justify-content:space-between}}
.mitem img{{width:100%;height:386px;object-fit:cover;display:block;background:#ece9e5;border:1px solid #d5dce0;border-radius:2px}}
.mcap{{margin-top:8px;font-size:14px;font-weight:700;display:flex;justify-content:space-between;align-items:center}}
.mcap b{{color:#c2272d;font-family:Bahnschrift,Arial}}
.mcap span.subt{{font:600 11.5px Bahnschrift,Arial;color:#5d6a74}}
.msub{{font-size:12px;color:#414c54;line-height:1.48;margin-top:3px}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / 核心硬表面 CNC 工艺、紧固件与切角工业字微距特写（04/04）</div>
  <div class="meta">MACRO CRAFTSMANSHIP INSPECTION &nbsp;/&nbsp; PORTS · BAFFLES · TIE-RODS · FASTENERS · STENCIL</div>
</div>

<div class="mac">
  <div class="card mitem">
    <img src="{U['mac_ck']}">
    <div>
      <div class="mcap"><span><b>A · CK-12F</b> 4 槽扳手冠、渐缩烤钛内喉与 18 孔剥杯泄压</span><span class="subt">FULL CHOKE TAPER</span></div>
      <div class="msub">前端 4 槽专用收束扳手缺口内嵌真实阶梯渐缩烤钛内衬（Ø19.0→Ø17.5 mm），配合三圈 22° 后掠剥杯泄压孔、16 槽前防滑环与 <code>/// CK-12F • FULL • 12GA</code> 斜面铭文。</div>
    </div>
  </div>

  <div class="card mitem">
    <img src="{U['mac_bc']}">
    <div>
      <div class="mcap"><span><b>B · BC-12V</b> 6 齿破门锯齿冠与双层烤钛消焰分散核</span><span class="subt">BREACHER BIRDCAGE</span></div>
      <div class="msub">近距可见外层 5 槽加强鸟笼肋与内层多排开孔热回火烤钛涡旋分散核的双层通透结构、前缘 6 枚斜切破门锯齿冠及 Ti-6Al-4V 装甲箍环。</div>
    </div>
  </div>

  <div class="card mitem">
    <img src="{U['mac_sv']}">
    <div>
      <div class="mcap"><span><b>C · SV-12X</b> 模块化钛灰骨节、不锈钢拉杆与 6 孔泄压前端盖</span><span class="subt">MODULAR SALVO-12</span></div>
      <div class="msub">上置烤钛 6 扇叶 12G 导流口 + 下置 6 孔 Flow-Through 泄压槽 + 4 枚香槟金 TiN 真内六角锁紧栓，侧壁不锈钢贯通拉杆串联四段 DLC 散热凹槽模块。</div>
    </div>
  </div>

  <div class="card mitem">
    <img src="{U['mac_db']}">
    <div>
      <div class="mcap"><span><b>D · DB-12W</b> 宽翼水平导流楔齿、钛夹板与 TiN 内六角螺栓</span><span class="subt">WIDE HORIZONTAL DISPERSION</span></div>
      <div class="msub">硬化 DLC 前防撞框内清晰呈现双道烤钛水平导流楔齿与上下导板，配合两侧钛合金加强夹板、6 组侧泄气窗、8 枚真内六角 TiN 螺栓与 <code>/// DB-12W • WIDE • 12GA</code> 顶面蚀刻。</div>
    </div>
  </div>
</div>

<div class="foot">
  <div><b>量产阶段前瞻（获批后执行 Model R2 + Game R3）</b>：单材质槽 4K Embree PBR（Draw Call 降 75%–83%）、显式 4-LOD Non-Nanite 零碰撞、双形态冷钢图标与 UE 5.8 D3D12 双枪实拍验收。</div>
  <div style="white-space:nowrap">Shotgun Muzzles Concept R1 &nbsp;/&nbsp; Plate 04 of 04</div>
</div>
</body></html>'''

edge = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft/Edge/Application/msedge.exe'
with sync_playwright() as api:
    br = api.chromium.launch(executable_path=str(edge), headless=True)
    for html_str, fname in [
        (p1_html, 'SG_MZ_01_Hero_Quartet'),
        (p2_html, 'SG_MZ_02_Orthographic'),
        (p3_html, 'SG_MZ_03_Legacy_Comparison'),
        (p4_html, 'SG_MZ_04_Macro_Details'),
    ]:
        hp = html_dir / f'{fname}.html'
        hp.write_text(html_str, encoding='utf-8')
        pg = br.new_page(viewport={'width': 1600, 'height': 1120}, device_scale_factor=2)
        pg.goto(hp.as_uri(), wait_until='load')
        pg.evaluate('() => document.fonts.ready')
        pg.screenshot(path=str(review_dir / f'{fname}.png'), animations='disabled')
        pg.close()
        print(f'PUBLISHED {review_dir / (fname + ".png")}', flush=True)
    br.close()

print('SHOTGUN_MUZZLES_4_PLATES_DONE', flush=True)
