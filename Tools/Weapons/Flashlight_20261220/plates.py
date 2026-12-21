"""Typeset FL-01 deluxe concept design plates from same-scene transparent renders.
Pass <work-dir> <review-dir> [publish|proof].
Matches the shared FPSGAME attachment review grid (RL-01 / BL-01) with tactical ice-cyan accent.
"""
import sys, os, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

work, review = (Path(p).resolve() for p in sys.argv[1:3])
mode = sys.argv[3] if len(sys.argv) > 3 else 'publish'
rev = sys.argv[4] if len(sys.argv) > 4 else 'R1'
review.mkdir(parents=True, exist_ok=True)

def img(view, x, y, w, cl=''):
    return f'<img src="{(work / (view + ".png")).as_uri()}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px" class="{cl}">'

def put(content, x, y, cls, style=''):
    return f'<div class="{cls}" style="position:absolute;left:{x}px;top:{y}px;{style}">{content}</div>'

css = '''
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:100%;height:100%;overflow:hidden}
body{font-family:"Microsoft YaHei",sans-serif;color:#1a2024;-webkit-font-smoothing:antialiased}
:root{--accent:#1c75a8;--muted:#566068;--rule:#b3b9bc}
.studio{background:radial-gradient(ellipse at 40% 11%,#fafbfb 0%,#eef1f3 48%,#dae0e4 100%)}
.paper{background:#f2f4f5}
.sheet{background:linear-gradient(162deg,#fafbfc,#e5e9ec)}
.bar{display:flex;align-items:center;gap:22px;font-size:18px;line-height:26px;font-weight:600;letter-spacing:2px}
.bar em{font:700 22px/24px Bahnschrift,Arial;letter-spacing:1.5px;position:relative;top:1px}
.bar b{font:400 18px Consolas;color:#989fa2}
.strike{display:inline-block;width:9px;height:22px;background:#242a2f;box-shadow:-13px 0 #242a2f,-26px 0 var(--accent);transform:skew(-25deg);margin:0 -7px 0 30px}
.barR{font:600 17px/26px Bahnschrift,Arial;letter-spacing:2.8px;color:var(--muted);text-align:right;width:650px}
.rule{border-top:1px solid var(--rule);width:1460px}
.rule:before{display:block;content:"";background:var(--accent);width:54px;height:3px;transform:translateY(-2px)}
.big{font:700 107px/1 Bahnschrift,Arial;letter-spacing:-4px}
.big i{color:var(--accent);font-style:normal}
.cn{font-size:36px;font-weight:700;letter-spacing:3px;line-height:1.35}
.slug{font:600 16px/24px Bahnschrift,Arial;letter-spacing:3.3px;color:var(--muted)}
.plus{font:300 24px/24px Consolas;color:#9da5ab}
.foot{display:flex;align-items:center;gap:17px;font-size:19px;font-weight:500;line-height:30px;letter-spacing:1.5px}
.foot b{font-family:Bahnschrift,Arial;font-weight:600;color:var(--accent);letter-spacing:1.65px}
.foot i{width:1px;height:16px;background:#a3aaad;transform:skew(-20deg);margin:0 5px}
.num{font:600 21px/28px Bahnschrift,Arial;letter-spacing:1.6px;text-align:right;width:228px}
.num span{color:#79818a}
.shadow{border-radius:100%;position:absolute;background:radial-gradient(ellipse closest-side,rgba(13,20,29,.24),rgba(22,29,36,.098) 46%,rgba(37,45,49,0) 100%);filter:blur(11px);transform:rotate(-6deg)}
.label{font-size:21px;font-weight:600;line-height:24px;letter-spacing:1.8px;display:flex;align-items:center;gap:15px}
.label i{font:500 16px/24px Bahnschrift,Arial;color:var(--muted);letter-spacing:2.35px}
.label b{font:600 20px/24px Bahnschrift,Arial;color:var(--accent);letter-spacing:1px}
.sub{font-size:18px;letter-spacing:1.4px;color:#50595f;line-height:1.6}
.caption{font-size:30px;letter-spacing:2px;font-weight:700;line-height:40px}
.midtitle{font:700 65px/1 Bahnschrift,Arial;letter-spacing:-1px}
.cent{transform:translateX(-50%);white-space:nowrap}
.macro{position:absolute;overflow:hidden;border:1px solid #c7cfd4;background:radial-gradient(ellipse at 50% 45%,#eef2f5 0%,#d7dde2 100%)}
'''

def frame(index, ht, eng, footer):
    h = put('<span class="strike"></span><em>FPSGAME</em><b>/</b>武器配件设计', 70, 34, 'bar')
    h += put(eng + f'&ensp; &nbsp; / &nbsp; &ensp;{rev}', 880, 35, 'barR')
    h += put('', 70, 84, 'rule') + put('', 70, ht - 82, 'rule', 'border-top-color:#acb3b6')
    h += put(footer, 70, ht - 57, 'foot')
    h += put(f'0{index} &nbsp;<span>/ &nbsp;04</span>', 1302, ht - 56, 'num')
    return h

def shadow(x, y, w, h):
    return f'<div class="shadow" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>'

def label(a, b, c, x, y):
    return put(f'<b>{a}</b> {b} <i>{c}</i>', x, y, 'label')

def cross(x, y):
    return put('+', x - 6, y - 13, 'plus')

def concept():
    h = frame(1, 1100, 'TACTICAL LIGHT &nbsp; / &nbsp; CONCEPT',
              '<b>CMF</b><i></i>石墨黑阳极氧化铝<i></i>钛灰切削攻击头<i></i>深抛物面反光杯与四核 LED<i></i>冰青光学定位环')
    h += shadow(305, 768, 1020, 170) + shadow(488, 830, 670, 74)
    h += img('hero', 148, -56, 1520)
    h += put('FL<i>-</i>01', 66, 142, 'big')
    h += put('战术枪灯手电', 71, 255, 'cn')
    h += put('M4 &nbsp; / &nbsp; 表面、光组与一体夹座概念', 73, 320, 'sub')
    h += cross(77, 945) + cross(1522, 945) + cross(1522, 151)
    return h

def ortho():
    h = frame(2, 1210, 'FL-01 &nbsp; / &nbsp; ORTHOGRAPHIC',
              '<b>FL-01</b><i></i>战术枪灯手电<i></i>全长 120.0 mm，三视图同一比例，发光端朝左')
    h += put('FL-01', 87, 185, 'midtitle')
    h += put('正交三视图', 90, 272, 'cn')
    h += put('M4 &nbsp; / &nbsp; 战术枪灯手电', 92, 344, 'sub')
    # Exact pixel-locked alignment guides derived from measured PNG bboxes:
    # top/side at x=532, w=960 (0.40x) -> X=[592, 1436], top optical axis Y=321, side optical axis Y=790
    # front at x=86, y=534, w=403.2 (0.40x) -> optical axis X=288, Y=790
    h += '''<svg width="1600" height="1210" style="position:absolute;left:0;top:0">
    <g stroke="#b4bdc1" stroke-width="1.15" stroke-dasharray="11 7 2 7" fill="none">
      <path d="M 592 142 L 592 1044 M 1436 142 L 1436 1044"/>
      <path d="M 76 790 H 1522 M 548 321 H 1495 M 288 564 V 1068"/>
    </g>
    <g stroke="#a5aeb1" stroke-width="1.1">
      <path d="M 498 162 V 1068 M 80 516 H 1520"/>
    </g>
    <g stroke="#1c75a8" fill="none" stroke-width="2">
      <path d="M 71 790 h 30 m 382 0 h 24 M 1494 790 h 34 M 288 552 v 24 M 592 484 v 22 M 1436 484 v 22"/>
    </g>
    </svg>'''
    h += img('top', 532, 134, 960)
    h += img('front', 86, 534, 403.2)
    h += img('side', 532, 534, 960)
    h += label('01', '顶视图', 'TOP', 588, 118) + label('02', '正视图', 'FRONT', 87, 539) + label('03', '侧视图', 'SIDE', 588, 539)
    return h

def comparison():
    h = frame(3, 870, 'M4 &nbsp; / &nbsp; FORM STUDY',
              '<b>M4</b><i></i>同机位、同光照。左侧用中性棚拍材质展示旧版原网格，右侧为 FL-01 升级概念。')
    h += put('', 800, 145, '', 'width:1px;height:580px;background:#bac2c6')
    for cx, v, label1, sub1 in [
        (427, 'legacy', '原版模型', 'M4 &nbsp; / &nbsp; 旧版网格（36,296 面 · 单壳体无真实光组）'),
        (1176, 'hero',  '升级概念', 'FL-01 &nbsp; / &nbsp; 硬表面精工 · 深反光杯与一体夹座'),
    ]:
        h += shadow(cx - 245, 560, 504, 84)
        h += img(v, cx - 364, 92, 812)
        h += put(label1, cx, 662, 'caption cent')
        h += put(sub1, cx, 718, 'sub cent')
    return h

def details():
    h = frame(4, 1030, 'FL-01 &nbsp; / &nbsp; DETAILS',
              '<b>FL-01</b><i></i>6 齿切削攻击头与真抛物面光组、6 片 CNC 散热鳍片、防误触护耳尾盖及一体直锁夹座。')
    h += '<div class="macro" style="left:70px;top:136px;width:710px;height:443px">' + img('optics', 0, -46, 710) + '</div>'
    h += '<div class="macro" style="left:820px;top:136px;width:710px;height:443px">' + img('mid', 0, -90, 710) + '</div>'
    h += label('01', '攻击头与深反光杯光组', 'OPTICS', 72, 602)
    h += label('02', '散热鳍片、铭牌与夹座', 'HEATSINK & ID', 820, 602)
    h += put('FL-01', 78, 718, 'midtitle') + put('尾盖与一体夹座', 80, 798, 'cn')
    h += put('防误触护耳尾盖配 56 齿滚花环与九筋橡胶尾键。', 416, 742, 'sub')
    h += put('顶部新增静音压键，底部一体夹座无缝衔接 M4 导轨。', 416, 788, 'sub')
    h += put('保持 120 mm 外包络与原光轴，便于后续全枪统一适配。', 416, 834, 'sub')
    h += shadow(1022, 858, 415, 58)
    h += img('rear', 918, 566, 610)
    return h

def draw(browser, art, filename, w, h, dpr=2, stage='paper'):
    content = f'<!doctype html><html lang="zh"><meta charset="utf-8"><style>{css}</style><body class="{stage}">{art}</body></html>'
    path = work / (filename + '.html')
    path.write_text(content, encoding='utf-8')
    page = browser.new_page(viewport={'width': w, 'height': h}, device_scale_factor=dpr)
    page.goto(path.as_uri(), wait_until='load')
    page.evaluate('() => document.fonts.ready')
    out_dir = review if mode == 'publish' else work
    page.screenshot(path=str(out_dir / (filename + '.png')), animations='disabled')
    page.close()

def main():
    if mode == 'publish':
        views = review / 'Views'
        views.mkdir(parents=True, exist_ok=True)
        for name in ['hero', 'legacy', 'side', 'front', 'top', 'rear', 'optics', 'mid']:
            shutil.copyfile(work / (name + '.png'), views / (name + '.png'))
    dpr = 2 if mode == 'publish' else 0.85
    edge = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft/Edge/Application/msedge.exe'
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path=str(edge), headless=True)
        draw(browser, concept(),    'FL01_01_Concept',      1600, 1100, dpr, 'studio')
        draw(browser, ortho(),      'FL01_02_Orthographic', 1600, 1210, dpr, 'paper')
        draw(browser, comparison(), 'FL01_03_Comparison',   1600,  870, dpr, 'sheet')
        draw(browser, details(),    'FL01_04_Details',      1600, 1030, dpr, 'paper')
        browser.close()
    print('FL01_PLATES_DONE', flush=True)

if __name__ == '__main__':
    main()
