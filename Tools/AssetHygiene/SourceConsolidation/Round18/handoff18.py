"""Archival preflight. Exact candidates only; a stale folder name or equal size is insufficient."""
from edition18 import *
from archive18 import archive
from patch18 import targets,inspect_patch,old_ob,OBS,IMP,REVIEW,STATION
def old(g):
    a=scope(g);items=set(map(Path,a['candidates']))
    limits={'AR03':25,'AR04':205,'AR05':37,'AR06':9,'AR07':5}
    require(len(items)==limits[g]and not items&set(map(Path,a['protected'])),g)
    if g=='AR05':items.update(old_ob().values())
    if g=='AR03':
        lower=P/'M4EnergyAccelerator_20261213/Source/EnergyFinish_R3'
        require(items=={lower/'M4_Energy_Finish_R3.blend',*(lower/'Textures_4K').rglob('*.png')}and (lower/'EA_R3_Construction.blend').exists(),g)
    if g=='AR04':
        roots={p for p in (P/'HK416HeavyHydraulic_20261214').glob('V*/BeforeV*')if p.is_dir()}
        require(len(roots)==11 and items=={p for d in roots for p in files(d)},(len(roots),len(items)))
    if g=='AR05':
        require(all(('BeforeSource'in p.parts and p.suffix in ('.h','.cpp','.ini'))or p in old_ob().values()for p in items),g)
    if g=='AR06':
        d=P/'M16DirectFit_20261220/Game_R3/Release/Source'
        require(items==set(files(d))and all((ROOT/'Source'/p.relative_to(d)).is_file()and sha(p)!=sha(ROOT/'Source'/p.relative_to(d)) for p in items),g)
    if g=='AR07':
        z=load(WORK/g/'handoffs.json')
        require(items=={Path(q['previous'])for q in z},g)
        for q in z:
            p=Path(q['previous']);r=Path(q['fromRelease'])
            require(p.parent.name=='Previous'and r not in items and sha(p)==sha(r)==q['sha256']and p.stat().st_size==q['bytes'],q)
    for other in GUN:
        if g!=other:require(not items&{Path(p)for p in scope(other)['protected']+scope(other)['candidates']},(g,other))
    for p in items:
        require(p.is_relative_to(P)and not p.is_relative_to(UE)and not p.is_relative_to(REC)and not p.is_relative_to(W),p)
    return items
def agent_reports(g):
    d=WORK/g
    result=set(p for p in d.iterdir()if p.is_file()and p.suffix in ('.json','.md'))
    chosen={'AR03':[], 'AR04':['Build03'], 'AR05':['Pass2','Parts1'], 'AR06':['Fit3','Legend1','Gyro1','Tracks1'], 'AR07':['Surface02','Geometry01','Contacts01','Contacts02']}
    for label in chosen[g]:
        result.update(p for p in (d/label).iterdir()if p.is_file()and p.suffix in ('.json','.log'))
    return result
def supplement(g):
    originals=receipt(g)
    inc,ignored=expand(g);z,extra=bindings(g)
    inc.update(extra);inc.update(old(g));inc.update(targets(g))
    inc.update(walk(HAND,ignored))
    inc.update([HAND.parent/'source_index.json',HAND.parent/'Results.json',C/'ColdSteelEnchantmentCombat.cpp',C/'FPSGunplayAnimInstance.cpp',SOURCE/'FPSGAMECharacterInitialization.cpp'])
    if g!='AR07':
        for n in ('SlapR3_20261229','DrumJoin_20261229'):
            inc.update(f for f in (SLAPR3/n).glob('*.json')if f.is_file())
        inc.update((ACCEPTED.parent.parent/'FinalSource/authored_126_npz').rglob('*.npz'))
    if g=='AR03':
        inc.update([TOOLS/'AssetPipeline/build_m4_folding_sights.py',D/'M4HK416Replica20260910/Reference/runtime_poses.json',D/'M4HK416Replica20260910/build_replica.py',D/'M4HK416Replica20260910/build_report.json'])
    if g=='AR04':
        for n,h in load(WORK/g/'Build03/deps.json').items():
            p=Path(n)
            if p.is_absolute()and allowed(p)and p.is_file():inc.add(p)
    if g=='AR07':
        inc.update(Path(x)for x in load(WORK/g/'more.json'))
        inc.update(Path(x['fromRelease'])for x in load(WORK/g/'handoffs.json'))
    if g=='AR06':inc.update(p for p in files(P/'M16DirectFit_20261220/Game_R3/Input'))
    for p in [*inc]:
        require(p.is_file()and plain(p)and (allowed(p)or p in set(map(Path,scope(g)['candidates']))),p)
    more={rel(p):p for p in inc if rel(p)not in originals}
    more['Evidence/ledger-at-entry.xlsx']=LEDGER
    print(g,len(more),sum(f.stat().st_size for f in more.values())//2**20,flush=True)
    if 'backup'in sys.argv:archive(g,'Inputs',more)
def retention(g):
    r=record(g);ref=base(g);guarded=old(g)
    for p in sorted(guarded|targets(g)):
        v=ref[rel(p)];guard(p)
        require(sha(p)==v['sha256']and all(v[key]==value for key,value in ident(p).items())and p==Path(v['path']),p)
    names={p.name.lower()for p in guarded};roots={p.parent for p in guarded}
    evidence=[];collision=[]
    for n,v in ref.items():
        if v['stream']or n.startswith('Evidence/'):continue
        p=Path(v['path'])
        if p.is_relative_to(UE)and p.suffix=='.uasset':
            raw=p.read_bytes().replace(b'\0',b'')
            for name in set(re.findall(rb'RelativeFilename"\s*:\s*"([^"]{1,480})"',raw)):
                text=name.decode('utf8',errors='replace').replace('\\','/')
                if not text:continue
                raw_path=Path(text)
                choices=[raw_path]if raw_path.is_absolute()else [parent/text for parent in ((ROOT/'Content'/p.relative_to(UE)).parent,p.parent,ROOT)]
                paths={Path(os.path.abspath(q))for q in choices}
                if paths&guarded:collision.append((p,text))
                evidence.append([n,text])
    require(not collision,collision[:3])
    return {rel(p):ref[rel(p)]['sha256']for p in sorted(guarded)},evidence
def prepared(g):
    ctrl=plan(g)/rel(edition(g))
    doc=load(ctrl)
    expected={rel(p)for p in targets(g)}|{rel(edition(g))}
    expected.update(n for n in doc['release']['sources']if actual(n).is_relative_to(fresh(g)))
    q=table(plan(g))
    require(set(q)==expected,(g,list(set(q)^expected)[:6]))
    return {n:sha(p)for n,p in q.items()}
def seal(g):
    b=work(g);r=record(g)
    require(not edition(g).exists()and not fresh(g).exists(),g)
    before=base(g);retire,links=retention(g)
    inspect_patch(g,False)
    ctrl=plan(g)/rel(edition(g));doc=load(ctrl)
    require(bindings(g)[0]==doc['records'],g)
    changed=prepared(g)
    require(not set(changed)&set(retire)and {n for n in changed if n in before}=={rel(p)for p in targets(g)},g)
    require(sign(b/'Trial')==load(b/'Trial-files.json'),'draft changed')
    cfg=doc['release']
    for val in [*cfg['rigs'].values(),*cfg['waves'].values(),*cfg['animations'].values()]:
        p=package(val['asset']);require(before[rel(p)]['sha256']==sha(p)==val['package_sha'],p)
    for n,h in doc['records']['assets'].items():require(before[n]['sha256']==h,n)
    version=dict(retired=retire,patch=changed,inputs=cfg['sources'])
    for n,data in [('change-set',version),('import-links',sorted(links)),('approved-scope',scope(g))]:
        f=r/(n+'.json')
        if not f.exists():dump(f,data)
        require(load(f)==data,n)
    mapping={n:plan(g)/n for n in changed}
    for n,h in cfg['sources'].items():
        if n not in mapping:
            p=actual(n)
            if not p.exists()and p.is_relative_to(fresh('AR03')):p=plan('AR03')/n
            mapping[n]=p
        require(sha(mapping[n])==h and n not in retire,n)
    for p in [T/'Round8/r8.py',T/'Round16/mesh16.py',T/'Round16/r16.py',T/'Round17/r17.py',T/'Round18.md',*HERE.glob('*.py'),*HERE.glob('*.ps1'),*walk(HERE/g,set())]:mapping[rel(p)]=p
    for p in agent_reports(g):mapping['Evidence/Authors/'+p.relative_to(WORK/g).as_posix()]=p
    for p in (b/'Trial.json',b/'Trial-files.json',b/'Trial/motion-reads.json',b/'Trial/models-reads.json',r/'change-set.json',r/'approved-scope.json',r/'import-links.json',r/'verified.json',r/'inputs-verified.json'):
        mapping['Evidence/'+p.name]=p
    for p in [*take(g).glob('*.json'),WORK/'Harvest/Seats/seats.json',WORK/(g+'_sources.log'),WORK/'joint_magazines.log']:
        mapping['Evidence/UE/'+p.name]=p
    print(now(),g,'release',len(mapping),len(links),'import strings',len(retire),'retire',flush=True)
    archive(g,'Master',mapping)
if __name__=='__main__':
    for g in sys.argv[2:]:
        if g in GUN:{'supplement':supplement,'seal':seal}[sys.argv[1]](g)
