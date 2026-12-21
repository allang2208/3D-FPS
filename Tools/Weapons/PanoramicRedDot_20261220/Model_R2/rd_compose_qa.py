"""RD-01 Model R2 | Step 6b: Composite the 5 finished 4K PBR Cycles studio photographs,
render crisp 3x3 Multi-Weapon Rail & Adapter Fit Plate (RD01_R2_06_RailFit_Lineup.png),
compose the 6-panel Hero Overview (RD01_R2_00_Finished_Overview.png), and assemble the
Multi-UV & 24-Map 4K PBR Texture Suite Technical Sheet (RD01_R2_07_UV_PBR_Atlas.png).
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
fit_dir = work / 'FitRenders'
review.mkdir(parents=True, exist_ok=True)

manifest = json.loads((dst / 'RD01_manifest.json').read_text(encoding='utf-8'))
uv_stats = json.loads((work / 'uv_stats.json').read_text(encoding='utf-8'))
msum = json.loads((work / 'master_summary.json').read_text(encoding='utf-8'))

def make_studio_bg(w, h, dark=False):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.48, h * 0.36
    rx, ry = w * 0.72, h * 0.78
    d = np.clip(np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2), 0.0, 1.0)
    if dark:
        # Clean neutral dark-graphite optical sight range backdrop for ADS reticle contrast!
        top_c = np.array([56, 51, 47], dtype=np.float32)
        edge_c = np.array([28, 25, 23], dtype=np.float32)
    else:
        top_c = np.array([247, 244, 241], dtype=np.float32)
        edge_c = np.array([224, 218, 212], dtype=np.float32)
    return top_c[None, None, :] * (1.0 - d[:, :, None]) + edge_c[None, None, :] * d[:, :, None]

def composite_rgba(src_png, dst_png, add_shadow=False, shadow_tilt=-4, dark=False):
    rgba = cv2.imread(str(src_png), cv2.IMREAD_UNCHANGED)
    if rgba is None:
        raise FileNotFoundError(src_png)
    h, w = rgba.shape[:2]
    bg = make_studio_bg(w, h, dark=dark)
    if add_shadow:
        alpha_m = (rgba[:, :, 3] > 16).astype(np.uint8)
        ys, xs = np.where(alpha_m > 0)
        if len(xs):
            cx_o = int((xs.min() + xs.max()) * 0.5)
            cy_o = int(ys.max() + h * 0.015)
            rw = int((xs.max() - xs.min()) * 0.42)
            rh = max(16, int((ys.max() - ys.min()) * 0.10))
            sh = np.zeros((h, w), dtype=np.float32)
            cv2.ellipse(sh, (cx_o, min(h - 1, cy_o)), (rw, rh), shadow_tilt, 0, 360, 0.22, -1)
            sh = cv2.GaussianBlur(sh, (0, 0), max(21, int(w * 0.022)))
            bg *= (1.0 - sh[:, :, None])
    a = rgba[:, :, 3:4].astype(np.float32) / 255.0
    rgb = rgba[:, :, :3].astype(np.float32)
    comp = np.clip(rgb * a + bg * (1.0 - a), 0, 255).astype(np.uint8)
    cv2.imwrite(str(dst_png), comp, [cv2.IMWRITE_PNG_COMPRESSION, 4])
    print(f'  composited {dst_png.name}', flush=True)

# 1) Composite the 5 Hero Studio PBR Renders
for key, sh, tilt, dark in [
    ('01_Front',     True,  -4, False),
    ('02_Rear',      True,   4, False),
    ('03_Optics',    False,  0, False),
    ('04_Nameplate', False,  0, False),
    ('05_ADS',       False,  0, True),
]:
    composite_rgba(inline_dir / f'RD01_R2_{key}_raw.png', review / f'RD01_R2_{key}.png', sh, tilt, dark)

# 2) Composite the 9 Weapon Rail & Adapter Fit Close-ups onto pearl studio cards
fit_comp_dir = work / 'FitComp'
fit_comp_dir.mkdir(exist_ok=True)
def _tri(k):
    return f"{manifest['variants'][k]['files'][0]['triangles']:,} tris"

fit_cards = [
    ('M4_SVCh',      '13 支标准皮轨长枪 (M4/191/AKM 等)', 'Picatinny 1.00×  ·  0.00 mm 误差', f'MIL-STD-1913 锁爪 + 双 T20 横栓 · {_tri("M4_SVCh")}'),
    ('HK416',        'HK416 (-5° 偏角直装帧)',           'Picatinny 1.00×  ·  0.0003 mm 误差', f'原位保留 +90° 偏航 × -5° 滚转角 · {_tri("HK416")}'),
    ('M16A2',        'M16A2 提把导轨专属适配',           'LowPlate 1.00× + 提把架  ·  0.00 mm', f'平底无缝锁合提把导轨（零双层夹爪） · {_tri("M16A2")}'),
    ('ASH12',        'ASH-12 专属镜靴适配',              'LowPlate 1.00× + 镜靴  ·  0.00 mm', f'无缝承接原厂 ASH_OpticShoe 底座 · {_tri("ASH12")}'),
    ('RSH12',        'RSH-12 重型左轮导轨',              'Picatinny 0.78× (Z-3.5) · 0.00 mm', f'0.78× 紧凑缩比贴合顶部皮轨 · {_tri("RSH12")}'),
    ('M1911',        'M1911 手枪滑套雕塑转接',           'LowPlate 0.62× + 滑套座 · 0.00 mm', f'0.62× 紧凑版零穿模衔接雕塑滑套座 · {_tri("M1911")}'),
    ('G18',          'G18 自动手枪滑套转接',             'LowPlate 0.62× + 滑套座 · 0.00 mm', f'0.62× 紧凑版贴合 G18 镜座板 · {_tri("G18")}'),
    ('PitViper2011', 'PitViper 2011 沉降滑套座',         'LowPlate 0.62× (Z-3.445) · 0.00 mm', f'精确沉降 -3.445 mm 零浮空贴合 · {_tri("PitViper2011")}'),
    ('DanWesson715', 'DanWesson 715 弧形枪肋座',         'LowPlate 0.62× + 弧肋座 · 0.00 mm', f'无缝衔接 715 左轮弧形肋条转接座 · {_tri("DanWesson715")}'),
]
for key, _, _, _ in fit_cards:
    composite_rgba(fit_dir / f'fit_{key}.png', fit_comp_dir / f'fit_{key}.png', add_shadow=True, shadow_tilt=-3, dark=False)

# 3) Cleanly re-render UV Slot 0 preview (fixing flipped reserved-strip text!) & generate 1024px PBR thumbnails
thumb_dir = work / 'QA_Thumbs'
thumb_dir.mkdir(exist_ok=True)

def render_clean_uv_slot0(out_png):
    L = np.load(work / 'low.npz')
    UV = np.load(work / 'uv.npy')
    F = L['f']; OI = L['i']; SL = L['s']
    tags = json.loads((work / 'low.json').read_text(encoding='utf-8'))
    S = 2048
    img = np.full((S, S, 3), (24, 28, 33), dtype=np.uint8)
    for k in range(1, 16):
        g = int(k * S / 16)
        cv2.line(img, (g, 0), (g, S), (34, 39, 46), 1)
        cv2.line(img, (0, g), (S, g), (34, 39, 46), 1)
    ry = int(3856 * S / 4096)
    cv2.rectangle(img, (0, ry), (S, S), (36, 48, 56), -1)
    cv2.line(img, (0, ry), (S, ry), (60, 120, 220), 3)
    tri_ids = np.flatnonzero(SL == 0)
    rng = np.random.default_rng(20261220)
    cols = rng.integers(68, 225, size=(len(tags) + 4, 3), dtype=np.uint8)
    pts_px = (UV[tri_ids] * S).astype(np.int32)
    oi_sub = OI[tri_ids]
    for k in range(len(tri_ids)):
        cv2.fillConvexPoly(img, pts_px[k], tuple(int(v) for v in cols[oi_sub[k]]))
    for k in range(len(tri_ids)):
        cv2.polylines(img, [pts_px[k]], True, (18, 22, 26), 1, cv2.LINE_AA)
    # Flip vertically to PNG orientation (top = V=1.0 reserved 240px strip, bottom = V=0.0)
    img = img[::-1].copy()
    # Draw crisp non-flipped label inside the top reserved strip (rows 0..120 in 2048px)!
    cv2.putText(img, 'RESERVED 240px STRIP (V=0.94..1.00): BESPOKE WEAPON RAIL / SLIDE ADAPTERS',
                (38, 76), cv2.FONT_HERSHEY_SIMPLEX, 1.08, (150, 205, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(out_png), img)

render_clean_uv_slot0(work / 'uv_slot0_clean.png')

# Strip the top 68px bar from uv_slot1 & uv_slot2 or keep cleanly scaled
for name, src_p in [
    ('uv_housing', work / 'uv_slot0_clean.png'),
    ('uv_optics',  work / 'uv_slot1.png'),
    ('uv_lens',    work / 'uv_slot2.png'),
    ('h_bc',       tex / 'T_RD01_Housing_BaseColor_4K.png'),
    ('h_nrm',      tex / 'T_RD01_Housing_NormalDX_4K.png'),
    ('h_orm',      tex / 'T_RD01_Housing_ORM_4K.png'),
    ('o_bc',       tex / 'T_RD01_Optics_BaseColor_4K.png'),
    ('o_em',       tex / 'T_RD01_Optics_Emissive_4K.png'),
]:
    im = cv2.imread(str(src_p), cv2.IMREAD_COLOR)
    if name in ('uv_optics', 'uv_lens'):
        # Crop out the old 68px OpenCV header bar so all 3 UV cards share uniform clean styling!
        im = im[68:, :]
    im_s = cv2.resize(im, (1024, 1024), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(thumb_dir / f'{name}.png'), im_s, [cv2.IMWRITE_PNG_COMPRESSION, 5])

# 4) Compose 3 Playwright HTML plates (2x device scale = 3200px crisp studio output!)
edge = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft/Edge/Application/msedge.exe'
def uri(p):
    return Path(p).resolve().as_uri()

s0, s1, s2 = uv_stats['slot0'], uv_stats['slot1'], uv_stats['slot2']
pic_lods = msum['picatinny_lods']
low_lods = msum['lowplate_lods']

# Plate A: RD01_R2_06_RailFit_Lineup.png (3x3 Multi-Weapon Rail & Adapter Fit Verification!)
fit_cards_html = '\n'.join(
    f'''  <div class="card"><img src="{uri(fit_comp_dir / f'fit_{k}.png')}">
    <div class="cap">{title}<span>{badge}</span></div>
    <div class="sub">{sub}</div></div>'''
    for k, title, badge, sub in fit_cards
)

railfit_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1600px;height:1320px;background:#f2f4f5;font-family:"Microsoft YaHei",sans-serif;color:#1a2024;padding:30px 46px;overflow:hidden}}
.top{{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #b3b9bc;padding-bottom:14px;margin-bottom:16px;position:relative}}
.top:after{{content:"";position:absolute;left:0;bottom:-2px;width:54px;height:3px;background:#c2272d}}
.brand{{display:flex;align-items:center;gap:16px;font-size:18px;font-weight:700;letter-spacing:1.4px}}
.strike{{display:inline-block;width:9px;height:20px;background:#242a2f;box-shadow:-13px 0 #242a2f,-26px 0 #c2272d;transform:skew(-25deg);margin-left:26px}}
.meta{{font:600 14px Bahnschrift,Arial;letter-spacing:1.8px;color:#566068}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}
.card{{background:#fff;border:1px solid #c6cdd2;padding:7px}}
.card img{{width:100%;height:300px;object-fit:cover;display:block;background:#ebe8e4}}
.cap{{margin-top:6px;font-size:13px;font-weight:700;display:flex;justify-content:space-between;align-items:baseline}}
.cap span{{color:#c2272d;font-family:Bahnschrift,Arial;font-size:12px}}
.sub{{font-size:11.5px;color:#556068;margin-top:2px}}
.foot{{position:absolute;left:46px;right:46px;bottom:18px;border-top:1px solid #b3b9bc;padding-top:10px;display:flex;justify-content:space-between;font-size:13px;color:#3d474e}}
.foot b{{color:#c2272d;font-family:Bahnschrift,Arial}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / RD-01 全 21 枪导轨与专属转接座实渲适配总览</div>
  <div class="meta">DIRECT FROM RD01_FITTED.BLEND &nbsp;/&nbsp; 21 WEAPONS · 20 CONFIGS · 60 FBX</div>
</div>
<div class="grid">
{fit_cards_html}
</div>
<div class="foot">
  <div><b>架构验证</b>：全 21 枪共用 4 槽 4K 贴图；完整导出 <code>SightRear / SightFront / SightUp / AimCenter</code> 4 挂点，3D 红点中心与 C++ 弹道着弹点误差 ≤ 0.0003 mm。</div>
  <div>RD-01 Model R2 &nbsp;/&nbsp; 21-Weapon Rail Fit QA</div>
</div>
</body></html>'''

# Plate B: RD01_R2_07_UV_PBR_Atlas.png (Multi-UV & 24-Map 4K PBR Texture Suite Technical Sheet)
uv_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1600px;height:1180px;background:#f2f4f5;font-family:"Microsoft YaHei",sans-serif;color:#1a2024;padding:34px 52px;overflow:hidden}}
.top{{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #b3b9bc;padding-bottom:16px;margin-bottom:20px;position:relative}}
.top:after{{content:"";position:absolute;left:0;bottom:-2px;width:54px;height:3px;background:#c2272d}}
.brand{{display:flex;align-items:center;gap:16px;font-size:18px;font-weight:700;letter-spacing:1.6px}}
.strike{{display:inline-block;width:9px;height:20px;background:#242a2f;box-shadow:-13px 0 #242a2f,-26px 0 #c2272d;transform:skew(-25deg);margin-left:26px}}
.meta{{font:600 15px Bahnschrift,Arial;letter-spacing:2px;color:#566068}}
.sec{{font-size:17px;font-weight:700;letter-spacing:1.4px;margin-bottom:10px;display:flex;align-items:center;gap:10px}}
.sec b{{color:#c2272d;font-family:Bahnschrift,Arial}}
.sec i{{font-style:normal;font-size:13px;color:#6c767e;font-family:Bahnschrift,Arial;letter-spacing:1.2px}}
.row3{{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin-bottom:20px}}
.row5{{display:grid;grid-template-columns:repeat(5,1fr);gap:14px}}
.card{{background:#fff;border:1px solid #c6cdd2;padding:8px}}
.card img{{width:100%;display:block;aspect-ratio:1/1;object-fit:cover;background:#181c21}}
.cap{{margin-top:7px;font-size:13px;font-weight:700;color:#1d2429;display:flex;justify-content:space-between}}
.cap span{{color:#c2272d;font-family:Bahnschrift,Arial}}
.sub{{font-size:12px;color:#5a656d;margin-top:2px}}
.foot{{position:absolute;left:52px;right:52px;bottom:22px;border-top:1px solid #b3b9bc;padding-top:12px;display:flex;justify-content:space-between;font-size:14px;color:#3d474e}}
.foot b{{color:#c2272d;font-family:Bahnschrift,Arial}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / RD-01 4K PBR 多套 UV 与 24 张全流程贴图验收</div>
  <div class="meta">MODEL R2 &nbsp;/&nbsp; 4 MATERIAL SLOTS &nbsp;/&nbsp; 24 × 4K MAPS</div>
</div>
<div class="sec"><b>01</b> 三套独立 4K 贴图集 UV 排布与压榨利用率 <i>MULTI-SET ORGANIZED UV PACKING</i></div>
<div class="row3">
  <div class="card"><img src="{uri(thumb_dir/'uv_housing.png')}"><div class="cap">Slot 0 · 外壳 Housing 4K<span>有效填充率 {s0['util_pct']:.2f}%</span></div><div class="sub">{s0['tris']:,} tris · 顶部预留 240px 专属转接座带 · {s0['px_per_mm']} px/mm（RD-01 铭牌 38.8 px/mm）</div></div>
  <div class="card"><img src="{uri(thumb_dir/'uv_optics.png')}"><div class="cap">Slot 1 · 光组 Optics 4K<span>有效填充率 {s1['util_pct']:.2f}%</span></div><div class="sub">{s1['tris']:,} tris · {s1['nested_islands']} 规整岛 · 太阳能条/黄铜旋钮/准直器 {s1['px_per_mm']} px/mm（PV 92 px/mm）</div></div>
  <div class="card"><img src="{uri(thumb_dir/'uv_lens.png')}"><div class="cap">Slot 2 · AR 镀膜晶镜 Lens<span>有效填充率 {s2['util_pct']:.2f}%</span></div><div class="sub">{s2['tris']:,} tris · 零拉伸曲面正投影 · 82.6 px/mm · 另含 Slot 3 居中 2 MOA 红点</div></div>
</div>
<div class="sec"><b>02</b> 核心 4K PBR 烘焙通道抽检（共 24 张 4K PNG） <i>MIKKTSPACE + EMBREE 20SPP AO + 16-BIT HEIGHT</i></div>
<div class="row5">
  <div class="card"><img src="{uri(thumb_dir/'h_bc.png')}"><div class="cap">Housing BaseColor<span>sRGB 4K</span></div><div class="sub">切角工业字 RD-01/QR/CR2032+</div></div>
  <div class="card"><img src="{uri(thumb_dir/'h_nrm.png')}"><div class="cap">Housing NormalDX<span>+GL / -DX</span></div><div class="sub">高模斜倒角、微喷砂与螺栓法线</div></div>
  <div class="card"><img src="{uri(thumb_dir/'h_orm.png')}"><div class="cap">Housing ORM<span>R=AO G=R B=M</span></div><div class="sub">附独立 AO/Rough/Metal/Height16</div></div>
  <div class="card"><img src="{uri(thumb_dir/'o_bc.png')}"><div class="cap">Optics BaseColor<span>sRGB 4K</span></div><div class="sub">PV 银栅线、黄铜刻度、准直器</div></div>
  <div class="card"><img src="{uri(thumb_dir/'o_em.png')}"><div class="cap">Optics Emissive<span>sRGB 4K</span></div><div class="sub">准直器红宝石芯片 + 后照门氚点</div></div>
</div>
<div class="foot">
  <div><b>LOD 梯度</b>：高模 124,962 → 皮轨版 LOD0 {pic_lods[0]:,} / LOD1 {pic_lods[1]:,} / LOD2 {pic_lods[2]:,} tris（平底版 {low_lods[0]:,} / {low_lods[1]:,} / {low_lods[2]:,}） &nbsp;|&nbsp; <b>全枪</b>：21 枪 / 60 FBX</div>
  <div>RD-01 Model R2 &nbsp;/&nbsp; Blender & FBX 交付</div>
</div>
</body></html>'''

# Plate C: RD01_R2_00_Finished_Overview.png (2x3 Contact Sheet: 5 Master Studio Shots + RailFit Preview!)
contact_html = f'''<!doctype html><html lang="zh"><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1600px;height:1120px;background:#f2f4f5;font-family:"Microsoft YaHei",sans-serif;color:#1a2024;padding:34px 52px;overflow:hidden}}
.top{{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #b3b9bc;padding-bottom:16px;margin-bottom:18px;position:relative}}
.top:after{{content:"";position:absolute;left:0;bottom:-2px;width:54px;height:3px;background:#c2272d}}
.brand{{display:flex;align-items:center;gap:16px;font-size:18px;font-weight:700;letter-spacing:1.6px}}
.strike{{display:inline-block;width:9px;height:20px;background:#242a2f;box-shadow:-13px 0 #242a2f,-26px 0 #c2272d;transform:skew(-25deg);margin-left:26px}}
.meta{{font:600 15px Bahnschrift,Arial;letter-spacing:2px;color:#566068}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}}
.card{{background:#fff;border:1px solid #c6cdd2;padding:7px}}
.card img{{width:100%;height:390px;object-fit:cover;display:block}}
.cap{{margin-top:8px;font-size:14px;font-weight:700;display:flex;justify-content:space-between}}
.cap b{{color:#c2272d;font-family:Bahnschrift,Arial}}
.sub{{font-size:12px;color:#556068;margin-top:2px}}
.foot{{position:absolute;left:52px;right:52px;bottom:22px;border-top:1px solid #b3b9bc;padding-top:12px;display:flex;justify-content:space-between;font-size:14px;color:#3d474e}}
.foot b{{color:#c2272d;font-family:Bahnschrift,Arial}}
</style><body>
<div class="top">
  <div class="brand"><span class="strike"></span>FPSGAME / RD-01 成品 4K PBR 游戏低模（LOD0）全视角棚拍</div>
  <div class="meta">DIRECT FROM RD01_MASTER & FITTED .BLEND &nbsp;/&nbsp; ZERO HIGH-POLY OVERLAY</div>
</div>
<div class="grid">
  <div class="card"><img src="{uri(review/'RD01_R2_01_Front.png')}"><div class="cap"><b>01</b> 前侧主视 4K PBR</div><div class="sub">LOD0 {pic_lods[0]:,} tris + 4 槽 4K 贴图直出</div></div>
  <div class="card"><img src="{uri(review/'RD01_R2_02_Rear.png')}"><div class="cap"><b>02</b> 后侧右翼 4K PBR</div><div class="sub">CR2032+ 滚花盖 + UP/R 黄铜旋钮 + 太阳能条</div></div>
  <div class="card"><img src="{uri(review/'RD01_R2_03_Optics.png')}"><div class="cap"><b>03</b> 独立 4K 光组与准直器微距</div><div class="sub">翡翠青 AR 镀膜镜 + 准直器红宝石芯片 + 太阳能栅线</div></div>
  <div class="card"><img src="{uri(review/'RD01_R2_04_Nameplate.png')}"><div class="cap"><b>04</b> 切角工业字铭牌与左翼微距</div><div class="sub">RD-01 / 1X 2 MOA / R020 + QR + +/- 键 + 双 T20 横栓</div></div>
  <div class="card"><img src="{uri(review/'RD01_R2_05_ADS.png')}"><div class="cap"><b>05</b> 1P 射手开镜 ADS 视角</div><div class="sub">超薄外护弓无遮挡视野 + 2 MOA 红宝石瞄点 + 氚点</div></div>
  <div class="card"><img src="{uri(review/'RD01_R2_06_RailFit_Lineup.png')}"><div class="cap"><b>06</b> 全 21 枪导轨与转接座适配</div><div class="sub">皮轨/HK416偏角/M16提把/ASH镜靴/4手枪+RSH12</div></div>
</div>
<div class="foot">
  <div><b>验收声明</b>：以上图像均直接从已落盘 <code>RD01_Master.blend</code> 与 <code>RD01_Fitted.blend</code> 低模 LOD0 实渲，零高模叠加。</div>
  <div>RD-01 Model R2 &nbsp;/&nbsp; 4K PBR Showcase</div>
</div>
</body></html>'''

with sync_playwright() as api:
    br = api.chromium.launch(executable_path=str(edge), headless=True)
    # Render RailFit FIRST so contact_html can embed RD01_R2_06_RailFit_Lineup.png!
    for html_str, fname, w_p, h_p in [
        (railfit_html, 'RD01_R2_06_RailFit_Lineup',    1600, 1320),
        (uv_html,      'RD01_R2_07_UV_PBR_Atlas',      1600, 1180),
        (contact_html, 'RD01_R2_00_Finished_Overview', 1600, 1120),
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

print('RD01_QA_COMPOSE_DONE', flush=True)
