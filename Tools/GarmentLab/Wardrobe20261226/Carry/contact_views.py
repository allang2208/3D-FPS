"""World captures from saved assets, with native settled WPO and spine attachment, no PIE."""
from pathlib import Path
import sys,os,math,traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
import carry as db
# Reuse the exact wardrobe lights, actors, material coverage and hair selectors.
studio=db.here/'studio_views.py'
preamble=studio.read_text(encoding='utf-8-sig').split("    prefix=g['id']+'_'+sex+'_'")[0]
preamble=preamble.replace("import inventory as db","import carry as db").replace("path=db.batch/job","path=db.ac/job").replace("root/'Before/Studio/cameras.json'","root/'Before/Studio/cameras.json'")
preamble=preamble.replace("target(1200,800)","target(1080,864)").replace("range(4)","range(3)")
exec(compile(preamble+'    return leader,components\n',str(studio),'exec'))
contacts=db.contact_map(job)
before=read(root/'After/Studio/cameras.json')
original_set=read(db.ac/('Contact27' if job.startswith('Carrier27')else 'After')/'inventory.json')['rows']
wanted={(r['group'],r['rig'],r['item'])for r,x in zip(inv['rows'],original_set) if r['selected']!=x['selected']or r['wear']!=x['wear']}
casefile=out/'cases.json'
cases=db.read(casefile)if casefile.exists()else {}
def unit3(x):
    n=sum(i*i for i in x)**.5
    return [i/n for i in x]
def plus(a,b):return [x+y for x,y in zip(a,b)]
def sub(a,b):return [x-y for x,y in zip(a,b)]
def rot(q,x):
    return mul(mul(q,list(x)+[0.]),inv(q))[:3]
def mul(a,b):
    x,y,z,w=a;i,j,k,l=b
    return [w*i+x*l+y*k-z*j,w*j+y*l+z*i-x*k,w*k+z*l+x*j-y*i,w*l-x*i-y*j-z*k]
def inv(q):return [-q[0],-q[1],-q[2],q[3]]
def tf(c,name):
    t=c.get_socket_transform(name,u.RelativeTransformSpace.RTS_COMPONENT)
    r=t.rotation
    return [t.translation.x,t.translation.y,t.translation.z],[r.x,r.y,r.z,r.w]
def ref(c,name):
    p,q=tf(c,name)
    return p+q
def stat(ref):
    a=spawn(u.StaticMeshActor);actors.append(a)
    part=a.static_mesh_component
    part.set_mobility(u.ComponentMobility.MOVABLE)
    part.set_static_mesh(asset(ref));part.set_bounds_scale(6.);part.set_forced_lod_model(1)
    return a
def move(a,p,q):
    a.set_actor_location_and_rotation(V(*p),u.Quat(*q).rotator(),False,True)
def world_matrix(q):
    axes=[rot(q,k)for k in ([1,0,0],[0,1,0],[0,0,1])]
    return [[a[i]for a in axes] for i in range(3)]
def product(a,b):
    return [[sum(x*y for x,y in zip(row,col))for col in zip(*b)]for row in a]
def child(leader,rig,slot,gid,body,avatar):
    shirt=gid['pieces'][1]
    if slot in db.belts:
        selected=db.beltref(mo,rig,slot,shirt,gid['pieces'][2])
        c=skin(selected,leader);c.set_bounds_scale(8.)
        q=db.route(mo,rig,slot,shirt,gid['pieces'][2]).get('quiver_motion')
        arrows=[]
        if q:
            d=asset(q['arrow_mesh']).get_bounding_box()
            apex=[d.max.x,.5*(d.max.y+d.min.y),.5*(d.max.z+d.min.z)]
            v=[-x for x in q['arrow_up']]
            spin=unit3([0.,-v[2],v[1],1.+v[0]])
            for pt in q['arrow_tips']:
                arrows.append((stat(q['arrow_mesh']),sub(pt,rot(spin,apex)),spin))
        def update():
            if arrows:
                p,r=tf(leader,'pelvis')
                x,y=avatar['pelvis'];turn=mul(r,inv(y))
                for a,tip,spin in arrows:move(a,plus(p,rot(turn,sub(tip,x))),mul(turn,spin))
        data=dict(mesh=selected,arrows=len(arrows))
        if q:data['tips']=q['arrow_tips']
        return update,data
    q=contacts[(rig,slot,shirt)]
    harness,cargo=db.packref(pb,rig,slot,shirt)
    if harness!=q['harness']or (cargo or '')!=q['rigid_mesh']:raise RuntimeError('Mismatched native contact '+slot)
    c=skin(harness,leader);c.set_bounds_scale(8.)
    a=stat(cargo) if cargo else None
    def update():
        p,r=tf(leader,'spine_03')
        x,y=avatar['spine_03']
        turn=mul(r,inv(y))
        m=world_matrix(turn)
        f=q['current_and_previous_wpo']
        w=product(product(m,[f[3:6],f[6:9],f[9:12]]),list(zip(*m)))
        row=plus(p,rot(turn,sub(f[:3],x)))+sum(w,[])+rot(turn,f[12:15])
        for i,z in enumerate(row*2):c.set_custom_primitive_data_float(i,float(z))
        if a:move(a,plus(p,rot(turn,sub(q['rigid_location'],x))),mul(turn,q['rigid_rotation_quat']))
    return update,dict(mesh=harness,cargo=cargo,gravity_mode=q['gravity_mode'],sag=q['settled_drop_cm'])
def render(g,rig):
    label=g['id']+'_'+rig+'_'
    if not any(k[:2]==(g['id'],rig)for k in wanted):return
    body=db.rigged(pb,rig)
    leader,dressed=wear(g,rig)
    avatar={n:tf(leader,n) for n in ('pelvis','spine_03')}
    persistent=len(actors)
    # Use the actual rest frame from the saved native skeleton, not a default animation blueprint.
    raw=db.read(db.cache/(rig+'_bones.json'))
    avatar={v['name']:(v['tf'][:3],v['tf'][3:7])for v in raw['bones']if v['name']in avatar}
    def pose(role,frac):
        clip=asset(body['clips'][role])
        u.GuardPoseLibrary.freeze(leader,clip,clip.get_play_length()*frac)
        data={v['name']:ref(leader,v['name'])for v in raw['bones']if leader.get_bone_index(v['name'])>=0}
        if len(data)<50:raise ValueError(len(data))
        db.save(db.cache/'Contact27'/job/'Poses'/(rig+'_'+role+'.json'),data)
    for slot in db.belts+db.bags:
        if (g['id'],rig,slot)not in wanted:continue
        code=label+slot
        if code in cases and all((out/(code+'_'+k+'.png')).exists()for k in ['A','B','C']):
            if slot in db.belts:
                correct=cases[code]['mesh']==db.beltref(mo,rig,slot,g['pieces'][1],g['pieces'][2])
                if slot==db.belts[-1]:correct=correct and cases[code].get('tips')==db.route(mo,rig,slot,g['pieces'][1])['quiver_motion']['arrow_tips']
            else:
                correct=[cases[code]['mesh'],cases[code]['cargo']]==db.packref(pb,rig,slot,g['pieces'][1])
            if correct:continue
            for k in ['A','B','C']:cameras.pop(code+'_'+k,None)
        belt=slot in db.belts
        update,case=child(leader,rig,slot,g,body,avatar)
        pose('Rifle.Idle',.21);update()
        z=96. if belt else (122. if rig=='Jason' else 117.)
        aim=V(0.,0. if belt else -6.,z)
        sign=-1 if slot=='ue_leather_quiver_belt' else 1
        if belt:
            shoot(code+'_A',aim+V(sign*58.,129.,10.),aim,32.)
            shoot(code+'_B',aim+V(-50.,-130.,11.),aim,33.)
        else:
            shoot(code+'_A',aim+V(93.,-155.,18.),aim,34.)
            shoot(code+'_B',aim+V(-78.,144.,15.),aim+V(0,6,2),36.)
        pose('Crouch.Idle',.42);update()
        pelvis=leader.get_socket_location('pelvis');upper=leader.get_socket_location('spine_04')
        focus=pelvis+V(0,0,11.)if belt else upper+V(0,-12,0)
        shoot(code+'_C',focus+(V(-97,108,32)if belt else V(135,-65,24)),focus,39 if belt else 45)
        case.update(garment=db.outfit(db.rigged(mo,rig),body,rig,g)['shirt'])
        cases[code]=case;db.save(casefile,cases)
        for a in reversed(actors[persistent:]):actor_sub.destroy_actor(a)
        del actors[persistent:]
        del update
        u.log('CARRY_PHOTO '+code+' '+str(len(cameras)))
    reset()
    gc.collect();u.GuardPoseLibrary.free_batch()
for g in db.sets:
    if g['id']in filters:
        for sex in db.rigs:
            if os.environ.get('CONTACT_RIG','both') in ['both',sex]:render(g,sex)
u.log('CARRY_PLATES '+str(len(cameras)))
if job=='Contact27'or job.startswith('Carrier27'):
    text=Path(__file__).with_name('contact_photos.py').read_text(encoding='utf-8-sig')
    text=text[text.index("out=root/job/'Combined'"):].replace("root/'Before/Combined/cameras.json'","root/'After/Combined/cameras.json'")
    if job.startswith('Carrier27'):text=text.replace('for rig in db.rigs:',"for rig in ['Kaitlin']:")
    exec(compile(text,__file__,'exec'))
