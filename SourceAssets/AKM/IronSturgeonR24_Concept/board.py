"""Typeset the R24 design sheets in a local, self-contained HTML presentation."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
here=Path(__file__).resolve().parent
out=Path(sys.argv[1]).resolve()
marked=sys.argv[2:]
css="""
*{box-sizing:border-box}body{margin:0;color:#f6f5f1;background:#12161b;font-family:'Microsoft YaHei',sans-serif}
main{width:2048px;height:1280px;overflow:hidden;position:relative;background:radial-gradient(ellipse 85% 67% at 51% 38%,#58616b 0,#313842 42%,#151b22 85%,#11161c 100%)}
.hdr{position:absolute;top:56px;left:70px;right:70px;display:flex;align-items:center;justify-content:space-between;z-index:2}
.title{display:flex;align-items:baseline;gap:23px} h1{font-size:58px;letter-spacing:5px;line-height:1.12;margin:0;font-weight:700}
.en{font:500 32px Bahnschrift,Arial;letter-spacing:6px;color:#dfb695}
.meta{color:#f4f2ef;font-size:22px;letter-spacing:2px;margin-left:18px}
.side{display:flex;align-items:center;gap:20px}.side span{font:500 21px Bahnschrift;letter-spacing:2px;color:#c6cdd4}
i{display:inline-block;background:#bb4837;transform:skew(-29deg);width:10px;height:20px;margin-left:-13px}i:first-child{background:#eda671}
.line{width:133px;height:1px;background:#75818e}
.render{position:absolute;filter:drop-shadow(0px 27px 19px #02070d80)}
.hero .render{top:95px;left:24px;width:2000px}
.legend{position:absolute;left:72px;bottom:505px;display:flex;align-items:center;gap:12px}
.legend b{font-size:20px;color:#e3e7e9;letter-spacing:1px;font-weight:400;margin-right:28px}
.legend div{height:23px;width:28px;transform:skew(-22deg);border:1px solid #ffffff41}
.macros{display:grid;grid-template-columns:1fr 1fr 1fr;gap:2px;position:absolute;bottom:0;width:100%;background:#13191e}
.macros section{background:#15191e}
.pane{height:364px;overflow:hidden;background:linear-gradient(148deg,#252932,#4f5964)}
.pane img{width:100%;height:100%;object-fit:cover}.macros section:last-child img{object-position:center 96%}
.cap{height:87px;display:flex;align-items:center;padding-left:46px;gap:22px}
.num{font:500 20px Bahnschrift;color:#e8ac84;letter-spacing:1.5px}
.cap b{font-size:25px;letter-spacing:2px;font-weight:500}
.cap small{font:400 18px Bahnschrift;color:#a9afb5;letter-spacing:2px}
.cmp{height:1470px;background:linear-gradient(180deg,#12171d,#323941 25%,#262e36 49%,#272f38 55%,#323a43 75%,#191e24)}
.cmp .render{width:1910px;left:69px}
.divider{height:1px;background:#ffffff31;position:absolute;left:70px;right:70px}
.note{position:absolute;left:85px;display:flex;align-items:center;gap:20px}
.note b{font-size:29px;letter-spacing:2px;font-weight:600}
.note span{font:600 38px Bahnschrift;color:#f0b28d;margin-right:7px}
.note p{margin:0;color:#bcc7cf;font-size:22px;letter-spacing:.9px}
.ortho{height:1370px;background:radial-gradient(ellipse 88% 126% at 52% 50%,#3b444e,#161d24)}
.ortho .render{width:1900px;left:76px;filter:drop-shadow(0 10px 9px #0c111674)}
.leg{position:absolute;left:83px;font-size:20px;letter-spacing:3px;color:#dadfe4;display:flex;align-items:center;gap:22px}
.leg strong{font:400 18px Bahnschrift;color:#ebb180;letter-spacing:3px}
"""
def header(variant,n):
    return f'<div class="hdr"><div class="title"><h1>火长矛</h1><div class="en">FIRE LANCE</div><div class="meta">AKM　/　{variant}</div></div><div class="side"><i></i><i></i><i></i><span>R24</span><div class="line"></div><span>{n}　/　03</span></div></div>'
def im(name,y):
    return f'<img class="render" style="top:{y}px" src="R24_{name}.png">'
def line(y):
    return f'<div class="divider" style="top:{y}px"></div>'
def note(title,y,code,txt):
    return f'<div class="note" style="top:{y}px"><span>{code}</span><b>{title}</b><p>{txt}</p></div>'
def leg(title,sub,y):
    return f'<div class="leg" style="top:{y}px"><strong>{sub}</strong>{title}</div>'
def page(title,body):
    return f'<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><title>{title}</title><style>{css}</style><body>{body}</body></html>'
legend='<div class="legend">'+''.join(f'<div style="background:{col}"></div><b>{name}</b>' for col,name in [('linear-gradient(125deg,#515a65,#151a21)','斜纹碳纤维'),('linear-gradient(125deg,#d33b28,#640a12)','酒红珐琅'),('linear-gradient(125deg,#f1b983,#9e5127)','拉丝红铜'),('linear-gradient(125deg,#98273b,#330711)','石榴红晶')])+'</div>'
hero=header('B 款　矛锋','01')+'<img class="render" src="R24_B.png">'+legend+'<div class="macros">'
for i,(img,name,tag) in enumerate([('Cap','石墨灰前罩','GRAPHITE'),('Enamel','铜线与折面','ENAMEL'),('Crest','六角红晶','GARNET')],1):
    hero+=f'<section><div class="pane"><img src="R24_{img}.png"></div><div class="cap"><span class="num">0{i}</span><b>{name}</b><small>{tag}</small></div></section>'
hero='<main class="hero">'+hero+'</div></main>'
compare='<main class="cmp">'+header('外观方案对照','02')+line(154)+note('赤脊',181,'A','沿用起伏叠甲，细铜线勾出原有折面。')+im('A_Side',239)+line(799)+note('矛锋',830,'B','以红晶为起点，三段折面向前收成矛尖。')+im('B_Side',887)+'</main>'
ortho='<main class="ortho">'+header('B 款　三视图','03')+line(155)+leg('俯视','TOP',183)+im('B_Top',232)+line(444)+leg('侧视','SIDE',472)+im('B_Side',514)+line(1066)+leg('仰视','BOTTOM',1095)+im('B_Base',1143)+'</main>'
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless=True,args=['--disable-gpu','--disable-extensions','--no-first-run'])
    for name,data,h in [('01_FireLance_B',hero,1280),('02_FireLance_AB',compare,1470),('03_FireLance_Views',ortho,1370)]:
        if marked and name[:2] not in marked:continue
        f=out/(name+'.html');f.write_text(page(name,data),encoding='utf8')
        p=browser.new_page(viewport=dict(width=2048,height=h),device_scale_factor=1.25)
        p.goto(f.as_uri(),wait_until='load')
        p.evaluate('Promise.all(Array.from(document.images,i=>i.decode()))')
        p.evaluate('document.fonts.ready')
        p.screenshot(path=str(out/(name+'.png')),animations='disabled')
        p.close()
        print(name,flush=True)
    browser.close()
    print('plates ready',flush=True)
