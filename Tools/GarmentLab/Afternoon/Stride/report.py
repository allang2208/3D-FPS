"""Frame-by-frame garment record. Evaluate the reference and the release with the same pair definitions."""
from pathlib import Path
import csv,json,os,hashlib
import numpy as np
from totals import r,side,get,categories
kit=Path(__file__).resolve().parent
a=side.parent
root=a.parent
def read(f):return json.loads(f.read_bytes())
meta=read(side/'all.json')
labels={'Death':'站立倒地','CrouchDeath':'蹲姿倒地','Knockdown':'击倒','Land':'着地缓冲','SlideIn':'滑铲进入',
        'StandUp':'滑铲起身','CrouchWalk':'蹲行','Spin':'双手旋身','JumpRunStart':'助跑起跳','JumpFallLoop':'空中下落',
        'JumpLand':'跳跃落地','Dual.Idle':'双持屈髋待机','Dual.Whirlwind.Start':'双持旋风起手'}
columns=['内裙与外摆','内裙与裤腿','外摆与裤腿','里布与内裙','里布与裤腿','外摆与包','里布与包','内裙与包',
         '外摆与腰鳞','内裙与腰鳞','挎带与腰鳞','裤腿与靴','外摆与靴','里布与靴','边饰与裤腿','边饰与包',
         '手套与包','袖口与包','外摆与挎带','袖口与挎带','人台与外摆','人台与内裙','人台与里布','人台与裤腿']
summary=[('裙摆重点接触',[0,1,2,3,4,5,6,7,12,13]),('裙料与裤腿',[1,2,4]),('内外裙与里布',[0,3]),('裙料与靴',[12,13]),('裙料与挎包',[5,6,7]),('裙料与腰鳞',[8,9]),('衣袖和手套与包具',[16,17,19])]
names=[dict(name=labels[k],fps=round(v['fps'] or 120,5),count=v['frames'])for k,v in meta.items()]
levels=[];tables=[]
for lod in range(3):
    suffix='_L'+str(lod) if lod else ''
    if not (r/('R10'+suffix)/'contacts.json').is_file():break
    jobs=[get(k+suffix) for k in ('R9','R10')]
    if any(list(q['clips'])!=list(meta)for q in jobs):break
    assert jobs[0]['pairs']==jobs[1]['pairs'] and len(columns)==len(jobs[0]['pairs'])
    for edition,q in zip(['R9','R10'],jobs):
        f=root.parent/edition/'Game'/('WhiteDragon_LOD%d.json'%lod if lod else 'WhiteDragon.json')
        if hashlib.sha256(f.read_bytes()).hexdigest()!=q['sha256']:raise RuntimeError('Stale mesh '+str(f))
    matrix=[];values=[]
    for key,m in meta.items():
        frames=[]
        for q in jobs:
            cmap=q['clips'][key]
            assert cmap['ids']==list(range(m['frames']))
            frames.append(cmap['contacts'])
        matrix.append(np.stack(frames,axis=1))
    merged=np.concatenate(matrix,axis=0)
    defs=summary+[(name,[i])for i,name in enumerate(columns)]
    defs=[(s,cols)for s,cols in defs if np.min(merged[:,:,cols])>=0]
    levels.append(dict(defs=defs,values=[[job['clips'][k]['contacts'] for k in meta]for job in jobs]))
    def stats(q,ids):
        v=q[:,:,ids].sum(axis=2)
        return dict(count=len(q),frames=(v>0).sum(0).tolist(),pairs=v.sum(0).tolist(),max=v.max(0).tolist(),id=v.argmax(0).tolist())
    selected=[0,1,2,3,4,5,6,7,12,13]
    tables.append(dict(parts={name:stats(merged,cols) for name,cols in defs},clips={key:stats(sub,selected) for key,sub in zip(meta,matrix)},total=stats(merged,selected)))
    with (r/f'LOD{lod}-pairs.csv').open('w',newline='',encoding='utf-8-sig') as f:
        out=csv.writer(f)
        out.writerow(['clip','frame','seconds']+[p+'_'+k for k in ('R9','R10')for p in jobs[0]['pairs']])
        for m,(key,data) in zip(names,zip(meta,matrix)):
            for j,row in enumerate(data):out.writerow([key,j,round(j/m['fps'],6)]+row.reshape(-1).tolist())
assert len(levels)==3,'Incomplete distance checks'
(r/'levels-comparison.json').write_text(json.dumps(tables,ensure_ascii=False,indent=1),'utf8')
(r/'index.html').write_text((kit/'review.html').read_text('utf8').replace('__DATA__',json.dumps(
    dict(levels=levels,clips=names),ensure_ascii=False,separators=(',',':'))),'utf8')
cover=read(r/'Coverage/WhiteDragon_coverage.json')
proof=read(r/'fit.json')
stats0=read(r/'measurements.json')['R10']
assert get('R10')['sha256']==stats0['sha256']
lines=['# 午后 · 白龙 R10 连续帧复查','','[逐帧曲线](index.html) · [汇总数据](levels-comparison.json) · [源动作与帧率](../../../ArtProduction/SourceAssets/Characters/Afternoon/Garments/R10/Author/Tracks/all.json) · [参考身体覆盖](Coverage/WhiteDragon_coverage.json) · [静态网格与权重](measurements.json)','',
'只做了后台复查。前八个片段来自 UE 的 Kaitlin 压缩动作采样，另五个来自同一骨架的项目动作源。以原采样时间顺序应用蒙皮，未插入新帧。每段索引从 0 开始。未启动游戏，没有在关卡中运行角色控制器、切档或物理倒地，也没有测试动作之间的混合。','',
'接触帧表示至少一对指定三角面相交。累计相交面为每帧的相交三角面对数相加，包含接缝搭接、内层和短暂挤压。没有按视角剔除遮挡，也不代表每一处都在画面中可见。人台为制衣用的参考身体，未随成衣导出，单独列项。','',
'## 每个动作的裙摆接触','',
'计入内外裙和里布之间、裙料与裤腿、靴、挎包之间的十组配对。鳞片、袖口、手、边饰、挎带和人台另列，不计入这张表。各动作对照使用同一套近景网格口径。','',
'| 动作 | 帧数 | R9 接触帧 | R10 接触帧 | R9 累计 | R10 累计 | R10 峰值帧 |','|---|---:|---:|---:|---:|---:|---:|']
for k,t in tables[0]['clips'].items():
    lines.append('| '+' | '.join(map(str,[labels[k],t['count'],*t['frames'],*t['pairs'],t['id'][1] if t['max'][1]else '—']))+' |')
lines.extend(['','## 近景部位细分','','前七项为分组汇总，后续为单项。不同分组可能在同一帧发生接触。','',
    '| 部位 | R9 接触帧 | R10 接触帧 | R9 累计 | R10 累计 |','|---|---:|---:|---:|---:|'])
for label,stat in tables[0]['parts'].items():
    lines.append('| '+' | '.join(map(str,[label,*stat['frames'],*stat['pairs']]))+' |')
lines.extend(['','## 分级网格和身体遮挡','','| 分级 | 三角面 | R9 接触帧 | R10 接触帧 | R9 累计 | R10 累计 |','|---|---:|---:|---:|---:|---:|'])
for i,table in enumerate(tables):
    q=table['total']
    lines.append('| '+' | '.join(map(str,[f'[LOD{i}](LOD{i}-pairs.csv)',proof['levels'][i]['tris'],*q['frames'],*q['pairs']]))+' |')
    print('LOD',i,q)
lines+=['',f"另以 {len(cover)} 个姿势、每帧 23,561 个参考点和八个水平方向检查整套衣装遮挡，累计外露采样点 {sum(v['count']for v in cover.values())}。这个结果只覆盖这组姿势，不等同于全部帧无穿插。",'',
        '重点复看滑铲折膝时的靴筒与腿后侧、深蹲下腰鳞与内裙，以及手套、挎带和包体之间的接触。']
batch=Path('F:/FPSGAMEData/ArtProduction/Afternoon/Garments/R10')
lines+=['','## 近景髋部接触区的逐帧遮挡','',
        '取各帧中参考下身网格与内裙或外摆相交的三角面，逐个检查对应的参考顶点。对每个点沿水平八个方向查找无遮挡路径，有一条通过即可计一次。先用主要衣片剔除已被挡住的路径，再用完整参考身体和整身衣装、头部复核。没有相交候选的帧记 0。该检查仅覆盖接触区，不是全身逐像素检查。','',
        '| 版本 | 总帧数 | 有候选点的帧 | 待查点次 | 发现无遮挡路径的帧 | 无遮挡点次 |',
        '|---|---:|---:|---:|---:|---:|']
for label in ('R9','R10'):
    item=read(r/label/'visibility.json')
    assert item['sha256']==get(label)['sha256'] and set(item['clips'])==set(meta)
    checks=[k for c in item['clips'].values()for k in c['suspects']]
    assert len(checks)==sum(t['frames'] for t in meta.values())
    open_frames=[lst for clip in item['clips'].values() for lst in clip['clear_rays'].values()]
    line=f"| [{label}]({label}/visibility.json) | {len(checks)} | {sum(i>0 for i in checks)} | {sum(checks)} | {len(open_frames)} | {sum(map(len,open_frames))} |"
    print(line);lines.append(line)
lines+=['','R10 的髋部内衬沿用原始身体的八个影响骨。最后一次修订在同一拓扑下只修正内衬权重。[权重差异记录](yoke-delta.json)。']
if (batch/'lods.json').is_file() and read(batch/'published.json')['assets'][read(batch/'lods.json')['asset']]['source_sha']==stats0['sha256']:
    record=read(batch/'lods.json');assets=read(batch/'published.json')['assets']
    assert assets[record['asset']]['source_sha']==stats0['sha256'] and len(record['lods'])==3
    lines+=['','## UE 资产','',record['asset'],'','| 分级 | 顶点 | 三角面 | 材质槽 |','|---|---:|---:|---|']
    for i,l in enumerate(record['lods']):
        assert l['triangles']==proof['levels'][i]['tris'] and set(l['material_ids'])==set(range(6))
        lines.append(f"| {i} | {l['vertices']:,} | {l['triangles']:,} | {l['material_ids']} |")
    print('UE saved',len(assets))
(r/'Review.md').write_text('\n'.join(lines)+'\n','utf8')
