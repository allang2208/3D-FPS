"""Belltail V5. Phase four reactions on the original split, armoured rig.
60 Hz contact and voice keys. 480 Hz secondary plate response.
"""
import numpy as np
from phase4 import SAMPLES,OUT,paths,save,sha,PREFIX
from author import PREV
from heavy import G,GUARD,keys,mix,actor
from flow import rig,spring,curve
from choreography import Y,P,R,AY,AP,AR,J,S,T,PIN,LIFT,SETTLE,beat,rise
DEATH=PREV/'A_Belltail_Death.npz'
STUN=PREV/'A_Belltail_Stun.npz'
OPEN=PREV/'A_Belltail_Stun_WeakpointOpen.npz'

def pose(n):
    return np.arange(n+1.),np.tile(G,(n+1,1))

def solve(v,end=G,start=G,loop=False):
    # The casting twists later than the sprung rings. Translation of the
    # jaw and the first cervical chain stays on the authored contact.
    for part,hz,share in [(AY,11.-8.4*S, .19+.51*S),(AR,13.-9.5*S,.21+.58*S),
                          (R,12.-5.5*T,.28*T)]:
        v[:,part]=mix(v[:,part],spring(v[:,part],hz,.82,loop),share)
    if loop:v[-1]=v[0]
    return rig.solve(v,start,end,cyclic=loop)

def recoil():
    f,v=pose(41)
    # Chin flinches before the breast. The jaw buckles shut and opens
    # on the hurt voice. A second smaller torsion travels to the bronze.
    c=f[:,None]-.95*(1.-T)
    punch=curve(c,0,0,2,.62,4,1,7,.79,12,-.35,19,.10,27,-.043,40,0)
    v[:,0]+=curve(f,0,0,5,-9,11,-6,19,2,30,0)
    v[:,1]+=curve(f,0,0,5,23,9,19,16,-4,25,1,38,0)
    v[:,Y]+=punch*np.array([1,3,4,6,10,14,18,21])
    v[:,P]+=punch*np.array([1,3,8,15,17,13,7,-3])
    v[:,R]-=punch*(4+13*T)
    v[:,J]=curve(f,0,G[J],2,12,5,-26,9,-19,14,3,18,11,28,5,41,G[J])
    delay=f[:,None]-6.5*S
    v[:,AY]+=curve(delay,0,0,6,1,13,-.37,22,.15,33,0)*np.sin(2*np.pi*S+.12)*7.
    v[:,AR]+=curve(delay,0,0,4,1,10,-.42,18,.21,32,0)*np.sin(np.pi*S)*12.
    v[:,LIFT]+=beat(f,5,8,9,13)*1.6
    v[:,PIN]=.8
    return solve(v)

def push():
    f,v=pose(66)
    # World displacement belongs to the server capsule. Counter it locally:
    # the front folds late, the plated belly brakes, the head looks up first.
    v[:,0]+=curve(f,0,0,10,8,24,-12,38,-6,51,4,66,0)
    v[:,1]+=curve(f,0,0,7,28,15,33,26,14,37,-9,49,-4,66,0)
    q=f[:,None]-3*T
    fold=curve(q,0,0,5,-.48,13,.37,25,1.,31,.94,44,.52,53,-.10,63,0)
    v[:,P]-=fold*np.array([5,14,23,30,32,25,14,10])
    v[:,Y]+=curve(q,0,0,8,-1,23,.67,34,1,46,-.18,63,0)*T*19.
    v[:,R]+=curve(q,0,0,9,1,28,-.85,40,-.52,50,.26,63,0)*T*15.
    v[:,J]=curve(f,0,G[J],5,-22,14,-29,26,-7,36,9,48,-4,59,8,66,G[J])
    d=f[:,None]-7*S
    bunch=curve(d,0,0,13,.83,23,1,32,.47,44,-.22,57,0)
    v[:,AY]+=bunch*np.sin(2*np.pi*S+.39)*19.
    v[:,AR]-=bunch*np.sin(np.pi*S)*10.
    v[:,LIFT]+=beat(f,10,20,22,27)*4.
    v[:,PIN]=.18
    return solve(v)

def stagger_loop():
    f,v=pose(144)
    t=2*np.pi*f/144.
    base=np.load(STUN)['angles'][0]
    v[:,1]=19
    v[:,P]=base[P]+[0,0,3,2,1,0,-2,-3]
    v[:,Y]=[-8,-13,-16,-9,2,10,8,4]
    v[:,R]=base[R]-T*9
    v[:,J]=-10
    q=t[:,None]-.9*T
    v[:,P]+=np.sin(2*q)*np.array([.5,1,2,3,4,3,2,2])
    v[:,R]+=T*(np.sin(q)*12+np.sin(3*q)*3.)
    v[:,Y]+=T*(np.sin(q)*11.-2*np.sin(2*q))
    v[:,0]+=np.sin(t)*4
    v[:,1]+=np.sin(2*t+.4)*2.2
    v[:,J]+=3.1*np.sin(2*t-.6)-4.*np.sin(t)
    v[:,AY]+=np.sin(t[:,None]-3.8*S)*np.sin(np.pi*S)*3.7
    v[:,AR]+=np.sin(2*t[:,None]-3.6*S)*3.
    v[:,AR]+=beat(f[:,None]-4*S,103,109,110,120)*S*6.
    v[:,PIN]=.74
    return solve(v,None,None,True)

def stagger_join(low,recover):
    f,v=pose(43 if recover else 28)
    for sl,chain in [(Y,T),(P,T),(R,T),(AY,S),(AP,S),(AR,S)]:
        rear=sl.start>=27
        lag=(5*chain if rear else 3*(1.-chain)) if recover else (4*chain if rear else 3*chain)
        w=rise(f[:,None]-lag,4 if recover else 0,36 if recover else 20)
        v[:,sl]=mix(low[sl],G[sl],w) if recover else mix(G[sl],low[sl],w)
    u=rise(f,0,f[-1])
    v[:,:3]=mix(low[:3],G[:3],u[:,None]) if recover else mix(G[:3],low[:3],u[:,None])
    if recover:
        v[:,P]+=beat(f[:,None]-3*(1.-T),1,7,8,22)*T*13.
        v[:,P]+=beat(f[:,None]-1.8*T,20,29,30,40)*np.sin(np.pi*T)*6.
        v[:,Y]-=beat(f[:,None]-2*T,2,14,16,35)*T*11.
        v[:,J]=curve(f,0,low[J],9,-19,20,-7,31,12,43,G[J])
        v[:,AR]+=beat(f[:,None]-5*S,2,12,13,27)*np.sin(np.pi*S)*9.
    else:
        v[:,P]-=beat(f[:,None]-2*T,2,10,11,24)*np.array([0,2,6,10,9,8,4,4])
        v[:,R]+=beat(f[:,None]-2*T,0,8,9,24)*T*17.
        v[:,AR]-=beat(f[:,None]-5*S,1,7,9,21)*np.sin(np.pi*S)*11.
        v[:,J]=curve(f,0,G[J],5,-23,10,-10,16,3,28,low[J])
    v[:,PIN]=.66
    return solve(v,G,low) if recover else solve(v,low,G)

def expose():
    f,v=pose(216)
    low=np.load(OPEN)['angles'][108]
    # The lower neck buckles onto the chest; the head rotates up and back
    # to expose the existing throat core. The six-second break stretches
    # only the breath between F27 and F179.
    q=f[:,None]-2.6*T
    w=beat(q,1,20,178,211)
    v[:,P]=mix(G[P],low[P]+[0,0,-3,-5,2,6,8,8],w)
    v[:,Y]=mix(G[Y],[-10,-12,-11,-3,7,11,6,1],w)
    v[:,R]+=w*T*10.
    v[:,1]+=beat(f,2,18,179,212)*19.
    v[:,P]-=beat(q,8,17,18,27)*np.sin(np.pi*T)*10.
    v[:,R]-=beat(q,0,12,15,27)*T*24.
    v[:,J]=curve(f,0,G[J],7,-26,14,-43,20,-35,27,-30,176,-30,184,-26,203,11,216,G[J])
    for at,gain in [(40,1.),(91,.86),(143,.68)]:
        gasp=beat(q,at-10,at,at+4,at+23)*gain
        v[:,P]+=gasp*(1.4+4*T)
        v[:,J]-=gasp[:,-1]*10.
        v[:,Y]+=gasp*T*4.*(-1 if at==91 else 1)
    cyc=np.sin(f[:,None]*.095-4*S)
    v[:,AY]+=beat(f[:,None]-5*S,0,23,181,208)*np.sin(2*np.pi*S)*(10+2*cyc)
    v[:,AR]+=beat(f[:,None]-5*S,0,19,180,210)*np.sin(np.pi*S)*(6+4*cyc)
    v[:,LIFT]+=beat(f,6,16,18,22)*5+beat(f,180,187,188,193)*3
    v[:,P]+=beat(q,179,193,195,212)*np.sin(np.pi*T)*7
    v[:,PIN]=.32
    return solve(v)

def death():
    f,v=pose(168)
    old=np.load(DEATH)['angles']
    # Keep the grounded terminal bank on the actual corpse skin. Weight
    # leaves the shoulders before the rear assembly yields.
    arch=G.copy()
    arch[P]=[13,38,68,91,86,66,31,9]
    arch[Y]=[-19,-27,-24,-9,6,23,35,31]
    arch[R]-=T*18
    arch[:2]=[-6,16]
    falter=mix(arch,old[45],.76)
    falter[AY]=G[AY]
    body=keys(f,(0,G),(8,mix(G,arch,.58)),(16,arch),(31,falter),
        (46,mix(falter,old[60],.53)),(54,old[62]),(61,old[66]),(66,old[70]),
        (70,old[80]),(75,old[86]),(88,old[91]),(114,old[114]),(136,old[136]),(168,old[168]))
    v[:,:27]=body[:,:27]
    v[:,SETTLE]=rise(f,66,70)
    v[:,R]+=beat(f[:,None]-2*T,70,73,74,87)*np.sin(np.pi*T)*4.
    v[:,J]=curve(f,0,G[J],7,-20,18,-37,37,-27,54,-31,65,-18,70,3,78,-5,88,-10,111,-12,142,-17,168,old[-1,J])
    # The long S stays behind the hips. The hammer lifts once, then
    # unwinds late as one rigid part and lands on the second audio transient.
    q=f[:,None]-6*S
    v[:,AY]=mix(G[AY],old[-1,AY],rise(q,34,106))
    v[:,AY]+=beat(q,1,26,43,78)*np.sin(2*np.pi*S)*19.
    v[:,AR]=mix(G[AR],old[-1,AR],rise(q,35,98))
    v[:,AR]+=beat(q,18,49,59,93)*np.sin(np.pi*S)*12.
    v[:,AP]=mix(G[AP],old[-1,AP],rise(q,55,89))
    hoist=curve(q,12,0,37,.36,58,.72,79,1.,95,.85,108,.52,118,0)
    fall=curve(f[:,None],94,.88,102,.7,109,.46,112,.23,113,.12,114,0)
    v[:,AP]+=mix(hoist,fall,rise(f[:,None],96,105))*rise(S,.3,.78)*33.
    v[:,AP]+=beat(f[:,None],114,117,118,125)*rise(S,.51,.86)*1.7
    v[:,PIN]=0
    v[:,LIFT]=.5
    return solve(v,old[-1],G)

def bake():
    loop=stagger_loop()
    low=loop['angles'][0]
    result=dict(version=5,phase=4,root_motion=False,fps=60,clips=[],
                sources={str(x.relative_to(paths.BASE)):sha(x) for x in [GUARD,DEATH,STUN,OPEN]})
    for name,data,marks in [
       ('HitReact',recoil(),dict(flinch=4,armour=9,catch=15)),
       ('Pushback',push(),dict(brace=7,drag=26,brake=37)),
       ('IdleToStun',stagger_join(low,False),dict(buckle=7,breath=28)),
       ('Stun',loop,dict(breath_a=26,breath_b=92,armour=111)),
       ('Stun_WeakpointOpen',expose(),dict(land=19,tail=21,hold=27,recover=179,drag=190)),
       ('StunToIdle',stagger_join(low,True),dict(inhale=5,armour=16,guard=43)),
       ('Death',death(),dict(cry=5,body=70,hammer=114,settle=120))]:
        fn=PREFIX+name
        np.savez(SAMPLES/(fn+'.npz'),**data)
        result['clips'].append(dict(name=fn,intervals=len(data['q'])-1,loop=name=='Stun',fbx=fn+'.fbx',event_frames=marks))
        print('Authored',fn,flush=True)
        if name=='Death':
            pts=actor(np.stack((data['centers'][70,8],data['centers'][114,34:36].mean(0))))
            save(OUT/'death_contacts.json',dict(shoulder=pts[0].tolist(),hammer=pts[1].tolist()))
    save(SAMPLES/paths.CONTRACT,result)
