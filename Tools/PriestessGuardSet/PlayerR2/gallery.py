"""A self-contained local index. The two image layers are the unedited UE outputs."""
from routes import *
import html
version=sys.argv[1]
report=read(review/version/'report.json')
cams=set(report['cameras'])
shots=[]
names={'ASH12':'ASH-12','M4':'M4A1','M4Reload':'M4A1 换弹','M4Inspect':'M4A1 检视','RuneSword':'符文剑','Body':'身体','Traversal':'翻越','FrostArms':'霜晶剑手臂','FrostSword':'霜晶剑','Bow':'旧弓','BowApex':'现役弓','Super90':'Super 90 旧版','Super90MW22':'Super 90 现役','Kaitlin':'Kaitlin','Jason':'Jason','Axe':'采伐斧','Pickaxe':'矿镐'}
labels=dict(Eye='视野',View='近景',Front='正面',Side='侧面',Back='背面',Quarter='斜侧',Knees='膝甲',Torso='胸甲',l='左臂',r='右臂',l_Couter='左肘外侧',r_Couter='右肘外侧',l_Fold='左肘内侧',r_Fold='右肘内侧')
def add(key,group):
    rig=next(n for n in sorted([*paths,*names],key=len,reverse=True) if key.startswith(n+'_'))
    view=key[len(rig)+1:]
    title=names.get(rig,rig)+' · '+labels.get(view,view)
    shots.append(dict(key=key,title=title,group=group,rig=rig))
for k in ['ASH12_View','M4Inspect_r_Couter','Kaitlin_Knees','ASH12_Eye','M4Reload_Eye','RuneSword_r_Couter','Super90MW22_Eye','BowApex_Eye']:
    add(k,'重点')
for r in paths:
    for s in sides(r):
        add(r+'_'+s,'手臂')
for k in sorted(cams-{q['key'] for q in shots}):
    add(k,'角色' if k.startswith(('Kaitlin','Jason')) else '动作')
assert len(shots)==len(cams)
for case in ('Boot','Standard'):
    for name,title in [('Unarmed_Idle_0','待机 LOD0'),('Unarmed_Idle_1','待机 LOD1'),('Unarmed_Idle_2','待机 LOD2'),('Unarmed_Jog_Fwd_0','慢跑'),('Crouch_Idle_0','深蹲')]:
        key=case+'_'+name
        shots.append(dict(key=key,title=('靴型' if case=='Boot' else '普通')+' · '+title,group='膝甲',rig='Kaitlin'))
page="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>密陵守卫重铠 · 穿戴对照</title>
<style>
*{box-sizing:border-box} body{background:#10151a;color:#edece8;margin:0;font:15px/1.6 "Microsoft YaHei UI",sans-serif}header,nav,.row{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
main{max-width:1560px;margin:auto;padding:22px 3.4%}header{justify-content:space-between;border-bottom:1px solid #364048;padding-bottom:14px}h1{margin:0;font-size:26px}small,.hint{color:#a5b0b8}small{font-size:13px;letter-spacing:2px}nav{margin:18px 0}button,select{background:#1e2830;color:inherit;font:inherit;border:1px solid #394750;border-radius:7px;padding:7px 14px;cursor:pointer}button:hover,a:hover{color:white;border-color:#97bbb6}button.on{background:#b5e3d2;color:#12221d}select{min-width:250px;max-width:100%}a{color:#abdace;text-decoration:none}figure{margin:0;position:relative;display:grid;grid-template-columns:1fr 1fr;gap:4px;background:#283239}figure img{width:100%;height:100%;display:block;object-fit:contain}figure.wipe{display:block}figure.wipe img{max-height:70vh}#new{position:relative}.wipe #new{position:absolute;inset:0;clip-path:inset(0 0 0 var(--val))}input{width:100%;accent-color:#a9dfce}.label{position:absolute;top:12px;padding:4px 14px;border-radius:5px;background:#081215dd;pointer-events:none}#a{left:12px;color:#f2cc8c}#b{right:12px;color:#9be8c6}.row{margin:12px 0;justify-content:space-between}strong{font-size:19px}#num{color:#a3b4bf;font-variant-numeric:tabular-nums}
@media(max-width:700px){main{padding:12px}h1{font-size:21px}nav{gap:6px}button,select{padding:6px 9px}select{flex:1}}
</style><main><header><div><small>PLAYER R2　/　UE 5.8</small><h1>密陵守卫重铠 · 穿戴对照</h1></div><a href="VERSION/rigs.csv">24 组测量明细 ↗</a></header>
<nav><span id="groups"></span><select id="pick" aria-label="选择机位"></select><button id="prev">上张</button><button id="next">下张</button><button id="mode">滑动比对</button></nav>
<div class="row"><strong id="title"></strong><span id="num"></span></div>
<figure id="pair"><img id="old" alt="修前"><div id="new"><img id="now" alt="修后"></div><span id="a" class="label">修前</span><span id="b" class="label">修后</span></figure>
<input type="range" id="slider" value="50" min="0" max="100" aria-label="对比位置" hidden>
<div class="row"><a id="before" target="_blank">修前原图 ↗</a><span class="hint">同一角色、动作帧、灯光和机位　·　左右方向键切图</span><a id="after" target="_blank">修后原图 ↗</a></div>
<div id="info"></div><p class="hint">离屏渲染，未叠加界面和镜头惯性。每组手臂分别检查实际存在的左右侧。测量记录的是采样方向未命中网格的次数，同一个缺口可影响多个方向。现役三款弓和 Super 90 共用 M4 臂甲。</p>
</main><script>const all=SHOTS, rows=ROWS, el=id=>document.getElementById(id);
let options=[],idx=0;
function select(group){options=all.filter(v=>v.group===group);el('pick').replaceChildren(...options.map((v,i)=>new Option(v.title,i)));
for(const b of el('groups').children)b.classList.toggle('on',b.textContent===group);show(0)}
function show(i){idx=(i+options.length)%options.length;const v=options[idx],s=v.key+'.png';const legs=v.group==='膝甲';el('old').src=el('before').href=(legs?'VERSION/Original_':'Before/')+s;el('now').src=el('after').href=(legs?'VERSION/Tucked_':'VERSION/')+s;el('title').textContent=v.title;el('num').textContent=(idx+1)+' / '+options.length;el('pick').value=idx;
const r=rows.find(q=>q.rig===({M4Inspect:'M4',M4Reload:'M4',Super90MW22:'M4',BowApex:'M4'}[v.rig]||v.rig));el('info').textContent=r?'骨架 '+r.rig+'　·　'+r.frames+' 个姿势样本　·　前臂未覆盖方向 '+r.before_misses+' → '+r.after_misses+'　·　修后腕口未覆盖方向 '+r.wrist_misses:(legs?'单独观察膝甲搭接与内衬。':'五件套待机，靴型腿甲。')}
for(const g of new Set(all.map(v=>v.group))){let b=document.createElement('button');b.textContent=g;b.onclick=()=>select(g);el('groups').append(b)}
el('prev').onclick=()=>show(idx-1);el('next').onclick=()=>show(idx+1);el('pick').onchange=e=>show(+e.target.value);
el('slider').oninput=()=>el('pair').style.setProperty('--val',el('slider').value+'%');el('mode').onclick=()=>{let state=el('pair').classList.toggle('wipe');el('slider').hidden=!state;el('mode').textContent=state?'并排比对':'滑动比对';el('slider').oninput()};
onkeydown=e=>{if(e.target.tagName==='INPUT'||e.target.tagName==='SELECT')return;if(e.key==='ArrowLeft')show(idx-1);if(e.key==='ArrowRight')show(idx+1)};select('重点');</script></html>"""
(review/'index.html').write_text(page.replace('SHOTS',json.dumps(shots,ensure_ascii=False)).replace('ROWS',json.dumps(report['arms'])).replace('VERSION',version),encoding='utf8')
print('Paired gallery',len(shots))
