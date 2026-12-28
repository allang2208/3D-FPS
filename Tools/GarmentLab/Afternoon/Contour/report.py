"""Generate a local comparison and a human-readable scope sheet from actual receipts."""
from pathlib import Path
import os,json
root=Path(os.environ['AF_REVIEW'])
here=Path(__file__).parent
def read(p):return json.loads(p.read_bytes())
images=[p.stem for p in (root/'Coverage/Frames').glob('*.png')]
page=(here/'index.html').read_text('utf8').replace('null /* frame list */',json.dumps(images))
(root/'index.html').write_text(page,'utf8')
coverage=read(root/'Coverage/WhiteDragon_coverage.json')
hits=read(root/'Coverage/hits.json')['WhiteDragon']
m=read(root/'measurements.json')['R8']
lines=['# 白龙 · R8 成衣检查','','[同机位和动作静帧](index.html) · [三角相交明细](Coverage/hits.json) · [覆盖明细](Coverage/WhiteDragon_coverage.json) · [网格与贴图](measurements.json)','',
'按每个姿势 23,561 个参考身体顶点、每点八个水平方向计算。射线同时离开参考身体和全部衣装、头部时才标记外露。衣装不包含裸身人台。检测未涵盖所有视角和动作中间帧。',
'',
'三角面相交是装配诊断，包含接缝、内衬、腋下叠片和动作压叠，不能直接当作画面中可见穿模的数量。姿势取自同一 Kaitlin 骨架，RaiseRig 为手动抬臂。无武器实体、游戏运行或联机性能结论。','',
'| 姿势 | 外露采样点 | 脚与靴相交 | 裤脚与靴相交 | 甲片与袖鳞相交 | 背带与鳞片相交 |',
'|---|---:|---:|---:|---:|---:|']
for k,c in coverage.items():
    label=f'[{k}](Coverage/Frames/{k}.png)' if k in images else k
    stats=[str(hits[k].get(n,[0])[0]) for n in ('Feet-Boot','Leg-Boot','Scales-Pauldron','Scales-BagStrap')]
    lines.append('| '+' | '.join([label,str(c['count'])]+stats)+' |')
lines.extend(['','## 衣装源','',f"共 {m['triangles']:,} 三角面，{m['scales_count']} 片鳞，最多 {m['max_influences']} 个骨骼影响。无效骨索引 {m['invalid_bones']}，退化三角面 {sum(m['degenerate_triangles'].values())}，零面积 UV {sum(m['uv_zero_area'].values())}。"])
lods=Path('F:/FPSGAMEData/ArtProduction/Afternoon/Garments/R8/lods.json')
if lods.exists():
    data=read(lods)
    lines+=['','## UE 实际读回','',data['asset'],'','| LOD | 顶点 | 三角面 | 材质槽 |','|---|---:|---:|---|']
    for r in data['lods']:lines.append(f"| {r['level']} | {r['vertices']} | {r['triangles']} | {r['material_ids']} |")
(root/'Review.md').write_text('\n'.join(lines)+'\n','utf8')
print('Frames',len(images),'poses',len(coverage),'with ray exits',[(k,v['count']) for k,v in coverage.items() if v['count']])
