"""Assemble the saved equipment with one visible layer changed at a time in the offscreen studio."""
from pathlib import Path
exec(compile(Path(__file__).with_name('photos.py').read_text(encoding='utf-8-sig').split('def render(g,rig):')[0],__file__,'exec'))
prior=read(root/'After/Studio/cameras.json')
out=root/'Contact27/Profiles' if os.environ.get('WARD_FILTER','all')!='pilot' else root/'Contact27/EdgeTest';out.mkdir(exist_ok=True,parents=True)
cameras={};before=read(root/'Contact27/Diagnosis/cameras.json')
def diagnostic(i,sex):
    g=db.sets[i]
    who=g['id']+'_'+sex
    body=db.rigged(pb,sex)
    leader,parts=wear(g,sex)
    bc=actors[1].skeletal_mesh_component
    raw=db.read(db.cache/(sex+'_bones.json'))
    avatar={v['name']:(v['tf'][:3],v['tf'][3:7])for v in raw['bones']if v['name']in ('pelvis','spine_03')}
    n=len(actors)
    def shoot_layer(item,letter,role,frac,tag,eye=None,aim=None,fov=None):
        q=prior[who+'_'+item+'_'+letter]
        clip=asset(body['clips'][role]);u.GuardPoseLibrary.freeze(leader,clip,clip.get_play_length()*frac)
        if item:update()
        shoot(who+'_'+tag,eye or V(*q['eye']),aim or V(*q['aim']),fov or q['fov'])
    if i in (7,10):
        item=db.belts[0]
        update,rec=child(leader,sex,item,g,body,avatar)
        for label,hidden in [('full',[]),('noBody',[bc]),('noPants',[parts[-2]]),('outerOnly',[bc,parts[-2],parts[-1]])]:
            for c in hidden:c.set_visibility(False,False)
            shoot_layer(item,'A','Rifle.Idle',.21,label)
            for c in hidden:c.set_visibility(True,False)
        if i==7:
            # The skirt alone. Exclude any accessories and the other robe materials.
            for a in reversed(actors[n:]):actor_sub.destroy_actor(a)
            del actors[n:]
            u.GuardPoseLibrary.freeze(leader,asset(body['clips']['Rifle.Idle']),asset(body['clips']['Rifle.Idle']).get_play_length()*.21)
            for c in (bc,parts[-2],parts[-1]):c.set_visibility(False,False)
            hide(parts[0],[j for j in range(parts[0].get_num_materials())if j!=4])
            q=prior[who+'_'+item+'_A']
            shoot(who+'_skirt',V(*q['eye']),V(*q['aim']),q['fov'])
    else:
        item=db.belts[1] if i==1 else db.bags[4]
        update,rec=child(leader,sex,item,g,body,avatar)
        for p,t in [('Rifle.Idle',.21),('Crouch.Idle',.42)]:
            u.GuardPoseLibrary.freeze(leader,asset(body['clips'][p]),asset(body['clips'][p]).get_play_length()*t)
            update()
            target=leader.get_socket_location('pelvis')+V(0,0,3 if i==1 else 28)
            for j,eye in enumerate([V(-124.,50.,4.),V(95.,108.,15.),V(120.,-75.,24.)]):
                shoot(who+'_'+p.replace('.','')+'_'+str(j),target+eye,target,35.)
    notes=out/'cases.json'
    ledger=read(notes)if notes.exists()else {}
    ledger[who]=dict(item=item,rig=sex,group=g['id'],gear=rec)
    db.save(notes,ledger)
    reset();gc.collect();u.GuardPoseLibrary.free_batch()
    u.log('CARRY_DIAG '+who)
if os.environ.get('WARD_FILTER','all')!='pilot':
    for i in (1,5):diagnostic(i,'Kaitlin')
diagnostic(3,'Jason')
