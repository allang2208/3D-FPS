"""Seal the per-rifle release and move a reviewed set to same-volume quarantine. No removal."""
from bridge17 import *
from build17 import sign
from support17 import visual
from current762 import INDEX,REF
from materials762 import IMP,MAP
from fittings17 import GRIP,POLISH,specs
def changes(g):
    st=plan(g);meta=load(st/rel(edition(g)))
    require(meta['batch']==BATCH and meta['gun']==g,g)
    deps={v['source']:v['sha']for v in meta['authoring']['files'].values()}
    deps.update({v['source']:v['sha']for v in meta['fittings']['files'].values()})
    deps.update(meta['fittings']['refs'])
    deps.update(meta['stock']);deps.update(meta['release']['sources'])
    allowed={rel(edition(g))}
    if g=='A762':
        allowed.update({rel(INDEX),rel(REF),rel(IMP),rel(MAP)})
        require(meta['mounts']=={rel(p):sha(st/rel(p))for p in (IMP,MAP)},g)
        deps.update({v['source']:v['sha']for v in meta['rig_reference']['files'].values()})
        deps.update(meta['parts']['inputs'])
        deps.update({v['source']:v['sha']for v in meta['parts_exports'].values()})
        deps.update(meta['hands'])
    for n,h in meta['release']['sources'].items():
        if actual(n).is_relative_to(fresh(g)):
            require(Path(n).suffix in ('.fbx','.npz','.wav')and sha(st/n)==h,n);allowed.add(n)
    if g=='AKM':allowed.update(rel(p)for p in [MAKER,MOD,L/'stock_uv.npz',LANCE_IDX,GRIP/'README.md',POLISH/'README.md'])
    got=table(st);require(set(got)==allowed,(set(got)^allowed))
    return {n:sha(p)for n,p in got.items()},deps
def covered(g,old):
    m=baseline(g)
    return {n:v for n,v in m.items()if not v['stream']and n not in old}
def legacy(g):
    doc=load(record(g)/'reviewed.json')
    return {n:v['sha']for n,v in doc.items()}
def reports(g):
    return ['Trial','Draft','FitsDraft','StockTrial']if g=='AKM'else ['AssetsTrial','Draft','FitsDraft','DualTrial','PartsTrial','MaterialsTrial']
def pack(g):
    r=record(g);base=WORK/g;st=plan(g);b=baseline(g)
    doc,deps=changes(g);old=legacy(g)
    require(set(old)=={rel(p)for p in candidates(g,b)}and not set(old)&(set(doc)|set(deps)),g)
    for n,h in old.items():require(h==b[n]['sha256'],n)
    for label in reports(g):
        require((r/(label+'.json')).is_file(),label)
        if label!='StockTrial':require(sign(base/label)==load(r/(label+'-files.json')),label)
    mapping={n:st/n for n in doc}
    share=load(r/'shared.json')
    require(share==visual(g),g)
    for n,h in share['hashes'].items():
        require(n not in doc and sha(actual(n))==h,n)
        if n not in b:mapping[n]=actual(n)
        else:require(h==b[n]['sha256'],n)
    for n,h in deps.items():
        if n not in mapping:mapping[n]=actual(n)
        require(sha(mapping[n])==h==(doc[n]if n in doc else b[n]['sha256']if n in b else load(st/rel(edition(g)))['fittings']['refs'].get(n,h)),n)
    if g=='AKM':
        idx=load(st/rel(LANCE_IDX))
        for n,v in idx['sources'].items():
            for f in [F/n,F/v['recipe']]:
                require(rel(f)not in old and sha(f)==b[rel(f)]['sha256'],f)
                mapping[rel(f)]=f
    for p in [T/n for n in ('Round8/r8.py','Round8/scenes.py','Round14/fbx14.py','Round16/r16.py','Round16/mesh16.py','rebuild.py','restore_collection.py','checkout.py','Round17.md')]+list(walk(HERE)):
        mapping[rel(p)]=p
    require(specs(g)==load(st/rel(edition(g)))['fittings'],g)
    mapping['Evidence/reviewed.json']=r/'reviewed.json'
    if g=='A762':
        for n in ('DualTrial-scenes','scene-final','parts-refs','MaterialsTrial-files','DualTrial-files','PartsTrial-files','AssetsTrial-files'):
            mapping['Evidence/'+n+'.json']=r/(n+'.json')
        require(not set(old)&set(load(r/'scene-final.json')['scenes']),'survivor conflict')
        require(len(load(r/'scene-final.json')['scenes'])==178,g)
        for q in (record('AKM')/'ledger.json',LEDGER):
            mapping['Evidence/AKM/'+q.name]=q
    for p in WORK.glob(g.lower()+'_*.log'):mapping['Evidence/UE/'+p.name]=p
    for n in ('connections','shared','scene-uses','FitsDraft-files','legacy','import-data','verified','inputs-verified','Trial-files','Draft-files',*reports(g)):
        mapping['Evidence/'+n+'.json']=r/(n+'.json')
    for p in [base/'Trial/author.log',base/'Draft/models.log',base/'Draft/motion.log',*(base/'Capture').glob('*.json')]:
        mapping['Evidence/UE/'+p.name]=p
    if g=='AKM':
        for p in (base/'StockTrial/stock.log',base/'StockTrial/reads.json'):mapping['Evidence/Stock/'+p.name]=p
    require(not set(mapping)&set(old),g)
    log=r/'change-set.json';info=dict(old=old,patch=doc,approved=deps)
    if log.exists():require(load(log)==info,log)
    else:dump(log,info)
    mapping['Evidence/change-set.json']=log
    print(now(),g,'release inputs',len(mapping),'revisions',len(old),'changes',len(doc),flush=True)
    archive(g,'Master',mapping)
def same(p,row,verify=True):
    guard(p);require(all(row[key]==v for key,v in ident(p).items()),p)
    if verify:require(sha(p)==row['sha256'],p)
def check(g,live):
    r=record(g);master=receipt(g,'master-');orig=baseline(g);change=load(r/'change-set.json')
    stamp,deps=changes(g);old=change['old']
    require(stamp==change['patch']and deps==change['approved']and old==legacy(g)and not set(old)&(set(stamp)|set(deps)),g)
    for n,h in old.items():
        p=actual(n)
        require(p==Path(orig[n]['path'])and (p.is_relative_to(D)or p.is_relative_to(P))and not p.is_relative_to(UE)and orig[n]['sha256']==h,p)
        if live:require(not p.exists(),p)
        else:same(p,orig[n])
    for n,v in master.items():
        if n.startswith('Evidence/')and n.count('/')==1:require(sha(r/n.split('/')[1])==v['sha256'],n)
        if n.startswith(rel(T)+'/'):require(sha(actual(n))==v['sha256'],n)
    for n,h in deps.items():require(h==master[n]['sha256']==(stamp[n]if n in stamp else orig[n]['sha256']if n in orig else sha(actual(n))),n)
    for n,h in stamp.items():
        p=actual(n);require(p.resolve()==p and h==master[n]['sha256'],n)
        if live:require(plain(p)and sha(p)==h,p)
        elif n in orig:same(p,orig[n])
        else:require(not p.exists(),p)
    if not live:
        for loc in (vault(g,'D'),vault(g,'F'),fresh(g),edition(g)):require(not loc.exists()and loc.resolve()==loc,loc)
        require(set(stamp)&set(orig)==({rel(MAKER),rel(LANCE_IDX),rel(GRIP/'README.md'),rel(POLISH/'README.md')}if g=='AKM'else {rel(INDEX),rel(REF),rel(IMP)}),'overwrites')
        require(set(old)=={rel(p)for p in candidates(g,orig)},'candidate drift')
    else:require(set(files(fresh(g)))=={actual(n)for n in stamp if actual(n).is_relative_to(fresh(g))},g)
    for d in roots(g):
        expected={Path(rw['path'])for rw in orig.values()if not rw['stream']and Path(rw['path']).is_relative_to(d)}
        if live:
            expected-={actual(n)for n in old}
            expected.update(actual(n)for n in stamp if actual(n).is_relative_to(d))
        present=set(walk(d))
        require(present==expected,('scope drift',d,list(expected^present)[:3]))
    print(now(),g,'checking physical inventory',len(orig),flush=True)
    protected={}
    for n,row in orig.items():
        p=Path(row['path'])
        if n in old or n in stamp:continue
        if p==LEDGER and g=='A762' and (record('AKM')/'ledger.json').is_file():
            ak=load(record('AKM')/'ledger.json')
            require(sha(LEDGER)==ak['after'] and row['sha256']in (ak['before'],ak['after']),LEDGER)
            protected[str(LEDGER)]=ak['after'];continue
        if row['stream']:
            require(sha(Path(str(p)+row['stream']))==row['sha256'],p);continue
        require(plain(p)and all(row[k0]==v for k0,v in ident(p).items())and sha(p)==row['sha256'],('drift',p))
        protected[str(p)]=row['sha256']
    require(specs(g)==load(plan(g)/rel(edition(g)))['fittings'],g)
    for n,h in deps.items():
        if n not in orig and n not in stamp:protected[str(actual(n))]=h
    require(not donor_files()&{actual(n)for n in old},'shared')
    prerequisites(g)
    share=load(r/'shared.json')
    require(share==visual(g),'shared route drift')
    for n,h in share['hashes'].items():
        require(h==(orig.get(n)or master[n])['sha256'],n)
        protected[str(actual(n))]=h
    return orig,old,stamp,protected
def isolate(g):
    orig,old,stamp,protected=check(g,False);r=record(g)
    st=plan(g);replace=k.ReplaceFileW
    replace.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p];replace.restype=ct.c_int
    held={}
    def reserve(n):
        p=actual(n);v=vault(g,p.drive[0])
        q=v/n;q.parent.mkdir(exist_ok=True,parents=True)
        require(v.resolve()==v and q.resolve()==q and q.is_relative_to(v)and not q.exists()and p.drive==q.drive and p.resolve()==p,q)
        held[n]=str(q);return q
    with (r/'switch.jsonl').open('x',encoding='utf8')as log:
        def mark(item):
            log.write(json.dumps(item)+'\n');log.flush()
        for n,h in sorted(stamp.items(),key=lambda pair:(pair[0]==rel(edition(g)),pair[0]in orig)):
            p=actual(n)
            require(p.resolve()==p and (p.is_relative_to(D)or p==LANCE_IDX or p.is_relative_to(fresh(g))),p)
            if n in orig:
                backup=reserve(n)
                tmp=p.with_name(p.name+'.'+BATCH+'.candidate')
                savecopy(st/n,tmp,h);same(p,orig[n])
                if not replace(str(p),str(tmp),str(backup),0,None,None):raise ct.WinError(ct.get_last_error())
                require(sha(backup)==orig[n]['sha256']and sha(p)==h,n)
            else:savecopy(st/n,p,h)
            mark(dict(live=str(p),hash=h,replaced=held.get(n)))
        for n,h in old.items():
            p=actual(n);q=reserve(n)
            require((p.is_relative_to(D)or p.is_relative_to(P))and not p.is_relative_to(UE),p)
            same(p,orig[n]);p.rename(q);same(q,orig[n]);mark(dict(source=str(p),held=str(q)))
    require(set(held)==set(old)|(set(stamp)&set(orig)),g)
    dump(r/'move.json',dict(batch=BATCH,held=held,published={str(actual(n)):h for n,h in stamp.items()},time=now()))
    print(now(),g,'snapshots isolated',len(old),'prior docs and scripts',len(held)-len(old),flush=True)
if __name__=='__main__':{'seal':pack,'switch':isolate}[sys.argv[2]](sys.argv[1])
