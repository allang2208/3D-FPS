"""A local reference board, linked to the existing town captures."""
from pathlib import Path
import json,os,html
b=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA34')
target=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA34')
target.mkdir(exist_ok=True,parents=True)
source=json.loads((b/'layers.json').read_text(encoding='utf8'))
params=json.loads((b/'interior.json').read_text())
report=source['report']
ratios=source['ratios']
page="""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>树篱迷宫 · 酒馆与商店室内参照</title>
<style>
*{box-sizing:border-box} body{margin:0;background:#151615;color:#e6e2d7;font:15px/1.75 'Microsoft YaHei',sans-serif}
main{margin:auto;max-width:1210px;padding:42px 4vw 64px}small{font-size:12px;letter-spacing:.18em;color:#e0b477}
h1{font-family:Georgia,'SimSun',serif;font-weight:500;font-size:clamp(28px,4vw,46px);margin:.2em 0 .35em}h2{font-size:21px;margin:1.65em 0 .65em}
p{margin:.5em 0;color:#c3c2b9} b{font-weight:500;color:#efd4a2}
.choices{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:22px 0 12px}
button,label{color:#ddd;border:1px solid #4a4840;font:inherit;font-size:14px;background:none;padding:6px 14px;cursor:pointer;border-radius:5px}
label{margin-left:auto}input{accent-color:#dcaf68}
button[aria-pressed=true]{background:#dfc498;border-color:#dfc498;color:#20190e}
figure{margin:0}.frame{position:relative;display:block}.frame img{width:100%;height:auto;display:block;border-radius:6px}
.mark{position:absolute;outline:2px solid #fdd087;box-shadow:0 0 0 3px #1119, inset 0 0 0 1px #0007}.mark.low{outline-color:#afd7dc}
figcaption{display:flex;align-items:center;gap:20px;flex-wrap:wrap;margin:12px 0;color:#eac28a}
figcaption span:nth-child(2){color:#afd7dc}
figcaption em{margin-left:auto;color:#a9a89d;font-style:normal;font-size:13px}
body.clean .mark{display:none}.notes{padding:12px 18px;background:#1d201f;border-left:3px solid #92764a}
.meter{display:grid;grid-template-columns:minmax(150px,28%) 1fr 64px;align-items:center;gap:8px;margin:10px 0;font-size:14px}
.meter div{background:#2a2e2c;border-radius:2px} .meter i{display:block;height:13px;background:#c89c62} .meter strong{text-align:right;font-variant-numeric:tabular-nums}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px} article{background:#222522;padding:12px 20px 18px;border-radius:6px}
.shelf{display:flex;height:40px;overflow:hidden;border-radius:4px}.shelf i{flex:1}details{margin-top:28px;color:#a8ada8;font-size:13px}summary{cursor:pointer}
footer{border-top:1px solid #494944;padding-top:16px;margin-top:30px;color:#a8ada8;font-size:13px}
@media(max-width:760px){.grid{grid-template-columns:1fr}label,figcaption em{margin-left:0}.meter{grid-template-columns:136px 1fr 55px}}
</style></head><body><main><small>FPSGAME　/　场景美术　/　V34</small>
<h1>酒馆与商店里的明暗层次</h1>
<p>亮部留给照到光的桌沿和陈设。暗色框架托住柜面，踢脚和墙角再往下压一层。庭院保留月光，把相同的层次放在石阶、烛盘和堆叶上。</p>
<div class="choices">"""
for i,p in enumerate(source['spots']):
    page+=f'<button type="button" aria-pressed="{str(i==0).lower()}" onclick="pick({i})">{p["label"]}</button>'
page+='<label><input type="checkbox" checked onchange="document.body.classList.toggle(\'clean\',!this.checked)"> 显示取样范围</label></div>'
notes=[
'柜台台面承接吊灯，凹入的柜门和后墙保留深色。庭院以石亭为中心，冷光只点出上方轮廓，石阶处的暖光单独收口。',
'两边的家具退到墙脚，入口地面留白。石凳与火盆脚边由深色压实叶衔接地砖，上层散叶更亮。',
'柜门与深边框保持清楚的分区，铜把手和烛焰只占很小面积。烛盘以暗哑氧化色作底，只让卷边出现窄亮线。']
for i,p in enumerate(source['spots']):
    link=os.path.relpath(p['file'],target).replace(chr(92),'/')
    page+=f'<figure {"" if i==0 else "hidden"}><a href="{link}" class="frame"><img src="{link}" alt="{p["label"]}，项目存档实拍">'
    caption=""
    for k in ('lit','shadow'):
        d=p[k];x,y,r,t=d['box']
        page+=f'<span class="mark {"low" if k=="shadow" else ""}" style="left:{x/12.8}%;top:{y/7.2}%;width:{(r-x)/12.8}%;height:{(t-y)/7.2}%"></span>'
        caption+=f'<span>▣　{d["name"]}　{d["code"]}</span>'
    page+=f'</a><figcaption>{caption}<em>存档画面亮度中位数 · 0–255　点击查看原图</em></figcaption><p class="notes">{notes[i]}</p></figure>'
page+='<h2>主面与暗部怎样分开</h2><p>酒馆和商店用两套相近的木色分出结构。下方用同一木色输入，比较两套室内材质的染色系数。然后单独比较迷宫表叶与堆底的线性亮度中位数。</p>'
for label,k in [('酒馆　家具 / 框架','TavernFurniture'),('商店　柜门 / 柜体','ShopPanel'),('旧版　表叶 / 堆底','33Day'),('本版　表叶 / 堆底','34Day')]:
    n=ratios[k]
    color='#c89c62' if '3' not in k else '#8eb8ae' if '34' in k else '#717b7a'
    page+=f'<div class="meter"><span>{label}</span><div><i style="width:{n/1.75*100:.1f}%;background:{color}"></i></div><strong>{n:.2f} ×</strong></div>'
page+='<p>两种口径用于判断主次关系。倍率相近不能证明最终画面或实际照明一致。</p><h2>迷宫日光下的材质色样</h2><div class="grid">'
for ver in ['33','34']:
    page+='<article><b>V'+ver+('　原版' if ver=='33' else '　室内分层参照')+'</b>'
    for name,key in [('表叶','Blade'),('堆底','Bank')]:
        d=report[key+ver+'Day']
        page+=f'<p>{name}　·　线性亮度中位数 {d["Y50"]:.3f}</p><div class="shelf">'
        for color in d["ramp"]:page+=f'<i style="background:{color}" title="{color}"></i>'
        page+='</div>'
    page+='</article>'
page+='</div><details><summary>取样口径与室内材质</summary><p>截图选区取 sRGB 显示码值的 Rec.709 加权中位数，包含光照和曝光。室内倍率按各自的 StyleTint 和 Desaturate 对单位中性色的响应计算，未叠加污渍。落叶由 16 个 LOD0 模型各取 6500 个表面样本，色条依次取 P10、P25、P50、P75、P90 附近的颜色。</p>'
for k,d in params.items():
    page+=f'<p>{html.escape(d["path"].split("/")[-1])}　{d["tint"]}　去饱和 {d["params"]["Desaturate"]}　凹缝系数 {d["params"]["CreviceDark"]}</p>'
page+='''</details><footer>室内参考来自酒馆一楼和魔法商店的 UE 存档实拍。迷宫数据来自材质与网格采样，本页未展示新版迷宫实拍。</footer>
<script>function pick(i){document.querySelectorAll("figure").forEach((el,j)=>el.hidden=j!==i);document.querySelectorAll("button").forEach((el,j)=>el.setAttribute("aria-pressed",j===i?"true":"false"))}</script></main></body></html>'''
(target/'index.html').write_text(page,encoding='utf8')
print(target/'index.html')
