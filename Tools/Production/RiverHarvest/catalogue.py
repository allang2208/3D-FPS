"""Model-level catalogue of stone health and yields from the editor's native balance export."""
import json,html,sys
from pathlib import Path
root,review=map(Path,sys.argv[1:3])
data=json.loads((root/'balance.json').read_text(encoding='utf8'))
photos=json.loads((root/'portraits.json').read_text(encoding='utf8'))
models=[]
for photo in photos:
    group=[p for p in data['points'] if p['mesh']==photo['path'] and not p['ore']]
    if not group:raise RuntimeError(photo['path'])
    def span(field):
        a=[int(p[field]) for p in group]
        return min(a),max(a)
    def fmt(lo,hi):
        return str(lo) if lo==hi else f"{lo}–{hi}"
    h1,h2=span('hp')
    s1,s2=span('stone')
    models.append(dict(code=photo['code'],name=photo['label'],hp=fmt(h1,h2),stone=fmt(s1,s2),
                       hp_min=h1,hp_max=h2,drop_min=s1,drop_max=s2,mesh=photo['path'].split('.')[-1]))
(root/'models_summary.json').write_text(json.dumps(models,indent=2,ensure_ascii=False),encoding='utf8')
cards=[]
for m in models:
    m={k:html.escape(str(v)) for k,v in m.items()}
    cards.append('''<article data-key="{code}" data-yield="{stone}">
    <button class="image" aria-label="放大{name}" data-id="{code}"><img src="Models/{code}.png" alt="{name}" width="1400" height="960"><span>{code}</span></button>
    <section><h2>{name}</h2><div class="metric"><span>生命值 <b>{hp}</b></span><span>掉落 <b>{stone}</b> 块</span></div></section>
    </article>'''.format(**m))
page="""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>丘陵可采石块图鉴</title>
<style>
:root{color-scheme:light;--ink:#192f35;--sub:#425d61;--line:#cdd8d6;--paper:#f3f6f4}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font-family:"Microsoft YaHei","Noto Sans CJK SC",sans-serif}
main{max-width:1460px;margin:0 auto;padding:38px clamp(16px,3vw,52px) 64px}
header{display:flex;align-items:center;justify-content:space-between;gap:28px;flex-wrap:wrap}
h1{font-size:clamp(26px,3vw,38px);line-height:1.2;margin:0 0 14px;font-weight:700;letter-spacing:.015em}
p{margin:0;line-height:1.75;color:var(--sub);font-size:14px}
nav{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
button{cursor:pointer;border:0;font:inherit;color:inherit}nav button{background:transparent;border-radius:6px;padding:9px 13px;font-size:14px}nav button[aria-pressed=true]{background:#154d4a;color:white}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,294px),1fr));gap:20px;margin-top:25px}
article{background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.image{width:100%;position:relative;background:#a3abb4;display:block;padding:0;cursor:zoom-in}
.image span{position:absolute;left:14px;top:14px;border-radius:4px;color:#fff;background:#172d34d9;font:600 13px/1.3 Consolas,monospace;padding:5px 9px}
.image img{width:100%;height:auto;display:block}
section{padding:16px 19px 18px}h2{margin:0;font-size:19px;line-height:1.4}
.metric{display:flex;align-items:center;justify-content:space-between;gap:10px;padding-top:13px;margin-top:12px;border-top:1px solid #e2e9e7;color:#54676b;font-size:13px;white-space:nowrap}
b{font:600 20px/1.2 "Segoe UI",sans-serif;color:#164f49;margin-left:5px;font-variant-numeric:tabular-nums}
dialog{padding:0;border:none;border-radius:12px;background:white;max-width:min(94vw,1180px);color:var(--ink)}
dialog::backdrop{background:#04191eda}dialog img{display:block;max-width:100%;max-height:75vh;object-fit:contain;margin:auto}
dialog footer{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:10px 18px}dialog button{padding:8px 14px;background:#ebf1ef;border-radius:5px}#caption{font-size:15px}
aside{margin-top:24px;font-size:13px;line-height:1.8;color:var(--sub)}
@media(max-width:620px){main{padding-top:24px}header{gap:12px}.metric{font-size:14px}dialog footer{gap:6px;padding:8px}dialog button{padding:8px}#caption{font-size:13px}}
</style></head>
<body><main><header><div><h1>丘陵可采石块图鉴</h1>
<p>同款石块按摆放尺寸计算生命值。点击图片查看 UE 原图。</p></div>
<nav aria-label="筛选"><button data-filter="*" aria-pressed="true">全部 11 款</button><button data-filter="G" aria-pressed="false">花岗岩 4 款</button><button data-filter="R" aria-pressed="false">岸岩 7 款</button></nav></header>
<div class="grid">"""+"".join(cards)+"""</div>
<aside>数据取自丘陵河湖、池塘及修复后的白崖采石场。显示当前样本的最小值与最大值，掉落按未改造、无额外产量加成计算。各图按造型单独取景。<br>新增岸岩按水平最大跨度满 1 米纳入采集，原四款花岗岩保留采集资格。宽度或深度达到 165 厘米，或高度达到 98 厘米时，基础掉落 2 块，其余掉落 1 块。</aside>
</main>
<dialog id="zoom"><img id="big" alt=""><footer><button id="prev">上一款</button><span id="caption"></span><button id="next">下一款</button><button id="exit">关闭</button></footer></dialog>
<script>
const q=s=>document.querySelector(s),all=Array.from(document.querySelectorAll('article')),zoom=q('#zoom'); let current;
function show(card){current=card;const img=card.querySelector('img');q('#big').src=img.src;q('#big').alt=img.alt;q('#caption').textContent=card.dataset.key+'  '+img.alt+'　'+card.querySelector('.metric').innerText.replace(/\\s+/g,' ');if(!zoom.open)zoom.showModal()}
function step(n){const v=all.filter(c=>!c.hidden);show(v[(v.indexOf(current)+v.length+n)%v.length])}
all.forEach(c=>c.querySelector('button').onclick=()=>show(c));q('#prev').onclick=()=>step(-1);q('#next').onclick=()=>step(1);q('#exit').onclick=()=>zoom.close();
zoom.onclick=e=>{if(e.target===zoom)zoom.close()};document.onkeydown=e=>{if(!zoom.open)return;if(e.key==='ArrowLeft')step(-1);if(e.key==='ArrowRight')step(1)};
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button').forEach(t=>t.setAttribute('aria-pressed',String(t===b)));all.forEach(c=>c.hidden=b.dataset.filter!=='*'&&!c.dataset.key.startsWith(b.dataset.filter))});
</script></body></html>"""
(review/'StoneGallery.html').write_text(page,encoding='utf8')
print(*[(m['code'],m['name'],m['hp'],m['stone']) for m in models],sep='\n')
