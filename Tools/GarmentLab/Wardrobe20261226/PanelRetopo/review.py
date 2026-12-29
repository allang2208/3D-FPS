"""Generate a portable offline review page alongside the 96 unedited UE images."""
from panels import *
batch=sys.argv[1]
review=ROOT/'Work/BlueMageCuffR3'/batch
panels=work/batch
def rows(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
lods=rows(panels/'new-lods.csv')
times=rows(review/'jump/times-ms.csv')
metrics={}
for key in keys:
    item=next(x for x in lods if x['asset']==key and x['lod']=='0')
    def ms(k):
        row=next(x for x in times if x['scope']==key and x['metric']==k)
        return [round(float(row[p]),4) for p in ('old50','new50')]
    metrics[key]=[int(item['tris_new']),int(item['verts_old']),int(item['verts_new']),round(float(item['saving_pct']),1),
                  *ms('scene_gpu'),*ms('cloth'),*ms('cpu_skin')]
    for suffix in ('','_Rifle.Walk.Fwd','_Crouch.Walk.Fwd','_JumpRun'):
        for f in [0,30,58]:
            for i in [0,1]:
                assert (review/f'jump/{key}{suffix}_{f:02d}_{i}.png').stat().st_size>10000
page="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>女性衣物分区重拓扑 · R01</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101315;color:#edf2f6;font:15px/1.65 "Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{margin:2.2vh auto;width:min(1220px,96vw)}h1{font-size:clamp(21px,2vw,29px);margin:0;font-weight:600}
header,.bar,.data{display:flex;align-items:center;flex-wrap:wrap;gap:10px;justify-content:space-between}
header span,small,.note{color:#a0b0bc}header span{letter-spacing:2px}label{display:flex;align-items:center;gap:9px;font-size:14px}
select,a,button{font:inherit;border:1px solid #46535e;background:#1b2228;border-radius:6px;color:inherit;text-decoration:none;padding:6px 12px;cursor:pointer}a:hover,button:hover{border-color:#6cddcc}
.bar{justify-content:flex-start;gap:10px 16px;margin:14px 0}#stage{position:relative;width:100%;aspect-ratio:16/9;background:#010101;overflow:hidden;--split:50%}
img{width:100%;position:absolute;inset:0;pointer-events:none}#before{clip-path:inset(0 calc(100% - var(--split)) 0 0)}
#edge{position:absolute;top:0;bottom:0;width:1px;left:var(--split);background:#8efbe4}
#stage b{position:absolute;top:12px;padding:4px 10px;font-size:13px;background:#132127dd;font-weight:500}
input{position:absolute;inset:0;width:100%;height:100%;margin:0;cursor:ew-resize;opacity:0}
#stage:focus-within{outline:1px solid #82e0d7}.data{margin-top:10px}.data div{flex:1 1 auto;padding:8px 14px;background:#192127}
strong{display:block;font-size:18px;font-weight:500}em{font-style:normal;color:#82e0d7}.note{font-size:13px}
</style>
<main><header><h1>女性衣物分区重拓扑 · 同机位对照</h1><span>KAITLIN　/　R01　/　LOD 0</span></header>
<div class="bar"><label>衣物<select id="garment">
<option value="BlueWorld">蓝色法袍 · 世界版</option><option value="BlueOwner">蓝色法袍 · 本人版</option>
<option value="GuardWorld">密陵守卫 · 世界版</option><option value="GuardOwner">密陵守卫 · 本人版</option></select></label>
<label>动作<select id="action"><option value="_JumpRun">跑跳</option><option value="_Rifle.Walk.Fwd">持枪步行</option><option value="_Crouch.Walk.Fwd">蹲走</option><option value="">合成起跳</option></select></label>
<label>帧<select id="frame"><option>00</option><option selected>30</option><option>58</option></select></label>
<button id="swap">整图切换</button><button id="middle">左右对照</button><a id="old" target="_blank">旧版原图</a><a id="current" target="_blank">新版原图</a></div>
<div id="stage"><img id="after" alt="新版"><img id="before" alt="旧版"><div id="edge"></div>
<b id="left" style="left:12px">旧版</b><b id="right" style="right:12px;color:#82e0d7">R01</b>
<input id="compare" type="range" min="0" max="1000" value="500" aria-label="左右拖动对比同机位"></div>
<div class="data" id="info"></div>
<p class="note">在图上左右拖动对比，原图分辨率为 1920 × 1080。本人版包含手臂与武器，世界版单独展示服装，蹲走从背面观察。下方数据取该网格四段动作、每段四轮的中位数。三角面含禁绘代理。GPU 计时包含预览场景，CPU 蒙皮是额外的离线测试，两者均不能直接换算成游戏帧率。</p></main>
<script>
const dataset=DATAJSON
const e=id=>document.getElementById(id)
function split(x){
 e('stage').style.setProperty('--split',x/10+'%')
 e('compare').value=x
 e('left').hidden=x<100
 e('right').hidden=x>900
}
function show(){
 const key=e('garment').value
 const file='jump/'+key+e('action').value+'_'+e('frame').value+'_'
 e('before').src=e('old').href=file+'0.png'
 e('after').src=e('current').href=file+'1.png'
 const [t,v,w,s,g,h,c,d,a,b]=dataset[key],num=x=>x.toLocaleString('zh-CN'),pair=(x,y)=>x.toFixed(3)+' → '+y.toFixed(3)
 const cells=[['三角面均为',num(t)],['渲染顶点　<em>−'+s+'%</em>',num(v)+' → '+num(w)],['场景 GPU · ms',pair(g,h)],['裙摆解算 · ms',pair(c,d)],['离线 CPU 蒙皮 · ms',pair(a,b)]]
 e('info').innerHTML=cells.map(([label,value])=>'<div><small>'+label+'</small><strong>'+value+'</strong></div>').join('')
}
document.querySelectorAll('select').forEach(x=>x.onchange=show)
e('compare').oninput=ev=>split(+ev.target.value)
e('swap').onclick=()=>split(+e('compare').value>500?0:1000)
e('middle').onclick=()=>split(500)
show()
</script></html>"""
(review/'compare.html').write_text(page.replace('DATAJSON',json.dumps(metrics)),encoding='utf8')
print(json.dumps(metrics,indent=1))
