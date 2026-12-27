"""Last receipt for distance waists and smooth pocket walls. Leave the original publication immutable."""
from binding import *
from metrics import unpack
import numpy as np
from shutil import copyfile
from scipy.spatial.transform import Rotation
def final_plan():
    source=ac/'R1'
    dest=ac/'Finish'
    dest.mkdir(parents=True,exist_ok=True)
    links=read(source/'replacements.json')
    recipes=read(source/'surface_jobs.json')
    merged=read(source/'smooth.json')
    assert len(recipes)==len(merged)==30
    prev=source/'replacements_pre_surface.json'
    if not prev.exists():save(prev,links)
    rig={ (r['sex'],r['shirts'][0]):r for r in aliases() if r['kind'].endswith('Harness') and r['item']==bags[4] }
    for r in recipes:
        ref=r['id'];s=r['shirts'][0]
        web=rig[r['sex'],s]
        mount=rigged(read(ac/'After/player_body.json'),r['sex'])['outfits'][bags[4]]
        R=Rotation.from_quat(mount['rigid_pack']['rotation_quat']).as_matrix()
        patch=np.fromfile(r['file'],'f').reshape(-1,6)
        cloud=(patch[:,:3]+patch[:,3:])@R.T+web['location']
        support=dict(web['support'],bounds_min=cloud.min(0).tolist(),bounds_max=cloud.max(0).tolist())
        merged[web['id']]=dict(support=support)
    links.update(merged)
    save(source/'replacements.json',links)
    stage('Finish')
def proof():
    q=read(art/'Finish/audit.json')
    if q['errors']or q['original_entries']!=151 or q['jobs']!=397:raise RuntimeError('mesh errors')
    src=read(art/'After/corners.json')
    if len(src)!=298 or any(l['moved_more_than_1um'] or l['cpd_mismatch']or l['skin_delta_over_4e5'] for m in src.values()for l in m):raise RuntimeError('donor attribute check')
    eq=[]
    for r in aliases():
        if r['skin']and key(r['dest'])not in src:raise ValueError('missing corners')
        if not r.get('prior_dest'):continue
        a,b=r['prior_dest'],r['dest']
        ba,x=unpack(key(a),True);bb,y=unpack(key(b),True)
        if ba!=bb or not all(np.array_equal(x[k],y[k])for k in ['sec','t','v','normal','tex','w']):raise ValueError('LOD0 shape changed '+a)
        def rgba(n):
            with (cache/'Masks'/(key(n)+'.rgba')).open('rb')as f:return f.read(4*len(x['v']))
        if rgba(a)!=rgba(b):raise ValueError('LOD0 mask drift')
        eq.append(dict(old=a,new=b,matched_vertices=len(x['v'])))
    assert len(eq)==28
    save(ac/'Finish/equivalent.json',eq)
def swap():
    proof()
    state=ac/'Finish'
    revisions={}
    for name in tables:
        a=read(ac/'After'/(name+'.json'));b=read(state/(name+'.json'))
        path=DATA/(name+'.json')
        raw=path.read_bytes();current=json.loads(raw)
        edits=[]
        for p,prior,value in fields(a,b):
            if name=='modular_outfits':
                if p[-2]not in ('rig_meshes','owner_body_meshes')or '/R1/Far/' not in value:raise ValueError(p)
            elif name=='player_body':
                if bags[4] not in p or not any(k in p for k in ('support','support_by_shirt','mesh','mesh_by_shirt')):raise ValueError(p)
            else:raise ValueError(p)
            old=parent(current,p)
            if old[p[-1]]not in (prior,value):raise RuntimeError('external change '+str(p))
            old[p[-1]]=value
            edits.append(dict(field=list(p),old=prior,new=value))
        file=state/'BeforePublish'/path.name
        file.parent.mkdir(exist_ok=True,parents=True)
        if not file.exists():file.write_bytes(raw)
        revisions[name]=(path,raw,current,edits)
    expected=references(*read3('Finish'))
    assert references(*(r[2]for r in revisions.values()))==expected
    for k,x in read(state/'inventory.json')['assets'].items():
        if sha(disk(x['ref']))!=x['sha256']:raise RuntimeError(x['ref'])
    assert len(revisions['modular_outfits'][3])==56
    save(state/'incremental.json',{n:r[3]for n,r in revisions.items()})
    result={}
    for name,(path,raw,doc,edits)in revisions.items():
        if doc!=json.loads(raw):
            if name=='player_body':
                result['transaction']=config_transaction.commit(path,raw,doc,owned_paths=[tuple(e['field'])for e in edits],producer=__file__)
            else:commit_json(path,raw,doc)
        if read(path)!=doc:raise RuntimeError(path)
        result[name]=dict(fields=len(edits),before=hashlib.sha256(raw).hexdigest(),new=sha(path))
        save(state/'progress.json',result)
    result.update(status='saved_and_integrated',published_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
    save(state/'published.json',result)
    print('CARRY_FINAL',[(n,len(r[3]))for n,r in revisions.items()])
def roll():
    # Once the refreshed motion report is present, every subsequent capture reads the new snapshots.
    current=ac/'After'
    dst=current/'PreDistance'
    dst.mkdir(exist_ok=True,parents=True)
    motion=read(art/'Finish/native_contacts.json')
    assert motion['passed']and len(motion['cases'])==210 and motion['fallback_cases']==14
    for f in ['player_body.json','modular_outfits.json','items.json','inventory.json','changes.json','original151.json','published.json']:
        if not (dst/f).exists():copyfile(current/f,dst/f)
        save(current/f,read(ac/'Finish'/f))
    for f in ['metrics.json','audit.json','native_contacts.json','capture.json']:
        prev=art/'After/PreDistance'/f
        if not prev.exists():save(prev,read(art/'After'/f))
        save(art/'After'/f,read(art/'Finish'/f))
    for p in (cache/'After').glob('*_LOD*.json'):
        if not (cache/'PreDistance'/p.name).exists():save(cache/'PreDistance'/p.name,read(p))
    print('CARRY_RELOAD',len(motion['cases']))
def sync():
    measures=list((cache/'Finish').glob('*_LOD*.json'))
    assert len(measures)==24
    for p in measures:save(cache/'After'/p.name,read(p))
    print('CARRY_FINAL_SURVEYS',len(measures))
if __name__=='__main__':{'stage':final_plan,'publish':swap,'roll':roll,'sync':sync}[sys.argv[1]]()
