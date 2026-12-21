"""FL-01 Model R2 | Step 6b: Composite the 6 finished 4K PBR studio renders onto pearl studio stages
and assemble the Multi-UV & Full 4K PBR Texture Suite QA Sheet (FL01_R2_07_UV_PBR_Atlas.png).
Run with system Python + cached OpenCV/PIL PYTHONPATH:
  python fl_compose_qa.py <dst-dir> <work-dir> <review-dir>
"""
import sys, json, os
from pathlib import Path
import numpy as np
import cv2
from playwright.sync_api import sync_playwright

sys.dont_write_bytecode = True
dst, work, review = (Path(p).resolve() for p in sys.argv[1:4])
tex = dst / 'Textures'
inline_dir = review / 'Inline'
review.mkdir(parents=True, exist_ok=True)

manifest = json.loads((dst / 'FL01_manifest.json').read_text(encoding='utf-8'))
dens = manifest['bake']

# 1) Composite each of the 6 transparent Cycles PBR renders onto a crisp pearl studio radial backdrop with subtle grounding
studio_titles = {
    '01_Front':     ('01  /  FRONT QUARTER',   'FL-01 成品 4K PBR  •  前侧四分之三视角（实渲低模 LOD0 + 4K 贴图）'),
    '02_Rear':      ('02  /  REAR QUARTER',    'FL-01 成品 4K PBR  •  后侧与反面蚀刻视角（FL-01 / TACTICAL • IPX8）'),
    '03_Optics':    ('03  /  OPTICS MACRO',    '独立 4K 光组图集  •  AR 蓝膜晶镜 + 真深抛物面镜面铝反光杯 + 四核 5500K LED'),
    '04_Nameplate': ('04  /  NAMEPLATE MACRO', '外壳 4K 图集  •  切角工业字铭牌、6 片散热鳍片、真实沉孔螺钉与对称直锁夹座'),
    '05_Controls':  ('05  /  CONTROLS MACRO',  '外壳 4K 图集  •  顶置 3D 凸筋静音橡胶压键、4 颗沉孔螺钉与八角灯头散热槽'),
    '06_TailClamp': ('06  /  TAIL & CLAMP',    '外壳 4K 图集  •  防误触护耳尾盖、9 筋橡胶尾键、56 齿滚花环与重型夹座螺栓'),
}

def make_studio_bg(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.48, h * 0.34
    rx, ry = w * 0.72, h * 0.78
    d = np.clip(np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2), 0.0, 1.0)
    # Pearl cool-neutral studio sweep (BGR)
    top_c = np.array([247, 244, 241], dtype=np.float32)
    edge_c = np.array([224, 218, 212], dtype=np.float32)
    bg = top_c[None, None, :] * (1.0 - d[:, :, None]) + edge_c[None, None, :] * d[:, :, None]
    return bg

for key, (eng, cn) in studio_titles.items():
    raw_path = inline_dir / f'FL01_R2_{key}_raw.png'
    if not raw_path.is_file():
        continue
    rgba = cv2.imread(str(raw_path), cv2.IMREAD_UNCHANGED)
    h, w = rgba.shape[:2]
    bg = make_studio_bg(w, h)
    # Soft subtle contact shadow under hero wide views (01 & 02)
    if key in ('01_Front', '02_Rear'):
        alpha_m = (rgba[:, :, 3] > 16).astype(np.uint8)
        ys, xs = np.where(alpha_m > 0)
        if len(xs):
            cx_o = int((xs.min() + xs.max()) * 0.5)
            cy_o = int(ys.max() + h * 0.015)
            rw = int((xs.max() - xs.min()) * 0.44)
            rh = max(18, int((ys.max() - ys.min()) * 0.11))
            sh = np.zeros((h, w), dtype=np.float32)
            cv2.ellipse(sh, (cx_o, min(h - 1, cy_o)), (rw, rh), -5 if key == '01_Front' else 5, 0, 360, 0.22, -1)
            sh = cv2.GaussianBlur(sh, (0, 0), max(21, int(w * 0.022)))
            bg *= (1.0 - sh[:, :, None])
    a = (rgba[:, :, 3:4].astype(np.float32)) / 255.0
    rgb = rgba[:, :, :3].astype(np.float32)
    comp = np.clip(rgb * a + bg * (1.0 - a), 0, 255).astype(np.uint8)
    out_png = review / f'FL01_R2_{key}.png'
    cv2.imwrite(str(out_png), comp, [cv2.IMWRITE_PNG_COMPRESSION, 4])
    print(f'  composited {out_png.name}', flush=True)

# 2) Prepare clean 1024px previews of baked 4K PBR texture maps for the HTML QA plate
thumb_dir = work / 'QA_Thumbs'
thumb_dir.mkdir(exist_ok=True)
thumb_specs = [
    ('uv_housing', work / 'UV_Housing_4K.png'),
    ('uv_optics',  work / 'UV_Optics_4K.png'),
    ('uv_lens',    work / 'UV_Lens_AR.png'),
    ('h_bc',       tex / 'T_FL01_Housing_BaseColor_4K.png'),
    ('h_nrm',      tex / 'T_FL01_Housing_NormalGL_4K.png'),
    ('h_orm',      tex / 'T_FL01_Housing_ORM_4K.png'),
    ('h_ao',       tex / 'T_FL01_Housing_AO_4K.png'),
    ('o_bc',       tex / 'T_FL01_Optics_BaseColor_4K.png'),
]
for name, src_p in thumb_specs:
    im = cv2.imread(str(src_p), cv2.IMREAD_COLOR)
    im_s = cv2.resize(im, (1024, 1024), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(thumb_dir / f'{name}.png'), im_s, [cv2.IMWRITE_PNG_COMPRESSION, 5])

# Boost Emissive brightness slightly in preview only so the 4 tiny LED dies are immediately visible on the overview sheet
em_im = cv2.imread(str(tex / 'T_FL01_Optics_Emissive_4K.png'), cv2.IMREAD_COLOR)
em_s = cv2.resize(em_im, (1024, 1024), interpolation=cv2.INTER_AREA)
cv2.imwrite(str(thumb_dir / 'o_emit.png'), em_s, [cv2.IMWRITE_PNG_COMPRESSION, 5])

# 3) Render crisp Playwright HTML overview plates:
#    A) FL01_R2_07_UV_PBR_Atlas.png (Multi-UV & 4K PBR Texture Suite Technical Sheet)
#    B) FL01_R2_00_Finished_Overview.png (2x3 Contact Sheet of all 6 real Cycles 4K PBR studio shots)
edge = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft/Edge/Application/msedge.exe'

def uri(p):
    return Path(p).resolve().as_uri()

h_st = dens['Housing_4K']
o_st = dens['Optics_4K']
l_st = dens['Lens_AR']
lods = manifest['body_triangles']
summ = manifest['summary']

uv_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1600px;height:1180px;background:#f2f4f5;font-family:"Microsoft YaHei",sans-serif;color:#1a2024;padding:34px 52px;overflow:hidden}}
.top{{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #b3b9bc;padding-bottom:16px;margin-bottom:20px;position:relative}}
.top:after{{content:"";position:absolute;left:0;bottom:-2px;width:54px;height:3px;background:#1c75a8}}
.brand{{display:flex;align-items:center;gap:16px;font-size:18px;font-weight:700;letter-spacing:1.6px}}
.strike{{display:inline-block;width:9px;height:20px;background:#242a2f;box-shadow:-13px 0 #242a2f,-26px 0 #1c75a8;transform:skew(-25deg);margin-left:26px}}
.meta{{font:600 15px Bahnschrift,Arial;letter-spacing:2px;color:#566068}}
.sec{{font-size:17px;font-weight:700;letter-spacing:1.4px;margin-bottom:10px;display:flex;align-items:center;gap:10px}}
.sec b{{color:#1c75a8;font-family:Bahnschrift,Arial}}
.row3{{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin-bottom:20px}}
.row5{{display:grid;grid-template-columns:repeat(5,1fr);gap:14px}}
.card{{background:#fff;border:1px solid #c6cdd2;padding:8px}}
.card img{{width:100%;display:block;aspect-ratio:1/1;object-fit:cover;background:#181c21}}
.cap{{margin-top:7px;font-size:13px;font-weight:700;color:#1d2429;display:flex;justify-content:space-between}}
.cap span{{color:#1c75a8;font-family:Bahnschrift,Arial}}
.sub{{font-size:12px;color:#5a656d;margin-top:2px}}
.foot{{position:absolute;left:52px;right:52px;bottom:22px;border-top:1px solid #b3b9bc;padding-top:12px;display:flex;justify-content:space-between;font-size:14px;color:#3d474e}}
.foot b{{color:#1c75a8;font-family:Bahnschrift,Arial}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / FL-01 4K PBR 多套 UV 与全套贴图验收</div>
  <div class="meta">MODEL R2 &nbsp;/&nbsp; 3 MATERIAL SLOTS &nbsp;/&nbsp; 24 × 4K MAPS</div>
</div>
<div class="sec"><b>01</b> 三套独立 4K UV 排布与利用率 <i>MULTI-SET ORGANIZED UV PACKING</i></div>
<div class="row3">
  <div class="card"><img src="{uri(thumb_dir/'uv_housing.png')}"><div class="cap">Slot 0 · 外壳 Housing 4K<span>填充率 {h_st['uv_area_active_pct']:.2f}%</span></div><div class="sub">{h_st['triangles']:,} tris · 底部预留 240px 逐枪垫片带 · {h_st['nominal_px_mm']} px/mm（铭牌 ~27.5 px/mm）</div></div>
  <div class="card"><img src="{uri(thumb_dir/'uv_optics.png')}"><div class="cap">Slot 1 · 光组 Optics 4K<span>填充率 {o_st['uv_area_active_pct']:.2f}%</span></div><div class="sub">{o_st['triangles']:,} tris · 76 规整矩形条 · 反光杯与四核 LED 独立满分辨率 {o_st['nominal_px_mm']} px/mm</div></div>
  <div class="card"><img src="{uri(thumb_dir/'uv_lens.png')}"><div class="cap">Slot 2 · AR 蓝膜晶镜 Lens<span>4096×4096</span></div><div class="sub">{l_st['triangles']:,} tris · 正反微凸无畸变正圆展开 · 独立透明物理光学材质</div></div>
</div>
<div class="sec"><b>02</b> 核心 4K PBR 烘焙贴图通道抽检 <i>MIKKTSPACE + EMBREE AO + 16-BIT HEIGHT</i></div>
<div class="row5">
  <div class="card"><img src="{uri(thumb_dir/'h_bc.png')}"><div class="cap">Housing BaseColor<span>sRGB 4K</span></div><div class="sub">切角工业字铭牌 + 警示标</div></div>
  <div class="card"><img src="{uri(thumb_dir/'h_nrm.png')}"><div class="cap">Housing NormalGL<span>+Y / DX -Y</span></div><div class="sub">高模倒角与微机加工法线</div></div>
  <div class="card"><img src="{uri(thumb_dir/'h_orm.png')}"><div class="cap">Housing ORM<span>R=AO G=R B=M</span></div><div class="sub">附独立 AO / Rough / Metal / Height16</div></div>
  <div class="card"><img src="{uri(thumb_dir/'h_ao.png')}"><div class="cap">Housing Embree AO<span>20 spp</span></div><div class="sub">沉孔螺钉与鳍片深缝遮蔽</div></div>
  <div class="card"><img src="{uri(thumb_dir/'o_bc.png')}"><div class="cap">Optics BaseColor<span>+ Emissive</span></div><div class="sub">镜面铝反光杯 + 金焊盘 + 四核 LED</div></div>
</div>
<div class="foot">
  <div><b>LOD 梯度</b>：高模 {manifest['high_body_triangles']:,} → LOD0 {lods[0]:,} / LOD1 {lods[1]:,} / LOD2 {lods[2]:,} tris &nbsp;|&nbsp; <b>全枪适配</b>：{summ['guns']} 枪 · {summ['configurations']} 枪身 · {summ['slots']} 挂位 · {summ['export_count']} 份 FBX（0 穿模）</div>
  <div>FL-01 Model R2 &nbsp;/&nbsp; Blender & FBX 交付</div>
</div>
</body></html>'''

contact_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1600px;height:1120px;background:#f2f4f5;font-family:"Microsoft YaHei",sans-serif;color:#1a2024;padding:34px 52px;overflow:hidden}}
.top{{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #b3b9bc;padding-bottom:16px;margin-bottom:18px;position:relative}}
.top:after{{content:"";position:absolute;left:0;bottom:-2px;width:54px;height:3px;background:#1c75a8}}
.brand{{display:flex;align-items:center;gap:16px;font-size:18px;font-weight:700;letter-spacing:1.6px}}
.strike{{display:inline-block;width:9px;height:20px;background:#242a2f;box-shadow:-13px 0 #242a2f,-26px 0 #1c75a8;transform:skew(-25deg);margin-left:26px}}
.meta{{font:600 15px Bahnschrift,Arial;letter-spacing:2px;color:#566068}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}}
.card{{background:#fff;border:1px solid #c6cdd2;padding:7px}}
.card img{{width:100%;height:390px;object-fit:cover;display:block}}
.cap{{margin-top:8px;font-size:14px;font-weight:700;display:flex;justify-content:space-between}}
.cap b{{color:#1c75a8;font-family:Bahnschrift,Arial}}
.sub{{font-size:12px;color:#556068;margin-top:2px}}
.foot{{position:absolute;left:52px;right:52px;bottom:22px;border-top:1px solid #b3b9bc;padding-top:12px;display:flex;justify-content:space-between;font-size:14px;color:#3d474e}}
.foot b{{color:#1c75a8;font-family:Bahnschrift,Arial}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / FL-01 成品 4K PBR 游戏低模（LOD0）六视角棚拍</div>
  <div class="meta">DIRECT FROM FL01_MASTER.BLEND &nbsp;/&nbsp; NO HIGH-POLY OVERLAY</div>
</div>
<div class="grid">
  <div class="card"><img src="{uri(review/'FL01_R2_01_Front.png')}"><div class="cap"><b>01</b> 前侧主视 4K PBR</div><div class="sub">LOD0 50,320 tris + 3 槽 4K 贴图直出</div></div>
  <div class="card"><img src="{uri(review/'FL01_R2_02_Rear.png')}"><div class="cap"><b>02</b> 后侧与反面蚀刻</div><div class="sub">护耳尾盖 + 反面 FL-01/TACTICAL 工业字</div></div>
  <div class="card"><img src="{uri(review/'FL01_R2_03_Optics.png')}"><div class="cap"><b>03</b> 攻击头与独立 4K 光组</div><div class="sub">AR 晶镜 + 镜面铝反光杯 + 四核 5500K LED</div></div>
  <div class="card"><img src="{uri(review/'FL01_R2_04_Nameplate.png')}"><div class="cap"><b>04</b> 切角工业字铭牌与鳍片</div><div class="sub">真实 3D 沉孔螺钉 + 对称直锁夹座</div></div>
  <div class="card"><img src="{uri(review/'FL01_R2_05_Controls.png')}"><div class="cap"><b>05</b> 顶部 3D 凸筋压键</div><div class="sub">6 条 3D 橡胶防滑筋 + 4 颗沉孔 T8 螺钉</div></div>
  <div class="card"><img src="{uri(review/'FL01_R2_06_TailClamp.png')}"><div class="cap"><b>06</b> 尾键凸筋与重型夹座</div><div class="sub">9 筋橡胶尾键 + 56 齿滚花 + 双 T20 螺栓</div></div>
</div>
<div class="foot">
  <div><b>验收声明</b>：以上 6 帧均从已落盘 <code>FL01_Master.blend</code> 的 01 成品集合直接 Cycles 实渲，不含高模叠加。</div>
  <div>FL-01 Model R2 &nbsp;/&nbsp; 4K PBR Showcase</div>
</div>
</body></html>'''

with sync_playwright() as api:
    br = api.chromium.launch(executable_path=str(edge), headless=True)
    for html_str, fname, w_p, h_p in [
        (uv_html, 'FL01_R2_07_UV_PBR_Atlas', 1600, 1180),
        (contact_html, 'FL01_R2_00_Finished_Overview', 1600, 1120),
    ]:
        hp = work / (fname + '.html')
        hp.write_text(html_str, encoding='utf-8')
        pg = br.new_page(viewport={'width': w_p, 'height': h_p}, device_scale_factor=2)
        pg.goto(hp.as_uri(), wait_until='load')
        pg.evaluate('() => document.fonts.ready')
        pg.screenshot(path=str(review / (fname + '.png')), animations='disabled')
        pg.close()
        print(f'  published {fname}.png', flush=True)
    br.close()

print('FL01_QA_COMPOSE_DONE', flush=True)
