"""Round 12. Explicit one-collection transaction. No removal or recursive operations.
Preflight and switch are separate commands. Never overwrite an existing archive or shared object.
"""
from seal12 import *
from inputs12 import extras,links
from versions12 import same_version
import stat
import subprocess
def trash(g):
    return (Path('F:/FPSGAMEData') if g in ('Viper','Eclipse') else ROOT)/'trash'/BATCH/g
def stage(g):
    return (Path('F:/FPSGAMEData/Work')/BATCH/g if g in ('Viper','Eclipse') else WORK/g)/'Stage'
def receipts(g):
    records=[]
    for key in ('','inputs-','master-'):
        rec=load(REC/g/(key+'verified.json'))
        where=NAS/g
        require(rec==load(where/(key+'verified.json')),key)
        name=key+'manifest.json'
        require(sha(where/name)==sha(REC/g/name)==rec['manifestSHA256'],name)
        p=Path(rec['archive'])
        require(p.parent==where and p.stat().st_size==rec['stored'],p)
        records.append(load(REC/g/name))
    return records
def clear(p):
    require(plain(p) and p.is_file() and p.stat().st_nlink==1 and not streams(p),p)
    locked(p)
def same(row):
    p=Path(row['path'])
    require(plain(p) and all(row[k]==v for k,v in ident(p).items()),('changed input',p))
def protect(g,rows,support,changed=()):
    current=dict(primary(g))
    require(set(current)==set(name for name,r in rows.items() if not r['stream']),('source membership changed',g))
    for name,row in rows.items():
        if row['stream']:
            require(sha(Path(row['path']+row['stream']))==row['sha256'],name)
        elif name not in changed:
            require(str(current[name])==row['path'],name)
            same(row)
            require(sha(current[name])==row['sha256'],name)
    for name,row in support.items():
        if not row['stream']:
            same(row)
            require(sha(Path(row['path']))==row['sha256'],name)
        else:require(sha(Path(row['path']+row['stream']))==row['sha256'],name)
    require(set(extras(g))=={n for n,r in support.items() if not r['stream']},'changed support roster')
    same_version(g)
    require(links(g)==load(REC/g/'junctions.json'),g)
    check_scope(g,current)
    require(set(changed) in (set(),set(TARGETS[g])),g)
def safe_target(root,rel):
    x=root/rel
    require(x.absolute()==x.resolve() and x.is_relative_to(root) and '..' not in Path(rel).parts and not Path(rel).is_absolute(),x)
    return x
def preflight(g):
    rows,dependencies,master=receipts(g)
    w,src,index=catalog(g)
    require(set(index['sources'])==set(TARGETS[g]),'scope')
    marks(g,'Rebuilt')
    protect(g,rows,dependencies)
    root=base(g)
    folder=stage(g)
    require(not folder.exists() and not trash(g).exists(),g)
    require(root.drive==folder.drive==trash(g).drive and folder==folder.resolve() and trash(g)==trash(g).resolve(),g)
    material={};live={};reuse={}
    for k,r in master.items():
        if not k.startswith('SourceAssets/'):continue
        rel=k[13:]
        p=safe_target(root,rel)
        extra=g=='Eclipse' and rel in index['shared'] and rel.startswith(LIB+'/Shared/M4Infima/')
        if rel in index['shared'] and not extra:
            require(plain(p) and sha(p)==r['sha256'],p)
            continue
        before=rows.get(rel)
        if rel in index['sources']:
            require(before and before['sha256']==index['sources'][rel]['original'],p)
            clear(p)
        else:
            require(extra or rel in index['images'] or rel==indexfile(g) or rel in {x['recipe'] for x in index['sources'].values()},rel)
            if p.exists():
                require((rel in index['images'] or extra) and plain(p) and sha(p)==r['sha256'],p)
                reuse[rel]=r['sha256']
                continue
        out=safe_target(folder,rel)
        savecopy(src/rel,out,r['sha256'])
        require(plain(out),out)
        material[rel]=dict(sha256=r['sha256'],allocated=alloc(out),size=r['bytes'])
        if before:live[rel]=dict(sha256=before['sha256'],id=before['id'],allocated=before['allocated'],bytes=before['bytes'])
    require(set(live)==set(index['sources']),g)
    summary=dict(when=now(),volume=root.drive,prior=sum(r['allocated']for r in live.values()),cost=sum(r['allocated']for r in material.values()),
                 switched=len(live),reuse=len(set(reuse)&set(index['images'])),images=len(set(index['images'])-set(reuse)),support=len(set(material)&set(index['shared'])),refs=sum(r['images'] for r in index['sources'].values()))
    print(g,summary,flush=True)
    dump(REC/g/'ready.json',dict(group=g,source=str(root),quarantine=str(trash(g)),before=live,files=material,existing=reuse,summary=summary))
def install(g):
    rows,deps,master=receipts(g)
    root=base(g);bin=trash(g);folder=stage(g)
    proposal=load(REC/g/'ready.json')
    require(proposal['quarantine']==str(bin) and proposal['source']==str(root) and not bin.exists(),g)
    w,src,index=catalog(g)
    require(set(index['sources'])==set(TARGETS[g]),'scope')
    protect(g,rows,deps)
    require(set(proposal['before'])==set(index['sources']),g)
    require({p.relative_to(folder).as_posix() for p in files(folder)}==set(proposal['files']),g)
    changes=[]
    for rel,desc in proposal['files'].items():
        new=safe_target(folder,rel)
        p=safe_target(root,rel)
        clear(new)
        require(sha(new)==desc['sha256']==master['SourceAssets/'+rel]['sha256'],new)
        replace=rel in index['sources']
        if replace:clear(p)
        else:require(not p.exists(),p)
        changes.append((2 if rel==indexfile(g) else int(replace),rel))
    for rel,sha256 in proposal['existing'].items():
        p=safe_target(root,rel)
        require(plain(p) and sha(p)==sha256,p)
    swap=k.ReplaceFileW
    swap.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p];swap.restype=ct.c_int
    # Only on the source volume. ReplaceFileW preserves the old file at the named backup path.
    with (REC/g/'switched.jsonl').open('x',encoding='utf8') as log:
        for kind,rel in sorted(changes):
            p=safe_target(root,rel);new=safe_target(folder,rel)
            p.parent.mkdir(exist_ok=True,parents=True)
            require(plain(p.parent),rel)
            clear(new)
            require(sha(new)==proposal['files'][rel]['sha256'],new)
            if kind==1:
                dest=safe_target(bin,rel);dest.parent.mkdir(exist_ok=True,parents=True)
                require(plain(dest.parent) and not dest.exists(),dest)
                same(rows[rel]);require(sha(p)==rows[rel]['sha256'],p);clear(p)
                if not swap(str(p),str(new),str(dest),0,None,None):raise ct.WinError(ct.get_last_error())
                require(sha(dest)==rows[rel]['sha256'] and dest.stat().st_nlink==1,dest)
            else:
                require(not p.exists(),p)
                new.rename(p)
                if rel in index['images'] or rel in index['shared']:p.chmod(stat.S_IREAD)
            require(plain(p) and sha(p)==proposal['files'][rel]['sha256'],p)
            log.write(json.dumps(dict(name=rel,applied=now(),**ident(p)))+'\n');log.flush()
    print(now(),g,'switched',len(proposal['before']),flush=True)
    checkout(edition(g),WORK/g/'Released',source_root=root)
    print(now(),g,'checkout complete',flush=True)
if __name__=='__main__':
    for g in sys.argv[2:]:
        require(g in GROUPS,g)
        {'plan':preflight,'install':install}[sys.argv[1]](g)
