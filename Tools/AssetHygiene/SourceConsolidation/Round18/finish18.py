"""Only inventory the disjoint Work checkout. Manual release is a separate step."""
from close18 import *
folders={'AR03':'Energy Factory Frost FrostMesh Links Repeat Sight',
'AR04':'Build01 Build02 Build03 Live04',
'AR05':'Live05 Parts1 Pass1 Pass2 SeatsLive05',
'AR06':'Fit1 Fit2 Fit3 Gyro1 Legend1 Tracks1 LiveFit LiveGyro LiveLegend LiveTracks',
'AR07':'Contacts01 Contacts02 Geometry01 LiveContacts01 LiveContacts02 LiveGeometry LiveSurface Surface01 Surface02'}
def roots_ok():
    require(plain(WORK)and WORK==ROOT/'Work'/'RifleCloseout-20261231-2245','work location')
    require({p.name for p in WORK.iterdir()}=={*GUN,'Harvest','Central','joint_magazines.log',*(g+'_sources.log'for g in GUN)},'foreign checkout')
    require({q.name for q in (WORK/'Central').iterdir()}==set(GUN),'unexpected staging')
    require({q.name for q in (WORK/'Harvest').iterdir()}==set(GUN)|{'Seats'},'unexpected export')
    for g in GUN:
        b=work(g);a=WORK/g;cap=take(g)
        require({q.name for q in a.iterdir()if q.is_dir()}==set(folders[g].split()),g)
        for p in a.iterdir():
            if p==WORK/'AR07/tangents.py':
                require(code(p).strip()==code(HERE/'AR07/tangents.py').replace("Path(__file__).resolve().parents[5]/'Work/"+BATCH+"/AR07'","Path(__file__).parent").strip(),p)
            elif p.is_file():require(sha(p)==sha(record(g)/'Authors'/p.name),p)
        for p in files(a):
            require(p.suffix in ('.json','.md','.log','.txt','.inl','.py','.fbx','.bin','.png','.jpg','.TGA','.blend','.drop','.raw','.src','.shift','.npz','.npy','.nbc','.nbi','.xyz','.ush'),p)
        require({p.name for p in b.iterdir()}=={'Stage','Trial','Live','Trial.json','Trial-files.json','Live.json','Live-files.json'},b)
        require(prepared(g)==load(record(g)/'move.json')['patch'],g)
        for label in ('Trial','Live'):
            require(set(table(b/label))==set(load(record(g)/(label+'-files.json'))),g)
            for n in (label+'.json',label+'-files.json'):require(sha(b/n)==sha(record(g)/n),n)
        want={'models.json','motion.json','sounds.json'}
        for n in tuple(want):
            data=load(cap/n)
            for t in data.values():want.add(t['file']);require(sha(cap/t['file'])==t['sha'],n)
        require(set(table(cap))==want,g)
        master=receipt(g,'master-')
        for p in [WORK/(g+'_sources.log'),WORK/'joint_magazines.log',*(cap.glob('*.json'))]:
            require(master['Evidence/UE/'+p.name]['sha256']==sha(p),p)
        require(not any(vault(g,d).exists()for d in ('D','F')),g)
    q=WORK/'Harvest/Seats';used={'seats.json'}
    for shots in load(q/'seats.json').values():
        for t in shots.values():used.add(t['file']);require(sha(q/t['file'])==t['sha'],t['file'])
    require(set(table(q))==used,q)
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
    require(set(empty)<={'AR03/Frost/Bake','AR03/Frost/Exports','AR03/FrostMesh/Bake','AR03/Repeat/FrostMesh/Bake','AR06/Fit1/M16DirectFit_20261220/Game_R3/Source','AR06/Fit1/Work/M16DirectFit_20261220'},empty)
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
    netD-=sum(alloc(p)for p in files(HERE))+alloc(T/'Round18.md')
    transfer=sum(alloc(p)for g in GUN for p in files(saved(g)))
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
