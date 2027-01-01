"""Manual, bounded per-project switch. No deletion. Rebuild from the active profile after quarantine."""
from build13 import *
def binroot(g):
    return (F.parents[1] if base(g)==F else ROOT)/'trash'/BATCH/g
def first(g):
    f=REC/g/'Builds/first.txt'
    return f.read_text()if f.exists()else 'Trial'
def receipt(g,prefix):
    p=REC/g;z=NAS/g
    v=load(p/(prefix+'verified.json'))
    require(v==load(z/(prefix+'verified.json')) and v['batch']==BATCH,g)
    require(Path(v['archive']).parent==z and Path(v['archive']).stat().st_size==v['stored'],g)
    x=prefix+'manifest.json'
    require(v['manifestSHA256']==sha(z/x)==sha(p/x),x)
    return load(p/x)
def close_file(p):
    require(plain(p)and p.is_file()and p.stat().st_nlink==1 and not streams(p) and not(p.stat().st_file_attributes&1),p)
    locked(p)
def verify(g,live=False):
    data=records(g);roster=load(REC/g/'roster.json')
    old=roster['files'];prior=roster['prior']
    require(set(str(base(g)/k)for k in scope(g)).issubset(old),g)
    original=receipt(g,'');support=receipt(g,'inputs-')
    expect={k for k,v in original.items()if not v['stream'] and not(live and v['path']in old)}
    require(set(primary(g))==expect,('new primary files',g))
    for key,row in list(original.items())+list(support.items()):
        p=Path(row['path'])
        if row['stream']:
            require(sha(Path(str(p)+row['stream']))==row['sha256'],key);continue
        if live and (str(p)in old or str(p)in prior):continue
        require(plain(p)and all(row[k]==v for k,v in ident(p).items())and sha(p)==row['sha256'],('source drift',p))
    if not live:
        require(targets(g)==old,g)
        if prior:require(index_update(g)==load(section(g)/'index.json'),g)
        require(not profile(g).exists() and not binroot(g).exists(),g)
        for p in list(old)+list(prior):close_file(Path(p))
    else:
        require(sha(profile(g))==sha(section(g)/'edition.json'),g)
        if prior:require(sha(idx(g))==sha(section(g)/'index.json'),g)
        for k in old:require(not Path(k).exists(),k)
    require(all(v['origin'] and str(origin(v['origin']))not in old for v in load(section(g)/'edition.json')['sources'].values()),g)
    return data,roster
def seal(g):
    review=REC/g/'Builds';trial=first(g);w=WORK/g/trial
    passed=load(review/(trial+'.json'))
    require(passed==result(g,load(w/'edition.json'),w),g)
    mapping={'edition.json':w/'edition.json'}
    for n,r in load(w/'edition.json')['sources'].items():
        require(sha(w/n)==r['hash'],n);mapping[n]=w/n
    for n in ('produce.py','local_blender.py'):
        p=w/n
        if p.exists():mapping[n]=p
    for n in ('roster.json','verified.json','inputs-verified.json'):
        mapping['Evidence/'+n]=REC/g/n
    for n in (trial+'.json',trial+'-files.json',trial+'.log'):mapping['Evidence/'+n]=review/n
    if (section(g)/'index.json').exists():mapping['CurrentIndex/'+idx(g).name]=section(g)/'index.json'
    for p in (HERE/'export_current.py',HERE/'build13.py',HERE/'plan13.py',HERE/'inputs13.py',HERE/'r13.py',EIGHT/'r8.py',EIGHT/'scenes.py',EIGHT.parent/'rebuild.py'):
        mapping[p.relative_to(ROOT).as_posix()]=p
    archive(g,'Master',mapping)
def switch(g):
    p=REC/g
    master=receipt(g,'master-')
    data,roster=verify(g)
    require(sha(section(g)/'edition.json')==master['edition.json']['sha256'],g)
    before=dict(roster['files']);oldindex=roster['prior']
    root=binroot(g)
    require(root.resolve()==root and not root.exists() and base(g).drive==root.drive,g)
    if oldindex:require(sha(section(g)/'index.json')==master['CurrentIndex/'+idx(g).name]['sha256'],g)
    for name,hash0 in {**before,**oldindex}.items():
        loc=Path(name);require(loc.is_relative_to(base(g)) and loc.resolve()==loc and sha(loc)==hash0 and hash0==data[name]['sha256'],loc)
        close_file(loc)
    proof=load(p/'Builds'/(first(g)+'.json'))
    require(proof and not (p/'switched.json').exists(),g)
    rollback={}
    new=profile(g)
    savecopy(section(g)/'edition.json',new,master['edition.json']['sha256'])
    if oldindex:
        current=idx(g)
        temp=current.with_name(current.name+'.'+BATCH+'.candidate')
        fallback=root/current.relative_to(base(g));fallback.parent.mkdir(exist_ok=True,parents=True)
        savecopy(section(g)/'index.json',temp,master['CurrentIndex/'+idx(g).name]['sha256'])
        replace=k.ReplaceFileW
        replace.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p]
        replace.restype=ct.c_int
        close_file(current);require(sha(current)==oldindex[str(current)] and not fallback.exists(),current)
        if not replace(str(current),str(temp),str(fallback),0,None,None):raise ct.WinError(ct.get_last_error())
        require(sha(fallback)==oldindex[str(current)]and sha(current)==sha(section(g)/'index.json'),g)
        rollback[str(current)]=str(fallback)
    with (p/'isolation.jsonl').open('x',encoding='utf8') as log:
        for name,h in sorted(before.items()):
            src=Path(name);dest=root/src.relative_to(base(g))
            require(dest.resolve()==dest and not dest.exists(),dest)
            dest.parent.mkdir(exist_ok=True,parents=True)
            close_file(src)
            require(sha(src)==h and all(data[name][q]==v for q,v in ident(src).items()),src)
            src.rename(dest)
            require(sha(dest)==h and dest.stat().st_nlink==1,dest)
            log.write(json.dumps(dict(original=name,held=str(dest),sha256=h))+'\n');log.flush()
            rollback[name]=str(dest)
    dump(p/'switched.json',dict(when=now(),rollback=rollback,profile=str(new),sha=sha(new)))
    print(now(),g,'isolated',len(before),'protected indexes',len(oldindex),flush=True)
if __name__=='__main__':
    for g in sys.argv[2:]:
        require(g in FAMILIES,g)
        {'seal':seal,'switch':switch}[sys.argv[1]](g)
