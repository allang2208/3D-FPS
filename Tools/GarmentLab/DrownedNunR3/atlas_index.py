"""Author the UV cutting plan from layout.py in material space. No viewport rendering."""
from layout import *
import json
zh={'Gown':'下裙','Surcoat':'罩裙','Bodice':'贴身衣片','CuffL':'左腕','CuffR':'右腕','SleeveL':'左袖','SleeveR':'右袖','Veil':'头纱','Neck':'叠领','Brow':'额带','Sash':'腰封','Yoke':'肩领','Cap':'内帽','Cape':'披肩','Gilt':'铜饰','Jet':'念珠','Filigree':'刻金','Braid':'织带','Bark':'绳芯','Hemp':'残纱','Iris':'鸢尾','Stem':'叶片'}
colors=['#c8b693','#93b4af','#bec5cb','#af8b6d','#cbcbc1','#91a399','#baa6b2']
parts=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>溺亡修女 / R3　UV 裁片</title>
<style>body{background:#161c21;color:#eae8de;margin:4vw;font:16px/1.65 "Microsoft YaHei",sans-serif}h1{font:500 30px/1.35 "Microsoft YaHei"}main{display:grid;gap:24px;grid-template-columns:repeat(auto-fit,minmax(325px,1fr))}section{max-width:720px}p{color:#bec7c6}svg{display:block;width:100%;height:auto}b{color:#d5bc81}a{color:#bcdad4;margin-right:14px}small{color:#a3b4b7}h2{font:500 19px/1.7 "Microsoft YaHei"}</style>
<small>FPSGAME &nbsp; / &nbsp; T3 &nbsp; / &nbsp; DROWNED NUN &nbsp; / &nbsp; R3</small>
<h1>溺亡修女 · 4K 服装 UV 分区</h1><p>每格代表整张 4096 × 4096 图集中的一个裁片或饰件区，左上角为像素原点。点击分区图可打开基础色。</p><main>''']
for label,group in zip(['裙身','上衣及束袖','头纱与饰件'],groups):
    areas=json.loads((P/'sources.json').read_text())['areas'][group]
    parts.append(f'<section><h2>{label}　<b>{areas["reserved_pct"]:.1f}%</b></h2><a href="{group}/BaseColor.png"><svg viewBox="0 0 4096 4096" xmlns="http://www.w3.org/2000/svg">')
    for i,(key,g,(x,y,w,h),kind,size,p) in enumerate(table):
        if g!=group:continue
        txt=zh[key];font=min(149,int(w*.66/len(txt)),int(h*.44))
        parts.append(f'<g><title>{key}　{x}, {y}　{w} × {h}　边距 {p}px</title><rect x="{x+p}" y="{y+p}" width="{w-2*p}" height="{h-2*p}" fill="{colors[i%len(colors)]}"/><text x="{x+w/2}" y="{y+h/2}" fill="#172327" text-anchor="middle" dominant-baseline="central" font-size="{font}">{txt}</text></g>')
    parts.append('</svg></a><p>'+''.join(f'<a href="{group}/{k}.png">{v}</a>' for k,v in [('BaseColor','基础色'),('NormalGL','法线'),('ORM','ORM'),('Height16','高度'),('Fabric','湿痕与绒光')])+'</p></section>')
parts.append('</main><p>百分比表示排布矩形扣除边距和半像素内缩后的面积占比。大布片独立展开，首饰重复件和细包边共用预留饰件区。此图记录排版方案，不表示逐像素覆盖或无重叠检查结果。</p></html>')
(P/'UV_R3.html').write_text(''.join(parts),'utf8')
