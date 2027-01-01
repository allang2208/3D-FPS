"""Build a private, non-executing worksheet delta from signed-off observations. Only manage.py may publish."""
from inventory import *
from manage import session,WORK
import sys
def md(s):return str(s).replace('|','／').replace('\n',' ')
def main():
    area=WORK/session()/'PistolChecks-20270101'
    area.mkdir(parents=True,exist_ok=True)
    tasks,pairs,mods=extract(read(LIVE));task={t[0]:t for t in tasks if t[0].startswith('PI-')}
    t=load(OUT/'totals.json');r=load(OUT/'diagnostics.json')
    explanations={'PI-DUAL':'双持原生检查 25 组原厂、8 组加件。三条开场动作未绑定，手臂深度需复核。沙鹰 11 组、真实备用弹与远端表现有缺口。',
      'PI-MAIN':'六枪配刀、斧、匕首的 18 组拔枪及回待机通过。仍需盾、书、火把以及改造后让位与恢复。',
      'PI-OFF':'五枪配法杖的切组通过，沙鹰及其余主手未覆盖到实际左枪射击、换弹和服务端计数。',
      'PI-EDGE':'逆向禁用 12 条已确认。主手书的设计意图待定，独左工具占手、沙鹰与左轮装填仍待核。',
      'PI-MODS':'5 条前握把限制通过，12 条排除。其余 123 条缺改造实装与还原等证据。',
      'PI-OTHER':'92 条改造及 2 条本体已核对依赖。未覆盖装件后逐搭配的动作、属性和占手切换。'}
    ops=[];lines=['# 手枪专项逐条记录','',
      '沿用原 Excel 的六个 PI 编号。组件装卸任务未获执行窗口，资产包属性与代码证据单列。受阻的明细仍有可直接复用的局部结论。','',
      '[返回结论与回执](README.md) · [原生检查摘要](diagnostics.json) · [跨枪资产和动作供体](hosts.json) · [代码和配置版本](source-digests.json)','']
    for id,tt in t.items():
        data=load(OUT/(id+'.json'))
        taskrow=task[id]
        check(taskrow[5]==session() and taskrow[3]=='进行中',id)
        check(taskrow[2]==data['scope'] and taskrow[9]==data['base'],id)
        live={z[0]:z for z in pairs+mods if z[1]==id}
        check(set(live)==set(data['cases']),id)
        changes=[]
        lines+=['## '+id+'　'+taskrow[1]+'　'+str(len(live))+' 条','',f'[本组原始证据]({id}.json)　按编号定位 checks 下的逐项数据。','',
                '|编号|主体和方向|原生或代码证据|本次结论及缺口|','|---|---|---|---|']
        for key,row in live.items():
            result=data['checks'][key];ob=result['proof']
            state=result['result']
            if row[-2]in ('确认排除','通过'):
                check(state==row[-2] and Path(row[-1]).is_file() and load(Path(row[-1]))['cases'][key]==state,key)
            elif row[-2]=='待核验':
                changes.append({'case':key,'receipt':(OUT/(id+'.json')).relative_to(ROOT).as_posix()})
            else:raise ValueError('已有进度，不重复提交 '+key)
            if id in ('PI-DUAL','PI-OFF','PI-MAIN','PI-EDGE'):
                title=row[2]+' → '+row[3]
                rec=[row[4]]
                if ob['componentCombinations']:rec.append(str(ob['componentCombinations'])+' 个枪身组合已装入独立组件')
                elif ob['input']['branchPairs']:rec.append(str(len(ob['input']['branchPairs']))+' 个枪身组合已登记')
                if ob.get('dual'):
                    z=ob['dual'];rec.append('原厂 %d 项，手臂最大深度右 %.2f、左 %.2f cm'%(z['n'],z['max_cm']['arm_R'],z['max_cm']['arm_L']))
                if ob.get('draw'):
                    z=ob['draw'];rec.append('拔枪回待机'+('通过'if z['pass']else'未过')+'，交接腕部位移 %.3f cm'%z['handoff_wrist_cm'])
                for tag in ('lone','staff'):
                    if ob.get(tag):rec.append('原生断言 %d/%d'%(sum(s['passed'] for s in ob[tag]),len(ob[tag])))
                if ob['input'].get('reverse'):rec.append('反向 '+ob['input']['reverse'])
            else:
                title=row[2]+' · '+row[3]+' · '+row[4]
                rec=[row[6]]
                if ob.get('assetCoverage'):
                    v=ob['assetCoverage']
                    if v.get('orderedCases'):rec.append('%d 条主副手关系'%len(v['orderedCases']))
                    if v.get('resources'):rec.append('%d 个直接资源'%len(set(v['resources'])))
                    if v.get('fieldReaders'):rec.append('%d 个属性键已定位'%len(v['fieldReaders']))
                    if ob.get('singleHandLimits'):rec.append('复算 48 个手位条件')
                    if ob.get('componentError'):rec.append(ob['componentError'].splitlines()[-1][:100])
                    elif ob.get('observedInterface'):
                        if ob.get('triggerCheck'):rec.append('纯数值件，无单独网格')
                        elif ob.get('activeMountCount'):rec.append(str(ob['activeMountCount'])+' 种宿主状态已读骨点')
                        elif ob['observedInterface'].get('hidden'):rec.append('隐藏和原件回读')
                        elif 'assembly'in ob['observedInterface']:rec.append(str(len(ob['observedInterface']['assembly']))+' 项组件读写')
                    if v.get('sharedOptionId'):rec.append('同 ID 另见 '+','.join(n.split('/')[0] for n in v['sharedOptionId']))
                elif ob.get('resources'):rec.append(str(len(ob['resources']))+' 个本体或动作资源')
            lines.append('| '+' | '.join(md(x)for x in (key,title,'，'.join(rec),state+'　'+result['note']))+' |')
        lines+=['']
        if changes:ops.append({'op':'result','id':id,'results':changes})
        if data['passed']:ops.append({'op':'done','id':id,'receipt':(OUT/(id+'.json')).relative_to(ROOT).as_posix()})
        else:
            note='受阻待续 · '+explanations[id]+' 详见 Docs/Production/PistolChecks-20270101/'+id+'.json'
            ops.append({'op':'block','id':id,'note':note})
            ops.append({'op':'release','id':id,'note':note})
    check(len(pairs)+len(mods)==360,'sheet length')
    save(area/'results.json',ops)
    (OUT/'Cases.md').write_text('\n'.join(lines),encoding='utf-8')
    print([(i['id'],i['op'],len(i.get('results',[])))for i in ops])
if __name__=='__main__':main()
