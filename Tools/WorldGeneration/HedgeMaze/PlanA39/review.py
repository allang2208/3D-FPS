"""Archive one supplied reference and six stills into a local, self-contained review."""
from pathlib import Path
import os, sys, json, shutil
root=Path(os.getenv("HM_DATA","F:/FPSGAMEData"))
rev=root/'ArtReviews/HedgeMaze/20261216-PlanA39'
batch=root/'ArtProduction/HedgeMaze/20261216-PlanA39'
lib=Path(os.getenv("HM_SOURCE",str(root/'ArtProduction/SourceAssets/WorldGeneration/HedgeMaze')))
src=lib/'PlanA39'
if len(sys.argv)>1 and not (rev/'00_Concept.png').exists():
    shutil.copyfile(Path(sys.argv[1]),rev/'00_Concept.png')
frames=[
    ('01_Court','庭院全景','对角火盆和东侧藤门，保留两边通路。'),
    ('02_Square','方池斜俯视','10 米见方的池沿与房间同轴，三级台阶每级下降 13.5 厘米。'),
    ('03_Font','泉台近景','八角石碗、十六处尖拱和四个铜出水口。'),
    ('04_Waterside','水边','白鸢尾、下沉石块、落水涟漪与水下玫瑰窗拼花。'),
    ('05_Plan','正俯视','25.6 米方形庭院，东西两端保留原有门套与封顶。'),
    ('06_Gate','西门内','在距地面 1.76 米的位置望向东门。'),
    ('00_Concept','原概念图','原图为八角池沿。建模时按要求改成正方形，中央石碗保留八角。')]
files=[src/'HM39_T3_SunkenSpring.blend',src/'HM39_Spring.blend']+[rev/(f+'.png') for f,_,_ in frames]
data=dict(stage='Blender 5.1 / Cycles • stills',ue_publish=False,backup='pending',
          dimensions_m={'room':25.6,'coping':10,'water':7.6,'tread':.4,'rise':.135,'level':-.321,'base':-.661},
          files=[str(f) for f in files])
(batch/'delivery.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>T3 · 沉陷圣泉迷苑</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#0d1519;color:#d3dbdb;font-family:system-ui,"Microsoft YaHei",sans-serif;max-width:1900px;padding:16px 3vw}
header,footer,nav{display:flex;align-items:baseline;gap:13px;flex-wrap:wrap}h1{font-size:24px;font-weight:500;margin:0;color:#f7f1e6;letter-spacing:.1em}
small,b{color:#c9a471;letter-spacing:.12em;font-weight:500}small{font-size:12px}header small{margin-left:auto}
nav{margin:18px 0;gap:6px}button{padding:7px 13px;font-size:14px;border:1px solid #344249;background:transparent;border-radius:3px;color:inherit;cursor:pointer}
button.active,button:hover{color:#151f25;background:#d5bb88}img{width:100%;height:calc(100dvh - 200px);object-fit:contain;background:#091115}
footer{margin:11px 0 8px;font-size:14px}a{color:#c9a471;text-underline-offset:.24em}footer a{margin-left:auto}
@media(max-width:800px){img{height:auto}header small{display:none}button{padding:6px}}
</style>
<header><b>T3 / 39</b><h1>沉陷圣泉迷苑</h1><small>树篱迷宫　·　BLENDER 5.1　/　CYCLES</small></header>
<nav></nav><a id="preview" target="_blank"><img id="still" alt="圣泉庭院"></a>
<footer><b id="idx"></b><span id="caption"></span><a id="file" target="_blank">打开原图 ↗</a></footer>
<small>← → 切换机位　·　点击图片查看原尺寸　·　离线建模预览，水体为固定时刻的 Clearwater 波形。</small>
<script>
const items=FRAMES, buttons=items.map(([id,name],i)=>{
 const b=document.createElement('button');b.textContent=name;b.onclick=()=>show(i);
 document.querySelector('nav').appendChild(b);return b;});
let selected=0;
function show(i){
 selected=(i+items.length)%items.length;
 const [id,name,note]=items[selected], dest=id+'.png';
 document.querySelector('#still').src=dest;document.querySelector('#still').alt=name;
 document.querySelector('#caption').textContent=note;document.querySelector('#idx').textContent=id.slice(0,2);
 document.querySelector('#file').href=document.querySelector('#preview').href=dest;
 buttons.forEach((b,j)=>b.classList.toggle('active',j===selected));
}
document.onkeydown=e=>{if(e.key=='ArrowRight')show(selected+1);if(e.key=='ArrowLeft')show(selected-1)};
show(0);
</script></html>"""
(rev/'index.html').write_text(page.replace('FRAMES',json.dumps(frames,ensure_ascii=False)),encoding='utf8')
print(rev/'index.html')
