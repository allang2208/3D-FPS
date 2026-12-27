"""Single follow-up for the six heavy tactical harnesses, using independent UE reads and camera rays."""
from routes27 import *
from fit_scan import *
from trace import ray,hits,refs
from web27 import phase
from schedule27 import build
from release27 import register
version='Carrier27'
batchid='Contact27_CarrierEdge'
out=ac/version
images=art/version
sex='Kaitlin';g=sets[6];s=g['pieces'][1]
def protect(path,backup):
    backup.parent.mkdir(exist_ok=True,parents=True)
    if not backup.exists():shutil.copyfile(path,backup)
def prepare():
    if (out/'published.json').exists():raise RuntimeError('already active')
    jobs=read(stage/batchid/'saved.json')
    audit=read(deliver/(batchid+'.json'))
    first=read(stage/'saved_assets.json')
    assert len(jobs)==6 and all(not audit[k]['issues']for k in jobs)
    pb,m,it=read3('Contact27')
    before=read(deliver/'native_contacts.json')
    now=copy.deepcopy(before);now['scope']='Frozen settled field for six revised harnesses. Replace before registration.'
    edits=[]
    for k,new in jobs.items():
        old=first[k]
        for p in ['item','sex','source','shirts','weights','support']:
            assert old.get(p)==new.get(p)
        assert new['sex']==sex and new['shirts']==[s] and sha(disk(new['dest']))==audit[k]['digest']==new['saved']
        item=new['item']
        field=['body_variants','kaitlin','outfits',item,'world_mesh_by_shirt',s]
        target=parent(pb,field)
        assert target[s]==old['dest']
        edits.append(dict(field=field,old=old['dest'],new=new['dest']))
        target[s]=new['dest']
        q=next(r for r in now['cases']if r['rig'].capitalize()==sex and r['shirt']==s and r['item']==item)
        assert q['harness']==old['dest']
        q['harness']=new['dest']
    for k,doc in zip(tables,[pb,m,it]):save(out/(k+'.json'),doc)
    snap=read(stage/'inventory.json')
    for r in snap['rows']:
        if r['rig']==sex and r['group']==g['id']and r['item']in bags:r['selected']=packref(pb,sex,r['item'],s)
    for e in edits:
        prior=snap['assets'].pop(key(e['old']))
        ref=e['new'];a=disk(ref)
        snap['assets'][key(ref)]=dict(ref=ref.split('.')[0],sha256=sha(a),size=a.stat().st_size,paths=prior['paths'])
    save(out/'inventory.json',snap);save(out/'patch.json',edits);save(out/'applied.json',jobs)
    save(images/'native_contacts.json',now);save(images/'provisional.json',now)
    compare()
def compare():
    earlier=contact_map('Contact27');later=contact_map(version)
    report={};totals=np.zeros((2,3),int)
    for pose in phase:
        field=fields('Before',sex,g,pose)
        for level in range(4):
            for row in read(out/'applied.json').values():
                k=(sex,row['item'],s);head='/'.join((pose,str(level),row['item']))
                results=[]
                for i,q in enumerate([earlier[k],later[k]]):
                    data=pack_points(q['harness'],sex,pose,q,field,level)
                    metrics=[sampling(v)for v in data[2:]]
                    totals[i]+=np.asarray([metrics[0]['penetrating'],metrics[1]['penetrating'],sum(t['floating']for t in metrics)])
                    results.append(metrics)
                report[head]=results
    print('CARRY_CARRIER_RECHECK',totals.tolist())
    assert totals[1,:2].sum()<totals[0,:2].sum()
    label='heavy_tactical_Kaitlin_ue_pathfinder_backpack_B'
    camera=read(deliver/'Studio/cameras.json')[label]
    examples={}
    pose=phase[1]
    for name,ref in [('panel',refs(sex,g)['shirt']),('first',earlier[sex,bags[4],s]['harness']),('revised',later[sex,bags[4],s]['harness'])]:
        v,a,_=dressed(ref,sex,pose,'spine')
        pos=transform(v,poses(sex,pose)[2])
        examples[name]=[hits(*ray(camera,x,y),pos,a['t'])[0][1]for x,y in [(572,653),(593,440)]]
    print('CARRIER_RAYS',examples)
    assert all(b<a<c for a,b,c in zip(examples['panel'],examples['revised'],examples['first']))
    save(images/'recheck.json',dict(totals=totals.tolist(),reference_camera=label,pixels=[[572,653],[593,440]],rays=examples,report=report))
def integrate():
    if (out/'published.json').exists():raise RuntimeError('published')
    verdict=read(images/'recheck.json')
    before=read(deliver/'Studio/cameras.json')
    after=read(images/'Studio/cameras.json')
    assert len(after)==18 and all(before[k]==v for k,v in after.items())
    combined=read(images/'Combined/cameras.json')
    assert len(combined)==3 and all(read(deliver/'Combined/cameras.json')[k]==v for k,v in combined.items())
    jobs=read(out/'applied.json')
    shots=read(images/'Studio/cases.json')
    for k,r in jobs.items():
        assert sha(disk(r['dest']))==r['saved'] and sha(disk(r['source']))==r['sha256']
        assert shots[g['id']+'_'+sex+'_'+r['item']]['mesh']==r['dest']
    edits=read(out/'patch.json')
    path=DATA/'player_body.json';raw=path.read_bytes();doc=json.loads(raw)
    assert references(doc,table('modular_outfits'),table('items'))==references(*read3('Contact27'))
    for edit in edits:
        p=edit['field'];q=parent(doc,p)
        if q[p[-1]]!=edit['old']:raise ValueError(p)
        q[p[-1]]=edit['new']
    assert references(doc,table('modular_outfits'),table('items'))==references(*read3(version))
    for sex_ in rigs:assert rigged(doc,sex_)['outfits']==rigged(read3(version)[0],sex_)['outfits']
    assert read(path)==json.loads(raw)
    protect(path,out/'BeforePublish/player_body.json')
    tx=config_transaction.commit(path,raw,doc,owned_paths=[tuple(e['field'])for e in edits],producer=__file__)
    assert read(path)==doc
    save(out/'published.json',dict(status='saved_and_integrated',transaction=tx,version=version,fields=len(edits),digest=sha(path),published=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print('CARRIER_PATCH_APPLIED',len(edits))
def merge():
    active=read(images/'native_contacts.json')
    assert active['passed'] and 'Frozen settled'not in str(active.get('scope','')) and len(active['cases'])==210
    prev=read(images/'provisional.json')
    def fingerprints(d):
        return {(r['rig'],r['item'],r['shirt']):[r.get(k)for k in ['harness','rigid_mesh','current_and_previous_wpo','rigid_location','rigid_rotation_quat']]for r in d['cases']}
    assert fingerprints(active)==fingerprints(prev)
    if not (out/'BackpackFit/affected.json').exists():register(version)
    assert references(*[table(n)for n in tables])==references(*read3(version))
    archive=stage/'Round1'
    for name in ['applied.json','saved_assets.json','inventory.json','schedule.json','published.json','recovery.json','player_body.json','proposed.json','BackpackFit/affected.json','original151.json']:
        protect(stage/name,archive/name)
    for name in ['native_contacts.json','confirmed.json','assessment.json']:
        protect(deliver/name,deliver/'Round1'/name)
    for sub in ['Studio','Combined']:
        src=images/sub;dst=deliver/sub
        for name in ['cameras.json','cases.json']:
            protect(dst/name,deliver/'Round1'/sub/name)
            data=read(dst/name)
            updates=read(src/name)
            if name=='cameras.json':
                for k,cam in updates.items():
                    assert data[k]==cam
                    old=dst/(k+'.png')
                    protect(old,deliver/'Round1'/sub/old.name)
                    shutil.copyfile(src/old.name,old)
                    assert sha(src/old.name)==sha(old)
            data.update(updates);save(dst/name,data)
    entries=read(archive/'applied.json')
    entries.update(read(out/'applied.json'))
    for keyname in ['applied.json','saved_assets.json']:save(stage/keyname,entries)
    for keyname in ['inventory.json','player_body.json']:save(stage/keyname,read(out/keyname))
    first=read(archive/'proposed.json')
    for r in read(out/'patch.json'):
        edit=next(e for e in first['player_body']if e['field']==r['field'])
        assert edit['new']==r['old']
        edit['new']=r['new']
    save(stage/'proposed.json',first);build()
    diff=read(archive/'BackpackFit/affected.json')
    latest=read(out/'BackpackFit/affected.json')
    for r in latest['changes']:
        item=next(t for t in diff['changes']if t['route']==r['route'])
        assert item['new']==r['old']
        item['new']=r['new']
    save(stage/'BackpackFit/affected.json',diff)
    save(deliver/'native_contacts.json',active)
    report=read(archive/'published.json')
    report.update(round1=str(archive/'published.json'),supplement=read(out/'published.json'),final_player_body_sha256=sha(DATA/'player_body.json'))
    save(stage/'published.json',report)
    save(deliver/'confirmed.json',dict(count=len(active['cases']),camera_parameters_unchanged=True,round1=str(deliver/'Round1/confirmed.json'),additional_poses=21))
    print('CARRIER_RECONCILED',len(entries),len(latest['changes']))
def merge_exclusive():
    # The render batches append the same case ledgers. Serialize their access for the brief merge.
    import ctypes
    from ctypes import wintypes as w
    dll=ctypes.WinDLL('kernel32',use_last_error=True)
    dll.CreateMutexW.argtypes=[w.LPVOID,w.BOOL,w.LPCWSTR];dll.CreateMutexW.restype=w.HANDLE
    dll.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];dll.WaitForSingleObject.restype=w.DWORD
    dll.ReleaseMutex.argtypes=[w.HANDLE];dll.CloseHandle.argtypes=[w.HANDLE]
    gate=dll.CreateMutexW(None,False,r'Local\CodexUeMcp-Port-8000')
    if not gate:raise ctypes.WinError(ctypes.get_last_error())
    try:
        if dll.WaitForSingleObject(gate,0xffffffff)not in (0,128):raise RuntimeError('studio busy')
        try:merge()
        finally:dll.ReleaseMutex(gate)
    finally:dll.CloseHandle(gate)
if __name__=='__main__':{'prepare':prepare,'integrate':integrate,'merge':merge_exclusive}[sys.argv[1]]()
