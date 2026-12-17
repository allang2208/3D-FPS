"""Archive the selected concept, publish the local review board, and record input dependencies."""
from pathlib import Path
import os,shutil,json,hashlib
from PIL import Image
p=Path(__file__).resolve().parents[4]
lib=Path(os.environ.get("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=lib/'PlanA36'
b=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA36')
r=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36')
original=Path(os.environ.get('HM36_CONCEPT',str(r/'00_Concept.png')))
description=Path(os.environ.get('HM36_DESIGN',str(src/'00_Design.md')))
for a,f in [(original,r/'00_Concept.png'),(description,src/'00_Design.md')]:
    if not f.is_file() and a.exists():shutil.copy2(a,f)
shots=[
 ('01_DuskCourt','黄昏中庭','新布局','两只火盆绕中心各错开 29°，保留 4.2 米半径。从入口侧面辨认黑曜石碑、刻度环和藤门。'),
 ('02_Instrument','日晷单体','工作室','5.5 米的黑曜石晷针与 32° 倾斜铜环。工作室中单独检查轮廓、承托和地面的残缺时圈。'),
 ('03_Chapter','刻度与镂空','金属细节','二十四段铜板，双组罗马时标、四叶孔、双唇滚边和细分刻线。黑石纹理跨棱线连续。'),
 ('04_Arcade','石座与支架','石作细节','沿八边形基座排布 24 组尖拱与三叶花。错层石阶、支座和接头均保留独立几何。'),
 ('05_InSitu','庭院近看','场景细节','同一日晷置入湿石地面和两处暖光之间。这里使用 Blender 的材质与体积火焰。'),
 ('07_Threshold','入口视线','推荐位置','火盆从通道轴线让开，近端与远端同时可见。用下面的按钮切换同机位原布局。'),
 ('06_Plan','俯视布局','局部剖切','显示两侧通道的开口。俯视图临时隐藏门顶和上方垂藤，游戏配置未变。'),
 ('00_Concept','原概念','设计参照','前一轮生成的氛围参考图。其余画面均为 Blender 5.1 Cycles 渲染。'),
 ('08_AxisBefore','原轴线','旧摆位预览','同一入口相机。原布置的近端火盆遮住部分台阶，远端火盆被日晷遮挡。')]
records=[]
for f,label,kind,note in shots:
    a=r/(f+'.png')
    with Image.open(a) as im:w,h=im.size
    records.append(dict(file=a.name,name=label,section=kind,note=note,w=w,h=h))
layout=json.loads((b/'blender-readback.json').read_text(encoding='utf8'))
sources=json.loads((b/'HM36_Court-sources.json').read_text(encoding='utf8'))
receipt=dict(traces=layout,shots=records,project_root=str(p),engine_imported=False,fbx_sources=sum(k.endswith('.fbx') for k in sources),
         master={x.name:dict(bytes=x.stat().st_size,sha256=hashlib.sha256(x.read_bytes()).hexdigest()) for x in src.iterdir() if x.suffix in ('.blend','.fbx')})
(b/'delivery.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding='utf8')
page="""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>黑曜日晷中庭 · T6</title>
<style>
*{box-sizing:border-box}body{background:#101516;color:#eae8dd;font:15px/1.6 "Microsoft YaHei",sans-serif;margin:0}main{max-width:1540px;padding:26px 4vw 60px;margin:auto}
header,footer,.line,.tools{display:flex;align-items:center;gap:14px;flex-wrap:wrap}header,footer,.line{justify-content:space-between}
small,em{color:#cfa766;font:12px/1.6 "Consolas",monospace;letter-spacing:.16em}h1{font:500 clamp(26px,3vw,43px)/1.45 "SimSun",serif;margin:2px 0 14px;letter-spacing:.09em}
a,button{font:inherit;color:inherit;text-decoration:none;border:1px solid #404c49;background:#181f20;border-radius:5px;cursor:pointer;padding:7px 14px}
button:hover,a:hover{color:#fff5dc;border-color:#ba9460}button.chosen{color:#ebcc95;border-color:#d8ad6b}
figure{margin:0;position:relative;background:#080b0c;overflow:hidden;border:1px solid #303936;border-radius:6px}
#hero{width:100%;height:clamp(330px,64vh,1000px);display:block;object-fit:contain;cursor:zoom-in}
#nav{display:grid;grid-template-columns:repeat(8,1fr);gap:10px;margin-bottom:15px}
#nav button{padding:4px 4px 6px;text-align:center;color:#c2c6c2;font-size:13px;min-width:0}
#nav img{object-fit:cover;aspect-ratio:1.75;width:100%;display:block;margin-bottom:5px;border-radius:3px}
.line{margin:13px 0}.tools{gap:6px}.tools button,.tools a{font-size:13px;padding:6px 11px}
#note{color:#b2bcb8;margin:5px 0 19px}.line strong{font-size:20px;font-weight:500;margin-right:10px}
footer{border-top:1px solid #36403c;padding-top:18px;font-size:13px;color:#a5b0ab}.info{display:flex;gap:14px;color:#a7b5b1;flex-wrap:wrap;font-size:13px}.info b{color:#e3c594;font-weight:400}
@media(max-width:810px){#nav{grid-template-columns:repeat(4,1fr)}#hero{height:53vh}.info{margin-bottom:16px}.tools{gap:3px}main{padding:16px 3vw}}
</style></head><body><main><header><div><small>HEDGE MAZE　 /　 ROOM 06</small><h1>黑曜日晷中庭</h1></div>
<div class="info"><span>庭院 <b>25.6 × 25.6 m</b></span><span>晷针 <b>5.5 m</b></span><span>铜环 <b>32°</b></span></div></header>
<div id="nav"></div><figure><img id="hero" alt="日晷"></figure>
<div class="line"><div><strong id="name"></strong><em id="meta"></em></div>
<div class="tools"><button id="prev">←</button><button id="next">→</button><button id="compare">入口摆位对照</button><a id="open" target="_blank">查看原图</a></div></div>
<p id="note"></p><footer><span>BLENDER 5.1　/　CYCLES　 ·　方向键换图，空格键切换入口摆位</span><span>树篱迷宫　·　2026.12.16　·　建模预览</span></footer></main>
<script>
const shots=__FRAMES__,el=k=>document.getElementById(k);let i=0;
function show(n){i=(n+shots.length)%shots.length;const s=shots[i];el('hero').src=s.file;el('hero').alt=s.name;el('name').textContent=s.name;el('note').textContent=s.note;
el('meta').textContent=s.section+'　'+s.w+' × '+s.h;el('open').href=s.file;el('compare').textContent=i==8?'看对角布局':i==5?'看原轴线布置':'入口摆位对照';
[...el('nav').children].forEach((b,j)=>{b.classList.toggle('chosen',j===(i===8?5:i));b.setAttribute('aria-pressed',String(j===(i===8?5:i)))})}
shots.slice(0,8).forEach((s,j)=>{let b=document.createElement('button'),m=document.createElement('img');m.src=s.file;m.alt='';b.append(m,s.name);b.onclick=()=>show(j);el('nav').appendChild(b)})
el('hero').onclick=()=>el('open').click();el('prev').onclick=()=>show(i-1);el('next').onclick=()=>show(i+1);el('compare').onclick=()=>show(i===5?8:5);
window.onkeydown=e=>{if(e.key==='ArrowLeft')show(i-1);if(e.key==='ArrowRight')show(i+1);if(e.key===' '){e.preventDefault();el('compare').click()}};show(0)
</script></body></html>"""
(r/'index.html').write_text(page.replace('__FRAMES__',json.dumps(records,ensure_ascii=False)),encoding='utf8')
print('Board:',r/'index.html',len(records),'plates;',receipt['fbx_sources'],'FBX inputs')
