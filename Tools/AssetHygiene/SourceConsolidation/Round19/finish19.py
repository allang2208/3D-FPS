"""Inventory our dedicated offline checkout only. This module never deletes."""
from close19 import *
folders={'HG01':'actions actions2 actions3 actions4 camera rebuild1 rebuild2 settings After',
'HG02':'Inspect01 Rigs01 Rigs02 Rigs03 Sections01 After','HG03':'author current first isolated production After',
'HG04':'Eagle new1 After','HG05':'export01 export02 rebuild01 After','HG06':'author1 author2 FormalTrial profiles1 After'}
def roots_ok():
    require(plain(WORK)and WORK==ROOT/'Work'/'PistolCloseout-20261231-2333','work location')
    require({p.name for p in WORK.iterdir()}=={*GUN,'Harvest','Central','HG_parts.log','HG_native.log',*(g+'_sources.log'for g in GUN)},'foreign checkout')
    require({q.name for q in (WORK/'Central').iterdir()}==set(GUN),'unexpected staging')
    require({q.name for q in (WORK/'Harvest').iterdir()}==set(GUN)|{'Parts','Native'},'unexpected export')
    require({q.name for q in (WORK/'Harvest/Parts').iterdir()}==set(GUN),'unexpected part')
    require({q.name for q in (WORK/'Harvest/Native').iterdir()}=={g+'.json'for g in GUN},'unexpected LOD')
    for g in GUN:
        b=work(g);d=WORK/g;cap=take(g)
        require({p.name for p in d.iterdir()if p.is_dir()}==set(folders[g].split()),g)
        for p in files(d):
            require(p.suffix in ('.json','.md','.log','.txt','.inl','.py','.fbx','.bin','.png','.jpg','.TGA','.blend','.npz','.npy','.cpp','.h','.ini','.gz','.pyc','.mp3','.wav','.dat','.exr'),p)
            if p.parent==d and p.suffix in ('.json','.md'):require(sha(p)==sha(record(g)/'Authors'/p.name),p)
        expected={'Trial','Live','Stage','Trial.json','Live.json','Trial-files.json','Live-files.json','import-records.json'}
        if g!='HG02':expected.add('migration.json')
        if g in ('HG01','HG06'):expected.add('import-verified.json')
        if g=='HG03':expected.add('GripsTrial')
        if g=='HG06':
            expected.add('ReverseStudy')
            require(len(table(b/'ReverseStudy'))==347 and load(b/'ReverseStudy/motion.json')==load(b/'Trial/motion.json'),g)
        if g=='HG04':expected.add('SprintTrial')
        require({p.name for p in b.iterdir()}==expected,b)
        require(prepared(g)==load(record(g)/'move.json')['patch'],g)
        for label in ('Trial','Live'):
            require(set(table(b/label))==set(load(record(g)/(label+'-files.json'))),g)
            for n in (label+'.json',label+'-files.json'):require(sha(b/n)==sha(record(g)/n),n)
        master=receipt(g,'master-')
        for q in (cap,plus(g)):
            want={'models.json','motion.json','issues.json'}
            if q==cap:want.update(['inventory.json','sounds.json','asset-issues.json'])
            for n in tuple(want):
                p=q/n
                require(sha(p)==master['Evidence/'+q.relative_to(WORK/'Harvest').as_posix()+'/'+n]['sha256'],p)
                if n not in ('models.json','motion.json','sounds.json'):continue
                for x in load(p).values():
                    want.add(x['file']);require(sha(q/x['file'])==x['sha'],n)
            require(set(table(q))==want,q)
        for n in (g+'_sources.log','HG_parts.log'):
            require(sha(WORK/n)==master['Evidence/UE/'+n]['sha256'],n)
        require(not any(vault(g,disk).exists()for disk in ('D','F')),g)
def dirs():
    return sorted(p.relative_to(WORK).as_posix()for p in WORK.rglob('*')if p.is_dir()and not any(p.iterdir()))
def prove(confirm=False):
    require(load(REC/'ledger-final.json')['after']==sha(LEDGER),'tracker')
    roots_ok()
    p=REC/'work.json'
    for g in GUN:
        for n,h in load(record(g)/'move.json')['patch'].items():require(sha(actual(n))==h,n)
        require(load(record(g)/'eligible.json')['pre']==sha(record(g)/'Live.json'),g)
    empty=dirs()
    approved={'HG01/actions','HG01/actions2'}
    for suffix in ('Single','Dual/l','Dual/r'):approved.add('HG02/Sections01/PitViper2011SICompensator20261002/Integration20261003/Before/'+suffix)
    for stem in ('author1','author2','FormalTrial','After/draw'):
        for tail in ('ArtReviews/Weapons/RSH12ForegripDraw_20261222/R2','Work/RSH12ForegripDraw_20261222/R2/AuditFrames'):
            approved.add('HG06/'+stem+'/'+tail)
    require(set(empty)<=approved,empty)
    if confirm:
        items=load(p);require(set(table(WORK))==set(items),p)
        for n,z in items.items():same(WORK/n,z)
        require(empty==load(REC/'work-empty.json'),empty)
    else:
        items=sign(WORK)
        for n,z in items.items():
            guard(WORK/n)
            require(plain(WORK/n)and ident(WORK/n)['id']==z['id']and z['links']==1,n)
        dump(p,items);dump(REC/'work-empty.json',empty)
    print(len(items),sum(x['allocated']for x in items.values()),sha(p),len(empty),flush=True)
def finish():
    require(not WORK.exists(),WORK)
    t=load(REC/'work-released.json');s=load(REC/'work.json')
    require(t['Proof'].lower()==sha(REC/'work.json')and t['Files']==len(s)and t['Allocated']==sum(x['allocated']for x in s.values()),t)
    netD=netF=retired=0;cases={};replaced=0;streams=0
    for g in GUN:
        r=record(g);row=load(r/'completed.json');e=row['details'];d=load(r/'change-set.json')
        require(all(not actual(n).exists()for n in d['retired'])and e['pre']==e['post'],g)
        require(load(r/'ledger.json')['group']==g and not any(vault(g,k0).exists()for k0 in ('D','F')),g)
        for n,h in e['published'].items():require(sha(actual(n))==h,n)
        for prefix in ('','inputs-','master-'):receipt(g,prefix)
        cases[g]=row;retired+=e['prior'];streams+=row['streams']
        netD+=e['allocations'].get('DiskD',0)-e['newD']
        netF+=e['allocations'].get('DiskF',0)-e['newF']
        replaced+=sum(e['allocations'].values())-e['prior']
    netD-=sum(alloc(p)for p in files(HERE))+alloc(T/'Round19.md')
    transfer=sum(alloc(p)for g in GUN for p in files(saved(g)))+sum(alloc(p)for p in files(ARCH/BATCH))
    records=sum(alloc(p)for p in files(REC))
    data=dict(batch=BATCH,items=cases,oldFiles=sum(s['details']['files']for s in cases.values()),archiveF=transfer,netD=netD,prior=retired,replaced=replaced,
        streams=streams,ledger=sha(LEDGER),date=now(),temporary=t['Allocated'],basis='NTFS allocation, excluding shared index and ledger size differences. No transient space added to savings.')
    size=0
    for _ in range(6):
        data.update(evidenceF=records+size,netF=netF-transfer-records-size,netDF=netD+netF-transfer-records-size,withoutTransfer=netD+netF-records-size)
        buf=jsontext(data).encode()
        if ((len(buf)+4095)//4096)*4096==size:break
        size=((len(buf)+4095)//4096)*4096
    with (REC/'completed.json').open('xb')as f:f.write(buf)
    require(alloc(REC/'completed.json')==size,size)
    print(now(),{k:v for k,v in data.items()if isinstance(v,int)})
if __name__=='__main__':
    if sys.argv[1]=='finish':finish()
    else:prove(sys.argv[1]=='confirm')
