"""Compute observed coverage. Emit only deltas for PI rows without a prior pass or exclusion."""
from match import *
import re
d=load('R2-summary');gear=load('Interfaces')
def group_program(name,expected):
    data=native(name)
    grouped=defaultdict(list)
    extras=[]
    for i,item in enumerate(data['checks']):
        k=item['case'].split('/')[0]
        if k in expected:grouped[k].append(dict(index=i,**item))
        elif not item['passed']:extras.append(item)
    verify(not extras,('fixture problem',extras[:5]))
    return grouped
def authority(name='ServerR2'):
    wanted={t['case_id']for t in load('Authority')['cases']}
    groups=group_program(name,wanted)
    verify(set(groups)==wanted,'authority missing cases')
    out={}
    for cid,rows in groups.items():
        slots={x['case'].split('/')[1]for x in rows}
        verify({'6','9'}<=slots,cid)
        out[cid]={'count':len(rows),'index':[rows[0]['index'],rows[-1]['index']],'failed':[x for x in rows if not x['passed']]}
    return out
def role(name='LoadoutsR2',plan='Trials'):
    tests=native(name);raw=load(plan)['cases'];obs=tests['observations']
    verify(len(raw)==len(obs),('trial count',len(raw),len(obs)))
    failures=defaultdict(list)
    for n,z in enumerate(tests['checks']):
        if z['passed']:continue
        q=z['case'].split('/',1)
        verify(len(q)==2 and q[0].isdigit(),('unassigned failure',z))
        failures[int(q[0])].append(dict(number=n,**z))
    grouped=defaultdict(list)
    for i,(task,result)in enumerate(zip(raw,obs)):
        verify(all(result[k]==task[v]for k,v in [('case','case_id'),('pair','pair'),('skin','body'),('side','side'),('part','part')]),('mismatch',i))
        verify(result['ok']==(not failures[i]),('status',i))
        grouped[result['case']].append(dict(i=i,file=name,errors=failures[i],**result))
    return grouped
def new_key(z):return (z['case'],z['pair'],z['skin'],z['side'],z['part'])
def overlay(groups,other):
    bykey={new_key(x):x for g in other.values()for x in g}
    for k,rows in groups.items():
        for i,z in enumerate(rows):
            if new_key(z)in bykey:rows[i]=bykey.pop(new_key(z))
    verify(not bykey,'extra actor observations')
def use_wire():
    name='WireR2'
    path=doc/name/'host.json'
    if not path.exists():return {}
    results=defaultdict(list)
    for n,item in enumerate(manage.load(path)['cases']):
        sides=item['case'].split('+')
        verify(len(sides)==2,item['case'])
        key='-'.join(back[t]for t in sides)
        results[key].append(dict(index=n,host=item['passed'],peer=item.get('client_observer_passed',False),detail=item))
    return dict(results)
def verify_mounts(key,v,samples):
    hand,slot,opt=key.split('/')
    wanted=[p+'.' for p in v['resources'] if '/SM_'in p]
    if opt=='rsh12_heavy_suppressor':wanted=['SM_RSH12_CubeSuppressor_Long.']
    if opt=='rsh12_tactical_square_sight':wanted=['SM_EOTH_RSH12.']
    observed=[]
    for row in samples:
        if slot=='body':
            original=row['restored_mesh'].split('.')[0]
            active=row['left'if row['side'] else 'right'].split('.')[0]
            ok=active in v['resources']and original not in v['resources']
        elif not wanted or slot=='reload_device'or (slot=='reargrip'and row['skin']=='de50_ferro_mkiv'):
            continue
        else:
            ok=any(m in row['children']for m in wanted)and not any(m in row['after'] for m in wanted)
        if not ok:observed.append([row['file'],row['i']])
    return observed
def evaluate(group,local,server,feed,wire):
    outcomes={}
    for key,x in pending.items():
        if x[1]!=group:continue
        problems=[]
        evidence={}
        samples=local.get(key,[])
        if not samples:problems.append('无原生装备回执')
        bad=[q for q in samples if not q['ok']]
        if bad:problems.append('原生装备或恢复未过 %d/%d'%(len(bad),len(samples)))
        evidence['trials']=samples
        if key in fixture['pairAudit']:
            if key not in server or server[key]['failed']:problems.append('权威开火或换弹未通过')
            evidence['authority']=server.get(key)
            if group=='PI-DUAL':
                example=d['dual']['cases'][key+'/base']
                evidence['body']=example
                if example['failed']:problems.append('第三人称体态或挂接超限')
                network=wire.get(key,[])
                if not network or not all(rec['host'] and rec['peer'] for rec in network):problems.append('远端表现未获通过')
                evidence['remote']=network
            elif group=='PI-EDGE' and key.startswith('BOOK-'):
                problems.append('待修复 PI-BOOK-GATE，主手书应禁止放入副枪')
            elif group=='PI-MAIN':
                if not all(q.get('inserted',0)>0 and q.get('raise',0)>0 and q.get('lower',0)>0 for q in samples):
                    problems.append('缺少有效收起、装入及恢复时钟')
        elif key.endswith('/BASE'):
            check_cases=[q['pair'] for q in samples]
            if not gear['bases'].get(key)or not check_cases:problems.append('未回读本体或互斥')
            if not all(server.get(k) and not server[k]['failed'] for k in check_cases):problems.append('配枪权威回执缺失')
        else:
            part=fixture['options'][key]
            h,slot,id0=key.split('/')
            if key in gear['errors']:
                contact=load('contact')['runes'].get(key,{})if (doc/'contact.json').exists()else {}
                evidence['slot_indices']=contact
                if not contact or any(not item['applied'] for item in contact.values()):problems.append('至少一种宿主材质槽未匹配')
            elif not gear['attachments'].get(key):problems.append('缺少部件回读')
            if group=='PI-OTHER':
                if sorted(q['pair']for q in samples)!=sorted(part['orderedCases']):problems.append('搭配方向不全')
                if not all(server.get(k)and not server[k]['failed']for k in part['orderedCases']):problems.append('对应枪型服务端判定未过')
            if group=='PI-MODS':
                evidence['mountErrors']=verify_mounts(key,part,samples)
                if evidence['mountErrors']:problems.append('实装网格或拆卸后残留不符')
                if {q['side']for q in samples}!={0,1}:problems.append('主副手未覆盖')
                if slot in ('reload_device','magazine'):
                    checks=feed.get((ids[h],id0),[])
                    evidence['feed']={'n':len(checks),'failed':[z for z in checks if not z['passed']]}
                    if not checks or not all(z['passed'] for z in checks):problems.append('装填器或弹匣交接未通过')
                if slot=='magazine'and id0=='g18_drum_50':
                    issue=d['dual']['cases']['HG03-HG03/g18_drum_50']['maximum']['depth 3']
                    if issue[0]>.2:problems.append('双 G18 冲刺时弹鼓与躯干深度 %.3f cm'%issue[0])
                if slot=='tactical'and id0=='smart_marker_launcher':
                    if any(r.get('remaining_markers')!=1 for r in samples):problems.append('标记弹发射及余弹缺口')
                if slot=='tactical'and id0=='blessed_laser':
                    host=doc/'LaserR3/host.json'
                    wireRows=[q for q in manage.load(host)['cases']if q['case']==ids[h]+'+'+ids[h]] if host.exists()else []
                    evidence['remoteLaser']=wireRows
                    if not wireRows or any(not(q.get('laser_remote_1')and q.get('client_observer',{}).get('laser_remote_1'))for q in wireRows):
                        problems.append('左手远端激光证据不足')
        outcomes[key]={'result':'受阻'if problems else '通过','problems':problems,'observations':evidence}
    return outcomes
if __name__=='__main__':
    a=authority();print('server',len(a),sum(not q['failed'] for q in a.values()))
    if not (doc/'LoadoutsR2.json').is_file():sys.exit()
    b=role();print('loadouts',len(b),sum(map(len,b.values())))
    if (doc/'BooksMarkersR3.json').is_file():
        extra=role('BooksMarkersR3','BookAndMarker')
        verify(sum('remaining_markers'in z for vet in extra.values()for z in vet)==65,'requires the reviewed marker-cycle build')
        overlay(b,extra)
    if (doc/'ReadinessR4.json').is_file():
        retry=role('ReadinessR4','FeedReadiness')
        unpassed={new_key(row)for g in b.values()for row in g if not row['ok']and row['part']=='smart_marker_launcher'}
        verify({new_key(row)for g in retry.values()for row in g}==unpassed and len(unpassed)==15,'only unresolved marker feeds')
        verify(all('return_frames'in row for g in retry.values()for row in g),'stale readiness fixture')
        overlay(b,retry)
    if (doc/'StaffFeedR5.json').is_file():
        retry=role('StaffFeedR5','StaffFeed')
        left={new_key(z)for g in b.values()for z in g if not z['ok']and z['part']=='smart_marker_launcher'}
        verify(len(left)==13 and left=={new_key(z)for g in retry.values()for z in g},'staff-only delta')
        verify(sum(x['case'].endswith('/switch completed before marker input')for x in native('StaffFeedR5')['checks'])==13,'stale staff fixture')
        overlay(b,retry)
    if (doc/'FirstStaffR6.json').is_file():
        retry=role('FirstStaffR6','FirstStaff')
        prev=[z for g in b.values()for z in g if not z['ok']and z['part']=='smart_marker_launcher']
        now=[z for g in retry.values()for z in g]
        verify(len(prev)==len(now)==1 and new_key(prev[0])==new_key(now[0])and now[0]['active']==prev[0]['active']==6,'first-load scope')
        verify(prev[0]['switching']and not now[0]['switching']and now[0]['pair']=='STF-HG01'and now[0]['gate_frames']==8 and now[0]['remaining_markers']==1,'staff entry')
        verify([x['case']for x in native('FirstStaffR6')['checks']]==[x['case']for x in native('StaffFeedR5')['checks']if x['case'].startswith('0000/')or x['case']=='nonempty trials'],'matching checks')
        now[0]['asset_callback']='FirstStaffMode.json'
        overlay(b,retry)
    c=defaultdict(list)
    if (doc/'FeedsR2.json').exists():
        for z in native('FeedsR2')['checks']:
            key=z['case'].split('/')
            if len(key)>=3:c[(key[0],key[1])].append(z)
    for g in sorted({v[1]for v in pending.values()}):
        outcomes=evaluate(g,b,a,c,use_wire())
        print(g,Counter(x['result']for x in outcomes.values()),Counter(p for x in outcomes.values()for p in x['problems']).most_common(4))
        manage.write(work/(g+'-outcomes.json'),outcomes)
