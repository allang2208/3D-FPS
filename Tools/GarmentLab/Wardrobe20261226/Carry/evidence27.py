"""Join the frozen 151-entry ledger to every derivative and check active item references on disk."""
from routes27 import *
from fit_scan import contact_map
from collections import Counter
import csv
gallery=deliver/'Compare'
gallery.mkdir(parents=True,exist_ok=True)
def ledger(rows):
    prior=read(ac/'After/original151.json')
    live=read(stage/'inventory.json')['assets']
    active={r['source_key']:r for r in rows.values()}
    links=read(art/'Compare/index.json')['originals']
    out=[]
    assert {key(p['source'])for p in prior}==ids and len(prior)==len(ids)==151
    for p in prior:
        assert p['before']==sha(disk(p['source']))
        targets=[]
        for a in p['destinations']:
            assert sha(disk(a['ref']))==a['sha256']
            r=active.get(key(a['ref']))
            ref=r['dest']if r else a['ref']
            final=live[key(ref)]
            assert final['sha256']==(r['saved']if r else a['sha256'])
            assert final['paths']==a['paths']
            targets.append(dict(previous=a['ref'],current=ref,hash=final['sha256'],updated=bool(r),paths=final['paths']))
        count=sum(t['updated']for t in targets)
        row=next(q for q in links if q['index']==p['i'])
        out.append(dict(index=p['i'],original=p['source'],sha256=p['before'],targets=targets,updated=count,images=row['keys']))
    save(stage/'original151.json',out)
    with (gallery/'资产清单.csv').open('w',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f)
        writer.writerow(['序号','原始包','原始 SHA256','本轮处理','上一轮关联包','本轮使用包','当前 SHA256','对应穿戴或展示'])
        for q in out:
            t=q['targets']
            label='复查沿用'if not q['updated']else '复查并更新 %d / %d'%(q['updated'],len(t))
            writer.writerow([q['index'],q['original'],q['sha256'],label,*['\n'.join(r[k]for r in t)for k in ('previous','current','hash')],'\n'.join(q['images'])])
    return dict(inputs=len(out),updated_inputs=sum(bool(r['updated'])for r in out),previous_packages=sum(len(q['targets'])for q in out),updated_packages=sum(r['updated']for r in out))
def current():
    latest=[table(k)for k in tables]
    expected=read3('Contact27')
    assert roster()==sets and references(*latest)==references(*expected)
    pb,mo,items=latest
    for k,doc in zip(tables,latest):
        for r in read(stage/'proposed.json')[k]:
            p=r['field'];assert parent(doc,p)[p[-1]]==r['new'],p
    inv=read(stage/'inventory.json')
    for k,a in inv['assets'].items():
        assert sha(disk(a['ref']))==a['sha256']
    for d in read(stage/'Before/reference.json')['resolved'].values():assert sha(disk(d['ref']))==d['sha256']
    raw=read(deliver/'native_contacts.json')
    assert raw['passed']and raw['gravity_movement_check']and 'Frozen settled' not in str(raw.get('scope',''))
    assert len(raw['cases'])==210 and raw['fallback_cases']==14
    poses=contact_map('Contact27')
    assert len(poses)==210
    for (sex,item,shirt),q in poses.items():
        assert q['gravity_applied']and q['stop_settled']and q['separation_within_limit']
        if shirt:assert shirt in rigged(pb,sex)['outfits'][item]['world_mesh_by_shirt']
        harness,cargo=packref(pb,sex,item,shirt)
        assert harness==q['harness']and (cargo or '')==q['rigid_mesh']
    wanted={(rig,group['id'],it)for rig in rigs for group in sets for it in belts+bags}
    assert len(inv['rows'])==len(wanted)==286 and {(q['rig'],q['group'],q['item'])for q in inv['rows']}==wanted
    for rec in inv['rows']:
        sex,it,s=rec['rig'],rec['item'],rec['shirt']
        g=next(g for g in sets if g['id']==rec['group'])
        sel=packref(pb,sex,it,s)if it in bags else [beltref(mo,sex,it,s,g['pieces'][2],owner)for owner in [False,True]]
        assert sel==rec['selected']
        if it==belts[-1]:
            assert route(mo,sex,it,s)['quiver_motion']==route(read3('After')[1],sex,it,s)['quiver_motion']
        worn=outfit(rigged(mo,sex),rigged(pb,sex),sex,g)
        under=rigged(mo,sex)['items'][s].get('underlayer_meshes',{})
        for part in ('pants','boots'):worn[part]=under.get(worn[part],worn[part])
        assert worn==rec['wear']
    changes=read(stage/'BackpackFit/affected.json')
    reg=read(P/'Tools/BackpackFit/fit_registry.json')
    for r in changes['changes']:assert reg['routes'][r['route']]==r['new']
    rows=read(stage/'saved_assets.json')
    counts=ledger(rows)
    details=[]
    audits={}
    for r in rows.values():
        sub=r['dest'].split('/Contact27/')[1].split('/')[0]
        if sub not in audits:audits[sub]=read(deliver/(sub+'.json'))
        proof=audits[sub][r['id']]
        assert proof['digest']==sha(disk(r['dest']))==r['saved'] and not proof['issues']
        details.extend(proof['levels'])
    info=dict(version='Contact27',issued=datetime.datetime.now(datetime.timezone.utc).isoformat(),originals=counts,
        installed_refs=len(inv['assets']),new=Counter(q['kind']for q in rows.values()),levels=len(details),
        read_errors={k:sum(q[k]for q in details)for k in ['degenerate','invalid_normals','invalid_bones','unbound']},
        component=dict(tested=len(poses),fallback=raw['fallback_cases'],motion=raw['passed'],registered=len(changes['routes']),changed=len(changes['changes'])),
        signed_fields={k:len(v)for k,v in read(stage/'proposed.json').items()},suits=len(sets),rigs=rigs)
    print('CARRY_CURRENT',info)
    save(gallery/'packages.json',info)
    return info
def assessment():
    records=read(deliver/'assessment.json')
    crown=read(deliver/'crown.json')
    old=read(art/'Compare/saddles.json')
    shoulder={p:[old['After_'+p]['over3cm_pct'],v['over3cm_pct']]for p,v in crown.items()}
    assert not any(v['missing']for v in crown.values())
    samples=Counter()
    before=read(art/'Compare/deep.json')
    routes={'/'.join([r['rig'],r['group'],r['item']]):r['selected'] for r in read(stage/'inventory.json')['rows']}
    both={'/'.join([sex,g['id'],b,x])for sex in rigs for g in sets for b in belts for x in bags}
    for lod in range(4):
        for pose in ('rest','Rifle.Idle','Crouch.Idle'):
            path=pose+'_LOD'+str(lod)+'.json'
            rows=read(deliver/'Measurements'/path)
            assert len(rows)==286 and set(rows)==set(routes)
            for identity,item in rows.items():
                assert item['ref']==routes[identity][0],identity
                if item['kind']=='pack':assert item['rigid']==routes[identity][1],identity
            pairs=read(deliver/'Measurements'/('simultaneous_'+path))
            assert len(pairs)==728 and set(pairs)==both
            for q in pairs.values():
                for k in ['samples','overlap','deep']:samples[k]+=q[k]
            samples['states']+=len(pairs)
            samples['single_states']+=len(rows)
    deep=read(deliver/'deep.json')
    gaps=[v['gap_cm']for q in deep for v in q['detail']]
    assert len(gaps)==samples['deep']and all(x is not None for x in gaps)
    samples=dict(samples,deep_gaps_cm=gaps,below_zero=sum(d<=0 for d in gaps),previous_over_2mm=before['over_2mm'])
    info=dict(projection=records,paired=samples,shoulder_over_3cm_percent=shoulder,robe=read(deliver/'Hip02.json'),
        units='Centimetres. Projected clearance below -0.2 cm / above 3 cm. Not a visible pixel count. Shoulder 3D distance to the surface samples is recorded separately. Metrics for held poses, not an animation sweep. Lower LOD requests clamp to each component’s last available level.')
    print('CARRY_ASSESSMENT',samples,shoulder)
    return info
if __name__=='__main__':
    if 'ledger'in sys.argv:print(ledger(read(stage/'applied.json')))
    elif 'scan'in sys.argv:assessment()
    else:current()
