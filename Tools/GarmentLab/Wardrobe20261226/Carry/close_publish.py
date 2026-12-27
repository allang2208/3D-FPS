"""Publish only candidates that survived readback with an exact donor match. No gameplay tables change."""
from close_stage import *
import runpy
def publish():
    changes=root/'applied.json'
    jobs=read(root/'jobs.json')
    digests=read(root/'candidatesR2.json')
    geo=read(work/'Close27/geometry.json')
    pressure=read(work/'Close27/contact.json')
    assert set(geo)==set(jobs)==set(read(root/'stage_check.json'))==set(digests)
    reviewed={q['key'] for records in pressure['cases'].values()for q in records.values()}
    keep=read(work/'Close27/decision.json')
    assert set(keep)==set(jobs)
    applied=read(changes) if changes.exists()else {}
    for k,r in jobs.items():
        if not keep[k]['publish']:continue
        assert not geo[k]['issues']and k not in pressure['inspect'],k
        p=r['ref']
        if r['kind']=='web':
            assert p.startswith('/Game/Characters/BackpackFit20261024/')and '/SK_Web_'in p
            if 'Charcoal'not in p and 'bare'not in p.lower()and 'default'not in p.lower():assert k in reviewed,k
        elif r['kind']=='pickup':assert p.split('/')[-1]in ('SM_Boots','SM_Cargo')and '/Pickups/'in p
        elif r['kind']=='usage':assert p.startswith('/Game/Characters/PortableBackpackAlice20261019/M_Alice_')
        else:raise ValueError(r)
        assert sha(packfile(p))==digests[k]and sha(Path(r['backup']))==r['source']
        if sha(disk(p))not in (r['source'],digests[k]):raise RuntimeError('concurrent edit '+p)
    cfg=[table(k)for k in ('player_body','modular_outfits','items')]
    if references(*cfg)!=references(*read3('Contact27'))or roster()!=sets:raise RuntimeError('routing changed')
    for k,r in jobs.items():
        if not keep[k]['publish']:continue
        path=disk(r['ref'])
        if sha(path)!=digests[k]:
            tmp=path.with_suffix('.close27.'+str(os.getpid())+'.tmp')
            if tmp.exists():raise RuntimeError(tmp)
            shutil.copyfile(packfile(r['ref']),tmp)
            if sha(tmp)!=digests[k]or sha(path)!=r['source']:raise RuntimeError(r)
            tmp.replace(path)
        assert sha(path)==digests[k]
        applied[k]=dict(r,final=digests[k],before_bytes=Path(r['backup']).stat().st_size,final_bytes=path.stat().st_size,actual=str(path.resolve()))
        save(changes,applied)
    print('CARRY_PATCHED',len(applied))
def register():
    changes=read(root/'applied.json')
    assert all(sha(disk(q['ref']))==q['final']for q in changes.values())
    for name in ('native_contacts','native_lifecycle'):
        doc=read(review_dir/(name+'.json'))
        assert doc['passed']and len(doc['cases'])==210
    plan_dir=root/'BackpackFit'
    os.environ['BACKPACK_FIT_RUN_DIR']=str(plan_dir)
    os.environ['BACKPACK_FIT_CLEAN_BASE']='0'
    sys.path.insert(0,str(P/'Tools/BackpackFit'))
    from pending import REG,signatures
    runpy.run_path(str(P/'Tools/BackpackFit/prepare.py'),run_name='__main__')
    plan=read(plan_dir/'plan.json');live=contact_map('Close27')
    for r in plan['rows']:
        q=live[r['rig'],r['item'],r['shirt']]
        assert q['harness']==r['mesh']and (r.get('rigid_mesh')or '')==q['rigid_mesh']
    plan['rows']=[r for r in plan['rows']if key(r['mesh'])in changes]
    edits=signatures(plan)
    raw=REG.read_bytes();doc=json.loads(raw)
    log=[]
    for route,q in edits.items():
        old=doc['routes'][route]
        if old==q:continue
        if q['sources']!=old['sources']:raise RuntimeError('prior body changed '+route)
        log.append(dict(route=route,previous=old,replacement=q))
    if log:
        snapshot=plan_dir/'affected.json'
        if not snapshot.exists():save(snapshot,log)
        doc['revision']='Wardrobe20261226_Close27'
        doc['routes'].update(edits)
        commit_json(REG,raw,doc)
    assert all(read(REG)['routes'][k]==v for k,v in edits.items())
    print('CARRY_FIT_SIGNATURES',len(log),len(edits))
if __name__=='__main__':{'publish':publish,'register':register}[sys.argv[1]]()
