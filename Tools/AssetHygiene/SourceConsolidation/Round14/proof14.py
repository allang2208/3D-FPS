"""Verify the live state and prepare evidence. Never deletes anything."""
from release14 import *
def identities(kind):
    require(kind in ('quarantine','scratch'),kind)
    d=VAULT if kind=='quarantine'else HOME
    rows=load(OUT/(kind+'.json'))
    require({p.relative_to(d).as_posix()for p in files(d)}==set(rows),d)
    for n,r in rows.items():
        p=d/n
        require(all(r[k]==v for k,v in ident(p).items()),p)
        close_file(p)
def temporary(task,results):
    allowed={}
    def group(base,names):
        actual={p.relative_to(base).as_posix():p for p in files(base)}
        require(set(actual)==set(names),('work extras or missing',base,sorted(set(actual)^set(names))[:10]))
        for n,p in actual.items():
            close_file(p);h=sha(p)
            if names[n]:require(h==names[n],p)
            allowed[p.relative_to(HOME).as_posix()]=dict(**ident(p),sha256=h)
    plan={rel(p):sha(q)for p,q in changed().items()}
    group(PLAN,plan)
    early=dict(plan);early.pop(rel(CURRENT));early.pop(rel(POTION/'README.md'));early['historical.json']=sha(OUT/'historical.json')
    group(HOME/'Incomplete1',early)
    ctrl=HOME/'Control';saved=prior()
    names={'build_index_animations.py':sha(HERE/'build_index_animations.py'),'__pycache__/build_index_animations.cpython-313.pyc':'',
           'control.json':'','old-replay.json':'','Content/ColdSteelData/potion_use_motion.json':saved[UE/'ColdSteelData/potion_use_motion.json']['sha256']}
    for f in ('hp_potion','mp_potion'):
        ref='AKM_V7_'+f+'_DrinkThrow.blend'
        names[ref]=saved[POTION/ref]['sha256']
        names[rel(POTION/ref)]=''
        q=POTION/(f+'_DrinkParts.blend');names[rel(q)]=saved[q]['sha256']
    names[rel(POTION/'author_left_hand.py')]=''
    arm=D/'ModularOutfit20260925/BarePalmV7/Editable/AKM_BareArmsV7.blend';names[rel(arm)]=saved[arm]['sha256']
    for v in ('FingerContactV3','IndexClearanceV4'):
        p=SRC/v/'AKM/standard/base/A_AKM_reload.blend'
        names[rel(p)]=saved[p]['sha256']
    for p in files(ctrl/'SourceAssets'):
        n=p.relative_to(ctrl).as_posix()
        if n.startswith(('SourceAssets/M4Infima/',f'SourceAssets/{LIB}/Textures/')):names[n]=task['files'][n]['hash']
    require(len(names)==48 and load(ctrl/'old-replay.json')==load(OUT/'control.json')['replay'] and load(ctrl/'control.json')==load(OUT/'control.json')['legacy'],'control')
    group(ctrl,names)
    for phase in ('Trial1','Released'):
        where=HOME/phase
        require(load(where/'manifest.json')==task and load(where/'paths.json')==load(OUT/(phase+'-reads.json'))['native'],phase)
        names={n:v['hash']for n,v in task['files'].items()}
        names.update({'manifest.json':'','paths.json':'','produce14.py':sha(HERE/'produce14.py'),rel(V4/'__pycache__/build_index_animations.cpython-313.pyc'):''})
        for stage in ('fit','potion','reload0','reload1','support'):
            names[stage+'.log']='';names['Artifacts/'+stage+'.json']=''
        for n in ('contact_diagnosis','selected_grasp','transitions',SVD.name,REPAIR.name):names['Artifacts/'+n+'.json']=''
        for row in task['jobs'].values():
            sub=(ROOT/row['scene']).relative_to(V4).with_suffix('.fbx').as_posix()
            for layer in ('IndexClearanceV4','Thumb4'):names['Artifacts/'+layer+'/'+sub]=''
        for n in ('hp_potion','mp_potion'):names[rel(POTION/('AKM_V7_'+n+'_DrinkThrow.blend'))]=''
        for z in results['support'].values():
            names[z['file']]='';names[Path(z['file']).with_suffix('.blend').as_posix()]=''
        for p in (SUPPORT/'source_pose_diagnosis.json',SUPPORT/'authoring.json',SUPPORT/'support_target.json',CHARGE/'authoring.json',CHARGE/'authored_pose_diagnosis.json'):
            names[rel(p)]=''
        group(where,names)
    q=HOME/'historical.json';close_file(q);allowed[q.name]=dict(**ident(q),sha256=sha(q))
    require({p.relative_to(HOME).as_posix()for p in files(HOME)}==set(allowed),'private directory membership')
    return allowed
def prove():
    task=load(CURRENT)
    a=load(OUT/'Trial1.json');b=load(OUT/'Released.json')
    require(a==b and sha(OUT/'Trial1.json')==sha(OUT/'Released.json'),'independent outputs')
    require(load(OUT/'links-before.json')==load(OUT/'links-after.json'),'protected routes')
    current=load(INDEX)
    require(set(current['sources'])=={(ROOT/v['scene']).relative_to(D).as_posix()for v in task['jobs'].values()},INDEX)
    for n,row in current['sources'].items():
        require(sha(D/n)==row['sha256'] and sha(D/row['recipe'])==row['recipe_sha256'],n)
    scratch=temporary(task,b)
    saved,retired,patch=verify(True)
    log=load(OUT/'switched.json')
    require(set(log['rollback'])=={str(p)for p in retired|set(patch).intersection(saved)},'rollback')
    require({str(p)for p in files(VAULT)}==set(log['rollback'].values()),'unexpected contents')
    table={};group=collections.Counter()
    for origin,name in log['rollback'].items():
        p=Path(name);q=Path(origin);close_file(p)
        require(p==VAULT/rel(q)and sha(p)==saved[q]['sha256']and all(saved[q][k]==v for k,v in ident(p).items()if k!='attr'),p)
        kind='index'if q in patch else ('approved'if q.suffix=='.blend'else 'export'if q.suffix=='.fbx'else 'recipe'if q.suffix=='.rebuild'else 'historical')
        group[kind]+=1
        table[rel(q)]=dict(**ident(p),sha256=saved[q]['sha256'],original=origin,kind=kind)
    require(group==dict(approved=90,export=90,recipe=90,historical=75,index=8),group)
    active={};inputs={}
    for p,r in saved.items():
        if p in retired or p in patch:continue
        (active if p.is_relative_to(SRC)else inputs)[str(p)]=r['sha256']
    require(log['published']=={str(p):sha(p)for p in patch},'published')
    prior_bytes=sum(r['allocated']for r in table.values())
    direct=sum(r['allocated']for r in table.values()if r['kind']=='approved')
    cost=sum(alloc(p)for p in patch)
    stage=sum(r['allocated']for r in scratch.values())
    result=dict(group=GROUP,batch=BATCH,quarantine=str(VAULT),pre=sha(OUT/'Trial1.json'),post=sha(OUT/'Released.json'),
        published=log['published'],files=len(table),kind=group,direct=direct,prior=prior_bytes,cost=cost,delta=prior_bytes-cost,
        scratchFiles=len(scratch),scratch=stage,counts=b['counts'],checked=now())
    for n,value in [('protected',dict(active=active,inputs=inputs)),('quarantine',table),('scratch',scratch),('eligible',result)]:
        dump(OUT/(n+'.json'),value)
    print(now(),group,'isolated',prior_bytes,'scratch',len(scratch),stage,'published',cost,flush=True)
if __name__=='__main__':
    if len(sys.argv)==1:prove()
    else:identities(sys.argv[1])
