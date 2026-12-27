"""Integrate only independently verified assets. Preserve all other concurrent fields."""
from routes27 import *
from metrics import meta
from fit_scan import contact_map
import runpy
def publish(ver):
    version=ac/ver
    expected=read3(ver)
    jobs=read(version/'applied.json')
    patches=read(version/'proposed.json')
    signed=read(stage/'Before/reference.json')
    latest=[table(n)for n in tables]
    baseline=read3('Contact27/Before')
    if roster()!=sets:raise RuntimeError('equipment roster changed')
    if references(*latest)!=references(*baseline)and references(*latest)!=references(*expected):raise RuntimeError('existing accessory routing changed')
    reports={}
    for tag,r in jobs.items():
        vv=r['version'] if r['kind']=='Robe'else r['dest'].split('/Contact27/')[1].split('/')[0]
        audit=reports.setdefault(vv,read(deliver/(vv+'.json')))if vv not in reports else reports[vv]
        evidence=audit[tag]
        if evidence['issues'] or evidence['digest']!=r['saved']:raise RuntimeError(('audit',tag))
        if sha(disk(r['dest']))!=r['saved']or sha(disk(r['source']))!=r['sha256']:raise ValueError(tag)
        if sha(Path(r['file']))!=r['patch']:raise RuntimeError('patch changed')
    for k,entry in signed['resolved'].items():
        if sha(disk(entry['ref']))!=entry['sha256']:raise RuntimeError('garment changed '+entry['ref'])
    runs={}
    for k,target in zip(tables,expected):
        path=DATA/(k+'.json');raw=path.read_bytes();doc=json.loads(raw)
        for r in patches[k]:
            p=r['field'];h=parent(doc,p)
            if h.get(p[-1])not in (r['old'],r['new']):raise ValueError('conflict '+str(p))
            h[p[-1]]=r['new']
        runs[k]=(path,raw,doc)
    pb,mo,items=[runs[k][2]for k in tables]
    if references(pb,mo,items)!=references(*expected):raise ValueError('destination set')
    for sex in rigs:
        if rigged(pb,sex)['outfits']!=rigged(expected[0],sex)['outfits']:raise ValueError('contact data changed')
        if rigged(mo,sex)['items'][sets[7]['pieces'][1]]!=rigged(expected[1],sex)['items'][sets[7]['pieces'][1]]:raise ValueError('robe changed')
        for it in belts:
            if rigged(mo,sex)['items'][it]!=rigged(expected[1],sex)['items'][it]:raise ValueError('belt changed')
        for g in sets:
            now=outfit(rigged(mo,sex),rigged(pb,sex),sex,g)
            if now!=outfit(rigged(expected[1],sex),rigged(expected[0],sex),sex,g):raise ValueError('outfit changed')
    assessment=read(art/ver/'assessment.json')
    for metric in ['full','strap','saddle','pads']:
        old=sum(z[metric]['under']for k in assessment['After'].values()for z in k.values())
        new=sum(z[metric]['under']for k in assessment[ver].values()for z in k.values())
        if new>=old:raise RuntimeError(('missed contact improvement',metric,old,new))
    for k,(path,raw,doc) in runs.items():
        if not patches[k]:continue
        if path.read_bytes()!=raw:raise RuntimeError('concurrent change')
        snap=version/'BeforePublish'/path.name
        snap.parent.mkdir(exist_ok=True,parents=True)
        if not snap.exists():snap.write_bytes(raw)
    report={}
    for k,(path,raw,doc) in runs.items():
        if not patches[k]:continue
        if json.loads(raw)!=doc:
            if k=='player_body':report['transaction']=config_transaction.commit(path,raw,doc,owned_paths=[tuple(e['field'])for e in patches[k]],producer=__file__)
            else:commit_json(path,raw,doc)
        if read(path)!=doc:raise RuntimeError('saved readback '+k)
        report[k]=dict(before=hashlib.sha256(raw).hexdigest(),new=sha(path),fields=len(patches[k]))
        save(version/'progress.json',report)
    report.update(status='saved_and_integrated',published=datetime.datetime.now(datetime.timezone.utc).isoformat(),version=ver)
    save(version/'published.json',report)
    save(version/'saved_assets.json',jobs)
    print('CARRY_CONTACT_INTEGRATED',len(jobs),[(n,len(r))for n,r in patches.items()])
def register(ver):
    root=ac/ver/'BackpackFit'
    os.environ['BACKPACK_FIT_RUN_DIR']=str(root)
    os.environ['BACKPACK_FIT_CLEAN_BASE']='0'
    sys.path.insert(0,str(P/'Tools/BackpackFit'))
    from pending import REG,signatures
    if read(ac/ver/'published.json')['status']!='saved_and_integrated':raise ValueError('not integrated')
    motion=read(art/ver/'native_contacts.json')
    if 'Frozen settled' in str(motion.get('scope','')) or not motion['passed']or not motion['gravity_movement_check']or len(motion['cases'])!=210 or motion['fallback_cases']!=14:raise RuntimeError('contact component evaluation')
    rows=contact_map(ver)
    runpy.run_path(str(P/'Tools/BackpackFit/prepare.py'),run_name='__main__')
    plan=read(root/'plan.json')
    mounted={r['dest']for r in read(ac/ver/'applied.json').values()}
    eligible=[]
    for r in plan['rows']:
        key=(r['rig'],r['item'],r['shirt'])
        q=rows[key]
        if q['harness']!=r['mesh']or q['rigid_mesh']!=(r.get('rigid_mesh')or ''):raise ValueError(key)
        if r['mesh']in mounted or r.get('rigid_mesh')in mounted or r.get('garment')in mounted:eligible.append(r)
    plan['rows']=eligible
    updates=signatures(plan)
    raw=REG.read_bytes()
    doc=json.loads(raw)
    snap=root/'registry_before.json'
    if not snap.exists():snap.write_bytes(raw)
    changed=[dict(route=k,old=doc['routes'].get(k),new=v)for k,v in updates.items()if doc['routes'].get(k)!=v]
    if not (root/'affected.json').exists():save(root/'affected.json',dict(routes=list(updates),changes=changed))
    if changed:
        doc['routes'].update(updates)
        doc['revision']='Wardrobe20261226_'+ver
        commit_json(REG,raw,doc)
    if read(REG)!=doc:raise RuntimeError('registry conflict')
    print('CARRY_CONTACT_REGISTERED',len(eligible),len(changed))
if __name__=='__main__':{'publish':publish,'register':register}[sys.argv[1]](sys.argv[2])
