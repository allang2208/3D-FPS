"""Install only exact reloaded fits, preserving the previous generation, other routes and handling settings."""
from hand_base import *
import runpy
sys.path.insert(0,str(P/'Tools/PlayerBody'))
import config_transaction
def parent(doc,p):
    for k in p[:-1]:doc=doc[k]
    return doc
def source_frames(alljobs):
    data=read(art/'Hand27Before/Studio/cases.json')
    cameras=read(art/'Hand27Before/Studio/cameras.json')
    assert len(data)==len(cameras)==92
    for k,r in alljobs.items():
        for view in ('ABCD'if r['kind']=='web'else 'XY'):
            name=r['code']+'_'+view
            assert data[name]['key']==k and data[name]['sha256']==r['source'] and name in cameras
            assert (art/'Hand27Before/Studio'/(name+'.png')).stat().st_size>15000
def publish():
    alljobs=read(root/'jobs.json')
    source_frames(alljobs)
    chosen=read(hand/'selected.json')
    assert len(chosen)==len(alljobs)==32 and set(chosen)==set(alljobs)
    face=read(hand/'faces.json')
    assert len(face['records'])==14 and not face['flags']
    assert len(read(hand/'cross.json'))==len(read(hand/'opposite.json'))==14
    display=read(hand/'display.json')
    assert len(display)==18 and all(not r['warnings']for r in display.values())
    path=DATA/'player_body.json'
    raw=path.read_bytes()
    body=json.loads(raw)
    base,mo,items=read3('Hand27Before')
    def clothing(doc):
        # Independent weapon view models can be added while these 3P meshes are staged.
        import copy
        obj=copy.deepcopy(doc)
        for entry in [obj,*obj.get('body_variants',{}).values()]:
            if 'profiles'in entry:
                entry['profiles']={k:v for k,v in entry['profiles'].items()if not k.startswith('/Game/Weapons/')}
        return obj
    if clothing(table('modular_outfits'))!=clothing(mo) or roster()!=sets:raise ValueError('Clothing changed')
    prior=read(root/'Pass1/published.json') if (root/'Pass1/published.json').exists()else {}
    current=table('items')
    edits=[];files={};checks={}
    for k,v in chosen.items():
        tr=root/v
        r=read(tr/'jobs.json')[k]
        donor=alljobs[k]
        assert r['source']==donor['source']and r['ref']==donor['ref']
        proof=read(hand/(v+'_check.json'))[k]
        if proof['issues']:raise RuntimeError(('hold',r['name'],proof['issues']))
        saved=read(tr/'saved.json')[k]
        assert saved['digest']==proof['digest']==sha(Path(saved['file']))
        assert sha(Path(r['backup']))==donor['source']
        if r['kind']=='web':
            if sha(disk(r['ref']))!=r['source']or sha(Path(r['patch']))!=r['patch_sha']:raise RuntimeError(k)
            assert saved['ref']==r['dest']and r['dest'].startswith('/Game/Characters/BackpackFit20261024/Hand27/'+v+'/')
            field=(['body_variants','kaitlin']if r['sex']=='Kaitlin'else [])+['outfits',r['item'],'world_mesh_by_shirt',r['shirt']]
            original=parent(base,field)[field[-1]]
            assert original.split('.')[0]==r['ref']
            after=r['dest']+'.'+r['name']
            h=parent(body,field)
            if h[field[-1]]not in (original,after):
                prev=prior[k]
                assert h[field[-1]]==prev['installed']+'.'+r['name']and sha(disk(prev['installed']))==prev['final'],field
            h[field[-1]]=after
            edits.append(dict(field=field,old=original,new=after))
            parent(base,field)[field[-1]]=after
        else:
            assert saved['ref']==r['ref']
            for f in ('world_mesh','ue_equipment_icon_mesh','ue_icon_pitch','ue_icon_yaw','ue_icon_roll'):
                assert current[r['item']].get(f)==items[r['item']].get(f)
        f=disk(saved['ref'])
        allowed=(saved['digest'],r['source'])if r['kind']=='display'else (saved['digest'],)
        if f.exists()and sha(f)not in allowed:raise RuntimeError('newer package '+str(f))
        files[k]=dict(r,version=v,installed=saved['ref'],final=saved['digest'],staged=saved['file'],actual=str(f.resolve()))
        checks[k]=proof
    assert len(edits)==14
    for sex in rigs:
        assert rigged(body,sex)['outfits']==rigged(base,sex)['outfits']
    save(root/'patch.json',edits);save(pictures/'verified.json',checks)
    for k,r in files.items():
        f=disk(r['installed'])
        if f.exists()and sha(f)==r['final']:continue
        f.parent.mkdir(parents=True,exist_ok=True)
        temp=f.with_suffix('.'+str(os.getpid())+'.hand27tmp')
        if temp.exists():raise RuntimeError(temp)
        shutil.copyfile(r['staged'],temp)
        assert sha(temp)==r['final']
        if r['kind']=='web':
            if f.exists():raise RuntimeError(f)
            temp.rename(f)
        else:
            if sha(f)!=r['source']:raise RuntimeError('source changed '+k)
            temp.replace(f)
        assert sha(f)==r['final']
    save(root/'saved_assets.json',files)
    if json.loads(raw)!=body:
        tx=config_transaction.commit(path,raw,body,owned_paths=[tuple(x['field'])for x in edits if parent(json.loads(raw),x['field'])[x['field'][-1]]!=x['new']],producer=__file__)
        save(root/'transaction.json',tx)
    for d in edits:assert parent(table('player_body'),d['field'])[d['field'][-1]]==d['new']
    save(ac/'Hand27After/player_body.json',body)
    save(root/'published.json',files)
    save(root/'selection.json',chosen)
    for name in ['faces','opposite','cut_baseline','camera_edges','cross','display']:
        if (hand/(name+'.json')).exists():save(root/(name+'.json'),read(hand/(name+'.json')))
    print('HAND27_APPLIED',len(files),len(edits))
def register():
    files=read(root/'published.json')
    changed={k:r for k,r in files.items()if r['kind']=='web'}
    active=table('player_body')
    for d in read(root/'patch.json'):
        assert parent(active,d['field'])[d['field'][-1]]==d['new']
    for k,r in files.items():
        assert sha(disk(r['installed']))==r['final'] and sha(Path(r['backup']))==r['source']
    check=read(art/'Hand27After/native_contacts.json')
    old=contact_map('Close27')
    new=contact_map('Hand27After')
    assert check['passed']and check['gravity_movement_check']and len(new)==210 and len(old)==210 and check['fallback_cases']==14
    transitions={}
    for index,x in old.items():
        y=new[index]
        if not all(y[z]for z in ['gravity_applied','separation_within_limit','stop_settled']):raise ValueError(index)
        for z in ['rigid_mesh','gravity_mode','current_and_previous_wpo','rigid_location','rigid_rotation_quat']:
            if x.get(z)!=y.get(z):raise RuntimeError((index,z))
        if x['harness']!=y['harness']:
            k=key(x['harness'])
            assert changed[k]['installed']==y['harness'].split('.')[0]
            transitions[k]=list(index)
    assert len(transitions)==len(changed)==14
    save(pictures/'contacts.json',dict(count=len(new),unchanged_motion=len(new),changed=transitions,passed=check['passed']))
    directory=root/'BackpackFit'
    os.environ['BACKPACK_FIT_RUN_DIR']=str(directory)
    os.environ['BACKPACK_FIT_CLEAN_BASE']='0'
    sys.path.insert(0,str(P/'Tools/BackpackFit'))
    from pending import REG,signatures
    runpy.run_path(str(P/'Tools/BackpackFit/prepare.py'),run_name='__main__')
    plan=read(directory/'plan.json')
    for r in plan['rows']:
        q=new[r['rig'],r['item'],r['shirt']]
        assert q['harness']==r['mesh'] and q['rigid_mesh']==(r.get('rigid_mesh')or '')
    plan['rows']=[r for r in plan['rows'] if [r['rig'],r['item'],r['shirt']]in transitions.values()]
    assert len(plan['rows'])==14
    update=signatures(plan)
    raw=REG.read_bytes();doc=json.loads(raw)
    adjustments=[]
    for k,x in update.items():
        old=doc['routes'][k]
        if x==old:continue
        if x['sources']!=old['sources']:raise RuntimeError('parallel garment edit '+k)
        adjustments.append(dict(route=k,previous=old,replacement=x))
    if adjustments:
        if (root/'Pass1/affected.json').exists():
            original=read(root/'Pass1/affected.json')
            for entry in original:
                key_=entry['route']
                assert doc['routes'][key_] in (entry['replacement'],update[key_])
                entry['replacement']=update[key_]
            save(directory/'revision.json',adjustments)
            save(directory/'affected.json',original)
        elif not (directory/'affected.json').exists():save(directory/'affected.json',adjustments)
        doc['routes'].update(update);doc['revision']='Wardrobe20261226_Hand27'
        commit_json(REG,raw,doc)
    live=read(REG)
    assert all(live['routes'][k]==x for k,x in update.items())
    print('HAND27_REGISTERED',len(adjustments))
if __name__=='__main__':{'publish':publish,'register':register}[sys.argv[1]]()
