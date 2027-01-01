"""Verify a single ledger row and switch it into reversible, same-volume isolation. Never delete."""
from evidence15 import *
def check(g,live):
    r=record(g);mf=snapshot(g);master=snapshot(g,'master-');action=patch(g)
    new=action['patch'];old=action['historical'];st=plan(g);vault=TRASH/g
    require(set(new).isdisjoint(old)and len(old)==(22 if g=='B-03'else 29),g)
    require(set(p for p in targets(g))=={ROOT/key for key in old if key.endswith('.blend')},'approval set')
    require(set(new)=={rel(p)for p in ([profile(g),index(g),A/'README.md',A/'build_return.py',A/'preserve_polish.py'] if g=='B-03'else [index(g),profile(g),N/'README.md',N/'Inputs/skin_stations.json',N/'author_natural.py',N/'inspect_contact.py',COMMON/'README.md',COMMON/'rifle_arm_support.py',*READERS])},'patch scope')
    for t in ('Trial.json','Trial-reads.json','Trial-set.json','plan.json'):
        require(sha(r/t)==master['Evidence/'+t]['sha256'],t)
    require(sha(WORK/g/'Trial/worker.py')==master[rel(HERE/'worker.py')]['sha256'],'trial worker')
    if g=='B-07':
        # The only post-seal edit was to the AKM-only downstream adapter.
        for script in (WORK/g/'Trial/worker.py',HERE/'worker.py'):
            b=script.read_bytes().split(b"if doc['id']=='B-03':\n",1)
            require(len(b)==2 and b'\nelse:\n    n=src/'in b[1],script)
            current=b[0]+b[1].split(b'\nelse:\n    n=src/')[1]
            if script==HERE/'worker.py':require(first==current,'M4 writer drift')
            else:first=current
    else:require(sha(HERE/'worker.py')==master[rel(HERE/'worker.py')]['sha256'],g)
    for p in (HERE/'export_current.py',HERE/'r15.py',HERE/'evidence15.py',T/'Round8/r8.py',T/'Round8/scenes.py',T/'Round14/fbx14.py',T/'rebuild.py'):
        require(sha(p)==master[rel(p)]['sha256'],p)
    for n,h in new.items():
        p=ROOT/n
        require(p.is_relative_to(D)and sha(st/n)==h==master[n]['sha256'],n)
        if live:require(plain(p)and sha(p)==h,n)
        elif n not in mf:require(not p.exists()and p.resolve()==p,p)
        else:guard(p)
    for n,h in old.items():
        p=ROOT/n
        require(p.is_relative_to(D)and h==mf[n]['sha256']and Path(mf[n]['path'])==p,n)
        if live:require(not p.exists(),p)
        else:guard(p)
    if not live:require(set(candidates(g))=={ROOT/k0 for k0 in old}and not vault.exists()and vault.resolve()==vault,g)
    def roster():
        expected={Path(v['path'])for v in mf.values()if any(Path(v['path']).is_relative_to(k0)for k0 in roots(g))}
        if live:
            expected-={ROOT/n for n in old}
            expected|={ROOT/n for n in new if any((ROOT/n).is_relative_to(root)for root in roots(g))}
        actual=set()
        for root in roots(g):
            if live and root==K:require(not K.exists(),K);continue
            for p in root.iterdir():
                if p.name in ('ImportHost','__pycache__')or p.suffix=='.pyc':continue
                for q in files(p):
                    if '__pycache__'not in q.parts and q.suffix!='.pyc':actual.add(q)
        require(expected==actual,('membership',list(expected^actual)[:3]))
        if g=='B-07':
            if live:require(set(files(COMMON))=={COMMON/'README.md',COMMON/'rifle_arm_support.py'},COMMON)
            else:require(not COMMON.exists(),COMMON)
    roster()
    print(now(),g,'checking',len(mf),'saved originals and dependencies',flush=True)
    watched={}
    for n,row in mf.items():
        p=Path(row['path'])
        if live and (n in old or n in new):continue
        if p==LEDGER:
            # The workbook is a shared progress log, protected by a separate update and lock check.
            require(plain(p)and p.is_file(),p);continue
        require(plain(p)and all(row[k]==v for k,v in ident(p).items())and sha(p)==row['sha256'],('concurrent edit',p))
        if n not in old and n not in new:watched[str(p)]=row['sha256']
    refs=donor_files()
    require(all(str(p)in watched for p in refs),'unexpected donor')
    packages=photos(g)
    require({p for p in packages}=={Path(v['path'])for v in mf.values()if Path(v['path']).is_relative_to(UE)},'weapon package set')
    snap=load(st/rel(index(g)))
    for n,v in snap['sources'].items():
        require((D/n).is_file()and (D/v['recipe']).is_file(),n)
    for n,s in load(st/rel(profile(g)))['files'].items():
        src=s['source']
        require(src not in old and (new[src]if src in new else mf[src]['sha256'])==s['sha']==master[src]['sha256'],src)
    if g=='B-03':
        keep,=targets('P-03')
        require(keep.relative_to(D).as_posix()in snap['primary']and str(keep)in watched and str(keep.with_suffix('.fbx'))in watched,keep)
    else:
        require(new[rel(COMMON/'rifle_arm_support.py')]==mf[rel(K/'arm_support.py')]['sha256'],'solver')
        for p in READERS:
            v=(st/rel(p)).read_bytes().replace(COMMON.name.encode(),K.name.encode()).replace(b'from rifle_arm_support import ',b'from arm_support import ')
            require(digest(v)==mf[rel(p)]['sha256'],p)
    roster()
    print(now(),'protected',len(watched),len(packages),'packages',flush=True)
    return mf,old,new,watched
def switch(g):
    mf,old,new,_=check(g,False)
    r=record(g);vault=TRASH/g;st=plan(g)
    require(vault.drive==D.drive and vault.is_relative_to(ROOT/'trash')and not vault.exists(),g)
    replace=k.ReplaceFileW;replace.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p];replace.restype=ct.c_int
    def fresh(p):
        guard(p);s=mf[rel(p)]
        require(sha(p)==s['sha256']and all(s[k]==v for k,v in ident(p).items()),p)
    def reserve(p):
        q=vault/rel(p)
        require(q.resolve()==q and q.is_relative_to(vault) and not q.exists(),q)
        q.parent.mkdir(parents=True,exist_ok=True)
        return q
    groups=[K,D/LIB/'Recipes'/K.name]if g=='B-07'else [A/'Baked/angled',D/LIB/'Recipes'/A.name/'Baked/angled']
    members={}
    def strict(d):
        items={ROOT/n for n in old if (ROOT/n).is_relative_to(d)}
        require(plain(d)and d.is_relative_to(D)and d.resolve()==d and items==set(files(d))and items,d)
        require({q for q in d.rglob('*')if q.is_dir()}=={k0 for p in items for k0 in p.parents if k0!=d and k0.is_relative_to(d)},d)
        return items
    for d in groups:members[d]=strict(d)
    single={ROOT/n for n in old}-set.union(*members.values())
    if g=='B-07':require(not single,g)
    else:require(len(single)==9 and all(p.parent.name=='prism'for p in single),single)
    rollback={}
    with (r/'isolation.jsonl').open('x',encoding='utf8')as log:
        def add(p):
            n=rel(p);held=vault/n
            require(sha(held)==mf[n]['sha256'],p)
            rollback[n]=str(held)
            log.write(json.dumps(dict(original=str(p),backup=str(held),sha=mf[n]['sha256']))+'\n');log.flush()
        for n,h in new.items():
            if n not in mf:savecopy(st/n,ROOT/n,h)
        for n in sorted(set(new)&set(mf),key=lambda n:n==rel(index(g))):
            p=ROOT/n;q=reserve(p);tmp=p.with_name(p.name+'.'+BATCH+'.candidate')
            savecopy(st/n,tmp,new[n]);fresh(p)
            if not replace(str(p),str(tmp),str(q),0,None,None):raise ct.WinError(ct.get_last_error())
            require(sha(p)==new[n],p);add(p)
        for d,items in members.items():
            q=reserve(d)
            for p in items:fresh(p)
            require(items==strict(d)and q.resolve()==q and q.drive==d.drive,d)
            d.rename(q)
            for p in sorted(items):add(p)
        for p in sorted(single):
            q=reserve(p);fresh(p);p.rename(q);add(p)
    dump(r/'move.json',dict(time=now(),rollback=rollback,published={str(ROOT/n):h for n,h in new.items()}))
    print(now(),g,len(rollback),'isolated',flush=True)
if __name__=='__main__':switch(sys.argv[1])
