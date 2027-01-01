"""Prepare physical evidence per isolated folder. This program never deletes."""
from release15 import *
def same(p,row,exclude=()):
    guard(p)
    require(all(row[k0]==v for k0,v in ident(p).items()if k0 not in exclude),('identity',p))
def confirm(g,kind):
    require(g in GUN and kind in ('quarantine','scratch'),kind)
    for tag in ('','master-'):snapshot(g,tag)
    root=TRASH/g if kind=='quarantine'else WORK/g
    r=record(g);items=flat(root);e=load(r/'eligible.json');expected=load(r/(kind+'.json'))
    require(set(items)==set(expected)and e['pre']==e['post']==sha(r/'Trial.json')==sha(r/'Released.json'),kind)
    for n,p in items.items():same(p,expected[n])
    for n,h in e['published'].items():require(plain(Path(n))and sha(Path(n))==h,n)
    if kind=='quarantine':
        for n,h in load(r/'protected.json').items():
            p=Path(n);require(plain(p)and sha(p)==h,p)
        for n in load(r/'plan.json')['historical']:require(not(ROOT/n).exists(),n)
        donor_files()
def proof(g):
    r=record(g);base=WORK/g;vault=TRASH/g
    a=load(r/'Trial.json');require(a==load(r/'Released.json')and sha(r/'Trial.json')==sha(r/'Released.json'),'output')
    scratch={}
    for stage in ('Trial','Released'):
        where=base/stage
        rows=load(r/(stage+'-set.json'))
        actual=files_expected(g,where)
        require(set(actual)==set(rows),stage)
        for n,p in actual.items():
            same(p,rows[n]);require(sha(p)==rows[n]['sha256'],p)
            scratch[stage+'/'+n]=rows[n]
    for name,p in flat(plan(g)).items():
        guard(p);scratch['Stage/'+name]=dict(**ident(p),sha256=sha(p))
    if g=='B-03':
        # First diagnostic checkout ended after the first support clip per variant.
        first=base/'Initial';early=flat(first);active_set=load(r/'Trial-set.json')
        absent={'Products/angled.json','Products/prism.json'}
        for grip in ('angled','prism'):
            for clip in ('reload_empty','drum_reload','drum_reload_empty'):
                for ext in ('.blend','.fbx'):absent.add('Products/Support_'+grip+'/A_AKM_'+grip+'_'+clip+ext)
        require(set(early)==set(active_set)-absent and len(early)==71,'diagnostic checkout')
        for n,p in early.items():
            guard(p);h=sha(p)
            if n.startswith('SourceAssets/')or n in ('manifest.json','native.json'):require(active_set[n]['sha256']==h,n)
            if n=='worker.py':require(sha(WORK/'B-07/Trial/worker.py')==h if (WORK/'B-07/Trial/worker.py').exists()else load(record('B-07')/'Trial-set.json')['worker.py']['sha256']==h,n)
            if n.endswith('.log'):require("unsupported operand type(s)"in p.read_text(encoding='utf8'),p)
            scratch['Initial/'+n]=dict(**ident(p),sha256=h)
    require(set(scratch)==set(flat(base)),'unexpected checkout entries')
    mf,old,new,protected=check(g,True)
    move=load(r/'move.json');held=flat(vault)
    require(set(move['rollback'])==set(held)==set(old)|set(new).intersection(mf),g)
    require(move['published']=={str(ROOT/n):v for n,v in new.items()},g)
    quarantine={};counts=collections.Counter()
    for n,p in held.items():
        same(p,mf[n],('attr',))
        require(str(p)==move['rollback'][n]and sha(p)==mf[n]['sha256'],p)
        typ='prior'if n in new else {'.blend':'scene','.fbx':'export','.rebuild':'recipe'}.get(p.suffix,'historical')
        quarantine[n]=dict(kind=typ,original=str(ROOT/n),**ident(p),sha256=mf[n]['sha256'])
        counts[typ]+=1
    require(counts==({'scene':7,'export':7,'recipe':7,'historical':1,'prior':4} if g=='B-03'else {'scene':6,'export':6,'recipe':6,'historical':11,'prior':11}),counts)
    e=dict(group=g,batch=BATCH,pre=sha(r/'Trial.json'),post=sha(r/'Released.json'),published=move['published'],counts=counts,
        quarantine=str(vault),scratch=str(base),prior=sum(v['allocated']for v in quarantine.values()),new=sum(alloc(ROOT/n)for n in new),
        temporary=sum(v['allocated']for v in scratch.values()),files=len(held),work=len(scratch),protected=len(protected),fbx=len(a['fbx']),samples=a['samples'],channels=a['channels'],verified=now())
    for n,d in [('protected',protected),('quarantine',quarantine),('scratch',scratch),('eligible',e)]:dump(r/(n+'.json'),d)
    print(now(),g,counts,'old',len(held),e['prior'],sha(r/'quarantine.json'),'scratch',len(scratch),e['temporary'],sha(r/'scratch.json'),flush=True)
if __name__=='__main__':
    if len(sys.argv)==2:proof(sys.argv[1])
    else:confirm(sys.argv[1],sys.argv[2])
