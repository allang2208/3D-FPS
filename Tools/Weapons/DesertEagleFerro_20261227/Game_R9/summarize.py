"""Build a human-readable inventory from the actual game package readback and current F-edition geometry."""
from pathlib import Path
import json,os,numpy as np
here=Path(__file__).resolve().parent
out=Path(os.getenv("FPS_ART_DATA","F:/FPSGAMEData"))/'ArtProduction/SourceAssets/Weapons'/here.parent.name/here.name
def read(file):return json.loads((out/file).read_text(encoding='utf-8-sig'))
data=read('assets.json')
meshes=data['meshes']
mat=data['materials']
rows=['# 沙漠之鹰网格与装配复核','',
'UE 5.8 无界面进程从正式包读取各级渲染缓冲。统计范围包括此次改造和直接关联的原厂、金色子弹与挂件。面数不等于实际每帧提交量，互斥的枪身和配件不会全部同时出现。','',
'| 模型 | Nanite | 各级三角面 | 各级顶点 | 材质槽 | UV 通道 | 碰撞 |','| --- | --- | --- | --- | ---: | --- | --- |']
for path,m in meshes.items():
    name=path.split('/')[-1]
    def col(k):
        return ' / '.join(format(l[k],',')for l in m['lods'])
    collision=('共享物理资产' if m['physics'] else '无独立物理资产') if m['rig'] else ' / '.join(map(str,m['collision']))
    rows.append('| '+ ' | '.join([name,'开启' if m['nanite'] else '关闭',col('tri'),col('verts'),str(len(m['slots'])),col('uv'),collision])+' |')
rows+=['','静态碰撞依次为盒、球、胶囊和凸包数量。挂件为附着式表现网格，弹匣落地使用独立的盒型物理组件。枪身使用骨骼动画和形态变换。镜片、准星和手电镜面存在透明或叠加材质，均保留普通 LOD。','',
'## 材质、音频与贴图','',f"本轮读取 {len(mat)} 个材质与父材质，{len(data['textures'])} 张自用贴图，{len(data['sounds'])} 条音频。",'',
'| 贴图 | 尺寸 | 压缩 | sRGB | 禁止流送 | Mip |','| --- | --- | --- | --- | --- | --- |']
def enum(v):return v.split('.')[-1].split(':')[0]
for k,v in data['textures'].items():
    rows.append('| '+' | '.join([k.split('/')[-1],' × '.join(map(str,v['size'])),enum(v['compression']),str(v['srgb']),str(v['never']),enum(v['mips'])])+' |')
rows+=['','| 音频 | 时间 | 声道 | 载入方式 | 循环 |','| --- | --- | ---: | --- | --- |']
for k,v in data['sounds'].items():
    rows.append('| '+' | '.join([k.split('/')[-1],f"{v['duration']:.2f} s",str(v['channels']),enum(v['load']),str(v['loop'])])+' |')
matrix=read('matrix.json');sweep=read('sweep_runtime.json');handoff=read('retained.json')
rows+=['','## 装配与动画','',f"减面 F 版分件与 R2 配件装配，共 {len(matrix)} 种组合。配件间相交或视线、发光轴受阻的组合为 {sum(bool(row[-1])for row in matrix)}。以下另列配件对枪身的几何相交。数字为网格三角形相交对数，不能直接解读为穿出表面的距离。",'']
for k,v in read('intersections.json').items():
    rows.append('- '+k+'　'+('、'.join(name+' × '+str(count) for name,count in v['contacts'].items()) or '未检出相交'))
rows+=['','| 动作 | 姿势数 | 挂件接触样本 | 弹匣与握把接触样本 |','| --- | ---: | ---: | ---: |']
for k,r in sweep.items():
    rows.append('| '+k+' | '+str(r['samples'])+' | '+str(sum(map(len,r['mount_contacts'].values())))+' | '+str(sum(map(len,r['magazine_body'].values())))+' |')
rows+=['',f"总计 {sum(r['samples'] for r in sweep.values()):,} 个姿势样本。主备匣交接中，普通匣相交 {len(handoff['solo'])} 帧，扩容匣相交 {len(handoff['ext'])} 帧。"]
for k in ['solo','l','r']:
    pose=read('evaluated_'+k+'.json')
    deviation=max(np.linalg.norm(np.asarray(v[:3])-pose['stock_ref'][b][:3])for b,v in pose['ref'].items())*10
    rows.append(f"- {k}　{len(pose['ref'])} 个参考骨点，最大位置差 {deviation:.6f} mm，{len(pose['morphs'])} 个形态。")
rows+=['','当前关卡 GPU 耗时、显存驻留和多人同屏帧率未实测。数据文件包含每个被查包的字节数、SHA-256、材质设置和每级分段面数。']
(out/'MeshReport.md').write_text('\n'.join(rows)+'\n',encoding='utf8')
