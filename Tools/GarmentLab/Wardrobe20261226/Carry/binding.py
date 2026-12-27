"""Compare-and-swap the precise worn, owner, pickup, support, and hanging routes. Preserve other edits."""
from jobs import *
import datetime
from release import fields
sys.path.insert(0,str(P/'Tools/PlayerBody'))
import config_transaction
tables=['player_body','modular_outfits','items']
def aliases(ver='R1'):
    rows=read(ac/ver/'jobs.json')
    if len(rows)!=397:raise ValueError(len(rows))
    if (ac/ver/'replacements.json').exists():
        replacements=read(ac/ver/'replacements.json')
        for row in rows:
            if row['id']in replacements:row.update(**replacements[row['id']])
    return rows
def parent(x,p):
    for k in p[:-1]:x=x[k]
    return x
def proposed(rows):
    cfg=dict(zip(tables,read3('Before')))
    expanded=collections.defaultdict(list)
    for row in rows:
        dest=row['dest'];source=row['source'];k=row['source_key']
        it=row['item']
        if key(source)!=k:raise ValueError(row['id'])
        expanded[k].append(dest)
        if row['kind']=='Companions' or row['kind'].startswith('Aux'):
            for path in before['assets'][k]['paths']:
                d=parent(cfg,path)
                if key(d[path[-1]])!=k:raise ValueError(path)
                d[path[-1]]=dest
            if row['kind']=='AuxHarness':
                gear=rigged(cfg['player_body'],row['sex'])['outfits'][it]
                shirt=row['shirts'][0]
                if 'location'in row:
                    if shirt:gear['rigid_pack']['location_by_shirt'][shirt]=row['location']
                    else:gear['rigid_pack']['location']=row['location']
                if it==bags[3]:
                    if shirt:gear['hanging_pack_by_shirt'][shirt]=row['hanging']
                    else:gear['hanging_pack']=row['hanging']
                elif shirt:gear['backpack_motion']['support_by_shirt'][shirt]=row['support']
                else:gear['backpack_motion']['support']=row['support']
            continue
        sex=row['sex'];s=row['shirts'][0]
        if it in belts:
            variant=rigged(cfg['modular_outfits'],sex)['items'][it]
            selected=variant if row['default']else variant['shirt_fit_meshes'][s]
            for mode in ['rig_meshes','owner_body_meshes']:
                if selected[mode][sex]!=source:raise RuntimeError(row['id'])
                selected[mode][sex]=dest
            if 'quiver_motion'in row:
                if it!=belts[-1]:raise ValueError(row['id'])
                selected['quiver_motion']=copy.deepcopy(row['quiver_motion'])
            continue
        outfit=rigged(cfg['player_body'],sex)['outfits'][it]
        if row['kind']=='Harness':
            if outfit['world_mesh_by_shirt'][s]!=source:raise RuntimeError(row['id'])
            outfit['world_mesh_by_shirt'][s]=dest
            if 'location'in row:outfit['rigid_pack']['location_by_shirt'][s]=row['location']
            if it==bags[3]:
                outfit['hanging_pack_by_shirt'][s]=row['hanging']
            else:
                outfit['backpack_motion']['support_by_shirt'][s]=row['support']
        elif row['kind']=='Cargo':
            pack=outfit['rigid_pack']
            if pack['mesh_by_shirt'][s]!=source:raise ValueError(row['id'])
            pack['mesh_by_shirt'][s]=dest
        else:raise ValueError(row)
    new=references(*(cfg[n]for n in tables))
    if ids & set(new):raise ValueError(('unresolved original accessory',ids & set(new)))
    if not all(key(row['dest'])in new for row in rows):raise RuntimeError('orphans')
    if not ids<=set(expanded):raise RuntimeError('omitted accessory')
    return cfg,expanded
def modified(cfg):
    edits={}
    for name,old in zip(tables,read3('Before')):
        routes=[]
        for path,a,b in fields(old,cfg[name]):
            if name=='items':
                assert path[0]in bags+belts and path[1] in ('world_mesh','ue_equipment_icon_mesh')
            else:
                i=2 if path[:2]==('body_variants','kaitlin') else 0
                if name=='player_body':
                    assert path[i]=='outfits'and path[i+1]in bags
                else:assert path[i]=='items'and path[i+1]in belts and (path[-2]in ('rig_meshes','owner_body_meshes')or (path[i+1]==belts[-1]and path[-2]=='quiver_motion'and path[-1]in ('arrow_tips','bounds_min','bounds_max','arrow_up')))
            if b is None:raise ValueError(path)
            routes.append(dict(field=list(path),old=a,new=b))
        edits[name]=sorted(routes,key=lambda r:r['field'])
    return edits
def stage(ver,save_now=True):
    rows=aliases()
    cfg,expanded=proposed(rows)
    changes=modified(cfg)
    print(len(rows),'packages covering',len(expanded),'sources; fields',[(k,len(v))for k,v in changes.items()])
    if not save_now:return
    saved=read(ac/'R1/saved.json')
    for r in rows:
        d=r['dest']
        if d not in saved or saved[d]['source']!=r['source']or saved[d]['patch']!=r['patch']:raise RuntimeError('not saved '+d)
        if sha(disk(d))!=saved[d]['sha256'] or sha(disk(r['source']))!=r['sha256']:raise RuntimeError('Package changed '+d)
    for k,x in cfg.items():save(ac/ver/(k+'.json'),x)
    inv=inventory(ver)
    for r in rows:
        if r['kind']=='Companions' or r['kind'].startswith('Aux'):continue
        for s in r['shirts']:
            choice=next(q for q in before['rows']if q['item']==r['item']and q['shirt']==s and q['rig']==r['sex'])
            assert r['source']in choice['selected']
    save(ac/ver/'changes.json',changes)
    save(ac/ver/'original151.json',[dict(i=r['index'],source=r['ref'],before=r['sha256'],destinations=[dict(ref=d,sha256=inv[key(d)]['sha256'],paths=inv[key(d)]['paths']) for d in expanded[r['key']]])for r in ledger])
def publish(ver):
    proof=read(art/ver/'audit.json')
    if proof['errors']or proof['original_entries']!=151 or proof['jobs']!=397:raise RuntimeError('readback errors')
    edits=read(ac/ver/'changes.json')
    for k,v in read(ac/ver/'inventory.json')['assets'].items():
        if sha(disk(v['ref']))!=v['sha256']:raise ValueError(v['ref'])
    plans={}
    for name in tables:
        path=DATA/(name+'.json')
        raw=path.read_bytes();doc=json.loads(raw)
        for change in edits[name]:
            route=change['field'];p=parent(doc,route)
            if p.get(route[-1])!=change['old']and p.get(route[-1])!=change['new']:raise RuntimeError('field conflict '+str(route))
            p[route[-1]]=change['new']
        plans[name]=(path,raw,doc)
    # Re-evaluate current item and gear routes. Exclude unrelated concurrent data from the patch.
    cfg=[plans[name][2]for name in tables]
    if references(*cfg)!=references(*read3(ver))or roster()!=sets:raise RuntimeError('scope changed')
    for g in sets:
        for sex in rigs:
            def worn(pb,m,_):return outfit(rigged(m,sex),rigged(pb,sex),sex,g)
            if worn(*cfg)!=worn(*read3('Before')):raise RuntimeError('outfit changed '+g['id'])
    for name,(path,raw,doc)in plans.items():
        archive=ac/ver/'BeforePublish'/path.name
        archive.parent.mkdir(exist_ok=True,parents=True)
        if not archive.exists():archive.write_bytes(raw)
        if path.read_bytes()!=raw:raise RuntimeError('concurrent edit '+name)
    report={}
    for name,(path,raw,doc)in plans.items():
        if name=='player_body':
            if json.loads(raw)!=doc:report['transaction']=config_transaction.commit(path,raw,doc,owned_paths=[tuple(e['field'])for e in edits[name]],producer=__file__)
        else:commit_json(path,raw,doc)
        if read(path)!=doc:raise RuntimeError('readback '+name)
        report[name]=dict(fields=len(edits[name]),old=hashlib.sha256(raw).hexdigest(),new=sha(path))
        save(ac/ver/'progress.json',report)
    report.update(status='saved_and_integrated',published_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
    save(ac/ver/'published.json',report)
    print('published fields',sum(len(e)for e in edits.values()))
if __name__=='__main__':
    if sys.argv[1]=='publish':publish('After')
    elif sys.argv[1]=='scope':stage('After',False)
    elif sys.argv[1]=='stage':stage('After')
    elif sys.argv[1]=='far':stage('Far')
    elif sys.argv[1]=='seat':stage('Seat')
    elif sys.argv[1]=='holster':stage('Holster')
    else:raise ValueError('mode')
