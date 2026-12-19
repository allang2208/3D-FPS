"""Compact per-package UE readback for the recovery bundle."""
from snapshot import *
j=json.loads((job/'drop_cold.json').read_text())
def reason(path,info):
    if info['skeletal']:
        return '服装跟随骨架，沿用角色 LOD' if path.startswith('Characters/') else '第一人称骨骼、手指与动作配件，保留近景 LOD0'
    if info['lods']==1:
        if path.startswith('Weapons/M1911/'):return '旧版配件，当前选择路径未指向此包'
        return '小型动态落匣，独立盒碰撞，45 米剔除' if 'DualPistolMagazineDrop' in path else '低面数活动小件'
    if 'DualPistolMagazineDrop' in path:return '第三人称移动落匣，独立盒体，45 米剔除'
    if 'mag' in path.lower() or 'drum' in path.lower():return '移动弹匣或弹鼓，按距离简化'
    if any(x!='<BlendMode.BLEND_OPAQUE: 0>' for x in info['blends']):return '含非不透明材质，保留多级 LOD'
    return '手持或移动零件，保留近景精度和多级 LOD'
rows=['# UE 5.8 正式资产副本回读','','静态网格记录三角面，骨骼网格记录顶点，按 LOD0 至最低级排列。静态碰撞列记录简单体及凸包数量，骨骼碰撞列记录 PhysicsAsset。物理掉落使用独立盒体。纹理列反映包设置，运行时驻留量尚未采样。','','| 游戏包 | 类型 | Nanite | 几何数量 | 碰撞 | 材质槽 | 选择依据 |','|---|---|---|---|---|---|---|']
for path,v in sorted(j['meshes'].items()):
    sk=v['skeletal']
    values=' → '.join(str(n) for n in v['verts' if sk else 'tris'])
    collision=(v['physics'] or '未绑定') if sk else str(v['collision'])+' / '+str(v['convex'])
    rows.append('| /Game/'+path[:-7]+' | '+('骨骼顶点' if sk else '静态面')+' | '+('开' if v['nanite'] else '关')+' | '+values+' | '+collision+' | '+str(len(v['materials']))+' | '+reason(path,v)+' |')
rows+=['','## 关联纹理','','| 游戏包 | 尺寸 | NeverStream | 压缩 | Mip |','|---|---|---|---|---|']
for path,v in sorted(j['textures'].items()):
    rows.append('| /Game/'+path[:-7]+' | '+' × '.join(map(str,v['size']))+' | '+str(v['no_stream'])+' | '+v['compression'].split(':')[0].split('.')[-1]+' | '+v['mips'].split(':')[0].split('.')[-1]+' |')
(job/'models.md').write_text('\n'.join(rows)+'\n',encoding='utf-8')
print(len(j['meshes']),len(j['textures']))
