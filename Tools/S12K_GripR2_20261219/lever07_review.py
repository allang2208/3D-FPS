"""Bundle the two native Blender crops as a single offline comparison without changing pixels."""
from pathlib import Path
from base64 import b64encode
import os
T=Path(__file__).resolve().parent
folder=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction')).parent/'ArtReviews'/T.name/'Photo07'
from shutil import copy2
folder.mkdir(exist_ok=True,parents=True)
copy2(folder.parent/'Photo06'/'S12K_Lever06.png',folder/'S12K_Lever06.png')
def src(v):
 return b64encode((folder/('S12K_Lever'+v+'.png')).read_bytes()).decode('ascii')
html="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>S12K · 机匣细节对照</title>
<style>
*{box-sizing:border-box}body{background:#111416;color:#e4e3de;font:15px/1.55 system-ui,"Microsoft YaHei",sans-serif;margin:0}main{width:min(96%,1800px);margin:4vh auto}header{display:flex;align-items:baseline;justify-content:space-between;gap:1em;flex-wrap:wrap}h1{font-size:clamp(20px,2.1vw,35px);font-weight:550;letter-spacing:.04em;margin:.4em 0}
header span,p{color:#a6a8aa}article{position:relative;isolation:isolate;background:#171819;overflow:hidden;--x:48%;margin:1.3em 0;line-height:0;user-select:none}
img{width:100%;display:block;pointer-events:none}#old{position:absolute;inset:0;clip-path:inset(0 calc(100% - var(--x)) 0 0)}
#bar{position:absolute;top:0;bottom:0;left:var(--x);width:2px;background:#f8ebca;pointer-events:none}
#bar b{position:absolute;top:50%;left:1px;transform:translate(-50%,-50%);padding:17px 6px;font:18px/1 monospace;color:#292419;background:#ffefce;border-radius:18px}
input{opacity:0;position:absolute;inset:0;margin:0;width:100%;height:100%;cursor:ew-resize;touch-action:pan-y}article:focus-within{outline:1px solid #e8c388}
nav{display:flex;gap:10px;flex-wrap:wrap}button{font:inherit;color:#eee;background:#262a2c;border:1px solid #44494b;border-radius:7px;padding:9px 17px;cursor:pointer}button[aria-pressed=true]{background:#f4e2c0;color:#1d1d1c}
a{color:#f0d6a9;text-underline-offset:.2em}p{margin:1.1em 0;font-size:14px}</style>
<main><header><h1>S12K · 机匣与保险拨杆</h1><span>相同机位和光线　/　枪机后退</span></header>
<article><img src="data:image/png;base64,NEW64" alt="调整后，V7"><img id="old" src="data:image/png;base64,OLD64" alt="调整前，V6">
<div id="bar"><b>↔</b></div><input aria-label="调整前画面占比" type="range" min="0" max="100" value="48" step=".1"></article>
<nav><button data-pos="100">V6　调整前</button><button data-pos="48">左右对照</button><button data-pos="0">V7　调整后</button></nav>
<p><a href="S12K_Lever07.png">新版原图</a>　<a href="S12K_Fold07.png">斜下方近景</a>　<a href="S12K_Closed07.png">闭合视角</a>　<a href="S12K_Factory07.png">全枪 4K</a></p>
<p>拖动分界线对照拨片下沿、浅压印、弧形磨痕和机匣铆钉。左侧为 V6，右侧为 V7。</p></main>
<script>
const a=document.querySelector("article"),r=document.querySelector("input"),l=document.querySelector("#bar")
function update(p){r.value=p;a.style.setProperty("--x",p+"%");l.hidden=p==0||p==100;for(const b of document.querySelectorAll('button'))b.setAttribute('aria-pressed',p==b.dataset.pos)}
r.oninput=()=>update(r.value)
for(const b of document.querySelectorAll('button'))b.onclick=()=>update(b.dataset.pos)
update(48)
</script></html>"""
(folder/'S12K_Lever_V6_V7.html').write_text(html.replace('NEW64',src('07')).replace('OLD64',src('06')),'utf8')
