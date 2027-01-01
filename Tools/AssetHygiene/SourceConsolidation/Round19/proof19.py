"""Prove the selected current sources, compare after isolation and authorize no automatic removal."""
from switch19 import *
from author19 import compare
def qualify(g):
    b=work(g);r=record(g);ctrl=load(edition(g));cfg=ctrl['release'];v=load(r/'move.json')
    require(load(b/'Live.json')==load(b/'Trial.json'),g)
    for tag in ('Trial','Live'):
        report=load(b/(tag+'.json'))
        require(sign(b/tag)==load(b/(tag+'-files.json')),g)
        for name,t in report['models'].items():
            info=cfg['rigs'][name]
            if info['type']=='rig':
                require(len(t['rig'])>=len(info['bones'])-1 and len(t['rig'])>=8 and info['slots']==t['slots'],name)
                require(sum(max(0,len(x['morphs'])-1)for x in t['mesh'].values())>=len(info['morphs']),name)
            else:require(sum(x['t']for x in t['mesh'].values())==info['triangles'],name)
        require(len(report['motion']['animations'])==len(cfg['animations']) and set(report['motion']['icons'])==set(cfg['icons']),g)
    label=compare(g);extra=set()
    require(load(WORK/g/'After/verified.json')==label,g)
    orig,retired,patch,pins=verify(g,True)
    require(pins==load(r/'pinned.json') and patch==v['patch']and retired==v['retired']and set(v['held'])==set(retired)|(set(patch)&set(orig)),g)
    kept=record(g)/'Authors'
    for p in set(extra)|agent_reports(g):
        path=kept/p.relative_to(WORK/g)
        if not path.exists():savecopy(p,path,sha(p))
        require(sha(p)==sha(path),p)
    for n in ('Trial.json','Live.json','Trial-files.json','Live-files.json'):
        if not(r/n).exists():savecopy(b/n,r/n,sha(b/n))
        require(sha(b/n)==sha(r/n),n)
    held={}
    for drive in ('D','F'):
        q=vault(g,drive);rows={}
        for n,path in v['held'].items():
            p=Path(path)
            if p.drive[0]!=drive:continue
            require(p==q/n and plain(p)and (n in patch or not actual(n).exists()),p)
            same(p,orig[n])
            rows[n]=dict(**ident(p),sha256=orig[n]['sha256'],original=str(actual(n)),kind='prior'if n in patch else 'legacy')
        if not rows:require(not q.exists(),q);continue
        require(set(table(q))==set(rows),q)
        held['Disk'+drive]=rows
    stats={key:sum(x['allocated']for x in rows.values())for key,rows in held.items()}
    e=dict(group=g,batch=BATCH,pre=sha(r/'Trial.json'),post=sha(r/'Live.json'),verified=now(),files=len(retired),
       allocations=stats,published=v['patch'],prior=sum(orig[n]['allocated']for n in retired),protected=len(pins),
       newD=sum(alloc(actual(n))for n in patch if actual(n).drive==ROOT.drive),newF=sum(alloc(actual(n))for n in patch if actual(n).drive==RF.drive),
       author=label,clips=len(cfg['animations']),waves=len(cfg['waves']),models=len(cfg['rigs']))
    require(e['pre']==e['post'],g)
    for name,items in held.items():
        e[name]=str(vault(g,name[-1]));p=r/(name+'.json')
        if not p.exists():dump(p,items)
        require(load(p)==items,p);print(g,name,len(items),stats[name],sha(p),flush=True)
    dump(r/'eligible.json',e)
def confirm(g,kind):
    require(g in GUN and kind in ('DiskD','DiskF'),kind)
    for prefix in ('','inputs-','master-'):receipt(g,prefix)
    root=vault(g,kind[-1]);r=record(g)
    e=load(r/'eligible.json');expected=load(r/(kind+'.json'))
    require(e[kind]==str(root)and plain(root)and set(table(root))==set(expected)and e['pre']==e['post']==sha(r/'Trial.json')==sha(r/'Live.json'),g)
    for n,v in expected.items():same(root/n,v)
    for n in load(r/'change-set.json')['retired']:require(not actual(n).exists(),n)
    for n,h in {**e['published'],**load(r/'pinned.json')}.items():require(plain(actual(n))and sha(actual(n))==h,n)
    for v in base(g).values():
        if v['stream']:require(sha(Path(v['path']+v['stream']))==v['sha256'],v['path'])
if __name__=='__main__':
    if sys.argv[1]=='verify':
        for g in sys.argv[2:]:qualify(g)
    else:confirm(*sys.argv[1:3])
