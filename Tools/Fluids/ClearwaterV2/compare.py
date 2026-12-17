"""Generate a local wipe viewer directly over original game PNGs, never regrade them."""
from paths import *
import csv,statistics,sys,math
pages=[];results={}
for label,name,run,titles in [('圣泉','Spring',sys.argv[1],['庭院全景','铜嘴与落水点','浅阶与水下拼花']),('东溪','Stream',sys.argv[2],['顺流视角','近岸水面','河道远景'])]:
    folder=shots/run/name
    rows=list(csv.DictReader((folder/'frames.csv').read_text(encoding='utf-8-sig').splitlines()))
    raw=(folder/'review.txt').read_bytes()
    log=raw.decode('utf-16' if raw[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig')
    if not ('Version=M_CW2_'+name in log and 'complete' in log):raise RuntimeError('Sampling started before bind '+name)
    if len(rows)!=864:raise RuntimeError('Incomplete '+name)
    for i in range(3):
        poses=[r.split(' eye=')[-1] for r in log.splitlines() if r.startswith('view='+str(i)+' ')]
        if len(poses)!=4 or len(set(poses))!=1:raise RuntimeError('View mismatch')
    def stats(view,mode):
        take=[r for r in rows if int(r['version'])==mode and (view<0 or int(r['view'])==view)]
        def seq(k):return sorted([float(r[k]) for r in take if float(r[k])>0])
        data={}
        for metric in ['wall_ms','gpu_ms','game_ms','render_ms']:
            vals=seq(metric)
            data[metric]={'median':round(statistics.median(vals),3),'p95':round(vals[math.ceil(.95*len(vals))-1],3),'n':len(vals)} if vals else None
        return data
    results[name]={}
    for i,title in enumerate(titles+['汇总']):
        v=i if i<3 else -1
        data=[stats(v,j) for j in (0,1)]
        results[name][title]=data
        if any(not a['gpu_ms'] for a in data):
            hint='GPU 计时不可用'
        else:
            old,new=[a['gpu_ms']['median'] for a in data]
            hint=f'整帧 GPU 中位数　{old:.2f} → {new:.2f} ms　{new-old:+.2f} ms'
        print(name,i,hint.encode('ascii','replace').decode())
        if i==3:continue
        for version in ['old','new']:
            if not (folder/f'View{i}_{version}.png').is_file():raise FileNotFoundError(title)
        pages.append(dict(title=label+' · '+title,hint=hint,base=f'{run}/{name}/View{i}_'))
(shots/'metrics.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf8')
page="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Clearwater V2 · 双样板实机对照</title>
<style>*{box-sizing:border-box}body{margin:0 auto;max-width:1650px;padding:22px;background:#0b1518;color:#d8e6e3;font:15px/1.5 system-ui}header,nav,footer{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}h1{font-weight:530;font-size:24px;margin:0}a,small{color:#9bddcf}nav{justify-content:start;padding:16px 0}button{font:inherit;border:1px solid #36504e;color:#d4e5e1;background:#122326;border-radius:6px;padding:6px 12px;cursor:pointer}button.on{background:#b2e7d6;color:#0a2726}main{position:relative;overflow:hidden;aspect-ratio:16/9;background:#122124}img,.fill{position:absolute;inset:0;width:100%;height:100%;user-select:none}#front{clip-path:inset(0 0 0 var(--x))}#bar{position:absolute;left:var(--x);border-left:2px solid white;height:100%;filter:drop-shadow(0 1px 3px black)}input{margin:0;opacity:0;cursor:ew-resize}b{position:absolute;top:13px;background:#07161cd9;padding:4px 10px;border-radius:4px;font-weight:500}footer{padding-top:12px;color:#b2c5c4}p{color:#90a4a5;font-size:13px}</style>
<header><h1>Clearwater V2　<small>实机对照</small></h1><div id="hint"></div></header>
<nav id="nav"></nav>
<main style="--x:50%"><img id="back"><img id="front"><div id="bar"></div><b style="left:14px">旧版</b><b style="right:14px">新版</b><input id="wipe" class="fill" min="0" max="100" value="50" type="range" aria-label="移动新旧版本分界线"></main>
<footer><span>拖动分界线查看同一区域　·　左右键微调</span><a id="prev">旧版原图</a><a id="next">新版原图</a><a href="SPRING/Spring/Impact.png">圣泉击水</a><a href="STREAM/Stream/Impact.png">东溪击水</a><a href="metrics.json">逐机位统计</a></footer>
<p>UE 5.8 · D3D12 · RTX 3080 Ti · 每机位按旧、新、新、旧顺序采样。去除切换预热和截图帧。整帧时间包含场景、天气和渲染负载，不能单独归因于水体。镜头位置与视角固定，流水、风和火焰随时间变化。</p>
<p>帧时明细　<a href="SPRING/Spring/frames.csv">圣泉</a>　<a href="STREAM/Stream/frames.csv">东溪复测</a>　<a href="Pair4/Stream/frames.csv">东溪首轮</a>　·　东溪远景首轮新版 GPU P95 为 56.85 ms，复测为 14.91 ms。并行进程可能影响数据，尚未确定峰值来源。</p>
<script>const frames=DATA,$=s=>document.querySelector(s);function show(i){const v=frames[i];$('#hint').textContent=v.hint;$('#prev').href=$('#back').src=v.base+'old.png';$('#next').href=$('#front').src=v.base+'new.png';document.querySelectorAll('button').forEach((b,k)=>b.classList.toggle('on',k===i))}frames.forEach((v,i)=>{let b=document.createElement('button');b.textContent=v.title;b.onclick=()=>show(i);$('#nav').appendChild(b)});$('#wipe').oninput=e=>$('main').style.setProperty('--x',e.target.value+'%');show(0)</script></html>"""
(shots/'index.html').write_text(page.replace('DATA',json.dumps(pages,ensure_ascii=False)).replace('SPRING',sys.argv[1]).replace('STREAM',sys.argv[2]),encoding='utf8')
