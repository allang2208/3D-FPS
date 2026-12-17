"""Read-only comparison of the current and preceding versions. Camera equality is required."""
from pathlib import Path
import json, numpy as np
from PIL import Image
d=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA35')
out=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35')/'Closeup'
def records(label):
    c=json.loads((d/label/'cameras.json').read_text())
    assert c['seed']==73109 and c['garden_hour']==12.
    return {q["id"]:q for q in c["frames"]}
old,new=records('Before'),records('Plate')
notes={
'01_Pavilion':['凉亭正面','原尖拱与穹顶保留，近处改用分块石阶、束柱与卷叶柱头。'],
'02_Brazier':['庭院火盆','对照炉心、余炭和锻铁架。炭床边缘加入碎炭，明火单独模拟。'],
'03_Candelabrum':['五臂烛台','比较卷铁支架、烛盘、蜡泪和五处烛焰。'],
'04_Stoop':['柱脚与石阶','踏步分块收边，攀藤末端顺柱脚分叉落到石台。'],
'05_Lantern':['八面吊灯','原有青色灯光保留，增加金属格栅、雾玻璃和底部吊饰。'],
'07_Full':['庭院全景','同一路口看向凉亭，检查两侧灯具和拱下通路。']}
assert set(new)==set(notes)
inst=json.loads((d/'Plate'/'mounted.json').read_text())
assert len(inst['fires'])==4 and len(inst['lights'])==10
for x,y,z,kind,active in inst['fires']:
    assert active and kind=='NS_CampfireTorchFire' and z==108.
    assert any(a==x and b==y and h==149. for a,b,h,_ in inst['lights'])
counts={key:entry['count'] for key,entry in inst['instances'].items()}
for key,n in [('HISM_OssuaryCryptBrazier',4),('HISM_OssuaryCandelabra',4),('HISM_OssuaryPavilion',1),('HISM_SecretBraziers',12),('HISM_SecretCandelabra',2)]:
    assert counts[key]==n
    assert ('_A35_' if 'Ossuary' in key else '_T1_') in inst['instances'][key]['mesh']
items=[]
for id,(title,note) in notes.items():
    pair={}
    f=new[id]
    for prop in ('target','eye','size','fov','torch'):assert old[id][prop]==f[prop],(id,prop)
    assert f['fire_active']==[True]*4
    for label in ['Before','Plate']:
        path=d/label/(id+'.png')
        with Image.open(path) as im:
            assert im.size==tuple(f['size'])
            y=np.asarray(im)[:,:,:3]@np.array([.2126,.7152,.0722])
        pair[label]=dict(mean=round(float(y.mean()),2),over240=round(float((y>240).mean()*100),5),over250=round(float((y>250).mean()*100),5))
    print(id,pair['Plate'])
    items.append(dict(k=id,label=title,note=note,width=f['size'][0],height=f['size'][1],fov=f['fov'],levels=pair))
(out/'comparison.json').write_text(json.dumps(dict(seed=73109,identical_cameras=True,fire=inst['fires'],lights=inst['lights'],counts=counts,shots=items),indent=2,ensure_ascii=False),encoding='utf8')
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>月光骸骨庭院 · 近景对照</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101515;color:#e9e4d9;font:15px/1.6 'Microsoft YaHei',sans-serif}main{max-width:1440px;margin:auto;padding:24px clamp(14px,3vw,42px) 46px}
header,nav,.controls,footer{display:flex;gap:9px;align-items:center;flex-wrap:wrap}header{justify-content:space-between}small,#meta{font:12px/1.7 monospace;letter-spacing:.09em;color:#b6beb7}small{color:#d6b679}h1{margin:0 0 6px;font-size:clamp(23px,3vw,32px);font-weight:500}
nav{margin:15px 0}button,a{appearance:none;cursor:pointer;border-radius:5px;border:1px solid #44504c;background:transparent;color:#ced7ce;padding:7px 14px;font:inherit;font-size:14px;text-decoration:none}button:hover,a:hover{background:#2c3432}button[aria-pressed=true]{background:#d9bc84;border-color:#d9bc84;color:#171912}a{font-size:13px}figure{margin:0;position:relative;max-width:100%;user-select:none;touch-action:pan-y;cursor:ew-resize;overflow:hidden;background:#070908;--split:34%;border-radius:5px}
figure img{display:block;width:100%;pointer-events:none}#before{position:absolute;left:0;top:0;clip-path:inset(0 calc(100% - var(--split)) 0 0)}
#stage{display:flex;justify-content:center;background:#0c0f10;border-radius:6px;border:1px solid #283130}
#divider{position:absolute;top:0;height:100%;width:2px;background:#f4ecd7;left:var(--split);filter:drop-shadow(0 1px 1px #13130d)}#divider:after{content:'↔';position:absolute;top:49%;left:1px;transform:translate(-50%,-50%);background:#efe4c9;color:#171916;height:32px;width:32px;text-align:center;border-radius:50%;font-size:21px;line-height:30px}
label{position:absolute;top:12px;padding:3px 11px;background:#101515c9;border-radius:4px;font-size:12px;pointer-events:none}#left{left:12px;color:#dadad4}#right{right:12px;color:#efd198}.controls{justify-content:center;margin:13px 0}.controls input{accent-color:#e1bf7c;width:min(40%,390px)}p{margin:8px 0;color:#c9cec5}footer{color:#9fa99e;font-size:13px;border-top:1px solid #39423e;padding-top:12px}footer span{flex:1;min-width:230px}
</style><main><header><div><small>FPSGAME　/　树篱迷宫　·　V35</small><h1>月光骸骨庭院</h1></div><div id="meta"></div></header>
<nav id="nav"></nav><div id="stage"><figure id="view"><img id="after" alt="精修版"><img id="before" alt="旧版"><label id="left">旧版</label><label id="right">精修版</label><div id="divider"></div></figure></div>
<div class="controls"><button onclick="move(100)">看旧版</button><input type="range" min="0" max="100" value="34" aria-label="旧版所占比例" oninput="move(this.value)" id="range"><button onclick="move(0)">看精修版</button><button onclick="move(50)">各半</button></div>
<p id="caption"></p><footer><span>UE 5.8 · D3D12 离屏实拍 · 种子 73109 · 固定日光。拖动分界线查看，左右方向键换机位。</span><a id="goOld" target="_blank">旧版原图</a><a id="goNew" target="_blank">精修原图</a></footer></main>
<script>
const shots=__SHOTS__,el=id=>document.getElementById(id),view=el('view');let i=0;
function move(v){v=Math.max(0,Math.min(100,+v));view.style.setProperty('--split',v+'%');el('range').value=v;el('left').hidden=v<12;el('right').hidden=v>86;el('divider').hidden=v==0||v==100}
function select(j){i=(j+shots.length)%shots.length;const s=shots[i];el('after').src=el('goNew').href='Plate/'+s.k+'.png';el('before').src=el('goOld').href='Before/'+s.k+'.png';view.style.width='min(100%, '+(73*s.width/s.height)+'vh)';view.style.aspectRatio=s.width+'/'+s.height;el('caption').textContent=s.note;el('meta').textContent=(i+1)+' / '+shots.length+'　'+s.width+' × '+s.height+'　FOV '+s.fov+'°';Array.from(el('nav').children).forEach((b,k)=>b.setAttribute('aria-pressed',k===i))}
shots.forEach((s,j)=>{let b=document.createElement('button');b.textContent=s.label;b.onclick=()=>select(j);el('nav').appendChild(b)});
function slide(e){const box=view.getBoundingClientRect();move(100*(e.clientX-box.left)/box.width)}
view.onpointerdown=e=>{view.setPointerCapture(e.pointerId);slide(e)};view.onpointermove=e=>{if(view.hasPointerCapture(e.pointerId))slide(e)};
window.onkeydown=e=>{if(e.target===el('range'))return;if(e.key==='ArrowRight')select(i+1);if(e.key==='ArrowLeft')select(i-1)};
select(0);move(34)
</script></html>"""
(d/'index.html').write_text(page.replace('__SHOTS__',json.dumps(items,ensure_ascii=False)),encoding='utf8')
