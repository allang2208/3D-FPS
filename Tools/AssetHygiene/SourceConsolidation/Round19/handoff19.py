"""Read-back gates, per-pistol change set and additional current source snapshot."""
from guard19 import *
from edition19 import sign,plus
from eagle19 import components
BASELINE={'HG01':['rebuild2','actions3','actions4','camera'],'HG02':['Rigs03','Sections01'],'HG03':['current','isolated'],'HG04':['new1','Eagle'],'HG05':['rebuild01','export02'],'HG06':['FormalTrial','profiles1']}
def names(g):
    return {'HG01':'M1911 钢匣与两种聚合物弹匣分开维护，保留握把窗口构造源。','HG02':'保留独立刻字、SI 参照、防闪动修正及七种手持方式。','HG03':'保留旋转动作、50 发弹鼓、R2 姿态、R14 及后续脉动修订。','HG04':'以 R13 单持和 R12 基础动作为准，保留双持与两类专属枪身。','HG05':'R2 动作与导出为准。R1 的原始动作、时间表、校准和音轨继续复用。','HG06':'R2 拔枪直接读取 715 定稿校准。保留 BeforeAuthored、五发表现及 R1 音效。'}[g]
def old(g):return review(g)
def agent_reports(g):
    d=WORK/g
    out={p for p in d.iterdir()if p.is_file()and p.suffix in ('.json','.md')}
    for tag in BASELINE[g]+['After']:
        q=d/tag
        if not q.exists():continue
        out.update(p for p in files(q)if p.suffix=='.json'and p.stat().st_size<16*2**20)
    return out
def declared(g):
    m=load(plan(g)/rel(edition(g)));result=dict(m['release']['sources'])
    result.update(m.get('author',{}))
    for row in m.get('donor_tracks',{}).values():result[row['source']]=row['sha']
    if g=='HG03':
        ref=load(plan(g)/rel(fresh(g)/'G18Bases/inputs.json'))
        for row in ref['inputs'].values():result[row['from']]=row['sha256']
    if g=='HG04':
        uses=load(work(g)/'SprintTrial/inputs.json')
        for n,h in uses.items():result[n]=h
    return result
def prepared(g):
    meta=load(plan(g)/rel(edition(g)));a=table(plan(g))
    keep={rel(edition(g)),*(rel(p)for p in targets(g)),*(n for n in declared(g)if actual(n).is_relative_to(fresh(g)))}
    require(keep==set(a),(g,list(keep^set(a))[:4]))
    return {n:sha(p)for n,p in a.items()}
def evidence(g):
    data=load(work(g)/('import-verified.json'if g in ('HG01','HG06')else 'import-records.json'))
    require(not data['direct'],data['direct'])
    return data
def seal(g):
    r=record(g);b=work(g);st=plan(g);before=base(g);doc=load(st/rel(edition(g)))
    require(not edition(g).exists()and not fresh(g).exists()and (WORK/g/'report.md').is_file(),g)
    inspect(g,False)
    retire={rel(p):before[rel(p)]['sha256']for p in sorted(old(g))}
    deps=declared(g);patch=prepared(g)
    require(not set(retire)&(set(deps)|set(patch))and set(patch)&set(before)=={rel(p)for p in targets(g)},g)
    require(sign(b/'Trial')==load(b/'Trial-files.json'),g)
    require(bindings(g)[0]==doc['records'],g)
    for n,h in doc['records']['files'].items():require(before[n]['sha256']==h,n)
    cfg=doc['release']
    for v in [*cfg['rigs'].values(),*cfg['animations'].values(),*cfg['waves'].values()]:
        q=package(v['asset']);require(v['package_sha']==sha(q)==before[rel(q)]['sha256'],q)
    mapping={n:st/n for n in patch}
    for n,h in deps.items():
        if n not in mapping:
            p=actual(n)
            if not p.exists()and p.is_relative_to(W/'PistolEditions'):
                family=next(tag for tag in GUN if p.is_relative_to(fresh(tag)))
                p=plan(family)/n
            mapping[n]=p
        require(sha(mapping[n])==h,n)
    if g=='HG06':
        require(sha(DWBASE/'R2/Calibration/target.npz')==before[rel(DWBASE/'R2/Calibration/target.npz')]['sha256'],g)
    if g=='HG04':
        for p in [T/'Round13'/n for n in ('export_current.py','build13.py','produce.py','local_blender.py')]:mapping[rel(p)]=p
    for p in [T/'Round8/r8.py',T/'Round16/r16.py',T/'Round16/mesh16.py',T/'Round17/r17.py',T/'Round19.md',*HERE.glob('*.py'),*HERE.glob('*.ps1'),*walk(HERE/g,set())]:
        mapping[rel(p)]=p
    for n,data in [('change-set',dict(retired=retire,patch=patch,inputs=deps)),('approved-scope',scope(g)),('import-links',evidence(g))]:
        p=r/(n+'.json')
        if not p.exists():dump(p,data)
        require(load(p)==data,n);mapping['Evidence/'+p.name]=p
    for p in agent_reports(g):mapping['Evidence/Authors/'+p.relative_to(WORK/g).as_posix()]=p
    for p in [b/'Trial.json',b/'Trial-files.json',r/'verified.json',r/'inputs-verified.json',b/'Trial/models-reads.json',b/'Trial/motion-reads.json']:
        mapping['Evidence/'+p.name]=p
    for p in [*take(g).glob('*.json'),*plus(g).glob('*.json')]:
        mapping['Evidence/'+p.parent.relative_to(WORK/'Harvest').as_posix()+'/'+p.name]=p
    for p in [WORK/(g+'_sources.log'),WORK/'HG_parts.log']:
        mapping['Evidence/UE/'+p.name]=p
    if g=='HG03':mapping['Evidence/GripsTrial.json']=b/'GripsTrial/Products/evidence.json'
    if g=='HG04':mapping['Evidence/SprintTrial.json']=b/'SprintTrial/checked.json'
    print(now(),g,len(mapping),len(patch),len(retire),'confirmed',flush=True)
    archive(g,'Master',mapping)
if __name__=='__main__':seal(sys.argv[1])
