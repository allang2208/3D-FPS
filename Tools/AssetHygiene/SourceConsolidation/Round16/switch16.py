"""Verify the complete back-up before switching. Isolation only; no removal."""
from current16 import *
before=lambda g:WORK/g/'Replaced'
def changes(g):
    st=plan(g);q=table(st)
    want=({rel(p)for p in (RAIL,R25/'README.md',R25/'rail_face_order.json',profile(g))}if g=='C-06'else
          {rel(p)for p in (SP/'README.md',SP/'import_sprint_only.py',profile(g))})
    additions={'Exterior.fbx','OpticClear.fbx','seals.json','release.json'}if g=='C-06'else {'prism_channels.npz','profile_channels.json','reference.json','release.json'}
    want.update(rel(revised(g)/n)for n in additions)
    require(set(q)==want,set(q)^want)
    return {n:sha(p)for n,p in q.items()}
def pack(g):
    st=plan(g);doc=changes(g);r=record(g);sample=WORK/g/'Trial';layer=WORK/g/'DraftLayer'
    main=load(sample/'inputs.json');release=load(layer/'assets.json')
    require(main==load(st/rel(profile(g)))and main['id']==release['id']==g,'scope')
    mf=baseline(g)
    mapping={n:st/n for n in doc}
    for n,v in main['files'].items():
        p=sample/n
        require(sha(p)==v['sha'],n)
        if v['source']in mapping:require(sha(mapping[v['source']])==v['sha'],n)
        else:mapping[v['source']]=p
    for n,h in release['assets'].items():
        f=layer/n
        require(sha(f)==h,n)
        if n in mapping:require(sha(mapping[n])==h,n)
        else:mapping[n]=f
    for n in ('index','donors'):
        if n not in main:continue
        name=main[n];idx=actual(name);mapping[name]=idx
        base=F if g=='C-06'else D
        for k0,row in load(idx)['sources'].items():
            if rel(base/k0)not in mapping:continue
            p=base/row['recipe'];require(sha(p)==row['recipe_sha256'],p)
            mapping[rel(p)]=p
    tools=[T/'Round8/r8.py',T/'Round8/scenes.py',T/'Round14/fbx14.py',T/'rebuild.py',T/'checkout.py',T/'restore_collection.py']
    tools += [HERE/n for n in ('r16.py','export_current.py','current16.py','layers16.py','release_layer.py','produce16.py','stage16.py','support16.py','mesh16.py','compare16.py','capture_ue.py')]
    if g=='C-06':tools.extend([R25/'bake_and_export_ember_v4.py',R25/'import_akm_tactical_and_reargrip_ue.py',U/LG/'import_legendary_irons_ue5.py'])
    else:tools.extend([M/'install_m16.py',TOOLS/MW/'GameR1/publish.py',C/'WeaponGripProfile.cpp',C/'WeaponGripProfile.h',SP/'import-receipt.json'])
    tools.extend([HERE/'read_seals_ue.py',HERE/'check_profiles_ue.py',T/'Round16.md'])
    for p in tools:mapping[rel(p)]=p
    if g=='C-07':
        for n in ('profiles.json','mw19.json'):
            mapping['Evidence/UE/'+n]=WORK/'Capture'/n
        mapping['Evidence/UE/DraftLayer-profiles.json']=WORK/'DraftLayer-profiles.json'
        mapping['Evidence/UE/current_after_queue.log']=WORK/'current_after_queue.log'
    else:
        mapping['Evidence/UE/seal_sockets.log']=WORK/'seal_sockets.log'
    for n in ('Trial.json','Trial-reads.json','Trial-files.json','active-sources.json','DraftLayer.json','DraftLayer-files.json','DraftLayer-reads.json','verified.json','inputs-verified.json'):
        mapping['Evidence/'+n]=r/n
    for f in [sample/'production.log',layer/'layer.log']:mapping['Evidence/'+f.name]=f
    require(not any(actual(n).is_relative_to(root(g))for n in mapping),g)
    dump(r/'change-set.json',dict(old={rel(p):v['当前SHA256']for p,v in targets(g).items()},patch=doc))
    mapping['Evidence/change-set.json']=r/'change-set.json'
    archive(g,'Master',mapping)
def check(g,live):
    r=record(g);master=receipt(g,'master-');orig=baseline(g);change=load(r/'change-set.json')
    stamp=changes(g);old=change['old']
    require(stamp==change['patch']and {actual(n)for n in old}==set(targets(g))and len(old)==(2 if g=='C-06'else 23),g)
    for n,h in old.items():require(orig[n]['sha256']==h,n)
    for n,v in master.items():
        if n.startswith('Evidence/') and n.count('/')==1 and n.endswith('.json'):require(sha(r/n.split('/')[1])==v['sha256'],n)
        if n.startswith(rel(T)+'/'):require(sha(actual(n))==v['sha256'],n)
    require((WORK/g/'Trial/produce16.py').read_bytes()==(HERE/'produce16.py').read_bytes(),'worker')
    for n,h in stamp.items():
        p=actual(n);require(h==master[n]['sha256'],n)
        if live:require(plain(p)and sha(p)==h,p)
        elif n in orig:guard(p)
        else:require(not p.exists()and p.resolve()==p,p)
    if live:require(not root(g).exists(),root(g))
    else:
        require(not vault(g).exists()and vault(g).resolve()==vault(g) and root(g).drive==vault(g).drive and not before(g).exists(),vault(g))
        require(not revised(g).exists(),revised(g))
        require(set(files(root(g)))==set(targets(g)),root(g))
        for p in targets(g):guard(p)
    for d in roots(g):
        expected={Path(rw['path'])for rw in orig.values()if not rw['stream']and Path(rw['path']).is_relative_to(d)}
        if live:
            expected-={actual(n)for n in old}
            expected.update(actual(n)for n in stamp if actual(n).is_relative_to(d))
        present={p for p in files(d)if '__pycache__'not in p.parts and p.suffix!='.pyc'}
        require(present==expected,('scope drift',d,list(expected^present)[:3]))
    print(now(),g,'checking physical inventory',len(orig),flush=True)
    protected={}
    for n,row in orig.items():
        p=Path(row['path'])
        if p==LEDGER:continue
        if live and (n in old or n in stamp):continue
        if row['stream']:
            require(sha(Path(str(p)+row['stream']))==row['sha256'],p);continue
        require(plain(p)and all(row[k0]==v for k0,v in ident(p).items())and sha(p)==row['sha256'],('drift',p))
        if n not in old and n not in stamp:protected[str(p)]=row['sha256']
    for st in [load(plan(g)/rel(profile(g)))['files'],load(plan(g)/rel(revised(g)/'release.json'))['assets']]:
        for n,x in st.items():
            src,h=(x['source'],x['sha'])if isinstance(x,dict)else(n,x)
            require(src not in old and master[src]['sha256']==h==(stamp[src]if src in stamp else orig[src]['sha256']),n)
    return orig,old,stamp,protected
def isolate(g):
    orig,old,stamp,protected=check(g,False);r=record(g)
    st=plan(g);v=vault(g);d=root(g);back=before(g)
    replace=k.ReplaceFileW
    replace.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p];replace.restype=ct.c_int
    def fresh(p):
        row=orig[rel(p)];guard(p)
        require(sha(p)==row['sha256'] and all(row[k0]==x for k0,x in ident(p).items()),p)
    prior={}
    with (r/'switch.jsonl').open('x',encoding='utf8')as log:
        def mark(item):
            log.write(json.dumps(item)+'\n');log.flush()
        for n,h in sorted(stamp.items(),key=lambda pair:pair[0]==rel(profile(g))):
            p=actual(n)
            require(p.resolve()==p and (p.is_relative_to(D)or p.is_relative_to(TOOLS)or p.is_relative_to(revised(g))),p)
            if n in orig:
                backup=back/n;backup.parent.mkdir(exist_ok=True,parents=True)
                require(not backup.exists()and backup.resolve()==backup and backup.drive==p.drive==ROOT.drive,backup)
                tmp=p.with_name(p.name+'.'+BATCH+'.candidate')
                savecopy(st/n,tmp,h);fresh(p)
                if not replace(str(p),str(tmp),str(backup),0,None,None):raise ct.WinError(ct.get_last_error())
                require(sha(backup)==orig[n]['sha256']and sha(p)==h,n);prior[n]=str(backup)
            else:savecopy(st/n,p,h)
            mark(dict(live=str(p),hash=h,replaced=prior.get(n)))
        require(set(files(d))==set(targets(g))and d.resolve()==d and d.is_relative_to(F if g=='C-06'else D),d)
        require({p for p in d.rglob('*')if p.is_dir()}=={q for p in targets(g)for q in p.parents if q!=d and q.is_relative_to(d)},'unexpected folder')
        v.parent.mkdir(exist_ok=True,parents=True)
        for p in targets(g):fresh(p)
        require(v.resolve()==v and not v.exists()and d.drive==v.drive and set(files(d))==set(targets(g)),v)
        d.rename(v);mark(dict(source=str(d),held=str(v)))
    require(set(table(v))=={p.relative_to(d).as_posix()for p in targets(g)},v)
    dump(r/'move.json',dict(batch=BATCH,prior=prior,archived=str(v),published={str(actual(n)):h for n,h in stamp.items()},time=now()))
    print(now(),g,'snapshots isolated',len(old),'prior docs and scripts',len(prior),flush=True)
if __name__=='__main__':{'seal':pack,'switch':isolate}[sys.argv[2]](sys.argv[1])
