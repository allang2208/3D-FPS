"""Task state and evidence rules. This module never edits any asset or workbook."""
from pathlib import Path
from datetime import datetime
from collections import Counter
import hashlib, json, re
from pistol_scope import ROOT, check
TABS=['收束待办','手枪搭配','改造适用性']
HEAD=[
 ['编号','工作对象','本次范围与完成条件','状态','结项','负责会话','类型','独占写入范围','共用输入','认可基线与入口','备份回读','依赖迁移','隔离重建','正式复核','旧件处置','结项证据','保留或阻断原因','更新时间'],
 ['组合编号','任务','主手','副手','归类','代码路径或规则','逐项核对重点','静态依据 · 文件及行号','核验状态','核验回执'],
 ['适用性编号','任务','宿主','槽位','选项','选项 ID','静态分类','核对重点','目录与规则依据','核验状态','核验回执']]
LIMIT=3000
def stamp():return datetime.now().strftime('%Y-%m-%d %H:%M:%S')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def val(x):
    check(isinstance(x,str)and x.strip()and len(x)<=8192 and not x.startswith('='),'请填写具体内容，不能为公式')
    return x.strip()
def key(x):
    s=val(x)
    check(re.fullmatch('[A-Z0-9][A-Z0-9_-]{2,55}',s),s)
    return s
def loc(x):
    v=val(x)
    check(not any(i in v for i in ['\n','\r','*','?','|',';']),'逐项填写实际路径')
    if v.casefold().startswith('/game/'): v='Content/'+v[6:]+('' if v.lower().endswith('.uasset') else '.uasset')
    p=(ROOT/v).resolve()
    check(p.drive.upper() in ('D:','F:','Y:') and len(p.parts)>1,'非工程路径 '+v)
    return p.as_posix()
def paths(values):
    check(isinstance(values,list),'按数组逐项登记路径')
    v='\n'.join(sorted(set(map(loc,values))))
    check(len(v)<30000,'请将任务按独立资产拆分')
    return v
def overlap(a,b):
    return any(x==y or x.startswith(y+'/') or y.startswith(x+'/') for x in a.casefold().splitlines() for y in b.casefold().splitlines())
def newrow(i,name,scope,kind,writes,reads,base,user=''):
    check(kind in ['专项核验','制作收束'],'缺少任务类型')
    check(reads or writes,'缺少资源范围')
    check(bool(writes)==(kind=='制作收束'),'制作收束须列独占路径，专项核验只登记读取范围')
    return [key(i),val(name),val(scope),'已计划' if user else '待安排','',user,kind,paths(writes),paths(reads),val(base)]+(['不涉及']*5 if kind=='专项核验'else ['']*5)+['','',stamp()]
def initial(data):
    plan=[]
    counts=Counter(r[1] for r in data['pairs']+data['mods'])
    for i,name,scope in [
       ('PI-DUAL','双持手枪','主副顺序分开，同款分实例。检查射击、换弹、切换、双侧挂件及远端表现'),
       ('PI-MAIN','主手枪＋其他副手','刀、斧、匕首、盾、书和火把。核对动作互斥、回握与各自改造'),
       ('PI-OFF','其他主手＋副手枪','法杖、火把及三种近战。核对左枪独立射击、换弹、挂点和服务端判定'),
       ('PI-EDGE','边界与反向限制','书作主手须先定支持口径。另核空主手、主手盾及副手法杖'),
       ('PI-MODS','六枪改造适用性','分枪、槽位、枪身及持握状态。实证可用条件或禁止原因，含公共项排除'),
       ('PI-OTHER','搭配武器改造','逐宿主核改造与混持。火把、魔法书各含一条本体对照')]:
        plan.append(newrow(i,name,str(counts[i])+' 条 · '+scope,'专项核验',[],
            ['Source/FPSGAME/Weapons','Source/FPSGAME/UI/ColdSteelInventoryRules.cpp',
             'Source/FPSGAME/Multiplayer/ColdSteelPlayerHitValidation.cpp','Content/ColdSteelData','SourceAssets/ProductionMasters_20261228/PistolEditions'],
            'R19 · '+('改造适用性' if i in ('PI-MODS','PI-OTHER') else '手枪搭配')+' · '+i))
    return [plan, [r+['待核验','']for r in data['pairs']], [r+['待核验','']for r in data['mods']]]
def update(rows,operations,owner):
    plan=rows[0]
    byid={r[0]:r for r in plan}
    proof={}
    def file(name):
        p=Path(loc(name))
        check(not p.is_relative_to(ROOT/'Work/CloseoutBoard'),'回执请放在本项目正式证据目录，不能引用候选表工作区')
        check(p.is_file() and p.stat().st_size>0, '回执不存在或为空 '+str(p))
        proof[p.as_posix()]=sha(p)
        return p
    def doc(name,task):
        f=file(name);d=json.loads(f.read_bytes())
        check(d['id']==task and d['files'] and isinstance(d['files'],list),'请提供对应编号和证据文件列表')
        for item in d['files']:file(item)
        return f.as_posix(),d
    check(len(byid)==len(plan)and isinstance(operations,list)and operations,'编号冲突或无操作')
    for a in operations:
        op=a['op'];i=key(a['id'])
        if op=='add':
            check(i not in byid,'已有编号 '+i)
            t=newrow(i,a['name'],a['scope'],a['kind'],a.get('writes',[]),a.get('reads',[]),a['base'],owner)
            check(not any(tuple(v.casefold() for v in (u[1],u[2],u[9]))==tuple(v.casefold() for v in (t[1],t[2],t[9]))for u in plan),'同对象、范围与基线重复')
            check(len(plan)<LIMIT,'表容量已满')
            plan.append(t);byid[i]=t
            continue
        t=byid[i]
        check(t[3]!='已完成' and not t[4],'结项行只读。变更另开差量任务')
        check(t[5]==owner or (not t[5] and t[3]=='待安排' and op=='start'),'无权操作 '+i)
        if op=='start':
            check(t[3]in ['已计划','待安排','受阻'],'已开始')
            for u in plan:
                if u is t or u[3]not in ('进行中','受阻'):continue
                check(not (overlap(t[7],u[7])or overlap(t[7],u[8])or overlap(t[8],u[7])),'写入或共用依赖冲突 '+u[0])
            t[3]='进行中';t[5]=owner;t[16]=''
        elif op=='release':
            check(t[3] in ('已计划','受阻'),'释放前先停工并记录现场')
            t[16]=val(a['note']);t[5]='';t[3]='待安排'
        else:
            check(t[3]=='进行中','先认领并开始此项')
            lines={z[0]:z for tab in rows[1:]for z in tab if z[1]==i}
            if op=='block':
                t[3]='受阻';t[16]=val(a['note'])
            elif op=='result':
                check(lines and a['results'],'无明细或未填写')
                for part in a['results']:
                    line=lines[part['case']]
                    check(line[-2]in ('待核验','受阻'),'已核实的明细不重做')
                    path,d=doc(part['receipt'],i)
                    result=d['cases'][line[0]]
                    check(result in ['通过','确认排除','受阻'],'无有效结论')
                    line[-2:]=[result,path]
            elif op=='done':
                check(all(z[-2]in ['通过','确认排除']and z[-1] for z in lines.values()),'仍有未通过或受阻的明细')
                reports={}
                for cid,z in lines.items():
                    if z[-1]not in reports:reports[z[-1]]=doc(z[-1],i)[1]
                    check(reports[z[-1]]['cases'][cid]==z[-2],cid)
                path,d=doc(a['receipt'],i)
                check(d['base']==t[9] and d['scope']==t[2] and d['passed'] is True and d['blocked']==[],'基线、范围或结论不符合')
                if t[6]=='制作收束':
                    stages=d['stages']
                    for flag in ['backup','rebuild','official','migration','retirement']:
                        file(stages[flag])
                    check(d['migration'] in ('已迁移','无替换') and d['retirement'] in ('已人工清退','无需清退','已移交 trash'),'阶段不完整')
                    if d['retirement']=='已移交 trash':
                        transfer=json.loads(file(stages['retirement']).read_bytes())
                        check(transfer.get('id')==i and transfer.get('verified') is True and
                              transfer.get('releasedBytes')==0 and transfer.get('pendingUserDeletion') is True,
                              '同卷移交须匹配任务、回读通过并标记待用户删除，已释放量为零')
                        items=transfer.get('items')
                        check(isinstance(items,list)and items,'缺少逐件移交清单')
                        for entry in items:
                            src,dst=Path(entry['source']),Path(entry['target'])
                            check(src.is_absolute()and dst.is_absolute()and src.drive.lower()==dst.drive.lower()
                                  and 'trash' in [p.lower()for p in dst.parts]and '..'not in dst.parts
                                  and re.fullmatch('[0-9a-fA-F]{64}',entry['sha256'])and entry['bytes']>=0,
                                  '移交需要同卷实际路径、长度和散列')
                    check(all(d[k] is True for k in ['backupVerified','isolated','officialVerified','sharedChecked']),'缺少通过依据')
                    t[10:15]=['通过',d['migration'],'通过','通过',d['retirement']]
                t[15]=path;t[16]=val(d['note'])if d.get('note') else '';t[3]='已完成';t[4]='✓'
            else:raise ValueError('未知操作 '+op)
        t[17]=stamp()
    return proof
