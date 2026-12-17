"""Static gallery. Pair direct UE captures with untouched Blender reference files."""
from pathlib import Path
import os, json
root=Path(os.environ.get('HM_DATA','F:/FPSGAMEData'))
out=root/'ArtReviews/HedgeMaze/20261216-PlanA41'
batch=root/'ArtProduction/HedgeMaze/20261216-PlanA41'
folder=os.getenv('HM41_SET','Final')
rec=json.loads((out/folder/'capture.json').read_text(encoding='utf8'))
labels={'07_Header':'藤门正视','01_Court':'庭院全景','02_Square':'石阶斜俯视','03_Font':'八角泉台','04_Waterside':'池畔','05_Plan':'正俯视','06_Gate':'西门内'}
shots=[]
for f in rec['frames']:
    k=f['name']
    if k not in labels:continue
    shots.append(dict(title=labels[k],name=k,ue=folder+'/'+k+'.png',bl='../20261216-PlanA39/'+k+'.png',before='../20261216-PlanA40/Dusk/'+k+'.png',
                      spec=str(f['w'])+' × '+str(f['h'])+'　·　'+('正交' if f['ortho'] else '水平视角 %.1f°'%f['fov'])))
page="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>沉陷圣泉迷苑 · V41 · UE 与 Blender 原场景</title><style>
*{box-sizing:border-box}body{background:#091113;color:#e7ede7;font:15px system-ui,'Microsoft YaHei',sans-serif;margin:0 auto;padding:18px 3vw;max-width:2100px}
h1{font:500 24px system-ui;margin:0;letter-spacing:.07em}header,nav,footer,.row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
small,em{font-size:13px;color:#98adac;font-style:normal}header em,footer a{margin-left:auto}a,strong{color:#e8c482;text-underline-offset:.32em}
nav{margin:18px 0 12px}button{background:#142325;color:#ced6d4;border:1px solid #334647;border-radius:4px;padding:7px 13px;cursor:pointer}
button.active,button:hover{color:#122024;background:#e3c28c}
figure{position:relative;margin:0 auto;overflow:hidden}img{display:block;width:100%;height:auto}
#ue{position:absolute;inset:0;width:100%;height:100%}
#rule{position:absolute;inset:0 auto 0 50%;width:1px;box-shadow:0 0 4px black;background:#f1dfa8;pointer-events:none}
input{accent-color:#d3b575;width:clamp(100px,24vw,600px)}footer{padding:12px 0}code{color:#bdcec7}
.row{justify-content:center;margin-bottom:12px}
@media(max-width:780px){header em{display:none}footer a{margin-left:0}button{padding:6px}}
</style>
<header><strong>T3</strong><h1>沉陷圣泉迷苑</h1><em>UE 5.8 离屏拍摄　/　Blender 5.1　·　种子 SEED</em></header>
<nav></nav><div class="row">
<button id="switch" onclick="choose()">当前参照 · Blender</button><button onclick="cut(0)">看参照</button><input type="range" min="0" max="100" value="100" aria-label="UE 画面占比" oninput="cut(this.value)">
<button onclick="cut(100)">UE V41</button><button onclick="cut(50)">同机位对照</button></div>
<figure><img id="bl" alt="对照原图"><img id="ue" alt="UE 截图"><span id="rule"></span></figure>
<footer><strong id="title"></strong><small id="spec"></small><a id="original" target="_blank">UE 原图 ↗</a><a id="source" target="_blank">Blender 原图 ↗</a></footer>
<small>← → 切换镜头　·　拖动滑块对照左侧 UE V41 和右侧参照图　·　光照沿用迷宫黄昏预览。传送指令 <code>fps.HedgeMaze.TeleportRoom T3</code></small>
<footer><a href="Centered/06_Gate.png" target="_blank">东门居中 · 种子 73116 ↗</a><a href="Centered/07_Header.png" target="_blank">居中门顶 ↗</a><a href="Final/03_Waves.png" target="_blank">泉台水波另一帧 ↗</a></footer>
<script>
const q=s=>document.querySelector(s),shots=SHOTLIST;
let i=0,before=false;
function choose(){before=!before;show(i);cut(50)}
const buttons=shots.map((d,j)=>{const b=document.createElement('button');b.innerText=d.title;b.onclick=()=>show(j);q('nav').append(b);return b});
function cut(p){q('input').value=p;q('#ue').style.clipPath='inset(0 '+(100-p)+'% 0 0)';q('#rule').style.left=p+'%';q('#rule').hidden=p==0||p==100}
function show(j){i=(j+shots.length)%shots.length;let s=shots[i];let solo=s.name==='07_Header';q('#source').hidden=solo;
q('#switch').innerText=before?'当前参照 · UE V40':'当前参照 · Blender';
q('#source').innerText=before?'UE V40 原图 ↗':'Blender 原图 ↗';
q('#bl').src=q('#source').href=solo?s.ue:before?s.before:s.bl;q('#ue').src=q('#original').href=s.ue;
q('.row').style.visibility=solo?'hidden':'visible';if(solo)cut(100);
q('#title').textContent=s.title;q('#spec').textContent=s.spec;

buttons.forEach((b,k)=>b.classList.toggle('active',k==i));resize()}
function resize(){const f=shots[i];const [w,h]=f.spec.split('　')[0].split(' × ').map(Number);
q('figure').style.maxWidth=(Math.max(innerHeight-241,360)*w/h)+'px'}
onresize=resize;onkeydown=e=>{if(e.target.tagName==='INPUT')return;if(e.key==='ArrowLeft')show(i-1);if(e.key==='ArrowRight')show(i+1)};
show(0);cut(100);
</script></html>"""
(out/'index.html').write_text(page.replace('SHOTLIST',json.dumps(shots,ensure_ascii=False)).replace('SEED',str(rec['seed'])),encoding='utf8')
print('HM41 gallery',len(shots),out)
