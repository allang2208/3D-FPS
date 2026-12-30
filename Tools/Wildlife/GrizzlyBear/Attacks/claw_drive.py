"""ClawDrive: refine the R6 Impact take in its existing 60 Hz action clock.
Axes are +Y up, +Z forwards, +X anatomical left. All positions are metres.
"""
from pathlib import Path
import sys,json
import numpy as np
from scipy.spatial.transform import Rotation
from fit_claws import (PAWS, ROOT, Support, load_bear, norm, vec, ypr, axis_rot,
                       curve, fade, between, mix, blend, solve, rot, gaussian)
from polish_claws import TRIPLE,SWEEP,rotation_mix,move_paw
from prepare_gaits import align


def claw_tip(skin,i):
    # Actual claw front, not the toe joint or the dorsal face of the wrist.
    xyz=skin.soles[i]
    return np.median(xyz[xyz[:,2]>xyz[:,2].max()-.020],axis=0)


def point_claw(b,w,i,tip,yaw,pitch,bank,limit,tension):
    a,k,j,_,_=PAWS[i]
    upper=vec(w[:,k,:3,3]-w[:,a,:3,3])
    fore=vec(w[:,j,:3,3]-w[:,k,:3,3])
    basis=align(np.broadcast_to(tip,fore.shape),np.broadcast_to([0.,0.,1.],fore.shape))
    target=ypr(yaw,pitch,bank)@basis
    aim=vec(target@tip)
    # Keep the wrist within a soft cone about the moving forearm.
    bend=np.arccos(np.clip((fore*aim).sum(-1),-1.,1.))
    trim=np.logaddexp(0.,(bend-np.radians(limit))*24)/24
    target=rot(vec(np.cross(aim,fore))*np.degrees(trim[:,None]))@target
    r=rotation_mix(w[:,j,:3,:3],target,tension)
    # Share roll along the two bones without changing their directions.
    q=Rotation.from_matrix(r@w[:,k,:3,:3].swapaxes(1,2)).as_quat()
    twist=np.degrees(2*np.arctan2((q[:,:3]*fore).sum(1),q[:,3]))
    twist=gaussian((twist+180)%360-180,1.35)*tension
    w[:,k,:3,:3]=rot(fore*(.53*twist)[:,None])@w[:,k,:3,:3]
    w[:,a,:3,:3]=rot(upper*(.23*twist)[:,None])@w[:,a,:3,:3]
    move_paw(b,w,i,r)


def elbow(b,w,i,c,weight,bank):
    """Lift the elbow around the reach axis so the hand need not fold back.
    Both links keep their lengths. Use the original bend plane on approach
    to the stance instead of pulling the planted wrist through the ground.
    """
    a,k,j,_,_=PAWS[i]
    side=1 if i==0 else -1
    solve(b,w,i,c,w[:,j,:3,:3].copy(),weight*.62)
    root=w[:,a,:3,3]
    n=vec(c-root)
    delta=w[:,k,:3,3]-root
    centre=n*(delta*n).sum(1,keepdims=True)
    old=delta-centre
    transverse=vec(np.c_[n[:,2],np.zeros(len(n)),-n[:,0]])
    down=np.cross(transverse,n)
    beta=np.radians(bank[:,None])
    guide=np.cos(beta)*down+side*np.sin(beta)*transverse
    elbow_pos=root+centre+norm(old)*vec(mix(vec(old),guide,weight))
    w[:,k,:3,3]=elbow_pos
    for node,target in ((a,k),(k,j)):
        offset=b.bind[target,:3,3]-b.bind[node,:3,3]
        direction=w[:,target,:3,3]-w[:,node,:3,3]
        w[:,node,:3,:3]=align(np.broadcast_to(offset,direction.shape),direction)


def attack_body(clip,t):
    p=clip.copy()
    turn=np.zeros_like(t)
    pitch=turn.copy()
    fore=turn.copy()
    side=turn.copy()
    sink=turn.copy()
    for hit,s in [(40,1.),(86,-1.)]:
        u=t-hit
        # Lead the claws with the rib cage. Begin braking the shoulder as
        # the tips overtake it. Counter-rotate the head to hold the target.
        turn+=s*curve(u,(-22,0),(-11,6.5),(-7,7.5),(-4,2.5),(0,-7.5),(4,-9.8),(10,-4.0),(18,0))
        fore+=curve(u,(-22,0),(-9,-.032),(-5,-.008),(1,.053),(5,.063),(15,0))
        side+=s*curve(u,(-20,0),(-9,.025),(2,-.036),(6,-.037),(16,0))
        sink+=curve(u,(-21,0),(-11,-.032),(-4,.019),(1,.006),(7,-.037),(17,0))
        pitch+=curve(u,(-19,0),(-10,-2.9),(-3,-1.),(5,2.4),(14,0))
    # The planted hind legs supply the last drive. The claws arrest first,
    # followed by a short shoulder compression and a softer head settle.
    fore+=curve(t,(131,0),(144,-.022),(150,.003),(155,.060),(161,.032),(171,0))
    pitch+=curve(t,(133,0),(144,-1.6),(151,-1.4),(157,2.1),(166,1.2),(173,0))
    sink+=curve(t,(134,0),(144,.009),(155,-.008),(161,.001),(164,-.018),(171,0))
    p[:,ROOT,:3,3]+=gaussian(np.c_[side,sink,fore],.9)
    for bone,g,lever in [(36,.21,.23),(35,.39,.40),(34,.40,.37),
                         (32,-.82,-.62),(31,-.52,-.33),(30,-.18,.12)]:
        r=axis_rot(1,turn*g)@axis_rot(0,pitch*lever)
        p[:,bone,:3,:3]=r@p[:,bone,:3,:3]
    # Follow the opponent with the eyes, not with the whole muzzle. The
    # opposing yaw also clears the inside of both rakes as they cross.
    for hit,side in [(40,1.),(86,-1.)]:
        clear=curve(t-hit,(-10,0),(-5,.28),(-1,.82),(3,1.),(9,.89),(15,.4),(21,0))
        for bone,dy,dp in ((32,17,-16),(31,11,-7),(30,-4,11)):
            p[:,bone,:3,:3]=axis_rot(1,side*dy*clear)@axis_rot(0,dp*clear)@p[:,bone,:3,:3]
    return p


def cut(b,skin,w,ref,t,i):
    """Left and right rakes. Angle progresses fastest near target crossing."""
    a,k,j,_,_=PAWS[i]
    hit=40 if i==0 else 86
    u=t-hit
    side=1 if i==0 else -1
    engage=between(u,-19 if i==0 else -17,-11,10,20)
    reach=between(u,-15,-9,6,16)
    start=w[:,a,:3,3]
    start[:,2]+=.038*between(u,-9,-2,3,13)
    phi=curve(u,(-14,68),(-10,70),(-7,68),(-5,59),(-3,39),(-1,9),
              (1,-23),(3,-45),(6,-55),(9,-50),(15,-22))
    phi=np.radians(phi)
    length=curve(u,(-15,.49),(-10,.638),(-6,.698),(-1,.722),(2,.719),(6,.68),(12,.52))
    height=curve(u,(-14,.702),(-9,1.003),(-6,1.058),(-2,.939),(1,.753),
                 (4,.637),(7,.573),(11,.49),(16,.388))
    dy=(height-start[:,1]).clip(-.34,.24)
    r=np.sqrt(np.maximum(.01,length**2-dy**2))
    arc=start+np.c_[side*r*np.sin(phi),dy,r*np.cos(phi)]
    original=ref[:,j,:3,3]
    c=mix(original,arc,reach)
    # Carry the paw out beyond the chest. Recover below the muzzle and
    # behind the departing claws, not via an upward flick of the wrist.
    back=curve(u,(6,[-.665,.58,1.023]),(10,[-.513,.492,1.013]),
                (14,[-.188,.414,.949]),(17,[.063,.329,.785]),
                (20,[.259,.188 if i==0 else .352,.562]))
    back[:,0]*=side
    c=mix(c,back,between(u,6,10,15,21))
    ray=c-start
    cap=.721-.012*np.logaddexp(0,(.721-norm(ray))/.012)
    c=mix(c,start+vec(ray)*cap,engage)
    c=mix(c,gaussian(c,.74),engage)
    # An outward elbow makes the edge lead as it crosses the target.
    elbow(b,w,i,c,engage,curve(u,(-15,20),(-9,43),(-2,64),(4,73),(9,69),(13,42),(19,8)))
    yaw=side*curve(u,(-18,18),(-10,48),(-6,42),(-3,12),(0,-26),
                      (3,-53),(6,-63),(10,-46),(15,-12),(20,0))
    dip=curve(u,(-18,51),(-10,5),(-6,2),(-2,13),(1,22),(5,26),
              (10,32),(16,39),(21,28))
    bank=-side*curve(u,(-19,5),(-9,27),(-2,47),(3,42),(8,25),(17,5))
    point_claw(b,w,i,claw_tip(skin,i),yaw,dip,bank,44.,between(u,-22,-14,16,22))


def slam(b,skin,w,ref,t,i):
    a,k,j,_,_=PAWS[i]
    side=1 if i==0 else -1
    active=between(t,120,133,156,161)
    c=ref[:,j,:3,3].copy()
    # Cock against the fall; send both claws forwards before pitching down.
    # Keep the pads distinct; the arms never cross at centre.
    c[:,0]+=side*curve(t,(124,0),(140,.044),(147,.036),(153,.014),(161,0))
    c[:,1]+=curve(t,(125,0),(143,.013),(149,.066),(152,.10),(155,-.016),(159,0))
    c[:,2]+=curve(t,(126,0),(141,-.018),(149,-.004),(154,.095),(157,.058),(161,0))
    h=w[:,a,:3,3]
    ray=c-h
    cap=.725-.012*np.logaddexp(0,(.725-norm(ray))/.012)
    c=mix(c,h+vec(ray)*cap,active)
    elbow(b,w,i,c,active,curve(t,(120,17),(132,29),(143,44),(149,54),(154,71),(157,59),(161,0)))
    yaw=side*curve(t,(118,10),(134,2),(143,-7),(151,-4),(157,-5),(161,0))
    dip=curve(t,(119,40),(131,10),(140,-13),(146,-10),(150,5),
               (153,22),(155,37),(158,48),(161,28))
    bank=-side*curve(t,(119,12),(137,25),(145,23),(152,11),(157,4),(161,0))
    point_claw(b,w,i,claw_tip(skin,i),yaw,dip,bank,49.,active)


def follow(b,skin,w,ref,t):
    # Retain the wind-up, measured horizontal arc and half-metre travel.
    # The return used to point up through the end of the slash. Raise the
    # elbow and roll the pads down before the wrist starts coming back.
    i=1
    c=ref[:,17,:3,3].copy()
    c[:,1]+=curve(t,(50,0),(54,.034),(58,.061),(63,.052),(69,.025),(74,0))
    c[:,2]+=curve(t,(51,0),(56,.035),(60,.045),(66,.012),(72,0))
    active=between(t,50,55,66,76)
    elbow(b,w,i,c,active,curve(t,(50,18),(55,65),(59,74),(64,71),(69,48),(75,3)))
    yaw=curve(t,(49,8),(53,44),(57,65),(60,58),(64,32),(68,11),(74,0))
    dip=curve(t,(49,-2),(53,5),(57,12),(61,19),(65,28),(69,32),(74,31))
    bank=curve(t,(49,19),(54,32),(57,31),(62,21),(68,9),(74,0))
    point_claw(b,w,i,claw_tip(skin,i),yaw,dip,bank,42.,between(t,49,54,69,76))


def carry(b,skin,w,t,i):
    # The return of the second paw flows directly into the rear-up. The
    # source curled the paw again in that gap. Apply the flexion constraint
    # *after* blending so neither action can introduce a new wrist kink.
    a,k,j,_,_=PAWS[i]
    amount=(between(t,16,21,56,62)+between(t,114,120,130,136) if i==0
            else between(t,66,71,130,136))
    fore=vec(w[:,j,:3,3]-w[:,k,:3,3])
    current=w[:,j,:3,:3]
    tip=vec(current@claw_tip(skin,i))
    bend=np.arccos((tip*fore).sum(-1).clip(-1.,1.))
    excess=np.logaddexp(0,(bend-np.radians(45))*25.)/25.
    r=rot(vec(np.cross(tip,fore))*np.degrees(excess*amount)[:,None])@current
    # Preserve the exact distal transforms from all planted frames.
    distal=list(PAWS[i][2:])
    kept=w[:,distal].copy()
    move_paw(b,w,i,r)
    w[:,distal]=np.where((amount>0)[:,None,None,None],w[:,distal],kept)

def fit(b,skin,role,clip):
    t=np.arange(len(clip),dtype=float)
    ref=b.global_pose(clip)
    combo=role==TRIPLE
    base=attack_body(clip,t) if combo else clip.copy()
    gate=between(t,14,24,170,180) if combo else between(t,49,54,70,77)
    def place(p):
        moved=b.global_pose(p)
        w=moved.copy()
        if combo:
            for i,chain in enumerate(PAWS):
                a,k,j,_,_=chain
                # Start from the captured wrist in world space even when its
                # parent chain shifts. Never feed torso motion to a planted paw.
                solve(b,w,i,ref[:,j,:3,3].copy(),ref[:,j,:3,:3].copy(),np.zeros_like(t))
                if i<2:
                    f=40 if i==0 else 86
                    strike=moved.copy()
                    cut(b,skin,strike,ref,t,i)
                    dual=moved.copy()
                    slam(b,skin,dual,ref,t,i)
                    ids=list(chain)
                    w[:,ids]=blend(w[:,ids],strike[:,ids],between(t,f-23 if i==0 else f-20,f-15,f+15,f+23))
                    w[:,ids]=blend(w[:,ids],dual[:,ids],between(t,117,126,157,162))
            w[:,:20]=blend(ref[:,:20],w[:,:20],gate)
            for i in (0,1):
                carry(b,skin,w,t,i)
        else:
            follow(b,skin,w,ref,t)
            w[:,15:20]=blend(ref[:,15:20],w[:,15:20],gate)
        q=p.copy()
        for j in (range(20) if combo else range(15,20)):
            q[:,j]=np.linalg.inv(w[:,b.parent[j]])@w[:,j]
        q[gate==0]=clip[gate==0]
        return q
    q=place(base)
    if combo:
        # Keep LandingLock after the new follow-through.
        for _ in range(3):
            extra=np.maximum(0.,-.00072-skin.floors(b.global_pose(q)).min(1))*gate
            if extra.max()<.0001:break
            base[:,ROOT,1,3]+=gaussian(extra,1.2)*1.16
            q=place(base)
    return q

def run(r1,source,out):
    b=load_bear(r1)
    skin=Support(b,source/'Exports/GrizzlyBear_R6Claws.glb')
    data=dict(np.load(source/'Rig/BearMotion.npz'))
    profile=json.loads((source/'authoring.json').read_text(encoding='utf8'))
    if profile.get('revision')!='Impact':
        raise ValueError('Use the previous Impact pass as the input')
    profile.update(revision='ClawDrive',process=profile['process']+'; chest-led inward rakes, guided elbow and distal claw direction')
    for role in (TRIPLE,SWEEP):
        data[role]=fit(b,skin,role,data[role])
        print('Fitted',role,len(data[role]))
    np.savez_compressed(out/'Rig/BearMotion.npz',**data)
    (out/'Rig/sweep_motion.json').write_bytes((source/'Rig/sweep_motion.json').read_bytes())
    (out/'authoring.json').write_text(json.dumps(profile,indent=2,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':
    run(*map(Path,sys.argv[1:4]))
