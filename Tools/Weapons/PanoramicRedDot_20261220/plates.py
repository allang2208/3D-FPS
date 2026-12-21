"""Typeset RD-01 Panoramic Red Dot Sight deluxe concept plates from same-scene transparent renders.
Pass <work-dir> <review-dir> [publish|proof] [rev].
Matches the shared FPSGAME tactical attachment review grid (RL-01 / BL-01 / FL-01) with tactical crimson accent.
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
:root{--accent:#b82828;--muted:#566068;--rule:#b3b9bc}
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
.plus{font:300 24px/24px Consolas;color:#9da5ab}
.foot{display:flex;align-items:center;gap:16px;font-size:18.5px;font-weight:500;line-height:30px;letter-spacing:1.3px}
.foot b{font-family:Bahnschrift,Arial;font-weight:600;color:var(--accent);letter-spacing:1.65px}
.foot i{width:1px;height:16px;background:#a3aaad;transform:skew(-20deg);margin:0 4px}
.num{font:600 21px/28px Bahnschrift,Arial;letter-spacing:1.6px;text-align:right;width:228px}
.num span{color:#79818a}
.shadow{border-radius:100%;position:absolute;background:radial-gradient(ellipse closest-side,rgba(13,20,29,.24),rgba(22,29,36,.098) 46%,rgba(37,45,49,0) 100%);filter:blur(11px);transform:rotate(-5deg)}
.label{font-size:20px;font-weight:600;line-height:24px;letter-spacing:1.6px;display:flex;align-items:center;gap:14px}
.label i{font:500 15.5px/24px Bahnschrift,Arial;color:var(--muted);letter-spacing:2.2px}
.label b{font:600 19.5px/24px Bahnschrift,Arial;color:var(--accent);letter-spacing:1px}
.sub{font-size:17.5px;letter-spacing:1.2px;color:#50595f;line-height:1.6}
.caption{font-size:30px;letter-spacing:2px;font-weight:700;line-height:40px}
.midtitle{font:700 64px/1 Bahnschrift,Arial;letter-spacing:-1px}
.cent{transform:translateX(-50%);white-space:nowrap}
.macro{position:absolute;overflow:hidden;border:1px solid #c7cfd4;background:radial-gradient(ellipse at 50% 45%,#eef2f5 0%,#d7dde2 100%)}
.macro-dark{position:absolute;overflow:hidden;border:1px solid #aeb8be;background:radial-gradient(ellipse at 50% 42%,#6b757e 0%,#444c54 68%,#2e343a 100%)}
.spec{font:500 15px/24px Bahnschrift,Consolas,monospace;color:#4e575e;letter-spacing:1.2px}
.spec b{color:#1a2024;font-weight:700}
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
    h = frame(1, 1100, 'PANORAMIC OPTIC &nbsp; / &nbsp; CONCEPT',
              '<b>CMF</b><i></i>石墨黑 7075 阳极铝<i></i>钛灰防撞外护弓<i></i>绿青双色镀膜 AR 反射镜<i></i>红宝石 2 MOA 瞄点与工业铭牌')
    h += shadow(515, 845, 830, 134) + shadow(635, 886, 560, 62)
    h += img('hero', 378, 30, 1130)
    h += put('RD<i>-</i>01', 66, 138, 'big')
    h += put('全景薄框红点瞄具', 71, 250, 'cn')
    h += put('UNIVERSAL 1× &nbsp; / &nbsp; 双层防撞薄框与低矮发射台', 73, 314, 'sub')
    h += put('<b>ENVELOPE</b>&nbsp; 60.2 × 55.6 × 47.6 mm', 73, 368, 'spec')
    h += put('<b>WINDOW</b>&nbsp;&nbsp;&nbsp; 49.6 × 26.8 mm · Z 32.50', 73, 396, 'spec')
    h += put('<b>FAMILY</b>&nbsp;&nbsp;&nbsp; RL-01 / BL-01 / FL-01 同系工业字', 73, 424, 'spec')
    h += cross(77, 945) + cross(1522, 945) + cross(1522, 151)
    return h

def ortho():
    h = frame(2, 1260, 'RD-01 &nbsp; / &nbsp; ORTHOGRAPHIC',
              '<b>RD-01</b><i></i>全景薄框红点瞄具<i></i>导轨面以上 47.6 mm · 瞄点轴线 Z=32.50 mm 原位兼容全 21 枪')
    h += put('RD-01', 84, 154, 'midtitle')
    h += put('正交三视图', 86, 234, 'cn')
    h += put('通用 1× 全景反射红点 · 镜面朝左', 88, 302, 'sub')
    h += put('<b>L</b> 60.2 mm &nbsp;|&nbsp; <b>W</b> 55.6 mm &nbsp;|&nbsp; <b>H</b> 47.6 mm', 88, 356, 'spec')
    h += put('<b>OPTICAL CENTER</b>&nbsp; X = -21.25 · Z = 32.50 mm', 88, 384, 'spec')
    h += put('<b>COMPATIBILITY</b>&nbsp;&nbsp; 16 长枪 + 5 手枪直装兼容', 88, 412, 'spec')

    # Pixel-locked guides at exact 0.34x display scale (8.500 px/mm):
    # top at (740, 94), w=714 -> X=[839, 1351], Y=0 axis at y=375
    # side at (740, 620), w=714 -> X=[839, 1351], Aim Z=32.50 at y=807, Rail Z=0 at y=1083
    # front at (74, 620), w=663 -> Y=0 axis at x=406, Aim Z=32.50 at y=807, Rail Z=0 at y=1083
    h += '''<svg width="1600" height="1260" style="position:absolute;left:0;top:0">
    <g stroke="#b4bdc1" stroke-width="1.15" stroke-dasharray="11 7 2 7" fill="none">
      <path d="M 839 116 L 839 1152 M 1351 116 L 1351 1152"/>
      <path d="M 76 807 H 1522 M 76 1083 H 1522 M 740 375 H 1495 M 406 618 V 1152"/>
    </g>
    <g stroke="#a5aeb1" stroke-width="1.1">
      <path d="M 716 122 V 1152 M 80 612 H 1520"/>
    </g>
    <g stroke="#b82828" fill="none" stroke-width="2">
      <path d="M 71 807 h 30 m 600 0 h 28 M 1490 807 h 34 M 406 626 v 24 M 839 596 v 22 M 1351 596 v 22"/>
    </g>
    <text x="1426" y="798" fill="#b82828" font-family="Bahnschrift,Arial" font-size="13" font-weight="700" letter-spacing="1.2">AIM Z=32.5</text>
    <text x="1426" y="1074" fill="#566068" font-family="Bahnschrift,Arial" font-size="13" font-weight="600" letter-spacing="1.2">RAIL Z=0.0</text>
    </svg>'''
    h += img('top',   740,  94, 714)
    h += img('front',  74, 620, 663)
    h += img('side',  740, 620, 714)
    h += label('01', '顶视图', 'TOP',   748, 108)
    h += label('02', '正视图', 'FRONT',  86, 628)
    h += label('03', '侧视图', 'SIDE',  748, 628)
    return h

def comparison():
    h = frame(3, 870, 'PANORAMIC RED DOT &nbsp; / &nbsp; FORM STUDY',
              '<b>BEFORE / AFTER</b><i></i>同机位、同光照对比。左侧为现役旧版网格，右侧为 RD-01 升级概念，瞄点与外包络原位保持。')
    h += put('', 800, 145, '', 'width:1px;height:580px;background:#bac2c6')
    for cx, v, label1, sub1 in [
        (410, 'legacy', '原版模型', 'SM_PanoramicRedDot &nbsp; / &nbsp; 旧版早期网格（15,894 面 · 框体浑圆无结构件）'),
        (1190, 'hero',  '升级概念', 'RD-01 &nbsp; / &nbsp; 双层切削护弓 · 真准直发射器、机械旋钮与导轨夹座'),
    ]:
        h += shadow(cx - 210, 560, 440, 78)
        h += img(v, cx - 355, 86, 720)
        h += put(label1, cx, 658, 'caption cent')
        h += put(sub1, cx, 714, 'sub cent')
    return h

def details():
    h = frame(4, 1140, 'RD-01 &nbsp; / &nbsp; DETAILS &amp; ADS VIEW',
              '<b>RD-01</b><i></i>薄框宽视野 ADS 镜窗、斜置蓝宝石准直发射器、黄铜机械归零旋钮、CR2032 滚花电池盖及防误触亮度键。')
    # Top row: 2 huge macro boxes
    h += '<div class="macro" style="left:70px;top:128px;width:710px;height:440px">' + img('optics', 0, -28, 710) + '</div>'
    h += '<div class="macro" style="left:820px;top:128px;width:710px;height:440px">' + img('mid', 0, -34, 710) + '</div>'
    h += label('01', '双层护弓、AR 反射镜与准直发射器', 'OPTICS &amp; EMITTER', 72, 584)
    h += label('02', '工业字铭牌、亮度键与导轨夹座', 'CONTROLS &amp; ID', 822, 584)

    # Bottom row: Left = ADS Shooter Eye View (dark contrast studio card so thin frame & red dot POP!)
    # Right = Starboard 3/4 view showing CR2032 cap + Brass Windage/Elevation turrets + Solar sensor
    h += '<div class="macro-dark" style="left:70px;top:636px;width:540px;height:368px">' + img('ads', 42, -14, 456) + '</div>'
    h += label('03', '射手开镜视野（薄框红点）', 'ADS SIGHT PICTURE', 72, 1018)

    h += put('右侧机件与电池仓', 642, 650, 'cn', 'font-size:28px')
    h += put('· 36 齿滚花 CR2032 侧装电池盖与 IPX8 密封圈', 642, 706, 'sub')
    h += put('· 嵌入式黄铜高低 / 风偏 1 MOA 机械归零旋钮', 642, 744, 'sub')
    h += put('· 后置微光太阳能自动调光传感器 + 双荧光点', 642, 782, 'sub')
    h += put('· 保留全 21 枪直装基准，适配长枪与手枪套筒座', 642, 820, 'sub')
    h += shadow(1105, 956, 355, 52)
    h += img('rear', 1020, 636, 515)
    h += label('04', '右侧旋钮与电池仓视角', 'STARBOARD / REAR', 1085, 1018)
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
        for name in ['hero', 'legacy', 'side', 'front', 'top', 'ads', 'rear', 'optics', 'mid']:
            shutil.copyfile(work / (name + '.png'), views / (name + '.png'))
    dpr = 2 if mode == 'publish' else 0.85
    edge = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft/Edge/Application/msedge.exe'
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path=str(edge), headless=True)
        draw(browser, concept(),    'RD01_01_Concept',      1600, 1100, dpr, 'studio')
        draw(browser, ortho(),      'RD01_02_Orthographic', 1600, 1260, dpr, 'paper')
        draw(browser, comparison(), 'RD01_03_Comparison',   1600,  870, dpr, 'sheet')
        draw(browser, details(),    'RD01_04_Details',      1600, 1140, dpr, 'paper')
        browser.close()
    print('RD01_PLATES_DONE', flush=True)

if __name__ == '__main__':
    main()
