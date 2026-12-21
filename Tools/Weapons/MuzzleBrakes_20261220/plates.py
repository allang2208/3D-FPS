"""FPSGAME | MB-01 & CB-01 Muzzle Brakes Concept R1 — Deluxe 4-Plate Review Sheet Composer.
Composites raw transparent Cycles studio renders onto pearl-neutral industrial sheets and renders
4 crisp 2x-DPI HTML/Playwright review plates in F:\FPSGAMEData\ArtReviews\Weapons\MuzzleBrakes_20261220\Concept_R1\.
"""
import sys, os
from pathlib import Path
import numpy as np, cv2
from playwright.sync_api import sync_playwright

sys.dont_write_bytecode = True
work = Path(sys.argv[1]).resolve()
review = Path(sys.argv[2]).resolve()
review.mkdir(parents=True, exist_ok=True)
comp_dir = work / 'Comp'
comp_dir.mkdir(exist_ok=True)

def make_bg(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.48, h * 0.36
    rx, ry = w * 0.74, h * 0.80
    d = np.clip(np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2), 0.0, 1.0)
    top_c = np.array([247, 244, 241], dtype=np.float32)
    edge_c = np.array([224, 219, 214], dtype=np.float32)
    return top_c[None, None, :] * (1.0 - d[:, :, None]) + edge_c[None, None, :] * d[:, :, None]

def comp_shot(name, shadow=False):
    src = work / f'{name}.png'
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
            cy_o = int(ys.max() + h * 0.025)
            rw = int((xs.max() - xs.min()) * 0.44)
            rh = max(14, int((ys.max() - ys.min()) * 0.11))
            sh = np.zeros((h, w), dtype=np.float32)
            cv2.ellipse(sh, (cx_o, min(h - 1, cy_o)), (rw, rh), -4, 0, 360, 0.20, -1)
            sh = cv2.GaussianBlur(sh, (0, 0), max(19, int(w * 0.022)))
            bg *= (1.0 - sh[:, :, None])
    a = rgba[:, :, 3:4].astype(np.float32) / 255.0
    comp = np.clip(rgba[:, :, :3].astype(np.float32) * a + bg * (1.0 - a), 0, 255).astype(np.uint8)
    out = comp_dir / f'{name}.png'
    cv2.imwrite(str(out), comp, [cv2.IMWRITE_PNG_COMPRESSION, 4])
    return out.as_uri()

U = {}
for k, sh in [
    ('mb_hero', True), ('cb_hero', True), ('leg_mb', True), ('leg_cb', True),
    ('mb_side', False), ('mb_top', False), ('mb_front', False),
    ('cb_side', False), ('cb_top', False), ('cb_front', False),
    ('mb_mac_a', False), ('mb_mac_b', False), ('cb_mac_a', False), ('cb_mac_b', False),
]:
    U[k] = comp_shot(k, sh)

BASE_CSS = '''
*{margin:0;padding:0;box-sizing:border-box}
body{background:#f2f4f5;font-family:"Microsoft YaHei",sans-serif;color:#1a2024;padding:30px 48px;overflow:hidden;position:relative}
.top{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #b3b9bc;padding-bottom:14px;margin-bottom:18px;position:relative}
.top:after{content:"";position:absolute;left:0;bottom:-2px;width:54px;height:3px;background:#c2272d}
.brand{display:flex;align-items:center;gap:16px;font-size:18px;font-weight:700;letter-spacing:1.4px}
.strike{display:inline-block;width:9px;height:20px;background:#242a2f;box-shadow:-13px 0 #242a2f,-26px 0 #c2272d;transform:skew(-25deg);margin-left:26px}
.meta{font:600 14px Bahnschrift,Arial;letter-spacing:1.8px;color:#566068}
.card{background:#fff;border:1px solid #c6cdd2;padding:10px}
.foot{position:absolute;left:48px;right:48px;bottom:20px;border-top:1px solid #b3b9bc;padding-top:10px;display:flex;justify-content:space-between;font-size:13px;color:#3d474e}
.foot b{color:#c2272d;font-family:Bahnschrift,Arial}
.tag{display:inline-block;padding:2px 8px;font:700 12px Bahnschrift,Arial;letter-spacing:1px;border-radius:2px;color:#fff}
.tag-mb{background:#232a30}
.tag-cb{background:#9b7328}
.swatches{display:flex;gap:10px;margin-top:8px;flex-wrap:wrap}
.sw{display:flex;align-items:center;gap:6px;font-size:11.5px;color:#455058}
.sw i{display:inline-block;width:14px;height:14px;border:1px solid rgba(0,0,0,.22);border-radius:2px}
'''

# PLATE 01: Hero Concept Duo (MB-01 & CB-01 Side-by-Side)
p1_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>{BASE_CSS}
body{{width:1600px;height:1120px}}
.duo{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}
.hero-img{{width:100%;height:500px;object-fit:cover;display:block;background:#ebe8e4}}
.hdr{{display:flex;justify-content:space-between;align-items:center;margin:10px 0 6px}}
.hdr h2{{font-size:20px;letter-spacing:.8px}}
.desc{{font-size:13px;color:#434e56;line-height:1.55;margin-bottom:10px}}
.specs{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:8px}}
.sp{{background:#f5f7f8;border:1px solid #d5dce0;padding:7px 9px}}
.sp b{{display:block;font-size:11px;color:#62707a;letter-spacing:.6px}}
.sp span{{font:700 14px Bahnschrift,"Microsoft YaHei";color:#1a2024}}
.pts{{margin-top:10px;padding-left:16px;font-size:12.5px;color:#333d44;line-height:1.65}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / 枪口制退器（M7-3B）&amp; 竞赛制退器（KRS-42）精致概念设计图</div>
  <div class="meta">CONCEPT R1 &nbsp;/&nbsp; SHARED CNC FAMILY DNA &amp; CUT-STENCIL FONT</div>
</div>
<div class="duo">
  <div class="card">
    <img class="hero-img" src="{U['mb_hero']}">
    <div class="hdr"><h2>M7-3B · 战术三腔枪口制退器 <small style="color:#65717a;font-size:13px">(brake)</small></h2><span class="tag tag-mb">标准战术级 · 14 枪支持</span></div>
    <div class="desc">对应游戏文案「三组侧孔制退结构」。采用氮化石墨黑 4140 军工钢八角削切主腔，内置 14° 后掠导气隔板与顶置 6 孔抑跳喷口，配 36 齿正时滚花环、双扳手平切面、不锈钢压溃垫片与四齿锯齿战术冠口。</div>
    <div class="specs">
      <div class="sp"><b>外包络（严格锁死旧模）</b><span>78.0 × Ø32.4 mm</span></div>
      <div class="sp"><b>枪管口径 / 轴向</b><span>Ø11.4 mm 贯通膛孔</span></div>
      <div class="sp"><b>属性定位</b><span>伤+5% / 后坐-15% / 稳+10%</span></div>
    </div>
    <ul class="pts">
      <li><b>切角工业字</b>：45° 上斜切面蚀刻 <code>/// M7-3B · TACTICAL · MULTI-CAL</code>，顶部 12 点绯红正时标。</li>
      <li><b>性能与适配</b>：覆盖 11 支长枪 + 3 支手枪（M1911 / G18 / PitViper 2011 紧凑缩比）。</li>
    </ul>
    <div class="swatches">
      <div class="sw"><i style="background:#1c2025"></i>氮化石墨黑钢</div>
      <div class="sw"><i style="background:#3e454d"></i>枪灰倒角加强肋</div>
      <div class="sw"><i style="background:#8a9096"></i>不锈钢压溃垫片</div>
      <div class="sw"><i style="background:#b82020"></i>绯红正时指示标</div>
    </div>
  </div>
  <div class="card">
    <img class="hero-img" src="{U['cb_hero']}">
    <div class="hdr"><h2>KRS-42 · 钛合金竞赛制退器 <small style="color:#65717a;font-size:13px">(titanium_brake)</small></h2><span class="tag tag-cb">竞赛钛合金级 · 10 长枪支持</span></div>
    <div class="desc">对应游戏文案「嵌边围住侧向排气孔，金属切面层次分明」。采用航空 Ti-6Al-4V 原色拉丝钛合金多切面棱柱主体，两侧嵌入深色 DLC 锁扣式排气孔嵌边与香槟金 TiN 微嵌条，内部配烤钛色后掠人字隔板与顶置 4 孔六角内槽调压螺钉。</div>
    <div class="specs">
      <div class="sp"><b>外包络（严格锁死旧模）</b><span>74.5 × 36.4 × 32.0 mm</span></div>
      <div class="sp"><b>核心识别特征</b><span>DLC 嵌边 + TiN 锁环 + 调压钉</span></div>
      <div class="sp"><b>属性定位</b><span>伤+12% / 后坐-20% / 稳+20%</span></div>
    </div>
    <ul class="pts">
      <li><b>切角工业字</b>：39° 上斜钛面深激光蚀刻 <code>/// KRS-42 · TI-6AL-4V · COMP 3G</code>（钴蓝主杠）。</li>
      <li><b>一眼区分档位</b>：冷银钛合金多切面 + 深黑嵌边 + 香槟金 TiN 与 M7-3B 战术全黑形成鲜明视觉分层。</li>
    </ul>
    <div class="swatches">
      <div class="sw"><i style="background:#a3aab2"></i>Ti-6Al-4V 拉丝钛</div>
      <div class="sw"><i style="background:#181c22"></i>DLC 碳黑嵌边框</div>
      <div class="sw"><i style="background:#c5a055"></i>TiN 香槟金锁环/调压钉</div>
      <div class="sw"><i style="background:#3364a8"></i>烤蓝竞赛标识杠</div>
    </div>
  </div>
</div>
<div class="foot">
  <div><b>设计阶段声明</b>：本图集为 <code>Concept R1</code> 概念拍板方案（采用独立军标/工坊型号 <code>M7-3B</code> &amp; <code>KRS-42</code>，沿用家族 CNC 与切角工业字库），尚未改正式游戏资产。</div>
  <div>M7-3B &amp; KRS-42 &nbsp;/&nbsp; Plate 01 of 04</div>
</div>
</body></html>'''

# PLATE 02: Precision Engineering Orthographic Views (Both MB-01 & CB-01)
p2_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>{BASE_CSS}
body{{width:1600px;height:1120px}}
.row-lbl{{font-size:15px;font-weight:700;margin:0 0 8px;display:flex;align-items:center;gap:10px}}
.row-lbl b{{color:#c2272d;font-family:Bahnschrift,Arial}}
.ortho{{display:grid;grid-template-columns:1.52fr 1.52fr 0.86fr;gap:14px;margin-bottom:22px}}
.ortho .card{{padding:8px}}
.ortho img{{width:100%;height:310px;object-fit:contain;display:block;background:#e6e2dd}}
.ocap{{margin-top:6px;font-size:12.5px;font-weight:700;display:flex;justify-content:space-between;color:#273038}}
.ocap span{{color:#63707a;font-family:Bahnschrift,Arial;font-weight:600}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / M7-3B &amp; KRS-42 正交工程三视图与外包络尺寸核验</div>
  <div class="meta">ORTHOGRAPHIC BLUEPRINT &nbsp;/&nbsp; 1:1 LEGACY ENVELOPE &amp; COLLAR PARITY</div>
</div>
<div class="row-lbl"><b>01</b> M7-3B 枪口制退器（<code>brake</code> · 全长 78.0 mm × 最大 Ø32.4 mm · 后端锁套 10.0 mm + 枪口延伸 68.0 mm）</div>
<div class="ortho">
  <div class="card"><img src="{U['mb_side']}"><div class="ocap">左视（Port Side）<span>78.0 × 30.4 mm · 三组侧向制退腔</span></div></div>
  <div class="card"><img src="{U['mb_top']}"><div class="ocap">俯视（Top Plan）<span>78.0 × 32.4 mm · 6 孔顶置抑跳喷口</span></div></div>
  <div class="card"><img src="{U['mb_front']}"><div class="ocap">正视（Muzzle Crown）<span>Ø11.4 mm 贯通膛孔 + 四齿冠</span></div></div>
</div>
<div class="row-lbl"><b>02</b> KRS-42 竞赛制退器（<code>titanium_brake</code> · 全长 74.5 mm × 宽 36.4 mm × 高 32.0 mm · 后锁母 2.0 mm + 前伸 72.5 mm）</div>
<div class="ortho">
  <div class="card"><img src="{U['cb_side']}"><div class="ocap">左视（Port Side）<span>74.5 × 32.0 mm · DLC 嵌边 + 39° 蚀刻面</span></div></div>
  <div class="card"><img src="{U['cb_top']}"><div class="ocap">俯视（Top Plan）<span>74.5 × 36.4 mm · 4 枚 TiN 内六角调压钉</span></div></div>
  <div class="card"><img src="{U['cb_front']}"><div class="ocap">正视（Muzzle Crown）<span>Ø12.0 mm 扩压膛杯 + 多切面棱柱</span></div></div>
</div>
<div class="foot">
  <div><b>接驳保证</b>：两款制退器轴向起点、后端螺纹锁套外径与前端枪口火光坐标均严格锁定现役 <code>M4MuzzleVisual.cpp</code> 契约（<code>6.80 cm / 7.25 cm</code>）。</div>
  <div>M7-3B &amp; KRS-42 &nbsp;/&nbsp; Plate 02 of 04</div>
</div>
</body></html>'''

# PLATE 03: Same-Camera Legacy vs Upgraded Side-by-Side Comparison (2x2)
p3_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>{BASE_CSS}
body{{width:1600px;height:1120px}}
.cmp{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
.cmp img{{width:100%;height:390px;object-fit:cover;display:block;background:#ebe8e4}}
.ccap{{margin-top:8px;font-size:15px;font-weight:700;display:flex;justify-content:space-between;align-items:center}}
.csub{{font-size:12.5px;color:#556068;margin-top:3px}}
.badge-old{{background:#7a848d;color:#fff;padding:2px 8px;font:700 11.5px Bahnschrift,Arial;border-radius:2px}}
.badge-new{{background:#c2272d;color:#fff;padding:2px 8px;font:700 11.5px Bahnschrift,Arial;border-radius:2px}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / 现役旧版 vs 升级方案同机位等比例对照</div>
  <div class="meta">SAME-CAMERA 1:1 COMPARISON &nbsp;/&nbsp; IDENTICAL LENGTH &amp; BARREL INTERFACE</div>
</div>
<div class="cmp">
  <div class="card"><img src="{U['leg_mb']}"><div class="ccap">现役旧版 · 枪口制退器（SM_*_brake）<span class="badge-old">LEGACY</span></div><div class="csub">单一平滑圆柱 + 3 个平直方孔，缺乏隔板斜角、抑跳孔、扳手平切面与工业字细节。</div></div>
  <div class="card"><img src="{U['mb_hero']}"><div class="ccap">升级方案 · M7-3B 战术三腔制退器<span class="badge-new">UPGRADED M7-3B</span></div><div class="csub">八角削切硬表面 + 三组 14° 后掠隔板 + 顶置 6 孔抑跳 + 36 齿滚花环 + 压溃垫片 + 四齿战术冠 + 切角工业字。</div></div>
  <div class="card"><img src="{U['leg_cb']}"><div class="ccap">现役旧版 · 竞赛制退器（SM_*_titanium_brake）<span class="badge-old">LEGACY</span></div><div class="csub">素面亮灰圆筒 + 3 个大矩形缺口与简易十边形螺母，无独立嵌边框、无切面层次与调压细节。</div></div>
  <div class="card"><img src="{U['cb_hero']}"><div class="ccap">升级方案 · KRS-42 钛合金竞赛制退器<span class="badge-new">UPGRADED KRS-42</span></div><div class="csub">Ti-6Al-4V 八切面棱柱 + DLC 独立嵌边围框 + 烤钛人字隔板 + 4 枚 TiN 顶置调压螺钉 + 10 棱锁母 + 切角工业字。</div></div>
</div>
<div class="foot">
  <div><b>同尺度核验</b>：上下两组均在 Blender 中完全重合挂载原点与枪口轴向，升级款在严格不超原包络前提下实现结构与材质层级跃升。</div>
  <div>M7-3B &amp; KRS-42 &nbsp;/&nbsp; Plate 03 of 04</div>
</div>
</body></html>'''

# PLATE 04: 4-Panel Macro Engineering Details
p4_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>{BASE_CSS}
body{{width:1600px;height:1120px}}
.mac{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
.mac img{{width:100%;height:390px;object-fit:cover;display:block;background:#ebe8e4}}
.mcap{{margin-top:8px;font-size:14.5px;font-weight:700;display:flex;justify-content:space-between}}
.mcap b{{color:#c2272d;font-family:Bahnschrift,Arial}}
.msub{{font-size:12.5px;color:#556068;margin-top:3px}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / M7-3B &amp; KRS-42 核心工业结构微距特写</div>
  <div class="meta">MACRO ENGINEERING DETAILS &nbsp;/&nbsp; BAFFLES · BEZELS · FASTENERS · STENCIL</div>
</div>
<div class="mac">
  <div class="card"><img src="{U['mb_mac_a']}"><div class="mcap"><span><b>01</b> M7-3B 三组后掠制退腔、锯齿冠与切角工业字</span><span>45° UPPER BEVEL</span></div><div class="msub">内置 14° 后掠导气隔板与阶梯倒角腔框，清晰呈现 <code>/// M7-3B · TACTICAL · MULTI-CAL</code> 蚀刻字样与四齿冠口。</div></div>
  <div class="card"><img src="{U['mb_mac_b']}"><div class="mcap"><span><b>02</b> M7-3B 后置 36 齿正时滚花、扳手切面与压溃垫片</span><span>BARREL INTERFACE</span></div><div class="msub">19 mm 双侧扳手平切面、36 齿细滚花定位环、不锈钢压溃垫片与 12 点绯红正时指示标。</div></div>
  <div class="card"><img src="{U['cb_mac_a']}"><div class="mcap"><span><b>03</b> KRS-42 DLC 排气孔嵌边、烤钛隔板与 39° 钛面蚀刻</span><span>TI-6AL-4V COMP</span></div><div class="msub">深黑 DLC 独立围框（「嵌边」）+ 香槟金微嵌条、腔内热回火渐变钛合金人字隔板及 <code>/// KRS-42 · TI-6AL-4V</code> 铭文。</div></div>
  <div class="card"><img src="{U['cb_mac_b']}"><div class="mcap"><span><b>04</b> KRS-42 顶置 4 孔六角调压钉、TiN 锁环与十棱锁母</span><span>GAS TUNING RAIL</span></div><div class="msub">竞赛级 4 枚真实 3D 内六角 TiN 调压螺钉、带 4 孔勾扳手孔的香槟金锁环与 10 棱精铣锁紧螺母。</div></div>
</div>
<div class="foot">
  <div><b>工艺前瞻</b>：概念审定后将按 4K PBR 全流程、高密 UV、3 档 LOD 与全枪枪口接驳适配标准进入 <code>Model R2</code> 生产。</div>
  <div>M7-3B &amp; KRS-42 &nbsp;/&nbsp; Plate 04 of 04</div>
</div>
</body></html>'''

edge = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft/Edge/Application/msedge.exe'
with sync_playwright() as api:
    br = api.chromium.launch(executable_path=str(edge), headless=True)
    for html_str, fname in [
        (p1_html, 'MB_CB_01_Hero_Duo'),
        (p2_html, 'MB_CB_02_Orthographic'),
        (p3_html, 'MB_CB_03_Legacy_Comparison'),
        (p4_html, 'MB_CB_04_Macro_Details'),
    ]:
        hp = work / f'{fname}.html'
        hp.write_text(html_str, encoding='utf-8')
        pg = br.new_page(viewport={'width': 1600, 'height': 1120}, device_scale_factor=2)
        pg.goto(hp.as_uri(), wait_until='load')
        pg.evaluate('() => document.fonts.ready')
        pg.screenshot(path=str(review / f'{fname}.png'), animations='disabled')
        pg.close()
        print(f'published {fname}.png', flush=True)
    br.close()

print('MUZZLE_BRAKES_PLATES_DONE', flush=True)
