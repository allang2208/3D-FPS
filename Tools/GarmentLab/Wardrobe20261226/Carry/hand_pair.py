"""One character, frozen clip and camera for the original and the three new levels."""
from pathlib import Path
exec(compile(Path(__file__).with_name('hand_views.py').read_text(encoding='utf-8-sig').split("if 'display'in filters:")[0],__file__,'exec'))
from hand_base import pictures
out=pictures/'Front'
out.mkdir(exist_ok=True)
done=read(out/'paired.json')if(out/'paired.json').exists()else {}
for k,r in jobs.items():
    if r['kind']!='web':continue
    check(k)
    row=released[k]
    if db.sha(db.disk(row['ref']))!=r['source']:raise ValueError(k)
    key=r['code']+'_B'
    c=frozen[key];eye,aim=V(*c['eye']),V(*c['aim'])
    rig=r['sex'];g=next(q for q in db.sets if q['id']==r['group'])
    body=db.rigged(pb,rig)
    leader,parts=wear(g,rig)
    raw=db.read(db.cache/(rig+'_bones.json'))
    avatar={v['name']:(v['tf'][:3],v['tf'][3:7])for v in raw['bones']if v['name']in ('pelvis','spine_03')}
    start=len(actors)
    update,data=child(leader,rig,r['item'],g,body,avatar)
    web=actors[start].skeletal_mesh_component
    new=asset(data['mesh']);old=asset(row['ref']+'.'+row['name'])
    assert new.get_path_name().split('.')[0]==row['installed'] and old.get_path_name().split('.')[0]==row['ref']
    clip=asset(body['clips']['Rifle.Idle'])
    u.GuardPoseLibrary.freeze(leader,clip,clip.get_play_length()*.21)
    update()
    # Warm reflections and hair before measurement. Keep the same frozen actor on screen.
    capture('_warm',eye,aim,c['fov'])
    for l in [-1,0,1,2]:
        target=old if l<0 else new
        if l<1:
            web.set_skeletal_mesh_asset(target)
            web.set_leader_pose_component(leader,True)
        web.set_forced_lod(max(l,0)+1)
        u.GuardPoseLibrary.freeze(leader,clip,clip.get_play_length()*.21)
        update()
        if u.GuardPoseLibrary.inspection_lod(web,max(l,0))!=max(l,0):raise RuntimeError(k)
        assert web.get_skeletal_mesh_asset()==target
        name=key+('_old'if l<0 else '_L'+str(l)if l else '')
        capture(name,eye,aim,c['fov'])
        file=out/(name+'.png')
        done[name]=dict(camera=c,key=k,model=target.get_path_name(),digest=row['source']if l<0 else row['final'],frame=db.sha(file),level=l)
        db.save(out/'paired.json',done)
    reset();gc.collect();u.GuardPoseLibrary.free_batch()
    u.log('CARRY_MATCHED_FRONT '+str(len(done))+' '+key)
assert len(done)==56
