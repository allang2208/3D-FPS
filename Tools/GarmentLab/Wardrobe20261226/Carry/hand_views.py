"""Recreate the production rig, lighting and saved cameras. Only the inspected strap changes LOD."""
from pathlib import Path
exec(compile(Path(__file__).with_name('photos.py').read_text(encoding='utf-8-sig').split('def render(g,rig):')[0],__file__,'exec'))
from hand_base import root as records
jobs=read(records/'jobs.json')
phase='before' if job=='Hand27Before'else 'after'
if phase=='after':
    released=read(records/'published.json')
    for key_,release in released.items():
        jobs[key_]['ref']=release['installed']
original=read(root/'After/Studio/cameras.json')
frozen=read(root/'Hand27Before/Studio/cameras.json')if phase=='after'else {}
before={}
def digest(k):
    return jobs[k]['source']if phase=='before'else released[k]['final']
def check(k):
    if db.sha(db.disk(jobs[k]['ref']))!=digest(k):raise ValueError('Unexpected package '+k)
def snap(k,key,tag,level,eye,aim,fov):
    name=key+'_'+tag
    base=name
    if level>0:name+='_L'+str(level)
    c=frozen.get(base)or original.get(base)
    if phase=='after'and base not in frozen:raise RuntimeError('Need camera '+base)
    if c:before[name]=c
    if name not in cases or cases[name]['sha256']!=digest(k)or not (out/(name+'.png')).is_file() or (out/(name+'.png')).stat().st_size<15000:
        cameras.pop(name,None)
    shoot(name,eye,aim,fov)
    cases[name]=dict(key=k,sha256=digest(k),lod=level,baseline=base,kind=jobs[k]['kind'])
    db.save(casefile,cases)
def worn(k,r):
    check(k)
    rig=r['sex'];g=next(q for q in db.sets if q['id']==r['group'])
    body=db.rigged(pb,rig)
    leader,parts=wear(g,rig)
    raw=db.read(db.cache/(rig+'_bones.json'))
    avatar={v['name']:(v['tf'][:3],v['tf'][3:7])for v in raw['bones']if v['name']in ('pelvis','spine_03')}
    start=len(actors)
    update,data=child(leader,rig,r['item'],g,body,avatar)
    web=actors[start].skeletal_mesh_component
    if db.key(data['mesh'])!=db.key(r['ref']):raise ValueError(data)
    code=r['code']
    for role,frac,shots in [('Rifle.Idle',.21,'AB'),('Crouch.Idle',.42,'CD')]:
        clip=asset(body['clips'][role])
        for level in ([0]if phase=='before'else [0,1,2]):
            web.set_forced_lod(level+1)
            u.GuardPoseLibrary.freeze(leader,clip,clip.get_play_length()*frac)
            update()
            if phase=='after':
                got=u.GuardPoseLibrary.inspection_lod(web,level)
                if got!=level:raise RuntimeError(('wrong LOD',code,level,got))
            for view in shots:
                if view=='D':
                    aim=leader.get_socket_location('spine_04')+V(0,4,7)
                    eye=aim+V(-85,102,53)
                    fov=34.
                else:
                    c=original[code+'_'+view];eye=V(*c['eye']);aim=V(*c['aim']);fov=c['fov']
                snap(k,code,view,level,eye,aim,fov)
    reset();gc.collect();u.GuardPoseLibrary.free_batch()
    u.log('CARRY_HAND_WORN '+code+' '+str(len(cameras)))
def display():
    body=db.rigged(pb,'Jason')
    guide=skin(body['body_mesh']);guide.set_visibility(False,False)
    actors.remove(guide.get_owner())
    clip=asset(body['clips']['Rifle.Idle'])
    for k,r in jobs.items():
        if r['kind']!='display':continue
        check(k)
        a=stat(r['ref']);part=a.static_mesh_component
        part.set_cast_shadow(False);part.set_editor_property('affect_distance_field_lighting',False)
        part.set_editor_property('visible_in_ray_tracing',False)
        pitch,yaw,roll=r['angle']
        a.set_actor_rotation(R(pitch=pitch,yaw=yaw,roll=roll),False)
        t=a.get_actor_transform().rotation
        quat=[t.x,t.y,t.z,t.w]
        target=V(0.,0.,110.)
        a.set_actor_location(target-V(*rot(quat,r['center'])),False,True)
        hw=r['extent']
        for j,look in enumerate([[-1.,0.,.04],[-.68,.72,.28]]):
            direction=unit3(look)
            right=unit3([-direction[1],direction[0],0.])
            up=[-direction[2]*right[1],direction[2]*right[0],direction[0]*right[1]-direction[1]*right[0]]
            def radius(axis):
                return sum(abs(x)*y for x,y in zip(rot(inv(quat),axis),hw))
            span=max(radius(up)*1.25,radius(right))
            dist=span/math.tan(math.radians(16))/.88+radius(direction)*.77
            eye=target+V(*(x*dist for x in direction))
            u.GuardPoseLibrary.freeze(guide,clip,0.)
            snap(k,r['code'],'XY'[j],0,eye,target,32.)
        reset();gc.collect();u.GuardPoseLibrary.free_batch()
        u.log('CARRY_HAND_DISPLAY '+r['code']+' '+str(len(cameras)))
if 'display'in filters:display()
for k,r in jobs.items():
    if r['kind']=='web'and ('all'in filters or r['group']in filters):
        if phase=='after' and all(cases.get(n,{}).get('sha256')==digest(k) and n in cameras and (out/(n+'.png')).is_file() and (out/(n+'.png')).stat().st_size>15000 for n in [r['code']+'_'+a+l for a in 'ABCD'for l in ('','_L1','_L2')]):continue
        worn(k,r)
u.log('CARRY_HAND_PHOTOS '+str(len(cameras)))
