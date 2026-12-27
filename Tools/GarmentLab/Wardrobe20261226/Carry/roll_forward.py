"""Publish the distance meshes only, preserving unrelated shared data and the initial field transaction."""
from binding import *
from metrics import unpack
import numpy as np
from shutil import copyfile
def promote():
    current=ac/'After';stage=ac/'Far'
    old=current/'PreDistance'
    actual=read(art/'Far/audit.json')
    if len(actual['details'])!=397 or actual['errors']:raise RuntimeError('dirty staged readback')
    img=read(art/'After/corners.json')
    assert len(img)==298 and all(not (x['moved_more_than_1um'] or x['cpd_mismatch']or x['skin_delta_over_4e5'])for n in img.values()for x in n)
    old.mkdir(exist_ok=True,parents=True)
    for file in ['modular_outfits.json','inventory.json','changes.json','original151.json','published.json']:
        if not (old/file).exists():copyfile(current/file,old/file)
    for k in ['items.json','player_body.json']:
        if read(current/k)!=read(stage/k):raise RuntimeError('not a belt-only edit')
    next_cfg=read(stage/'modular_outfits.json')
    delta=list(fields(read(old/'modular_outfits.json'),next_cfg))
    links={r['prior_dest']:r['dest']for r in aliases()if r.get('prior_dest')}
    used=set()
    changed=[]
    path=DATA/'modular_outfits.json';raw=path.read_bytes();candidate=json.loads(raw)
    for p,prior,value in delta:
        if p[-2]not in ('rig_meshes','owner_body_meshes') or links.get(prior)!=value:raise ValueError(p)
        item=parent(candidate,p)
        if item[p[-1]]not in (prior,value):raise ValueError('preserve parallel edit '+str(p))
        changed.append(dict(field=list(p),old=prior,new=value))
        item[p[-1]]=value
        used.add(prior)
    assert set(links)==used and len(changed)==2*len(links)
    saved=read(ac/'R1/saved.json')
    same=[]
    for a,b in links.items():
        for target in [a,b]:
            if saved[target]['sha256']!=sha(disk(target)):raise ValueError('changed after readback')
        # Exactly equal triangles, normals, bone influences, UVs, colours on all near images.
        ba,x=unpack(key(a),True);bb,y=unpack(key(b),True)
        if ba!=bb or not all(np.array_equal(x[k],y[k])for k in ['sec','t','v','normal','tex','w']):raise ValueError('LOD0 shape changed '+a)
        def rgba(n):
            with (cache/'Masks'/(key(n)+'.rgba')).open('rb')as f:return f.read(4*len(x['v']))
        if rgba(a)!=rgba(b):raise ValueError('LOD0 mask drift')
        same.append(dict(old=a,new=b,matched_vertices=len(x['v'])))
        if key(b)not in img:raise ValueError('missing matching record')
    for p in (cache/'Far').glob('*_LOD*.json'):
        if not (cache/'PreDistance'/p.name).exists():
            (cache/'PreDistance').mkdir(exist_ok=True)
            copyfile(cache/'After'/p.name,cache/'PreDistance'/p.name)
        earlier=read(cache/'PreDistance'/p.name)
        now=read(p)
        if set(earlier)!=set(now):raise RuntimeError(p.name)
        if p.name.startswith('simultaneous_') and sum(x['deep']for x in now.values())>sum(x['deep']for x in earlier.values())+10:raise ValueError(p.name)
    assert len(list((cache/'Far').glob('*_LOD*.json')))==18
    save(stage/'distance.json',dict(same_near=same,fields=changed,old_sha=sha(path)))
    commit_json(path,raw,candidate)
    if read(path)!=candidate:raise RuntimeError('commit mismatch')
    for f in ['modular_outfits.json','inventory.json','changes.json','original151.json']:save(current/f,read(stage/f))
    for f in ['capture.json','metrics.json','audit.json']:
        src=art/'After'/f
        prev=art/'After/PreDistance'/f
        if not prev.exists():save(prev,read(src))
        save(src,read(art/'Far'/f))
    for p in (cache/'Far').glob('*_LOD*.json'):save(cache/'After'/p.name,read(p))
    for name in ['rest','Rifle.Idle','Crouch.Idle']:
        p=cache/'After'/(name+'_LOD0.json')
        data=read(p)
        for r in data.values():r['ref']=links.get(r['ref'],r['ref'])
        save(p,data)
    report=read(old/'published.json')
    report.update(distance_revision='Far/distance.json',distance_published=datetime.datetime.now(datetime.timezone.utc).isoformat())
    report['modular_outfits'].update(new=sha(path))
    save(current/'published.json',report)
    print('CARRY_FAR',len(same),'confirmed LOD0 identical,',len(changed),'fields')
if __name__=='__main__':promote()
