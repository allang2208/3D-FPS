"""One combined rig per body and set in each pass. Real saved before and after are never recoloured."""
from pathlib import Path
exec(compile(Path(__file__).with_name('photos.py').read_text(encoding='utf-8-sig').split('def render(g,rig):')[0],__file__,'exec'))
# Read the two staged snapshots directly.
out=root/job/'Combined';out.mkdir(exist_ok=True,parents=True)
prior=root/'Before/Combined/cameras.json'
before=read(prior)if job!='Before'else {}
cameras=read(out/'cameras.json')if (out/'cameras.json').exists()else {}
cases=read(out/'cases.json') if (out/'cases.json').exists()else {}
def pair(g,i,rig):
    body=db.rigged(pb,rig)
    raw=db.read(db.cache/(rig+'_bones.json'))
    avatar={v['name']:(v['tf'][:3],v['tf'][3:7])for v in raw['bones']if v['name']in ('pelvis','spine_03')}
    leader,dressed=wear(g,rig)
    if g['id']in ('heavy_tactical','priestess_guard','steel_chainmail','archmage'):
        band=db.belts[0 if rig=='Kaitlin'else 1]
        pack=db.bags[4 if rig=='Kaitlin'else 6]
    else:
        band=db.belts[(i+(1 if rig=='Jason'else 0))%4]
        pack=db.bags[(i+(3 if rig=='Jason'else 0))%7]
    u1,b=child(leader,rig,band,g,body,avatar);u2,p=child(leader,rig,pack,g,body,avatar)
    code=g['id']+'_'+rig
    cases[code]=dict(belt=band,pack=pack,group=g['id'],sex=rig,meshes=[b,p])
    for j,(motion,t) in enumerate([('Rifle.Idle',.21),('Crouch.Idle',.42)]):
        clip=asset(body['clips'][motion])
        u.GuardPoseLibrary.freeze(leader,clip,clip.get_play_length()*t)
        u1();u2()
        aim=leader.get_socket_location('pelvis')+V(0.,-9.,12. if not j else 7.)
        eye=aim+V(161.,-72.,8.) if not j else aim+V(-161.,-92.,14.)
        shoot(code+'_'+str(j),eye,aim,38.)
    clip=asset(body['clips']['Rifle.Idle'])
    u.GuardPoseLibrary.freeze(leader,clip,clip.get_play_length()*.21)
    u1();u2()
    for actor in actors:
        if isinstance(actor,u.SkeletalMeshActor)and actor.skeletal_mesh_component!=leader:
            actor.skeletal_mesh_component.set_forced_lod(3)
        if isinstance(actor,u.StaticMeshActor):
            actor.static_mesh_component.set_forced_lod_model(4)
    shoot(code+'_2',V(240.,-373.,126.),V(0.,-8.,97.),32.)
    db.save(out/'cases.json',cases)
    reset();gc.collect();u.GuardPoseLibrary.free_batch()
    u.log('CARRY_COMBINED '+code+' '+str(len(cameras)))
for i,g in enumerate(db.sets):
    if 'all' not in filters and g['id']not in filters:continue
    for rig in db.rigs:
        tag=g['id']+'_'+rig
        if tag in cases and all(tag+'_'+str(k)in cameras for k in range(3)):
            record=cases[tag]
            oldb,oldp=record['meshes']
            arrow_ok=job=='Before' or record['belt']!=db.belts[-1] or oldb.get('tips')==db.route(mo,rig,record['belt'],g['pieces'][1])['quiver_motion']['arrow_tips']
            if arrow_ok and oldb['mesh']==db.beltref(mo,rig,record['belt'],g['pieces'][1],g['pieces'][2])and [oldp['mesh'],oldp['cargo']]==db.packref(pb,rig,record['pack'],g['pieces'][1]):continue
            for k in range(3):cameras.pop(tag+'_'+str(k),None)
        pair(g,i,rig)
