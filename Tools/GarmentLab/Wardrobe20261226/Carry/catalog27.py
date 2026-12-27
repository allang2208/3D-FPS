"""Reference both prior and current real photographs, including a clearly labeled archive for retained assets."""
from evidence27 import *
from PIL import Image,ImageStat
def viewdata():
    d=read(art/'Compare/index.json')
    jobs=read(stage/'applied.json')
    saved={r['source_key']:r for r in jobs.values()}
    past=read(ac/'After/inventory.json')
    new=read(stage/'inventory.json')
    boards=read(stage/'schedule.json')
    current_cases={r['code']for r in boards['cases']}
    shots=read(deliver/'Studio/cases.json')
    old=read(art/'After/Studio/cases.json')
    combo=read(deliver/'Combined/cases.json')
    old_combo=read(art/'After/Combined/cases.json')
    assert set(shots)==current_cases and set(combo)==set(old_combo)and len(combo)==26
    tables=[read3(v)for v in ('After','Contact27')]
    source=d['cases']
    for row in source.values():row['historic']=True
    levels={}
    robes=[]
    for k,r in saved.items():
        sub=r['dest'].split('/Contact27/')[1].split('/')[0]
        if sub not in levels:levels[sub]=read(deliver/(sub+'.json'))
        v=levels[sub][r['id']]
        dest=key(r['dest'])
        rec=d['assets'].get(k,{})
        prev=rec.get('after')
        if r['kind']=='Robe':
            robes.append(dest)
            from metrics import metrics
            prior=metrics(r['source_key'])
            assert prior['sha256']==r['sha256']
            prev=[q['triangles']for q in prior['lods']]
        assert prev and (r['kind']=='Robe'or rec['dst']==r['source'].split('.')[0])
        d['assets'][dest]=dict(i=rec.get('i'),role=rec.get('role','蓝色法师袍 · '+('本地角色'if r['id'].endswith('owner')else '世界模型')),src=r['source'].split('.')[0],dst=r['dest'].split('.')[0],prior=prev,after=[q['triangles']for q in v['levels']])
    def changes(old,new):
        keys=[]
        for a,b in zip(old['selected'],new['selected']):
            if a==b:continue
            assert a and b and saved[key(a)]['dest']==b
            if key(b)not in keys:keys.append(key(b))
        if old['wear']!=new['wear']:
            assert new['group']=='blue_mage'and new['rig']=='Kaitlin'
            keys.extend(robes)
        return keys
    def records_for(a,b):
        # A robe or rigid insert can change while the harness being looked up remains the same.
        keys=changes(a,b)
        for prior,current in zip(a['selected'],b['selected']):
            if not prior or prior!=current:continue
            k=key(prior);label='same_'+k
            if label not in d['assets']:
                donor=copy.deepcopy(d['assets'][k])
                donor.update(prior=donor['after'],src=donor['dst'],role=donor['role']+' · 沿用')
                d['assets'][label]=donor
            keys.append(label)
        return list(dict.fromkeys(keys))
    def verify(q,row,t):
        it=row['item']
        assert q['mesh']==row['selected'][0]
        if it in bags:assert q['cargo']==row['selected'][1]
        if it==belts[-1]:
            assert q['arrows']==5
            assert q['tips']==route(t[1],row['rig'],it,row['shirt'])['quiver_motion']['arrow_tips']
        if 'garment'in q:assert q['garment']==row['wear']['shirt']
    stats={(v,pose):read(art/v/'Measurements'/(pose+'_LOD0.json'))for v in ('After','Contact27')for pose in ('Rifle.Idle','Crouch.Idle')}
    def metric(row):
        sid='/'.join([row['rig'],row['group'],row['item']])
        values=[]
        for pose in ('Rifle.Idle','Rifle.Idle','Crouch.Idle'):
            strings=[]
            for k,caption in ([('full','腰带')]if row['item']in belts else [('strap','胸背带'),('saddle','肩顶'),('pads','背垫')]):
                x=[stats[v,pose][sid][k]for v in ('After','Contact27')]
                strings.append(caption+'  '+' → '.join(('%.2f%%'%(100*q['penetrating']/q['n']))if q['n']else '无采样'for q in x))
            values.append('　·　'.join(strings))
        return values
    d['retained']=[k for k in d['worn']+d['extra'] if k not in current_cases]
    d['worn']=[];lookup={}
    for a,b in zip(past['rows'],new['rows']):
        code='_'.join([b['group'],b['rig'],b['item']])
        lookup[code]=(a,b)
        verify(old[code],a,tables[0])
        rec=changes(a,b)
        if code not in current_cases:
            assert not rec
            continue
        assert rec and shots[code]['garment']==b['wear']['shirt']
        verify(shots[code],b,tables[1])
        d['worn'].append(code)
        source[code].update(records=records_for(a,b),stats=metric(b),historic=False)
    assert len(d['worn'])==len(current_cases)
    for code,q in combo.items():
        previous=old_combo[code]
        assert all(q[k]==previous[k]for k in ('belt','pack','group','sex'))
        payload=[]
        for j,s in enumerate(['belt','pack']):
            a,b=lookup[code+'_'+q[s]]
            verify(previous['meshes'][j],a,tables[0])
            verify(q['meshes'][j],b,tables[1])
            payload.extend(records_for(a,b))
        source[code].update(historic=False,records=list(dict.fromkeys(payload)))
    profiles=read(deliver/'Profiles/cases.json')
    diag=[]
    for code,rec in profiles.items():
        name=code+'_'+rec['item']
        a,b=lookup[name];verify(rec['gear'],b,tables[1])
        base=copy.deepcopy(source[name]);assert not base['historic']
        base.update(diag=True,views=['下蹲 · 前侧','下蹲 · 侧面','下蹲 · 后侧','持枪 · 前侧','持枪 · 侧面','持枪 · 后侧'],
            pics=[code+'_'+p+'_'+str(i)for p in ('CrouchIdle','RifleIdle')for i in range(3)],stats=[base['stats'][2]]*3+[base['stats'][0]]*3)
        base['name']='局部复查　/　'+base['name']
        tag='diag_'+code
        source[tag]=base;diag.append(tag)
    d['extra']=['blue_mage_Kaitlin_ue_melee_combat_belt',*diag,'heavy_tactical_Kaitlin_ue_pathfinder_backpack','modern_tactical_Kaitlin_ue_expedition_backpack']
    assert all(not source[k]['historic']for k in d['extra']) and len(d['retained'])==125
    for row in d['originals']:
        row['keys'].sort(key=lambda k:source[k]['historic'])
        assert all(k in source for k in row['keys'])
        for code in row['keys']:
            assert any(d['assets'][asset_id].get('i')==row['index']for asset_id in source[code]['records']),(code,row['index'])
    return d
def photographs(d):
    evidence={};suspect=[];identical=[]
    for sub,previous,after,count in [('Studio',art/'After/Studio',deliver/'Studio',3*len(d['worn'])),('Combined',art/'After/Combined',deliver/'Combined',78),('Profiles',deliver/'Diagnosis',deliver/'Profiles',18)]:
        old=read(previous/'cameras.json');now=read(after/'cameras.json')
        assert len(now)==count,(sub,len(now),count)
        for stem,camera in now.items():
            assert camera==old[stem],(stem,camera,old[stem])
            identity=sub+'/'+stem
            row=dict(camera=camera)
            for version,folder in [('previous',previous),('current',after)]:
                path=folder/(stem+'.png')
                with Image.open(path)as img:img.verify()
                with Image.open(path)as img:
                    assert img.size==(1080,864)
                    stat=ImageStat.Stat(img.convert('L')).stddev[0]
                    if stat<8:suspect.append([identity,version,stat])
                row[version]=sha(path)
            if row['previous']==row['current']:identical.append(identity)
            evidence[identity]=row
    want={('Profiles/'if r.get('diag')else '')+pic for r in d['cases'].values()if not r['historic']for pic in r['pics']}
    assert set(evidence)==want
    save(gallery/'cameras.json',dict(count=len(evidence),identical=identical,inspect=suspect,pairs=evidence))
    return dict(singles=len(d['worn'])*3,simultaneous=78,detail=18,pairs=len(evidence),identical=identical,inspect=suspect)
def make():
    data=viewdata()
    info=read(gallery/'packages.json')
    info.update(assessment())
    pics=photographs(data)
    info.update(photos=pics)
    save(gallery/'report.json',info)
    save(gallery/'index.json',data)
    template=(tools/'gallery27.html').read_text(encoding='utf-8-sig')
    (gallery/'index.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')),encoding='utf-8')
    print('CARRY_GALLERY',pics['pairs'],len(pics['identical']),pics['inspect'][:4])
if __name__=='__main__':make()
