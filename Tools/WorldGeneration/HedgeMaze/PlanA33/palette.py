"""Display representative linear surface samples as sRGB swatches, never as lit screenshots."""
import json
from pathlib import Path
b=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33')
out=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA33')
out.mkdir(parents=True,exist_ok=True)
data=json.loads((b/'estimates.json').read_text())
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>树篱迷宫 · V33 材质对照</title>
<style>
*{box-sizing:border-box}body{background:#151819;color:#eceae0;font:15px/1.65 'Microsoft YaHei',sans-serif;margin:0}main{max-width:1100px;margin:auto;padding:36px 4% 58px}
small{color:#d6b476;letter-spacing:2px}h1{font-size:32px;letter-spacing:.05em;margin:9px 0 12px}h2{margin:34px 0 12px;font-size:19px;font-weight:500}p{color:#b9c2c1;max-width:860px;margin:.55em 0}section{overflow:auto}
table{border-collapse:collapse;width:100%;min-width:680px;font-variant-numeric:tabular-nums;text-align:right;font-size:14px}
td,th{padding:8px;border-bottom:1px solid #353a3a}th{text-align:right;color:#bcc3bf;font-size:13px;font-weight:400}td:first-child,th:first-child{text-align:left;width:14%}td:nth-child(3){width:38%}
tr.new{background:#202727}tr.new td:nth-child(2){color:#edcb8b}tr.old{color:#b6bfbd}
.ramp{display:flex;overflow:hidden;border-radius:4px}.ramp i{flex:1;height:37px;cursor:crosshair}
footer{border-top:1px solid #48504b;padding-top:15px;margin-top:32px;font-size:13px;color:#b8c2be}b{color:#f3e3c4;font-weight:500}
</style><main><small>FPSGAME　/　美术对照　　2026.12.15</small>
<h1>树篱迷宫 · 城镇与庭院的色阶</h1>
<p>石亭从偏灰的高反差石面转为略暖的风化石。压实层的亮部比表叶暗，灯下仍能区分枯黄叶尖和深褐叶底。暖蜡与火焰分开处理。</p>
<p><b>材质取样估算</b>　色块由暗到亮取自线性亮度第 10、25、50、75、90 百分位附近，指向色块可查看色值。未计光照、雾、曝光或镜头后处理。</p>"""
def group(title,rows):
    global html
    html+='<h2>'+title+'</h2><section><table><tr><th>取样对象</th><th>版本</th><th>从暗部到亮部</th><th>亮暗比</th><th>亮度中位</th><th>饱和度</th><th>粗糙度</th></tr>'
    for label,keys in rows:
        for i,key in enumerate(keys):
            row=data[key]
            cls,ver=('ref','参照') if len(keys)==1 else [('old','原版'),('new','V33')][i]
            cols="".join(f'<i style="background:{v}" title="{v}"></i>' for v in row['ramp'])
            html+=f'<tr class="{cls}"><td>{label if not i else ""}</td><td>{ver}</td><td><div class="ramp">{cols}</div></td>'
            html+=f'<td>{row["P90/P10"]:.2f}</td><td>{row["Y50"]:.3f}</td><td>{row["S50"]:.1%}</td><td>{row["R50"]:.2f}</td></tr>'
    html+='</table></section>'
group("01　城镇建筑参照",[('诺曼底石墙',['NormandyStone']),('墙脚石',['StoneFooting']),('风化铺石',['WeatheredFlagstone']),('风化橡木',['WeatheredOak']),('酒馆烟囱',['ChimneyStone'])])
group("02　月光骸骨庭院",[('石亭',['Stone32','Stone33']),('石棺',['crypt','crypt33']),('壁龛',['wall','wall33']),('矮墙主款',['cover','cover33']),('蜡身',['Beeswax32','Beeswax33'])])
group("03　全迷宫落叶",[(title+kind,[layer+'30'+mode,layer+'33'+mode]) for title,mode in [('日光','Day'),('黄昏','Dusk'),('雨湿','Rain')] for kind,layer in [('表叶','Blade'),('堆底','Bank')]])
html+="""<footer>亮暗比为 P90 / P10，用于对照同类材质的明暗跨度。它是这次分析的统计量，和后处理的对比度参数含义不同。饱和度取 sRGB HSV 的中位数。亮度为线性 Rec.709，粗糙度越高，反射越柔。<br>
城镇取诺曼底建筑材质的干燥主体平面，保留实例自带潮气，宏观斑驳取中值，排除局部积泥和边角。酒馆烟囱保留作高反差对照。庭院按 LOD0 表面积取样，蜡身不含火焰。落叶 16 款等权，按每款三角面面积取样。色样不代表游戏实拍。</footer></main></html>"""
(out/'index.html').write_text(html,encoding='utf8')
print(out/'index.html')
