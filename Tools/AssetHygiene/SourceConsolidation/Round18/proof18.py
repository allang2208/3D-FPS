"""Verify a rifle, record the exact isolated directories and compare baseline with the live build."""
from switch18 import *
def author(g):
    d=WORK/g;label={};documents=[]
    def evidence(*names):
        documents.extend(d/n for n in names)
    if g=='AR03':
        for n in ('energy','factory','sight','profiles','frost'):
            x=n+'.json';require(load(d/x)==load(d/'Repeat'/x),n);evidence(x,'Repeat/'+x)
        for n,count in [('energy',5),('frost',8)]:
            rows=load(d/(n+'.json'));require(len(rows)==count and all(a==b for a,b in rows.values()),n)
        label.update(energy=5,frost=8,confirmed=['factory','sight','profiles'])
    elif g=='AR04':
        for n in ('compare','result'):
            x=n+'.json';require(load(d/'Build03'/x)==load(d/'Live04'/x),n);evidence('Build03/'+x,'Live04/'+x)
        q=load(d/'Live04/compare.json')
        require(q['equal']and len(q['reconstructed'])==29,g)
        label.update(meshes=29,approved_sealed=6)
    elif g=='AR05':
        for a,b in [('Pass2','Live05'),('Parts1','SeatsLive05')]:
            q=load(d/a/'compare.json');x=load(d/b/'compare.json')
            require(set(q)==set(x),b);evidence(a+'/compare.json',b+'/compare.json')
            for n,t in q.items():
                require(t.get('exact')or t.get('equal'),n)
                require({k:v for k,v in t.items()if k!='rebuilt_sha'}=={k:v for k,v in x[n].items()if k!='rebuilt_sha'},n)
            label[b]=len(q)
    elif g=='AR07':
        for a,b in [('Geometry01/products.json','LiveGeometry/products.json'),('Contacts02/products.json','LiveContacts02/products.json')]:
            require(load(d/a)==load(d/b),b);evidence(a,b)
        out=[row for branch in load(d/'LiveGeometry/products.json')for row in branch['outputs']]
        require(len(out)==19 and all(v['sha256']==v['accepted']for v in out),g)
        contacts=load(d/'LiveContacts02/products.json')
        require(contacts['exact']==15 and max(contacts['maxDeviationByBlock'].values())<2e-9,contacts)
        for n,folder in [('tangents.json','Surface02'),('final-tangents.json','LiveSurface')]:
            j=folder+'/Surface/fbx.json';evidence(n,j)
            z=load(d/j);left=z['accepted'];right=z['rebuild']
            require(len(left)==len(right)and all(a==b or a[0]==b[0]and a[0]in ('Tangents','Binormals') for a,b in zip(left,right)),j)
            q=load(d/n);require(len(q)==4 and all(v['maximum']<1e-5 and not v['above1e_5']for v in q),q)
        for entry in load(d/'handoffs.json'):require(sha(Path(entry['fromRelease']))==entry['sha256'],entry)
        label.update(products=19,contacts=contacts,final_tangent_max=max(v['maximum']for v in q))
    else:
        for name in ('M16DawnVerdict_20261214','M16AstralOrrery_20261215'):
            j='LiveLegend/'+name+'/compared.json';a='Legend1/'+name+'/compared.json';evidence(j,a)
            require(load(d/j)==load(d/a)and all(load(d/j).values()),name)
        a='LiveGyro/geometry.json';b='LiveGyro/Reference/geometry.json';evidence(a,b)
        require(all(load(d/a).get(k0)==v for k0,v in load(d/b).items()),g)
        u='LiveTracks/baked.json';v='Tracks1/baked.json';evidence(u,v)
        require(load(d/u)==load(d/v)and len(load(d/u))==548,g)
        q='LiveFit/max_abs_vertex_index_normal_uv.json';evidence(q,'LiveFit/compared.json')
        require(all(max(a)==0 for a in load(d/q).values()),q)
        label.update(latest=636,source_tracks=548,prism=88,fit=len(load(d/q)))
    return label,documents
def qualify(g):
    b=work(g);r=record(g);ctrl=load(edition(g));cfg=ctrl['release'];v=load(r/'move.json')
    require(load(b/'Live.json')==load(b/'Trial.json'),g)
    for tag in ('Trial','Live'):
        report=load(b/(tag+'.json'))
        require(sign(b/tag)==load(b/(tag+'-files.json')),g)
        for name,t in report['models'].items():
            info=cfg['rigs'][name]
            if info['type']=='rig':
                require(len(t['rig'])>=len(info['bones'])-1 and len(t['rig'])>75 and info['slots']==t['slots'],name)
                require(sum(max(0,len(x['morphs'])-1)for x in t['mesh'].values())>=len(info['morphs']),name)
            else:require(sum(x['t']for x in t['mesh'].values())==info['triangles'],name)
        require(len(report['motion']['animations'])==COUNTS[g] and len(report['motion']['icons'])==3,g)
    label,extra=author(g)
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
