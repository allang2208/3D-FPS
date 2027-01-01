"""Read-only gate and receipts, never delete. Abort on drift or unaccounted files."""
from release13 import *
from collections import Counter
def stage_inventory(g,root,rec,plan,master):
    table={}
    special=first(g)
    stages={'Plan','Trial','Released',special}
    require(set(x.name for x in root.iterdir())==stages,'unexpected work path')
    for phase in stages:
        loc=root/phase
        expected={'edition.json':sha(section(g)/'edition.json')}
        if phase=='Plan':
            if g in ('Hammer','Staff','M4','Eagle'):expected['index.json']=sha(idx(g))
        else:
            for n,v in plan['sources'].items():expected[n]=v['hash']
            good=phase in (special,'Released')
            expected['produce.py']=master['produce.py']['sha256'] if phase==special else (sha(HERE/'produce.py') if good else '')
            if g in ('Staff','Hammer','Eagle'):
                expected['local_blender.py']=master['local_blender.py']['sha256'] if phase==special else (sha(HERE/'local_blender.py')if good else '')
                expected['__pycache__/local_blender.cpython-313.pyc']=''
                for title in plan['jobs']:
                    for suffix in ('.tracks.gz','.fbx','.json')if good else ('.tracks.gz','.fbx'):expected['Products/'+title+suffix]=''
            elif g=='Icons':
                for key in plan['jobs']:expected['Products/'+key+'.png']=''
            elif g=='M4':
                for key in plan['jobs']:
                    for ext in ('.npz','.tracks.f32'):expected['Products/'+key+ext]=''
            elif g=='LMG':
                expected['RigAuthor/inputs.json']=''
                if good:
                    tracks=load(loc/'RigAuthor/authoring.json')
                    require(set(tracks)==set(plan['jobs']),phase)
                    for key,row in tracks.items():
                        dest=loc/'RigAuthor/Tracks'/Path(plan['jobs'][key]['input']).name
                        require(Path(row['tracks'])==dest and row['keys']==plan['jobs'][key]['keys'],key)
                    expected['RigAuthor/authoring.json']=sha(loc/'RigAuthor/authoring.json')
                    for row in plan['jobs'].values():expected['RigAuthor/Tracks/'+Path(row['input']).name]=''
            if good:expected['Products/evidence.json']=sha(rec/'Builds'/(phase+'-files.json'))
            if not good:
                # Keep the actual early diagnostic script outside the temporary workspace.
                for name in ('produce.py','local_blender.py'):
                    if (loc/name).exists():
                        p=rec/'Builds'/('initial-'+name)
                        if not p.exists():savecopy(loc/name,p,sha(loc/name))
                        expected[name]=sha(p)
        actual={p.relative_to(loc).as_posix():p for p in files(loc)}
        require(set(actual)==set(expected),(phase,'work mismatch',sorted(set(actual)^set(expected))[:6]))
        for name,p in actual.items():
            close_file(p);h=sha(p)
            if expected[name]:require(h==expected[name],p)
            table[p.relative_to(root).as_posix()]=dict(sha256=h,**ident(p))
    return table
def prove(g):
    rec=REC/g;w=WORK/g;master=receipt(g,'master-')
    data,roster=verify(g,True)
    original=roster['files'];baseline=roster['prior']
    prod=load(profile(g));old=binroot(g)
    pack=load(rec/'switched.json')
    require(pack['sha']==sha(profile(g))==master['edition.json']['sha256'],g)
    require(set(pack['rollback'])==set(original)|set(baseline),g)
    proof=rec/'Builds'
    initial=first(g)
    a=load(proof/(initial+'.json'));b=load(proof/'Released.json')
    require(a==b and set(a)==set(prod['jobs']),g)
    for stage in (initial,'Released'):
        report=load(proof/(stage+'-files.json'))
        require(not report['blocked'] and {p.lower() for p in prod['sources']}<=set(report['inputs']),stage)
        if g in ('Hammer','Staff','Eagle'):
            lines=(proof/(stage+'.log')).read_text(encoding='utf8',errors='replace').splitlines()
            bad=[l[:142] for l in lines if 'error:' in l.lower() or 'missing file' in l.lower() or 'not found' in l.lower() or 'failed to load'in l.lower() or 'warning'in l.lower()]
            require(not bad,bad[:3])
    if baseline:
        current=load(idx(g))
        for rel in scope(g):
            require(rel not in json.dumps(current),rel)
        for rel,row in current['sources'].items():
            require((base(g)/rel).is_file()and (base(g)/row['recipe']).is_file(),rel)
        require(sha(idx(g))==master['CurrentIndex/'+idx(g).name]['sha256'],g)
    retired={}
    require(set(files(old))=={Path(p)for p in pack['rollback'].values()},g)
    for orig,path in pack['rollback'].items():
        p=Path(path);t=Path(orig);close_file(p)
        require(p==old/t.relative_to(base(g)) and sha(p)==data[orig]['sha256'],orig)
        require(all(data[orig][k]==v for k,v in ident(p).items()if k!='attr'),p)
        body=data[orig]
        retired[p.relative_to(old).as_posix()]=dict(**ident(p),sha256=body['sha256'],original=orig,
            kind='index'if orig in baseline else 'recipe'if p.suffix=='.rebuild'else 'approved',archive='Originals'if t.is_relative_to(folder(g))else 'Inputs')
    work=stage_inventory(g,w,rec,prod,master)
    output={str(profile(g)):sha(profile(g))}
    if baseline:output[str(idx(g))]=sha(idx(g))
    backups={str(origin(v['origin'])):v['hash']for v in prod['sources'].values()}
    active={k:r['sha256']for k,r in data.items()if not r['stream'] and Path(k).is_relative_to(UE)}
    direct=sum(r['allocated']for r in retired.values()if r['kind']=='approved')
    old_cost=sum(r['allocated']for r in retired.values());new_cost=sum(alloc(Path(k))for k in output)
    require(sum(1 for v in retired.values()if v['kind']=='approved')==COUNTS[g],g)
    report=dict(group=g,batch=BATCH,proofAt=now(),review=TAGS[g],direct=direct,prior=old_cost,cost=new_cost,
        delta=old_cost-new_cost,files=COUNTS[g],kind=dict(Counter(v['kind']for v in retired.values())),sources=len(prod['sources']),
        outputs=len(a),protected_packages=len(active),pre=sha(proof/(initial+'.json')),post=sha(proof/'Released.json'),
        quarantine=str(old),work=str(w),receipts=str(rec),published=output)
    dump(rec/'scratch.json',work)
    dump(rec/'quarantine.json',retired)
    dump(rec/'protected.json',dict(active=active,inputs=backups))
    dump(rec/'eligible.json',report)
    print(g,report['kind'],'old',len(retired),old_cost,'new',new_cost,'work',len(work),sum(v['allocated']for v in work.values()),flush=True)
if __name__=='__main__':
    for g in sys.argv[1:]:prove(g)
