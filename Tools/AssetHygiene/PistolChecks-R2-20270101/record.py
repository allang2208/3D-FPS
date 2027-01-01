"""Prepare a per-group delta from native results. The official workbook is written only by the board CLI."""
from match import *
groups=['PI-DUAL','PI-MAIN','PI-OFF','PI-EDGE','PI-MODS','PI-OTHER']
def publish_jobs(label,selected):
    rows=manage.extract(manage.read(manage.LIVE))
    tasks={q[0]:q for q in rows[0]}
    live={t[0]:t for tab in rows[1:]for t in tab}
    ops=[]
    for id in selected:
        verify(id in groups and tasks[id][3]=='进行中'and tasks[id][5]==manage.session(),id)
        base=tasks[id]
        conclusions=manage.load(work/(id+'-outcomes.json'))
        verify(set(conclusions)=={k for k,y in pending.items()if y[1]==id},id)
        states={k:v['result']for k,v in conclusions.items()}
        bad=[k for k in states if states[k]=='受阻']
        rawFiles=['ServerR2.json','LoadoutsR2.json','fixture.json','Trials.json','Authority.json','R2-summary.json','Interfaces.json']
        if id in ('PI-EDGE','PI-MAIN','PI-OTHER','PI-MODS'):
            rawFiles+=['BookAndMarker.json','BooksMarkersR3.json','contact.json']
        if id in ('PI-DUAL','PI-MODS'):rawFiles+=['DualR2.json','FeedsR2.json']
        if id=='PI-DUAL':rawFiles+=['WireR2/host.json','WireR2/client.json','WireR2/rejoin.json']
        if id=='PI-MODS':rawFiles+=['LaserR3/host.json','LaserR3/client.json','LaserR3/rejoin.json','ReadinessR4.json','FeedReadiness.json','StaffFeedR5.json','StaffFeed.json','FirstStaffR6.json','FirstStaff.json','FirstStaffMode.json','Reuse.md']
        if id=='PI-EDGE':rawFiles+=['DropsR2.json']
        hashes={n:manage.sha(doc/n) for n in rawFiles if (doc/n).is_file()}
        verify('ServerR2.json'in hashes and 'LoadoutsR2.json'in hashes,'missing proof')
        report=dict(id=id,base=base[9],scope=base[2],cases=states,passed=not bad,blocked=bad,
            evidence=hashes,files=[(doc/'delta.json').relative_to(ROOT).as_posix(),(doc/'R2-summary.json').relative_to(ROOT).as_posix()],
            note='本轮核销 %d 条，沿用此前 %d 条。服务端处理函数、实际装备和回读按编号记录。'%(len(states)-len(bad),sum(z[1]==id for z in delta['preserved'])),observations=conclusions)
        save(id,report)
        receipt=(doc/(id+'.json')).relative_to(ROOT).as_posix()
        changes=[]
        for k in states:
            verify(live[k][:-2]==pending[k],('unexpected case change',k))
            if live[k][-2]=='通过':
                verified=Path(live[k][-1])
                verify(states[k]=='通过'and verified.samefile(doc/(id+'-confirmed.json'))and manage.load(verified)['cases'][k]=='通过',k)
                continue
            verify(live[k][-2]=='受阻',k)
            changes.append(dict(case=k,receipt=receipt))
        if changes:ops.append(dict(op='result',id=id,results=changes))
        if not bad:ops.append(dict(op='done',id=id,receipt=receipt))
        else:
            why='受阻待续 · 已核销本轮 %d 条，余 %d 条。'%(len(states)-len(bad),len(bad))
            why+=dict(zip(groups,['手臂伸展、换弹中断及远端检查见回执。','主手枪与其他副手实测有缺口。','左手与搭配复核未通过。','主手魔法书必须禁止放入副枪，已登记 PI-BOOK-GATE。','双 G18 冲刺弹鼓深度超限，双 Pit Viper 重连激光证据不足。','战斧原厂斧刃三条纹章材质槽未匹配。']))[id]
            why+=' '+receipt
            ops.extend([dict(op='block',id=id,note=why),dict(op='release',id=id,note=why)])
        print(id,Counter(states.values()))
    manage.write(work/(label+'.json'),ops)
if __name__=='__main__':publish_jobs(sys.argv[1],sys.argv[2:])
