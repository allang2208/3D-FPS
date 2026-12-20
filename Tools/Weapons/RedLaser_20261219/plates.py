"""Typeset concept sheets from same-scene transparent cameras. Pass <work-dir> <review-dir>."""
import sys, os, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

work,review=(Path(p).resolve() for p in sys.argv[1:3])
mode=sys.argv[3] if len(sys.argv)>3 else 'publish'
def img(view,x,y,w,cl=''):
    return f'<img src="{(work/(view+".png")).as_uri()}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px" class="{cl}">'
def put(content,x,y,cls,style=''):
    return f'<div class="{cls}" style="position:absolute;left:{x}px;top:{y}px;{style}">{content}</div>'
def draw(art,filename,w,h,dpr=2,stage='white'):
    content=f'<!doctype html><html lang="zh"><meta charset="utf-8"><style>{css}</style><body class="{stage}">{art}</body></html>'
    path=work/(filename+'.html')
    path.write_text(content,encoding='utf-8')
    page=browser.new_page(viewport={'width':w,'height':h},device_scale_factor=dpr)
    page.goto(path.as_uri(),wait_until='load')
    page.evaluate('() => document.fonts.ready')
    page.screenshot(path=str((review if mode=='publish' else work)/(filename+'.png')),animations='disabled')
    page.close()
def select():
    art=''.join(img(name,x,y,wd) for name,x,y,wd in [
        ('hero',0,-64,700),('wide',695,-64,700),('back',42,372,410),('top',440,393,839),('legacy',76,699,528),('parallel',767,699,528)])
    draw(art,'angles',1390,1070,1,'proof')
css='''
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:100%;height:100%;overflow:hidden}
body{font-family:"Microsoft YaHei",sans-serif;color:#1a2024;-webkit-font-smoothing:antialiased}
.proof{background:#e5e7e8}
'''
def run(fn):
    global browser
    with sync_playwright() as api:
        browser=api.chromium.launch(executable_path=str(Path(os.environ['ProgramFiles(x86)'])/'Microsoft/Edge/Application/msedge.exe'),headless=True)
        fn()
        browser.close()
if mode=='select':
    run(select)
    sys.exit(0)


css+='''
:root{--red:#c02727;--muted:#566068;--rule:#b3b9bc}
.studio{background:radial-gradient(ellipse at 40% 11%,#fafaf9 0%,#eef0f0 48%,#dce0e2 100%)}
.paper{background:#f3f4f3}
.sheet{background:linear-gradient(162deg,#fafafa,#e6e9ea)}
.bar{display:flex;align-items:center;gap:22px;font-size:18px;line-height:26px;font-weight:600;letter-spacing:2px}
.bar em{font:700 22px/24px Bahnschrift,Arial;letter-spacing:1.5px;position:relative;top:1px}
.bar b{font:400 18px Consolas;color:#989fa2}
.strike{display:inline-block;width:9px;height:22px;background:#242a2f;box-shadow:-13px 0 #242a2f,-26px 0 var(--red);transform:skew(-25deg);margin:0 -7px 0 30px}
.barR{font:600 17px/26px Bahnschrift,Arial;letter-spacing:2.8px;color:var(--muted);text-align:right;width:650px}
.rule{border-top:1px solid var(--rule);width:1460px}
.rule:before{display:block;content:"";background:var(--red);width:54px;height:3px;transform:translateY(-2px)}
.big{font:700 107px/1 Bahnschrift,Arial;letter-spacing:-4px}
.big i{color:var(--red);font-style:normal}
.cn{font-size:36px;font-weight:700;letter-spacing:3px;line-height:1.35}
.slug{font:600 16px/24px Bahnschrift,Arial;letter-spacing:3.3px;color:var(--muted)}
.plus{font:300 24px/24px Consolas;color:#9da5ab}
.foot{display:flex;align-items:center;gap:17px;font-size:19px;font-weight:500;line-height:30px;letter-spacing:1.65px}
.foot b{font-family:Bahnschrift,Arial;font-weight:600;color:var(--red);letter-spacing:1.65px}
.foot i{width:1px;height:16px;background:#a3aaad;transform:skew(-20deg);margin:0 5px}
.num{font:600 21px/28px Bahnschrift,Arial;letter-spacing:1.6px;text-align:right;width:228px}
.num span{color:#79818a}
.shadow{border-radius:100%;position:absolute;background:radial-gradient(ellipse closest-side,rgba(13,20,29,.25),rgba(22,29,36,.103) 46%,rgba(37,45,49,0) 100%);filter:blur(11px);transform:rotate(-6deg)}
.label{font-size:21px;font-weight:600;line-height:24px;letter-spacing:1.8px;display:flex;align-items:center;gap:15px}
.label i{font:500 16px/24px Bahnschrift,Arial;color:var(--muted);letter-spacing:2.35px}
.label b{font:600 20px/24px Bahnschrift,Arial;color:var(--red);letter-spacing:1px}
.sub{font-size:18px;letter-spacing:1.7px;color:#50595f}
.caption{font-size:30px;letter-spacing:2px;font-weight:700;line-height:40px}
.midtitle{font:700 65px/1 Bahnschrift,Arial;letter-spacing:-1px}
.cent{transform:translateX(-50%);white-space:nowrap}
'''
def frame(index,ht,eng,footer):
    h=put('<span class="strike"></span><em>FPSGAME</em><b>/</b>武器配件设计',70,34,'bar')
    h+=put(eng+'&ensp; &nbsp; / &nbsp; &ensp;R1',880,35,'barR')
    h+=put('',70,84,'rule')+put('',70,ht-82,'rule','border-top-color:#acb3b6')
    h+=put(footer,70,ht-57,'foot')
    h+=put(f'0{index} &nbsp;<span>/ &nbsp;03</span>',1302,ht-56,'num')
    return h
def shadow(x,y,w,h):
    return f'<div class="shadow" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>'
def label(a,b,c,x,y):
    return put(f'<b>{a}</b> {b} <i>{c}</i>',x,y,'label')
def cross(x,y):
    return put('+',x-6,y-13,'plus')
def concept():
    h=frame(1,1100,'RED LASER  &nbsp; / &nbsp;  CONCEPT','<b>CMF</b><i></i>石墨黑阳极氧化铝<i></i>细纹橡胶<i></i>深红镀膜镜片')
    h+=shadow(299,808,1100,181)+shadow(482,874,730,77)
    h+=img('hero',103,-79,1600)
    h+=put('RL<i>-</i>01',66,142,'big')
    h+=put('红色激光指示器',71,255,'cn')
    h+=put('M4 &nbsp; / &nbsp; 表面与造型概念',73,320,'sub')
    h+=cross(77,945)+cross(1522,945)+cross(1522,151)
    return h
def ortho():
    h=frame(2,1210,'RL-01 &nbsp; / &nbsp; ORTHOGRAPHIC','<b>RL-01</b><i></i>红色激光指示器<i></i>三视图同一比例，顶视图与侧视图的发射端朝左')
    h+=put('RL-01',87,185,'midtitle')
    h+=put('正交三视图',90,272,'cn')
    h+=put('M4 &nbsp; / &nbsp; 红色激光指示器',92,344,'sub')
    h+='''<svg width="1600" height="1210" style="position:absolute;left:0;top:0">
    <g stroke="#b4bdc1" stroke-width="1.15" stroke-dasharray="11 7 2 7" fill="none">
    <path d="M 585 140 L 585 1032 M 1439 140 L 1439 1032"/>
    <path d="M 80 755 H 1519 M 548 314 H 1493 M 292 558 V 1064"/>
    </g><g stroke="#a5aeb1" stroke-width="1.1"><path d="M 492 162 V 1067 M 80 510 H 1520" /></g>
    <g stroke="#bf2928" fill="none" stroke-width="2"><path d="M 71 755 h 32 m 378 0 h 22 M 1494 755 h 34 M 292 549 v 25 M 585 476 v 22 M 1439 476 v 22"/></g>
    </svg>'''
    h+=img('top',532,119,960)
    h+=img('front',82,528,420)
    h+=img('side',532,528,960)
    h+=label('01','顶视图','TOP',583,118)+label('02','正视图','FRONT',87,539)+label('03','侧视图','SIDE',583,539)
    return h
def comparison():
    h=frame(3,870,'M4 &nbsp; / &nbsp; FORM STUDY','<b>M4</b><i></i>同机位、同光照。旧版用中性材质展示原网格，右侧为升级概念。')
    h+=put('',800,145,'','width:1px;height:580px;background:#bac2c6')
    for idx,(cx,v,label1,sub1) in enumerate([(427,'legacy','原版模型','M4   /   旧版网格'),(1176,'hero','升级概念','RL-01   /   分区材质')]):
        h+=shadow(cx-242,585,511,88)
        h+=img(v,cx-379,94,812)
        h+=put(label1,cx,669,'caption cent')
        h+=put(sub1,cx,724,'sub cent')
    return h
def layout():
    if mode=='publish':
        views=review/'Views'
        views.mkdir(parents=True,exist_ok=True)
        for name in ['hero','front','side','top','back','legacy']:
            shutil.copyfile(work/(name+'.png'),views/(name+'.png'))
    dpr=2 if mode=='publish' else .81
    draw(concept(),'RL01_01_Concept',1600,1100,dpr,'studio')
    draw(ortho(),'RL01_02_Orthographic',1600,1210,dpr,'paper')
    draw(comparison(),'RL01_03_Comparison',1600,870,dpr,'sheet')
run(layout)
