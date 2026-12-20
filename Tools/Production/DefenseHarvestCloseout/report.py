"""Make the review from actual mesh readbacks and publication receipts."""
from pathlib import Path
import json,csv,hashlib,html,sys
rec,out,project=map(Path,sys.argv[1:4])
def load(f):return json.loads((rec/f).read_text(encoding="utf-8-sig"))
rows=load("meshes.json")
updated={x['asset']:x for x in load('readback.json')}
published=load('published.json')['changes']
old=load('manifest.json')['files']
group_names={'Searchlight12':'探照灯','SmartTurret':'机枪塔','HotOil':'热油锅','SiegeEngines':'投石机与弩炮','LightningSpire':'雷电塔','Fracture':'城防碎片','Hoist':'吊装机构','ChapelGatehouse':'城门与墙体','VillageWallRoots':'城墙基座','VillageDefenses':'木门与碎片','HighVillageDefense':'高墙与楼梯','SquareKeep':'塔楼','PlacementPreview':'建造指示','StoneMaterial20261219':'掉落石块','EngineeringMaterials':'工程材料','LightFX':'光束','StoneFX':'岩石碎片'}
assert len(updated)==len(published)==4
out.mkdir(parents=True,exist_ok=True)
table=[]
for row in rows:
    a=row['asset']
    group=row['group']
    is_rock=group in ('G1','G2','G3','G4','R1','R2','R3','R4','R5','R6','R7')
    title=group_names.get(group,group+'  采集岩石')
    updated_row=updated.get(a)
    new_hash=updated_row['sha256'] if updated_row else old[a]['sha256']
    path=project/'Content'/(a[6:]+'.uasset')
    if hashlib.sha256(path.read_bytes()).hexdigest().lower()!=new_hash.lower():raise ValueError('Changed on disk '+a)
    if updated_row:
        row.update(updated_row)
    name=row['name']
    blend=sorted({m['blend'].split('.')[-1].split(':')[0].replace('BLEND_','') for m in row['materials']})
    blend=' / '.join(blend)
    if updated_row:note='本次开启 Nanite，保留四级 LOD 和原凸包'
    elif is_rock:note='原有 Nanite，实际尺寸达到采集门槛时生效'
    elif name in ('SM_SL12_Preview','SM_TrebuchetPreview'):note='建造预览从 LOD1 起步'
    elif 'TRANSLUCENT' in blend or 'ADDITIVE' in blend:note='透明或叠加材质，保留常规渲染'
    elif row['nanite']:note='保留现有 Nanite'
    elif row['lods']>1:note='保留分级模型'
    else:note='低面数或辅助件'
    role='岩石' if is_rock else '材料与特效' if group in ('LightFX','StoneFX','EngineeringMaterials','StoneMaterial20261219') else '城防'
    table.append([title,name,'开启' if row['nanite'] else '关闭',row['lods'],' / '.join(f'{n:,}' for n in row['triangles']),row['simple'],row['convex'],blend,note,a,role,' × '.join(str(n) for n in row['size_cm']),row['min_z'],row['bytes'],new_hash])
head=['所属','网格','Nanite','LOD 数','各级三角面','简单体','凸包','材质','处理','游戏路径','分类','尺寸 cm','最低 Z cm','包字节','SHA-256']
with (out/'meshes.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(head);w.writerows(table)
def esc(val):return html.escape(str(val),quote=True)
table.sort(key=lambda x:({'岩石':0,'城防':1,'材料与特效':2}[x[10]],0 if x[0]=='探照灯' else 1,x[0],x[1]))
lines=[]
for t in table:
    vals=[t[0],t[1],t[2],t[3],t[4],str(t[5])+' / '+str(t[6]),t[7],t[8]]
    parts=[]
    for i,v in enumerate(vals):
        v=esc(v)
        if i==1:v=f'<details><summary>{v}</summary><p>{esc(t[9])}</p><p>{esc(t[11])} cm</p></details>'
        if i==2:v='<b class="'+('on' if t[2]=='开启' else 'off')+'">'+v+'</b>'
        parts.append('<td>'+v+'</td>')
    lines.append(f'<tr data-kind="{esc(t[10])}" data-n="{esc(t[2])}">'+''.join(parts)+'</tr>')
n=sum(t[2]=='开启' for t in table)
lod=sum(t[2]=='关闭' and t[3]>1 for t in table)
assert n==69 and len(table)==132
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>城防与采集 · 静态网格回读</title><style>
*{box-sizing:border-box}body{margin:0;background:#10181d;color:#e1e9e7;font:14px/1.6 "Microsoft YaHei",sans-serif}main{max-width:1580px;margin:auto;padding:33px 3.2%}small,aside,.hint{color:#a1b6bc}small{letter-spacing:2px}h1{font-size:29px;margin:7px 0 14px}nav,.controls{display:flex;gap:12px;flex-wrap:wrap;align-items:center}nav>div{flex:1 1 190px;background:#192930;padding:14px 17px;border-top:2px solid #69c4ae}strong{font:600 28px/1.3 system-ui;display:block;color:#8fe1c5}aside{margin:15px 0 21px;max-width:1100px}input,select,a{background:#1d2c33;border:1px solid #3b5059;border-radius:6px;padding:9px;color:#dde9e8;font-size:14px;text-decoration:none}input{width:280px;max-width:100%}a{margin-left:auto;color:#9cebd1}.sc{overflow:auto;max-height:66vh;margin-top:13px;border:1px solid #34444d}table{border-collapse:collapse;width:100%;text-align:left;font-size:13px;font-variant-numeric:tabular-nums;white-space:nowrap}th{position:sticky;top:0;background:#273c46;z-index:1}td,th{padding:10px 12px;border-bottom:1px solid #2c3c44}tbody tr:hover{background:#223239}td:nth-child(2){font-family:Consolas,monospace}td:nth-child(8){white-space:normal;min-width:170px}summary{cursor:pointer;color:#cfe3ea}details p{max-width:310px;color:#8eb2c1;white-space:normal;overflow-wrap:anywhere}b{font-weight:500;padding:2px 7px;border-radius:3px}.on{color:#a6eed1;background:#22423d}.off{color:#d5c096;background:#38352e}.hint{margin-top:12px;font-size:12px}</style>
<main><small>FPSGAME　 /　 UE 5.8　 /　 2026.12.20</small><h1>城防与采集 · 静态网格回读</h1>
<nav><div><strong>11 / 11</strong>采集岩石已开启 Nanite</div><div><strong>69 / 132</strong>全部样本中开启 Nanite</div><div><strong>@@LOD@@</strong>常规渲染 · 多级 LOD</div><div><strong>@@ONE@@</strong>常规渲染 · 单级 LOD</div></nav>
<aside>新花岗岩全部保留 45 厘米地下底座。探照灯灯头和预览包含半透明材质，继续使用四级 LOD。点击网格名可查看完整路径及包围盒尺寸。这里的三角面是 UE 静态网格接口回读值，开启 Nanite 后可能对应回退网格，无法据此推算实际绘制面数或帧率。</aside>
<div class="controls"><input id="search" type="search" placeholder="搜索网格、路径、材质或处理方式"><select id="kind"><option value="">全部分类</option><option>岩石</option><option>城防</option><option>材料与特效</option></select><select id="nan"><option value="">全部 Nanite 状态</option><option>开启</option><option>关闭</option></select><span id="count"></span><a href="meshes.csv">下载 CSV</a></div>
<div class="sc"><table><thead><tr><th>所属</th><th>网格</th><th>Nanite</th><th>LOD 数</th><th>各级三角面</th><th>简单体 / 凸包</th><th>材质</th><th>处理</th></tr></thead><tbody>@@TABLE@@</tbody></table></div>
<div class="hint">按 /Game 包路径去重，包含预览、碎片和复用件。表内碰撞为网格自带的简单体和凸包计数，运行时另建的交互盒、动态地基与组件碰撞开关不在此列。正式文件已与回读时的 SHA-256 核对。</div></main>
<script>const el=id=>document.getElementById(id);function update(){let n=0;const s=el('search').value.toLowerCase(),k=el('kind').value,b=el('nan').value;for(let r of document.querySelectorAll('tbody tr')){r.hidden=!!((k&&k!==r.dataset.kind)||(b&&b!==r.dataset.n)||!r.textContent.toLowerCase().includes(s));if(!r.hidden)n++}el('count').textContent=n+' / 132 项'}document.addEventListener('input',update);update()</script></html>"""
(out/'index.html').write_text(page.replace('@@TABLE@@','\n'.join(lines)).replace('@@LOD@@',str(lod)).replace('@@ONE@@',str(len(table)-n-lod)),encoding='utf8')
print('Production hashes and review table:',len(table),'Nanite:',n,'multi LOD:',lod,'single:',len(table)-n-lod)
