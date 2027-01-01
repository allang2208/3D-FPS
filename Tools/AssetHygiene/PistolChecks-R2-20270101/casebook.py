from match import *
from record import groups
def format_cell(x):return str(x).replace('|','／').replace('\n',' ')
def book():
    rows=manage.extract(manage.read(manage.LIVE))
    act={q[0]:q for q in rows[0]}
    lookup={q[0]:q for tab in rows[1:]for q in tab}
    for row in delta['preserved']:verify(lookup[row[0]]==row,row[0])
    lines=['# 本轮 331 个编号的检查结果','',
       '[返回总览](README.md) · [原有 29 项保留依据](delta.json) · [原生装备观察](LoadoutsR2.json) · [开火与换弹](ServerR2.json)','',
       '方向为主手 → 副手。编号后的实测次数按未结条目计数，重复取样、左右手和替换枪身没有拆成新的待办。回执中保留测试档、对应检查项、网格、挂点、恢复信息与失败原因。','']
    total=Counter()
    stats={}
    for g in groups:
        rec=load(g);this=Counter(rec['cases'].values())
        verify(len(rec['cases'])==sum(v[1]==g for v in pending.values()),g)
        stats[g]=dict(state=act[g][3],tick=act[g][4],passed=this['通过'],blocked=this['受阻'],retained=sum(v[1]==g for v in delta['preserved']))
        total.update(this)
        lines+=['## '+g+'　'+act[g][1]+'　'+str(this['通过'])+'/'+str(sum(this.values())),'',
                '[逐项证据]('+g+'.json)　'+('✓ 已整项核销' if act[g][4]=='✓'else '保留未结原因，未勾选整项。'),'',
                '|编号|对象或方向|样本与结论|状态|','|---|---|---|---|']
        for key,val in rec['observations'].items():
            old=pending[key];live=lookup[key]
            proof=Path(live[-1])
            verify(live[-2]==val['result'] and proof.parent.samefile(doc) and manage.load(proof)['cases'][key]==live[-2],key)
            item=old[2]+' → '+old[3] if key in fixture['pairAudit'] else ' · '.join(old[2:5])
            raw=val['observations'];cases=raw['trials'];tags=['装备与还原 %d/%d'%(sum(z['ok'] for z in cases),len(cases))]
            if raw.get('authority'):
                a=raw['authority'];tags.append('权威 %d/%d'%(a['count']-len(a['failed']),a['count']))
            if g=='PI-DUAL':
                x=raw['body']['maximum']
                tags.append('臂展 %.2f%%，位置 %.2f cm，角度 %.2f°'%(100*x['native bent arms'][0],x['gun attachment cm'][0],x['gun attachment degrees'][0]))
                flags=raw['body']['failureTypes']
                if 'gun attachment degrees' in flags:tags.append('回握角度超限')
                if 'gun attachment cm' in flags:tags.append('回握位置超限')
                if raw['remote']:tags.append('远端 %d/%d'%(sum(v['host'] and v['peer']for v in raw['remote']),len(raw['remote'])))
            if g=='PI-MAIN'and cases:tags.append('装入 %d 发'%cases[0].get('inserted',0))
            if raw.get('feed'):tags.append('装填专查 %d 项'%raw['feed']['n'])
            if raw.get('remoteLaser'):
                lasers=raw['remoteLaser']
                tags.append('远端左手激光 %d/%d'%(sum(bool(v.get('laser_remote_1')and v.get('client_observer',{}).get('laser_remote_1'))for v in lasers),len(lasers)))
            if key.endswith('/smart_marker_launcher'):
                tags.append('标记弹扣除 %d/%d'%(sum(t.get('remaining_markers')==1 for t in cases),len(cases)))
            if raw.get('slot_indices'):tags.append('按斧刃复核 %d/6'%sum(bool(t['applied'])for t in raw['slot_indices'].values()))
            tags+=val['problems']
            lines.append('| '+' | '.join(map(format_cell,[key,item,'，'.join(tags),val['result']]))+' |')
        lines+=['']
    verify(sum(total.values())==331 and len(delta['preserved'])==29,'totals')
    (doc/'Cases.md').write_text('\n'.join(lines),encoding='utf-8')
    manage.write(doc/'totals.json',dict(groups=stats,delta=dict(total),all=dict(Counter(z[-2]for z in lookup.values())),workbook=manage.sha(manage.LIVE)))
    print(stats,total)
if __name__=='__main__':book()
