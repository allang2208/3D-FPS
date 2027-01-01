"""Per-batch publish and reversible isolation only. Does not remove files."""
from plan14 import *
from routes14 import check_after
from compare14 import signature
def receipt(prefix):
    p=OUT;z=NAS/GROUP
    v=load(p/(prefix+'verified.json'))
    require(v==load(z/(prefix+'verified.json')) and v['batch']==BATCH,prefix)
    require(Path(v['archive']).parent==z and Path(v['archive']).stat().st_size==v['stored'],prefix)
    name=prefix+'manifest.json'
    require(v['manifestSHA256']==sha(z/name)==sha(p/name),name)
    return load(p/name)
def close_file(p):
    require(plain(p)and p.is_file()and p.stat().st_nlink==1 and not streams(p) and not(p.stat().st_file_attributes&1),p)
    locked(p)
def changed():
    items={ROOT/p.relative_to(PLAN):p for p in files(PLAN)}
    require(set(items)=={CURRENT,INDEX,SRC/'README.md',POTION/'README.md',POTION/'author_left_hand.py',SUPPORT/'author_support.py',
        *[V4/k for k in ('author_index.py','build_index_animations.py','render_index.py','Inputs/selected_grasp.json','Inputs/extra_magazines.json','Inputs/native_arm_solver.py')]},'change set')
    return items
def retire_set():
    data=prior();roster=load(OUT/'historical.json')
    require(roster==load(HOME/'historical.json')and len(roster)==345,'roster')
    targets={ROOT/n for n in roster}
    for n,r in roster.items():require(data[ROOT/n]==r and Path(r['path'])==ROOT/n,n)
    known={D/n for n in scoped()}
    require({p for p in targets if p.suffix=='.blend'}==known,'blend count')
    require({p for p in targets if p.suffix=='.fbx'}=={p.with_suffix('.fbx') for p in known},'fbx count')
    recipes={D/LIB/'Recipes'/(n+'.rebuild')for n in scoped()}
    require({p for p in targets if p.suffix=='.rebuild'}==recipes,'recipe count')
    require(all(p.is_relative_to(SRC)and not p.is_relative_to(V4) or p in recipes for p in targets),'bounds')
    return targets
def seal():
    base=HOME/'Trial1';inputs=load(base/'manifest.json')
    require(inputs==load(PLAN/rel(CURRENT))and load(OUT/'Trial1.json')['counts']['changed']==0,base)
    mapping={}
    for n,r in inputs['files'].items():
        require(sha(base/n)==r['hash'],n)
        mapping[r['source']]=base/n
    for p,q in changed().items():
        if rel(p)in mapping:require(sha(q)==sha(mapping[rel(p)]),q)
        mapping[rel(p)]=q
    for row in load(PLAN/rel(INDEX))['sources'].values():
        p=D/row['recipe'];require(sha(p)==row['recipe_sha256'],p);mapping[rel(p)]=p
    # Keep retained importer templates, reference receipts, follow-up edit scripts and replay tools.
    for p in list(files(SRC))+list(files(TWIST))+list(files(SUPPORT))+list(files(CHARGE)):
        if p.is_relative_to(SRC)and not p.is_relative_to(V4)and p.name not in ('read_sources.py','import_animations.py'):continue
        if p.suffix in ('.py','.json','.md')and rel(p)not in mapping:mapping[rel(p)]=p
    for p in [*files(HERE),EIGHT/'r8.py',EIGHT/'scenes.py',EIGHT.parent/'rebuild.py',EIGHT.parent/'checkout.py',EIGHT.parent/'restore_collection.py',EIGHT.parent/'build_thumb.py',EIGHT.parent/'build_sources.py']:
        if p.suffix in ('.py','.ps1','.md'):mapping[rel(p)]=p
    for n in ('verified.json','inputs-verified.json','historical.json','Trial1.json','Trial1-reads.json','control.json','links-before.json'):
        mapping['Evidence/'+n]=OUT/n
    for p in base.glob('*.log'):mapping['Evidence/'+p.name]=p
    require(shutil.disk_usage(NAS.parent).free>sum(p.stat().st_size for p in mapping.values())+2**30,'capacity')
    archive(GROUP,'Master',mapping)
def verify(live=False):
    receipt('');receipt('inputs-');master=receipt('master-')
    saved=prior();retired=retire_set();patch=changed()
    print(now(),'checking original identities and hashes',len(saved),flush=True)
    for p,r in saved.items():
        if live and (p in retired or p in patch):continue
        require(plain(p) and all(r[k]==v for k,v in ident(p).items())and sha(p)==r['sha256'],('source drift',p))
    require(not any(x['stream']for m in ('manifest.json','inputs-manifest.json')for x in load(OUT/m).values()),'streams')
    for p,q in patch.items():
        require(sha(q)==master[rel(p)]['sha256'],q)
        if live:require(plain(p)and sha(p)==sha(q),p)
        elif p in saved:close_file(p)
        else:require(not p.exists()and p.resolve()==p,p)
    for suffix in ('Trial1.json','Trial1-reads.json','control.json','links-before.json','historical.json'):
        require(sha(OUT/suffix)==master['Evidence/'+suffix]['sha256'],suffix)
    for p in files(HERE):
        if p.suffix=='.py' and rel(p) in master:require(sha(p)==master[rel(p)]['sha256'],p)
    for root in [SRC,SUPPORT,CHARGE,TWIST,REPAIR,SVD,POTION,D/LIB/'Recipes'/NAME]:
        expected={p for p in saved if p.is_relative_to(root)}
        if live:expected=(expected-retired)|{p for p in patch if p.is_relative_to(root)}
        actual={p for p in files(root) if '__pycache__'not in p.parts and p.suffix!='.pyc'}
        require(actual==expected,('membership',root,list(actual^expected)[:6]))
    for p in retired:
        if live:require(not p.exists(),p)
        else:close_file(p)
    check_after()
    print(now(),'verified protected files',flush=True)
    return saved,retired,patch
def switch():
    require(not VAULT.exists() and VAULT.resolve()==VAULT and VAULT.is_relative_to(ROOT/'trash') and VAULT.drive==D.drive,VAULT)
    saved,retired,patch=verify()
    require(not (OUT/'switched.json').exists(),'already published')
    names=['A762','AKM','ThumbOppositionV2','FingerContactV3']
    folders=[SRC/n for n in names+['Diagnosis']]+[D/LIB/'Recipes'/NAME/n for n in names]
    def inspect(d):
        actual=set(files(d));require(actual=={p for p in retired if p.is_relative_to(d)} and actual,d)
        require({p for p in d.rglob('*')if p.is_dir()}=={a for p in actual for a in p.parents if a!=d and a.is_relative_to(d)},('unexpected folders',d))
        return actual
    grouped=set().union(*(inspect(d)for d in folders))
    singles=retired-grouped
    require(len(singles)==25 and all(p.parent==SRC for p in singles),singles)
    def fresh(p):
        close_file(p);r=saved[p]
        require(sha(p)==r['sha256']and all(r[k]==v for k,v in ident(p).items()),p)
    def backup(p):
        q=VAULT/rel(p)
        require(q.resolve()==q and q.is_relative_to(VAULT)and not q.exists(),q)
        q.parent.mkdir(exist_ok=True,parents=True)
        return q
    replace=k.ReplaceFileW
    replace.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p];replace.restype=ct.c_int
    rollback={};added={}
    with (OUT/'isolation.jsonl').open('x',encoding='utf8')as log:
        def record(p):
            dest=VAULT/rel(p);require(sha(dest)==saved[p]['sha256'],dest)
            rollback[str(p)]=str(dest)
            log.write(json.dumps(dict(original=str(p),held=str(dest),sha256=saved[p]['sha256']))+'\n');log.flush()
        for p,q in patch.items():
            if p in saved:continue
            savecopy(q,p,sha(q));added[str(p)]=sha(q)
        for p in sorted((p for p in patch if p in saved),key=lambda p:p==INDEX):
            q=patch[p];dest=backup(p)
            tmp=p.with_name(p.name+'.'+BATCH+'.candidate')
            savecopy(q,tmp,sha(q));fresh(p)
            if not replace(str(p),str(tmp),str(dest),0,None,None):raise ct.WinError(ct.get_last_error())
            record(p);require(sha(p)==sha(q),p)
        for d in folders:
            dest=backup(d);members=inspect(d)
            for p in members:fresh(p)
            require(plain(d)and d.is_relative_to(D)and d.drive==dest.drive and inspect(d)==members,d)
            d.rename(dest)
            require(set(files(dest))=={VAULT/rel(p)for p in members},d)
            for p in sorted(members):record(p)
        for p in sorted(singles):
            dest=backup(p);fresh(p);p.rename(dest);record(p)
    dump(OUT/'switched.json',dict(when=now(),rollback=rollback,added=added,published={str(p):sha(q)for p,q in patch.items()}))
    print(now(),'isolated',len(rollback),'new',len(added),flush=True)
if __name__=='__main__':{'seal':seal,'switch':switch}[sys.argv[1]]()
