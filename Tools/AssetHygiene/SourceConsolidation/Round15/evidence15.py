"""Compare rebuilt actions, FBX graph samples, consumers and physical file identities."""
from stage15 import *
from fbx14 import compare,extract
def flat(p):
    return {q.relative_to(p).as_posix():q for q in files(p)}
def guard(p):
    require(plain(p)and p.is_file()and p.stat().st_nlink==1 and not streams(p)and not p.stat().st_file_attributes&1,p)
    locked(p)
def sig(p):
    h=hashlib.sha256()
    for key,(t,w)in sorted(extract(p).items()):
        h.update(str(key).encode());h.update(t);h.update(w)
    return h.hexdigest()
def patch(g):
    d=load(record(g)/'plan.json');st=plan(g)
    require({k:sha(v)for k,v in flat(st).items()}==d['patch'],'staged drift')
    return d
def files_expected(g,base):
    mf=load(base/'manifest.json')
    names={'manifest.json','native.json','worker.py',*mf['files']}
    for j,s in mf['jobs'].items():
        prof=s['category']
        if g=='B-03':
            for k0 in ('Final/'+prof,'Support_'+prof):
                for suffix in ('.blend','.fbx'):names.add('Products/'+k0+'/'+j+suffix)
        else:
            names.update(['Products/'+prof+'/'+j+'.blend','Products/'+prof+'/Animations/A_M4_QuickCombat_'+prof+'.fbx'])
    if g=='B-03':
        for v in ('prism','angled'):names.update([v+'.log','Products/'+v+'.json','Products/Final/build_'+v+'.json','Products/Support_'+v+'/validation.json'])
    else:names.update(['natural.log','Products/natural.json','Products/authoring.json','Products/grip_geometry.json'])
    actual=flat(base)
    require(set(actual)==names,('unexpected products',sorted(set(actual)^names)[:12]))
    return actual
def compare_products(g,label):
    base=WORK/g/label;prod=base/'Products'
    rec=record(g);defn=load(base/'manifest.json')
    data=snapshot(g)
    require(defn==load(plan(g)/rel(profile(g))) and sha(base/'worker.py')==sha(HERE/'worker.py'),label)
    actions={};reports={};fbx={};observed={}
    for stage in (['prism','angled']if g=='B-03'else ['natural']):
        r=load(prod/(stage+'.json'));actions.update(r['actions']);reports[stage]=r['extra'];observed[stage]=r['read']
        require(not r['denied']and {n.lower()for n in defn['files']}<=set(r['read']),stage)
        log=(base/(stage+'.log')).read_text(encoding='utf8',errors='replace')
        bad=[x[:180]for x in log.splitlines() if re.search(r'warning:|error:|not found|failed to load|traceback|missing (object|image|file)',x,re.I)]
        require(not bad and 'COMPLETE '+stage in log,bad[:4])
    require(set(actions)==set(defn['jobs']),g)
    if g=='B-07':
        require(load(prod/'grip_geometry.json')==load(N/'grip_geometry.json'),'contact')
        require(len(reports['natural']['readers'])==7,'readers')
        require(all(h[0]==data[rel(K/'arm_support.py')]['sha256']for h in reports['natural']['readers'].values()),'shared solver')
    def test(name,ref,p):
        require(sha(ref)==data[rel(ref)]['sha256'],ref)
        m=compare(ref,p);print(name,m['samples'],m['changed'],flush=True)
        require(m['channels']==909 and m['changed']==0,(name,m))
        fbx[name]=dict(**m,digest=sig(p),original=rel(ref))
    for j,s in defn['jobs'].items():
        prof=s['category'];ref=ROOT/s['reference']
        test(j,ref,prod/ref.relative_to(A if g=='B-03'else N))
        if g=='B-03':test('Support/'+j,ARM/prof/(j+'.fbx'),prod/('Support_'+prof)/(j+'.fbx'))
    actual=files_expected(g,base)
    for n,v in defn['files'].items():require(sha(actual[n])==v['sha'],n)
    report=dict(actions=actions,other=reports,fbx=fbx,channels=sum(v['channels']for v in fbx.values()),samples=sum(v['samples']for v in fbx.values()))
    if label=='Released':require(report==load(rec/'Trial.json'),'independent outputs mismatch')
    dump(rec/(label+'.json'),report)
    dump(rec/(label+'-reads.json'),dict(when=now(),files=defn['files'],native=load(base/'native.json'),observed=observed))
    dump(rec/(label+'-set.json'),{n:{**ident(p),'sha256':sha(p)}for n,p in actual.items()})
    print(now(),g,label,'OK',len(actions),len(fbx),report['channels'],report['samples'])
def seal(g):
    r=record(g);base=WORK/g/'Trial';st=plan(g)
    check=load(r/'Trial.json');require(len(check['fbx'])==(16 if g=='B-03'else 6),g)
    mappings={};meta=load(base/'manifest.json');change=patch(g)
    for n,row in meta['files'].items():
        require(sha(base/n)==row['sha'],n);mappings[row['source']]=base/n
    for n,h in change['patch'].items():
        if n in mappings:require(sha(mappings[n])==h,n)
        mappings[n]=st/n
    obj=load(st/rel(index(g)))
    for n in meta['jobs'].values():
        row=obj['sources'][n['scene'].removeprefix('SourceAssets/')]
        q=D/row['recipe'];require(sha(q)==row['recipe_sha256'],q)
        mappings[rel(q)]=q
    for p in (active(g)/'import.json',active(g)/('build.json'if g=='B-03'else 'authoring.json'),*([A/'import.py',POLISH/'import.py',ARM/'preserve_runtime_digits.py',ARM/'editable_runtime.py'] if g=='B-03'else [N/'check_source.py',N/'check_contact.py',N/'grip_geometry.json',N/'import_replica.py'])):
        mappings[rel(p)]=p
    for p in (HERE/'r15.py',HERE/'export_current.py',HERE/'worker.py',T/'Round8/r8.py',T/'Round8/scenes.py',T/'Round14/fbx14.py',T/'rebuild.py',T/'checkout.py',T/'restore_collection.py',HERE/'stage15.py',HERE/'evidence15.py'):
        mappings[rel(p)]=p
    for n in ('verified.json','Trial.json','Trial-reads.json','Trial-set.json','plan.json'):mappings['Evidence/'+n]=r/n
    for p in base.glob('*.log'):mappings['Evidence/'+p.name]=p
    archive(g,'Master',mappings)
if __name__=='__main__':
    g,op=sys.argv[1:3]
    if op=='seal':seal(g)
    else:compare_products(g,op)
