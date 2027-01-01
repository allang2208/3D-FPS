"""Build one manually reviewable inventory for each approved directory. Read-only when called with a kind."""
from switch16 import *
def same(p,r):
    guard(p);require(all(r[k]==v for k,v in ident(p).items()),p)
def expected(g,base):
    item=load(base/'inputs.json')
    names={'inputs.json','native.json','production.log','produce16.py','reads.json',*item['files']}
    if g=='C-06':
        names.update(['Products/firelance_v4_rail_report.json','Products/sights.json'])
        for tag in ('Exterior','OpticClear'):
            stem='SM_AKM_RedRidge_'+tag
            for sub in ('Components','V4'):names.add('Products/'+sub+'/'+stem+'_V4.fbx')
            for i in range(4):names.add('Products/V5/'+stem+'_V5_LOD'+str(i)+'.fbx')
        for n in ('Front','Rear'):names.add('Products/V5/SM_AKMFireLance_'+n+'Sight_LOD0.fbx')
    else:
        names.add('Products/authored.json')
        for p in files(SP):
            if p.suffix in ('.blend','.fbx') and p.relative_to(SP).parts[0]in ('Base','Angled','Drum','Vertical','Canted','Prism'):
                names.add('Products/'+p.relative_to(SP).as_posix())
    return names
def expect_layer(g,base):
    info=load(base/'assets.json')
    names={'assets.json','observed.json','layer.log','result.json','release_layer.py',*info['assets']}
    if g=='C-06':names.update(['Output/Exterior.bin','Output/OpticClear.bin','Output/sockets.json'])
    else:
        for key in load(base/'result.json'):names.add('Output/'+key.replace('/','__')+'.npz')
        for n in ('angled','drum','vertical','canted','prism'):names.add('Output/'+n+'-sprint.json')
    return names
def prove(g):
    r=record(g);base=WORK/g;v=vault(g);d=root(g)
    capture=load(r/'move.json')
    if g=='C-07':
        saved_profiles=load(WORK/'DraftLayer-profiles.json')
        live_profiles=load(WORK/'LiveLayer-profiles.json')
        require(saved_profiles==live_profiles and len(live_profiles)==5 and all(len(entries)==3 for entries in live_profiles.values()),'UE sprint profile layer')
        require(sum(clip['keys']for entries in live_profiles.values()for clip in entries.values())==5813,'unapproved sprint keys')
    require(sha(r/'Trial.json')==sha(r/'Released.json')and sha(r/'DraftLayer.json')==sha(r/'LiveLayer.json'),g)
    current=changes(g);require(capture['published']=={str(actual(n)):h for n,h in current.items()},g)
    scratch={}
    for label in ('Trial','Released','DraftLayer','LiveLayer'):
        loc=base/label
        exact=expect_layer(g,loc)if 'Layer'in label else expected(g,loc)
        members=table(loc);rows=load(r/(label+'-files.json'))
        require(set(rows)==set(members)==exact,(label,set(rows)^exact,set(members)^exact))
        for n,p in members.items():
            same(p,rows[n]);require(sha(p)==rows[n]['sha256'],p)
            scratch[label+'/'+n]=rows[n]
    if g=='C-06':
        early=base/'Unsorted';members=table(early);exact=expected(g,early)
        require(set(members)==exact,set(members)^exact)
        for n,p in members.items():
            guard(p)
            if n.startswith(('SourceAssets/','FData/')):require(sha(p)==sha(base/'Trial'/n),n)
            scratch['Unsorted/'+n]=dict(**ident(p),sha256=sha(p))
    for key,p in table(plan(g)).items():guard(p);scratch['Stage/'+key]=dict(**ident(p),sha256=current[key])
    data,old,patch,protected=check(g,True)
    prior=table(before(g))
    require(set(prior)==set(patch)&set(data)==set(capture['prior'])and len(prior)==2,g)
    for n,p in prior.items():
        same(p,data[n]);require(sha(p)==data[n]['sha256']and str(p)==capture['prior'][n],p)
        scratch['Replaced/'+n]=dict(**ident(p),sha256=data[n]['sha256'])
    require(set(scratch)==set(table(base)),list(set(scratch)^set(table(base)))[:6])
    held={}
    require(len(table(v))==len(old),g)
    for n,h in old.items():
        original=actual(n);key=original.relative_to(d).as_posix();p=v/key
        same(p,data[n]);require(sha(p)==h and not original.exists(),n)
        held[key]=dict(**ident(p),sha256=h,original=str(original))
    sig=lambda label,layer:digest((sha(r/label)+sha(r/layer)).encode())
    e=dict(group=g,batch=BATCH,quarantine=str(v),scratch=str(base),files=len(held),work=len(scratch),published=capture['published'],
        pre=sig('Trial.json','DraftLayer.json'),post=sig('Released.json','LiveLayer.json'),prior=sum(x['allocated']for x in held.values()),
        temporary=sum(x['allocated']for x in scratch.values()),replaced=sum(data[n]['allocated']for n in prior),
        newD=sum(alloc(actual(n))for n in current if actual(n).drive==ROOT.drive),newF=sum(alloc(actual(n))for n in current if actual(n).drive==RF.drive),
        checked=now(),protected=len(protected))
    for name,row in [('protected',protected),('scratch',scratch),('quarantine',held),('eligible',e)]:dump(r/(name+'.json'),row)
    print(now(),g,len(held),e['prior'],sha(r/'quarantine.json'),len(scratch),e['temporary'],sha(r/'scratch.json'),flush=True)
def confirm(g,kind):
    require(g in GUN and kind in ('quarantine','scratch'),kind)
    for prefix in ('','inputs-','master-'):receipt(g,prefix)
    root0=vault(g)if kind=='quarantine'else WORK/g
    r=record(g);items=table(root0);e=load(r/'eligible.json');expected=load(r/(kind+'.json'))
    require(set(items)==set(expected)and e['pre']==e['post']==digest((sha(r/'Trial.json')+sha(r/'DraftLayer.json')).encode())==digest((sha(r/'Released.json')+sha(r/'LiveLayer.json')).encode()),kind)
    for n,p in items.items():same(p,expected[n])
    for n,h in e['published'].items():require(plain(Path(n))and sha(Path(n))==h,n)
    if kind=='quarantine':
        require(not root(g).exists(),root(g))
        for n,h in load(r/'protected.json').items():
            p=Path(n);require(plain(p)and sha(p)==h,p)
        for item in baseline(g).values():
            if item['stream']:require(sha(Path(item['path']+item['stream']))==item['sha256'],item['path'])
if __name__=='__main__':
    if len(sys.argv)==2:prove(sys.argv[1])
    else:confirm(*sys.argv[1:3])
