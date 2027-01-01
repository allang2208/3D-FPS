"""The proof and the per-directory read-only gate never remove a file."""
from switch17 import *
def names(g,label):
    b=WORK/g/label
    if label.startswith('Materials'):return {IMP.name,MAP.name,'resolved.json'}
    if label.startswith('Dual'):
        return {'links762.py','use.json','reads.json','open.log','result.json',*load(b/'use.json')['inputs']}
    if label.startswith('Parts'):
        cfg=load(b/'job.json')
        return {'job.json','build.log','reads.json','parts762.py',*cfg['inputs'],*('Parts/'+n+'.bin'for group in cfg['groups'].values()for n in group)}
    if label=='Stage':return set(changes(g)[0])
    if label=='Capture':
        s={'motion.json','models.json','sounds.json'}
        if g=='AKM':s.add('fallback.json')
        return s|{v['file']for n in s for v in load(b/n).values()}
    if label.startswith('Stock'):
        q=rel(LANCE/'R23_RailSeamPolish')+'/'
        return {'inputs.json','reads.json','stock.log','stock_worker.py',*load(b/'inputs.json'),q+'R23_InspectionGeometry.json',q+'R23_SurfaceReady.json',q+'AKM_RedRidge_R23_Master.blend'}|{q+'AKM_RedRidge_R23_'+n+e for n in ('OpticClear','Exterior')for e in ('.glb','.fbx')}
    if label in ('Draft','Live','DraftImport'):
        cfg=load(b/'live.json');res={'live.json','models.log','motion.log','models.json','motion.json','motion-reads.json','models-reads.json','products17.py',*cfg['sources'],'Motion/controller.json','Motion/bindings.json'}
        for group,folder,ext in [('rigs','Models/','.blend'),('waves','Motion/','.wav'),('animations','Motion/','.npz'),('icons','Motion/','.png')]:
            res.update(folder+n+ext for n in cfg[group])
        if label=='DraftImport':return {n for n in res if not n.startswith('Models/')}-{'models.json','models-reads.json'}
        if (b/'__pycache__/mesh16.cpython-313.pyc').is_file():
            require(g=='AKM' and (b/'__pycache__/mesh16.cpython-313.pyc').read_bytes()[16:32]!=(b'\0'*16),b)
            res.add('__pycache__/mesh16.cpython-313.pyc')
        return res|{'mesh16.py'}
    item=load(b/'source.json')
    res={'source.json','author17.py','reads.json','report.json','author.log',*item['inputs']}
    if label.startswith('Fits'):
        res.update('Output/'+Path(n).name for n in item['refs'])
    elif g=='AKM':
        res.update(('Output/A_AKM_prism_drum_reload.fbx','Output/Arc.fbx','Output/Receiver.fbx'))
        for key in ['SM_ExtMag_AKM40_Continuous']+['SM_AKM_BlackFalcon_Exterior_LOD'+str(i)for i in range(4)]:
            res.update(('directions/'+key+'.json','Output/'+key+'.fbx'))
    else:res.update('Output/'+n+'.fbx'for n in item['masters'])
    return res
def stages(g):
    return ['Trial','Official','FitsDraft','FitsLive','Draft','Live','Stage','Capture']+(['DraftImport','StockStudy','StockRoundoff','StockTrial','StockOfficial']if g=='AKM'else ['AssetsTrial','DualTrial','DualLive','PartsCheck','PartsTrial','PartsLive','MaterialsTrial','MaterialsLive'])
def workspace(g,label):
    base=WORK/g/label;got=table(base);want=names(g,label)
    require(set(got)==want,(label,list(set(got)^want)[:6]))
    mark=record(g)/(label+'-files.json')
    rows=load(mark)if mark.is_file()else sign(base)
    require(set(rows)==set(got),label)
    if label=='Capture':
        for x in (['models','motion','sounds']+(['fallback']if g=='AKM'else [])):
            for info in load(base/(x+'.json')).values():require(rows[info['file']]['sha256']==info['sha'],x)
    if label.startswith('Stock'):
        for n,h in load(base/'inputs.json').items():require(rows[n]['sha256']==h,n)
        require(sha(base/'stock_worker.py')==sha(HERE/'stock_worker.py'),base)
    for n,p in got.items():same(p,rows[n])
    return {label+'/'+n:v for n,v in rows.items()}
def signature(g,live):
    r=record(g)
    labels=reports(g)if not live else ['Official','Live','FitsLive']+(['StockOfficial']if g=='AKM'else ['DualLive','PartsLive','MaterialsLive'])
    return digest(''.join(sha(r/(n+'.json'))for n in labels).encode())
def prove(g):
    r=record(g);base=WORK/g;capture=load(r/'move.json')
    require(signature(g,False)==signature(g,True),g)
    orig,old,patch,protected=check(g,True)
    require(capture['published']=={str(actual(n)):h for n,h in patch.items()},'publication')
    require(set(capture['held'])==set(old)|(set(orig)&set(patch)),g)
    held={}
    for drive in ('D','F'):
        v=vault(g,drive);rows={}
        for n,q in capture['held'].items():
            p=actual(n)
            if p.drive[0]!=drive:continue
            require(v/n==Path(q)and plain(v)and (n in patch or not p.exists()),q)
            same(Path(q),orig[n])
            rows[n]=dict(**ident(Path(q)),sha256=orig[n]['sha256'],original=str(p),kind='prior'if n in patch else 'legacy')
        if rows:require(set(table(v))==set(rows),v);held['Disk'+drive]=rows
        else:require(not v.exists(),v)
    scratch={}
    for label in stages(g):scratch.update(workspace(g,label))
    require(set(scratch)==set(table(base)),list(set(scratch)^set(table(base)))[:5])
    held['scratch']=scratch
    amounts={key:sum(x['allocated']for x in rows.values())for key,rows in held.items()}
    e=dict(group=g,batch=BATCH,scratch=str(base),files=len(old),work=len(scratch),published=capture['published'],
        pre=signature(g,False),post=signature(g,True),prior=sum(orig[n]['allocated']for n in old),allocations=amounts,
        replaced=sum(orig[n]['allocated']for n in set(orig)&set(patch)),newD=sum(alloc(actual(n))for n in patch if actual(n).drive==ROOT.drive),
        newF=sum(alloc(actual(n))for n in patch if actual(n).drive==RF.drive),checked=now(),protected=len(protected))
    require(sum(v for k0,v in amounts.items()if k0!='scratch')==e['prior']+e['replaced'],g)
    for name,rows in held.items():
        if name!='scratch':e[name]=str(vault(g,name[-1]))
        dump(r/(name+'.json'),rows)
        print(g,name,len(rows),amounts[name],sha(r/(name+'.json')),flush=True)
    dump(r/'protected.json',protected);dump(r/'eligible.json',e)
def confirm(g,kind):
    require(g in GUN and kind in ('DiskD','DiskF','scratch'),kind)
    for prefix in ('','inputs-','master-'):receipt(g,prefix)
    loc=WORK/g if kind=='scratch'else vault(g,kind[-1])
    r=record(g);items=table(loc);e=load(r/'eligible.json');expected=load(r/(kind+'.json'))
    require(e[kind]==str(loc)and plain(loc)and set(items)==set(expected)and e['pre']==e['post']==signature(g,False)==signature(g,True),kind)
    for n,p in items.items():same(p,expected[n],False)
    for n,h in e['published'].items():require(plain(Path(n))and sha(Path(n))==h,n)
    for n in legacy(g):require(not actual(n).exists(),n)
    if kind!='scratch':
        for n,h in load(r/'protected.json').items():
            p=Path(n);require(plain(p)and sha(p)==h,p)
        for row in baseline(g).values():
            if row['stream']:require(sha(Path(row['path']+row['stream']))==row['sha256'],row['path'])
if __name__=='__main__':
    if len(sys.argv)==2:prove(sys.argv[1])
    else:confirm(*sys.argv[1:3])
