"""Switch one pistol only. Same-volume quarantine is reversible. This tool does not delete."""
from handoff19 import *
def same(p,v):
    guard(p)
    require(all(v[key]==value for key,value in ident(p).items())and sha(p)==v['sha256'],p)
def verify(g,live):
    b=base(g);r=record(g);master=receipt(g,'master-')
    change=load(r/'change-set.json');retired=change['retired'];patch=change['patch']
    require(patch==prepared(g) and scope(g)==load(r/'approved-scope.json'),'review drift')
    require(not set(retired)&set(patch)and not set(retired)&set(change['inputs']),g)
    require(set(patch)&set(b)=={rel(p)for p in targets(g)},'overwrites')
    for n,v in master.items():
        if n.startswith('Evidence/'):
            if n in ('Evidence/change-set.json','Evidence/import-links.json','Evidence/approved-scope.json'):require(sha(r/Path(n).name)==v['sha256'],n)
            continue
        if n in patch:require(patch[n]==v['sha256'],n)
        else:require(sha(actual(n))==v['sha256'],n)
    for n,h in change['inputs'].items():
        p=actual(n)
        require(master[n]['sha256']==h and (h==patch[n]if n in patch else sha(p)==h),n)
    if live:
        require(all(not actual(n).exists()for n in retired),'old item resurfaced')
        require(set(files(fresh(g)))=={actual(n)for n in patch if actual(n).is_relative_to(fresh(g))},g)
        for n,h in patch.items():require(plain(actual(n))and sha(actual(n))==h,n)
    else:
        require(old(g)=={actual(n)for n in retired},'target drift')
        for p in [fresh(g),edition(g),vault(g,'D'),vault(g,'F')]:require(not p.exists()and p.resolve()==p,p)
        for n in patch:
            p=actual(n)
            if n in b:same(p,b[n])
            else:require(p.resolve()==p and not p.exists(),p)
    inspect(g,live)
    print(now(),g,'read current commitments',len(b),'live',live,flush=True)
    pins={}
    for n,v in b.items():
        if n.startswith('Evidence/'):continue
        p=Path(v['path'])
        if v['stream']:
            require(sha(Path(v['path']+v['stream']))==v['sha256'],p);continue
        if g=='HG06'and p==HERE/'HG06/rebuild.py':
            require(sha(p)==master[n]['sha256'],p);pins[n]=sha(p);continue
        if n in retired or n in patch:
            if not live:same(p,v)
            continue
        require(p==actual(n)and plain(p)and all(v[k0]==x for k0,x in ident(p).items())and sha(p)==v['sha256'],('changed',n))
        pins[n]=v['sha256']
    idx=load(edition(g)if live else plan(g)/rel(edition(g)))
    require(bindings(g)[0]==idx['records'],g)
    for n,h in change['inputs'].items():
        if n not in patch:pins[n]=h
    return b,retired,patch,pins
def isolate(g):
    b,retired,patch,pins=verify(g,False)
    r=record(g);held={};st=plan(g)
    replace=k.ReplaceFileW
    replace.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p];replace.restype=ct.c_int
    def reserve(n):
        p=actual(n);v=vault(g,p.drive[0]);q=v/n
        require(q.resolve()==q and q.is_relative_to(v)and plain(p)and p.drive==v.drive and not q.exists(),q)
        q.parent.mkdir(exist_ok=True,parents=True)
        require(plain(q.parent),q)
        held[n]=str(q);return q
    with (r/'changes.jsonl').open('x',encoding='utf8')as out:
        def write(v):out.write(json.dumps(v)+'\n');out.flush()
        for n,h in sorted(patch.items(),key=lambda pair:(pair[0]==rel(edition(g)),pair[0]in b)):
            p=actual(n);require(p.resolve()==p and (p==edition(g)or p.is_relative_to(fresh(g))or p in targets(g)),p)
            if n in b:
                q=reserve(n);tmp=p.with_name(p.name+'.'+BATCH+'.candidate')
                savecopy(st/n,tmp,h);same(p,b[n])
                if not replace(str(p),str(tmp),str(q),0,None,None):raise ct.WinError(ct.get_last_error())
                require(sha(q)==b[n]['sha256']and sha(p)==h,n)
            else:savecopy(st/n,p,h)
            write(dict(path=n,live=h,prior=held.get(n)))
        for n,h in sorted(retired.items()):
            p=actual(n)
            require((p.is_relative_to(P)or p.is_relative_to(D)or(g=='HG01'and p==STEP3C))and not p.is_relative_to(UE)and h==b[n]['sha256'],p)
            q=reserve(n);same(p,b[n]);p.rename(q);same(q,b[n]);write(dict(retired=n,held=str(q),hash=h))
    require(set(held)==set(retired)|(set(patch)&set(b)),g)
    dump(r/'move.json',dict(held=held,patch=patch,retired=retired,batch=BATCH,at=now()))
    dump(r/'pinned.json',pins)
    print(now(),g,len(patch),'published',len(retired),'isolated',flush=True)
if __name__=='__main__':isolate(sys.argv[1])
