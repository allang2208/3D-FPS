"""Prepare evidence for the original six-by-six ledger. Only CloseoutBoard can publish."""
from receipts import *

def path(p):
    return p.relative_to(root).as_posix()
def plan_row(task):
    row=next(r for r in manage.extract(manage.read(manage.LIVE))[0]if r[0]==task)
    require(row[3]=='进行中' and row[5]==manage.session(),task)
    return row
def finish(task,native,build,note):
    row=plan_row(task)
    prod=next(p for p in base['plan']if p['id']==task)
    require(row[2]==prod['scope']and prod['base']==row[9],task)
    check=load(doc/'baseline.json')
    require(check==load(backup/'readback.json'),'backup change')
    linked=load(doc/(build+'.json'))
    require(linked['Isolated']and linked['ProofStatus']in ['Ready','Revalidated'],task)
    qa=load(doc/(native+'-result.json'))
    require(qa['queue']['RuntimeBatch']==linked['Batch'],'different runtime')
    require(set(qa['pairs'])==set(pairs),'incomplete pairs')
    if task=='PI-CLOCK-R3':
        require(qa['receipt']['passed'] and all(x['passed']for xs in qa['pairs'].values()for x in xs),'network issue')
    else:
        issues=[r['case']for x in qa['pairs'].values()for r in x['failed']]
        contact=lambda q:q.endswith(('/gun attachment cm','/gun attachment degrees'))
        require(not any(contact(q)if task=='PI-RETURN-R3'else not contact(q)for q in issues),'unresolved '+task)
    diff={}
    for key in prod['writes']:
        after=sha(root/key)
        require(after==linked['digests'][key] and sha(backup/key)==check[key]['sha']!=after,key)
        diff[key]=dict(before=check[key]['sha'],after=after)
    for k in prod['reads']:require(check[k]['sha']==sha(root/k),k)
    save(task+'-switch',dict(sources=diff,shared=prod['reads'],before=backup.as_posix(),
        scope=note,retained='沿用第一人称动作、枪身、各手独立武器实例、公共动作和现行计时规则。未迁移生产资产。',
        retirement='原路径定点更新，原版本与依赖已在 F 回读，无独立旧目录或废弃资产需要另删。旧证据保留。'))
    files=[path(doc/(n+'.json'))for n in (native+'-result','baseline','prior',build,task+'-switch')]
    save(task,dict(id=task,passed=True,blocked=[],files=files,scope=prod['scope'],base=prod['base'],
        stages=dict(backup=(backup/'readback.json').as_posix(),migration=files[-1],rebuild=files[3],official=files[0],retirement=files[-1]),
        migration='已迁移',retirement='无需清退',backupVerified=True,sharedChecked=True,isolated=True,officialVerified=True,note=note))
    return dict(op='done',id=task,receipt=path(doc/(task+'.json')))
def cases(body,wire):
    row=plan_row('PI-DUAL')
    plans=manage.extract(manage.read(manage.LIVE))
    current={x[0]:x for x in plans[1] if x[1]=='PI-DUAL'}
    require(current==pairs,'concurrent change or partial completion')
    bodydata=load(doc/(body+'-result.json'));net=load(doc/(wire+'-result.json'))
    require(set(bodydata['pairs'])==set(net['pairs'])==set(pairs),'complete 36')
    require(bodydata['hash']==sha(doc/(body+'.json'))and all(sha(doc/wire/(k+'.json'))==v for k,v in net['files'].items()),'new results changed')
    require(all(sha(prior/k)==v for k,v in ref['evidence'].items()),'historical data changed')
    data={};states={};lines=['# 双持手枪 36 组复核','','[报告](README.md) · [身体与接触](%s-result.json) · [主客机和重连](%s-result.json) · [上轮明细](../PistolChecks-R2-20270101/PI-DUAL.json)'%(body,wire),'',
        '主手在左列，副手在右列。伸展为肩腕距离占臂长的比例。握点取整段动作最大偏差，网络误差取主机及观察端两手的最大源时间误差。条目依据原编号逐一回填。','',
        '|结果|编号|主手|副手|原伸展|现伸展|位置 cm|角度 °|时钟误差 ms|重连|','|---|---|---|---|---:|---:|---:|---:|---:|---|']
    for key,p in pairs.items():
        old=ref['observations'][key]['observations']
        require(old['authority']['count']==25 and not old['authority']['failed']and old['trials']and all(x['ok']for x in old['trials']),key)
        now=bodydata['pairs'][key];exchange=net['pairs'][key]
        passed=not now['failed']and exchange and all(z['passed'] for z in exchange)
        states[key]='通过'if passed else '受阻'
        metrics=now['maximum'];error=max((e for z in exchange for e in z['sourceError']),default=None)
        data[key]=dict(body=now,network=exchange,priorAuthority=old['authority'],priorTrials=[z['i']for z in old['trials']])
        reconnect='、'.join('通过' if z['passed']else '受阻'for z in exchange if z['rejoin']) or '—'
        lines.append('| %s | %s | %s | %s | %.3f%% | %.3f%% | %.5f | %.5f | %s | %s |'%(
            '✓' if passed else '受阻',key,p[2],p[3],old['body']['maximum']['native bent arms'][0]*100,
            metrics['native bent arms']*100,metrics['gun attachment cm'],metrics['gun attachment degrees'],'%.4f'%(1000*error)if error is not None else '缺',reconnect))
    issues=[k for k,v in states.items()if v!='通过']
    require(not issues and net['receipt']['passed'] and not bodydata['failed'],issues)
    text='\n'.join(lines)+'\n'
    (doc/'Cases.md').write_text(text,encoding='utf8')
    files=[path(doc/n)for n in [body+'-result.json',wire+'-result.json','Cases.md',body+'.json',wire+'/host.json',wire+'/client.json',wire+'/rejoin.json','prior.json']]+[path(prior/'PI-DUAL.json')]
    save('PI-DUAL',dict(id='PI-DUAL',scope=row[2],base=row[9],passed=True,blocked=[],cases=states,observations=data,files=files,
        note='R3 双持 36 个有序组合逐项通过。单列 11 组沙鹰、20 组左轮，原两组装备槽和弹药权威结果沿用 R2。其他 PI 专项独立保留。'))
    proof=path(doc/'PI-DUAL.json')
    ops=[dict(op='result',id='PI-DUAL',results=[dict(case=z,receipt=proof)for z in states]),dict(op='done',id='PI-DUAL',receipt=proof)]
    write(work/'cases.json',ops)
    print(Counter(states.values()))
if __name__=='__main__':
    step,*args=sys.argv[1:]
    if step=='body':
        native,build=args
        ops=[finish('PI-POSE-R3',native,build,'36 组共用臂姿与骨长按原阈值核对，逐项记录。'),
             finish('PI-RETURN-R3',native,build,'左右轮中断后使用当前手掌的握点，20 组含左轮和 16 组对照逐项核对。')]
        write(work/'body.json',ops)
    elif step=='wire':
        native,build=args
        op=finish('PI-CLOCK-R3',native,build,'双持左右手独立起点和源进度。本机主客机 36 组、4 个重连样本。')
        write(work/'clock.json',[op,dict(op='start',id='PI-DUAL')])
    elif step=='cases':cases(*args)
    else:raise ValueError(step)
