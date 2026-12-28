"""Produce the local R8/R9 plate comparison and a receipt-based clothing check table."""
import os,json
from pathlib import Path
r=Path(os.environ['AF_REVIEW'])
def read(p):return json.loads(p.read_bytes())
def collisions(path):return read(path/'Coverage/hits.json')['WhiteDragon']
def hit(stats,k):return stats.get(k,[0])[0]
v=read(r/'Coverage/WhiteDragon_coverage.json')
prior=collisions(r.parent/'20261227-Contour-R8');current=collisions(r)
assert set(prior)==set(current)==set(v)
img=sorted(f.stem for f in (r/'Coverage/Frames').glob('*.png'))
html=Path(__file__).with_name('index.html').read_text('utf8').replace('null /* frame list */',json.dumps(img))
(r/'index.html').write_text(html,'utf8')
m=read(r/'measurements.json')['R9'];proof=read(r/'fit.json')
lines=['# 白龙 R9 · 内裙与外摆检查','','[同机位对比及动作图](index.html) · [源数据](measurements.json) · [输入与分级网格](fit.json) · [身体覆盖](Coverage/WhiteDragon_coverage.json) · [全部衣层和部件相交](Coverage/hits.json)','',
       '两版使用同一具 Kaitlin 骨架。每个姿势从 23,561 个参考身体顶点向八个水平方向发射射线。只有身体与整套成衣均未遮挡才计外露点。三角面相交包含内衬、重叠缝、被遮盖的衣层以及挤压，不能直接推算可见穿模的数量。','',
       '## 近景网格 · 20 个姿势的三角面相交对数之和','','| 衣层 | R8 | R9 |','|---|---:|---:|']
items={'Tunic-Coat':'内裙和外摆','Tunic-Leg':'内裙和裤腿','Coat-Leg':'外摆和裤腿','Coat-Traveller_satchel':'外摆和挎包','Tide_reverse-Traveller_satchel':'新增里布和挎包','Tide_reverse-Leg':'新增里布和裤腿','Leg-Boot':'裤腿和靴','Feet-Boot':'脚与靴'}
for pair,label in items.items():
    old=sum(hit(q,pair) for q in prior.values()) if not pair.startswith('Tide') else '无该层'
    now=sum(hit(q,pair) for q in current.values())
    lines.append(f'| {label} | {old} | {now} |')
lines+=['','## 动作明细','','| 姿势 | 外露点 | 内外裙相交 | 外摆与裤腿 | 外摆与挎包 | 里布与裤腿 | 里布与挎包 |','|---|---:|---:|---:|---:|---:|---:|']
for key,q in current.items():
    label=f'[{key}](Coverage/Frames/{key}.png)' if key in img else key
    row=[label,str(v[key]['count'])]+[str(hit(q,k))for k in ('Tunic-Coat','Coat-Leg','Coat-Traveller_satchel','Tide_reverse-Leg','Tide_reverse-Traveller_satchel')]
    lines.append('| '+' | '.join(row)+' |')
lines+=['','A 为绑定姿势，RaiseRig 为手动抬臂。其他 18 帧来自项目的骨骼动作。画面为离线蒙皮，未挂接武器实体。未做游戏内连续动作、联机、动态切档、帧耗时或场景光照测试。','',
        '## 质量与版本','',f"R9 衣装 {m['vertices']:,} 顶点、{m['triangles']:,} 三角面。最多 {m['max_influences']} 个影响骨。无效骨索引 {m['invalid_bones']}，退化三角面 {sum(m['degenerate_triangles'].values())}，零面积 UV {sum(m['uv_zero_area'].values())}，超过两面共用的边 {m['nonmanifold_edges']}。", '',
        f"R8 其余贴图内容相同 {sum(proof['maps'].values())}/{len(proof['maps'])}，UE 原生动作包与上次读回的散列相符 {sum(proof['poses'].values())}/{len(proof['poses'])}。",
        '','[近景](Distance/LOD0.png) · [中景](Distance/LOD1.png) · [远景](Distance/LOD2.png)']
batch=Path('F:/FPSGAMEData/ArtProduction/Afternoon/Garments/R9')
if (batch/'lods.json').exists():
    data=read(batch/'lods.json')
    lines+=['','## UE 分级网格读回','',data['asset'],'','| 级别 | 顶点 | 三角面 | 材质槽 |','|---|---:|---:|---|']
    for lod in data['lods']:
        lines.append(f"| {lod['level']} | {lod['vertices']:,} | {lod['triangles']:,} | {lod['material_ids']} |")
        assert set(lod['material_ids'])==set(range(6)) and lod['triangles']==proof['levels'][lod['level']]['tris']
    assert len(data['lods'])==3
    record=read(batch/'published.json')['assets']
    assert record[data['asset']]['source_sha']==m['sha256']
    print('Saved assets',len(record))
(r/'Review.md').write_text('\n'.join(lines)+'\n','utf8')
print('Recorded',len(current),'frames',sum(a['count']for a in v.values()),'uncovered samples')
