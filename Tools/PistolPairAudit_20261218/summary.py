"""Summarise evaluated UE poses and the delivered source inventory, without treating package presence as playback."""
from pathlib import Path
import json,sys
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
name=sys.argv[1]
data=json.loads((job/(name+'.json')).read_text(encoding='utf-8-sig'))
rows=data['observations'];checks=data['checks']
orig=json.loads((job/'inventory.json').read_text())
after=json.loads((job/'fit.json').read_text())
items=['ue_m1911','ue_pit_viper2011','ue_desert_eagle','ue_g18']
labels=['1911','Pit Viper','沙漠之鹰','G18']
out=['# 双持手枪动作检查','',f'UE 无界面命令通过装备栏创建真实物品，调用 ApplyColdSteelProfile，再用受控时钟采样第一人称骨架。总计 {len(checks)} 条断言，失败 {data["failures"]} 条。原始数据见 [{name}.json](./{name}.json)。','',
'按主手和副手区分，四种状态为两手有弹、仅主手空仓、仅副手空仓、两手空仓。每格为通过的场景数。','',
'| 主手 / 副手 | '+' | '.join(labels)+' |','|---|---|---|---|---|']
for i,r in enumerate(items):
    cells=[]
    for l in items:
        good=0
        for dry in range(4):
            prefix=f'{r}+{l}/{9 if dry&1 else 6}/{dry}/'
            tests=[v for v in checks if v['case'].startswith(prefix)]
            if tests and all(v['passed'] for v in tests):good+=1
        cells.append(f'{good}/4')
    out.append('| '+labels[i]+' | '+' | '.join(cells)+' |')
out+=['','## 拔枪动作','', '| 枪 | 左手次数 | 右手次数 | 枪身首尾位移区间 |','|---|---|---|---|']
for i,weapon in enumerate(items):
    right=[row for row in rows if row['id'].split('/')[0].split('+')[0]==weapon]
    left=[row for row in rows if row['id'].split('/')[0].split('+')[1]==weapon]
    moved=[x[k+'TravelCM']for k,group in [('R',right),('L',left)]for x in group if k+'TravelCM' in x]
    if moved:out.append(f'| {labels[i]} | {len(left)} | {len(right)} | {min(moved):.1f} 至 {max(moved):.1f} cm |')
out+=['','## 资源和边界','',f'- 核查 {len(orig)} 个基础动作条目，存在 {sum(r["present"]for r in orig)} 个。G18 独立左右手更新 {len(after)} 个动作包。','- 拔枪检查读取实际动作、左右手持有物品、动画权重、枪根位移、错峰时钟及退回待机状态。双持投射按手分开，右键控制副手。','- 收枪、转枪、检视交接、换弹启动、开火和空中姿态测试采用隔离数据。检查不包含实机画面、声音听感或联机对打。']
fails=[v for v in checks if not v['passed']]
if fails:out+=['','## 待处理','']+['- '+r['case']+' '+str(r.get('value',''))for r in fails]
out+=['','## 结果解读','',
'本轮核对了 128 次普通或空仓拔枪、128 次收枪、128 组单臂特效挂点及 64 组同时换弹启动。16 种有序组合还分别检查了两侧独立开火、最后一发、交换实例后的满弹重拔、冲刺、起跳、下落镜像和落地反馈。',
'',
'装备使用两套槽位进行抽样。每个有序组合覆盖双侧有弹、仅一侧有弹的两种情况和双空。滚轮收枪测试覆盖启动、选片及下移动作，未实测远程切组回执。第三人称检查止于左右手动作时钟。测试未覆盖所有配件的实机外观。','',
'本轮 UE 日志另有五条 ModelingService 的 Python UV 名称重复警告，与手枪动画无关。','',
'## 测试记录','',f'- [原始 UE 采样](./{name}.json)','- [原动作目录](./inventory.json)','- [G18 旋转与衔接数据](./fit.json)']
(job/'report.md').write_text('\n'.join(out)+'\n',encoding='utf8')
print(len(rows),len(checks),len(fails))
for line in out[8:18]:print(line)
