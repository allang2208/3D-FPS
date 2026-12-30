"""Phase 1. Local animation channels for the split 36-bone Belltail rig, in cm / degrees.
All poses share one guarded silhouette. The bronze mass never inherits a rotation from a chest rig.
"""
import numpy as np
from math import pi, tau
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from author import SAMPLES,OUT,REF,PREV,PREFIX,paths,save,sha
from choreography import REST,Y,P,R,AY,AP,AR,J,T,S,PIN,LIFT,rise,beat,taste,rattle
import solve as rig

ref=np.load(REF)
guard=REST.copy()
guard[:3]=[0.,5.,0.]
guard[Y]=[-10,-12,-9,1,9,12,6,0]
guard[P]=[9,29,55,71,61,35,9,-7]
guard[R]=[0,1,2,3,2,0,-2,-1]
guard[AY]=[11,20,22,13,-4,-22,-39,-49,-51,-45,-33,-19,-7,2,6,2,-8,-22,-37,-44,-44]
guard[PIN]=.34
guard[LIFT]=1.1
guard[J]=7.
rig.REST=guard  # Use the V5 plant for the existing skin support / pin solver in this process only.
xpos=np.cumsum(rig.length[rig.back])-rig.length[rig.back]*.5
NAMES=['Idle','Slither','Pursuit','IdleToSlither','SlitherToIdle','FangBite']
# The lead of the chin, rolling shoulders and off-beat gestures are independent.
def curve(x,*keys):
    k,v=np.array(keys,float).reshape(-1,2).T
    return PchipInterpolator(np.r_[k[0]-.1,k,k[-1]+.1],np.r_[v[0],v,v[-1]])(np.clip(x,k[0],k[-1]))

def sample(name,bone,axis,phase):
    a=ref[name][:,bone,axis].copy()
    if name=='Slither':
        # Extract one representative locomotion cycle from the three V9 cycles.
        a=a[:-1].reshape(3,-1).mean(0)
    else: a=a[:-1]
    a=gaussian_filter1d(a,1.3,mode='wrap')
    a-=a.mean()
    a/=max(.01,np.max(abs(a)))
    return np.interp((phase%1.)*len(a),np.arange(len(a)+1),np.r_[a,a[0]])

def spring(x,hz,damping,loop):
    # 480 Hz secondary response, warm-started for periodic tracks.
    src=np.tile(x[:-1],(3,1)) if loop else x
    nextrow=np.roll(src,-1,axis=0)
    if not loop: nextrow[-1]=src[-1]
    k=tau*hz
    pos=src[0].copy()
    vel=np.zeros_like(pos)
    out=[]
    for a,b in zip(src,nextrow):
        out.append(pos.copy())
        for s in range(8):
            drive=(a+(b-a)*(s+1)/8.-pos)*k*k
            vel+=(drive-2*damping*k*vel)/480.
            pos+=vel/480.
    if loop: out=out[len(x)-1:2*(len(x)-1)]+[out[len(x)-1]]
    return np.vstack(out)

def idle():
    frames=np.arange(337.)
    v=np.tile(guard,(len(frames),1))
    t=frames/336.
    inhale=sample('Idle',0,2,t)
    listen=sample('Idle',0,0,t)
    # Watch first, then let the neck follow. The armour moves across two different breaths.
    gaze=curve(frames,0,0,32,0,55,-.48,76,-.36,119,0,183,.14,198,.83,228,.78,255,.1,295,0,336,0)
    v[:,Y]+=listen[:,None]*np.array([1,2.8,4,5.4,6.6,7.6,8.,8.4])+gaze[:,None]*T**2*10.
    v[:,P]+=inhale[:,None]*np.array([.84,2.2,2.6,1.8,-.5,-1.32,-2.8,-3.3])
    v[:,R]+=(-3.8*listen+3.2*gaze)[:,None]*T
    v[:,0]+=2.5*listen
    v[:,1]+=1.75*sample('Idle',0,1,t)
    v[:,J]+=1.5*inhale-2.6*np.sin(tau*t*2)
    phase=t[:,None]*tau*2-5.4*S
    v[:,AY]+=np.sin(phase)*(2.1+1.45*S)+np.cos(phase*.5)*1.77*S
    v[:,AR]+=np.sin(phase+.54)*2.6*np.sin(pi*S)
    v[:,LIFT]+=.52*np.cos(tau*2*t-.36)
    for f,row in enumerate(v):
        taste(row,f/60,1.29,.45)
        taste(row,f/60,3.60,.28,.67)
        rattle(row,f/60,4.28,4.60,3.6)
    return v

def stride(f,fast=False):
    phase=f/108.
    w=tau*phase
    # One travelling bend every 416 cm. Pursuit is flatter and narrower, never twice as loose.
    q=w-.097*np.sin(2*w)+.038*(1.-np.cos(w))
    factor=.69 if fast else 1.
    v=np.tile(guard,(len(f),1))
    v[:,0]=-18.5*factor*np.sin(q)
    v[:,1]=2.7-2.2*np.sin(q*2-.28)
    wave=xpos[None,:]*tau/416.-q[:,None]
    v[:,AY]=guard[AY]*(.65 if fast else .76)
    v[:,AY]+=factor*(16.4+3.3*np.sin(pi*S)-7*rise(S,.66,1.))*np.cos(wave)
    v[:,AR]+=factor*np.sin(wave+.24)*(1.-.8*S)*3.2
    v[:,AP]+=np.sin(wave*2-.6)*rise(S,.35,.72)*(1.-rise(S,.72,.94))*.42
    v[:,LIFT]=(2.85 if fast else 1.75)+.64*np.sin(2*q-1.1)
    v[:,PIN]=0.
    neck=np.array([15,45,75,103,131,160,187,239])
    flank=sample('Slither',0,0,phase-.043)
    reach=sample('Slither',0,1,phase)
    lift=sample('Slither',0,2,phase)
    v[:,Y]=guard[Y]*.75+factor*(-np.cos(-neck*tau/416.-q[:,None])*(15.-11.*T**2)+flank[:,None]*T*4.8)
    v[:,P]=np.array([9,27,52,68,57,31,7,-6])-(np.array([1,2,4,4,3,2,.5,0]) if fast else 0.)
    v[:,P]+=lift[:,None]*np.array([.6,1.7,2.3,1.2,-.7,-1.5,-2.5,-1.5])
    v[:,P]+=np.sin(2*q[:,None]-1.22*T)*1.2+reach[:,None]*1.1
    v[:,R]+=factor*(3.1*np.sin(q[:,None]+2.1*T)-flank[:,None]*T*4.5)
    v[:,J]=6.+1.58*np.sin(q-.21)
    if not fast:
        for t,row in zip(f,v):taste(row,t/60.,.61,.32,.62)
    return v

def bite():
    # V9 jaw-bite recoil converted to a signed lateral force, not a borrowed pose.
    f=np.arange(88.)
    v=np.tile(guard,(len(f),1))
    trace=ref['JawBite'][:,0,0]
    lateral=np.interp(f,[0,17,33,46,62,87],[0,15,26,40,52,len(trace)-1])
    lateral=np.interp(lateral,np.arange(len(trace)),trace)
    lateral*=beat(f,0,15,65,86)
    load=curve(f,0,0,6,.09,14,.71,19,1,22,.95,26,.74,30,.33,33,0)
    hold=curve(f,0,0,34,0,39,.45,44,1,48,.74,54,-.37,59,-.29,66,.15,78,0,87,0)
    # Keep the proven reach and closing pose on F33..34. Use the preceding
    # frames to extend upper links, so the pelvis does not have to teleport.
    old=np.load(PREV/'A_Belltail_FangBite.npz')['angles']
    locked=old[33].copy()
    v[:,0]=curve(f,0,0,9,-4,18,-13,23,-11,28,-8,31,-4,33,0,35,0,43,6,54,-4,68,2,87,0)
    v[:,1]=curve(f,0,5,8,10,19,30,23,27,26,23,29,13,30,-3,31,-23,32,-44,33,-61,34,-63,38,-58,46,-35,54,-29,64,-12,74,8,87,5)
    v[:,Y]=guard[Y]+load[:,None]*np.array([-6,-9,-7,-3,2,3,4,-2])
    v[:,Y]+=lateral[:,None]*np.array([.023,.047,.064,.082,.094,.12,.14,.16])
    fire=rise(f[:,None]-.78*T,21.,32.)
    recover=rise(f[:,None]+2.*T,38.,79.)
    v[:,Y]+=(locked[Y]-v[:,Y])*fire*(1.-recover)
    v[:,Y]+=hold[:,None]*(3.+9.*T)
    v[:,R]=guard[R]+load[:,None]*T*(-6.)
    v[:,R]+=(locked[R]-v[:,R])*fire*(1.-recover)+hold[:,None]*T*10.
    # F29..34 is sampled for the same five active sweeps as the shipped bite.
    peak=np.array([20.,49.,76.,95.,75.,46.,18.,-9.])
    cock=np.array([22.,53.,84.,103.,86.,54.,18.,-11.])
    for i in range(8):
        v[:,11+i]=curve(f,0,guard[P][i],9,guard[P][i]+.27*(cock[i]-guard[P][i]),
            19-1.2*T[i],cock[i],25-.85*(1.-T[i]),cock[i]*.97,
            28.5-.4*(1.-T[i]),peak[i],31.,peak[i]*.47+locked[P][i]*.53,
            33.85,locked[P][i],36.,locked[P][i]+.45,45.+1.2*T[i],.48*guard[P][i]+.52*locked[P][i],
            54.,.43*guard[P][i]+.57*locked[P][i],68.,guard[P][i]+1.3,79.,guard[P][i]-.8,87.,guard[P][i])
    v[:,P]+=hold[:,None]*T*6.
    v[:,J]=curve(f,0,7,7,9,15,-4,21,-13,27,-31,29,-40,30,-38,31,-26,32,-5,
                  33,13,34,15,43,13,51,9,59,-11,64,-6,72,6,80,9,87,7)
    v[:,91]=-8*beat(f,21,27,54,65)
    # The proximal coil compresses against the ground then pays out behind the jaw.
    t=f[:,None]-5.*S
    brace=curve(t,0,0,7,.08,19,1,25,1,36,-.66,45,-.47,56,.12,70,-.11,84,0)
    v[:,AY]+=brace*(np.sin(tau*S+.35)*14.+3.*np.sin(2*tau*S))
    v[:,AR]+=brace*4.*np.sin(pi*S)
    v[:,LIFT]+=1.*beat(f,24,32,35,49)+.37*beat(f,51,58,61,74)
    v[:,PIN]=.52+.34*beat(f,10,20,42,69)
    for i,row in enumerate(v):
        rattle(row,i/60.,.09,.4,4.3)
        taste(row,i/60.,1.15,.25,.42)
    return v

def follow(v,loop):
    # Collar, ventral armour, loose tail joints and rigid bell have separate
    # inertia. Sway progressively falls behind the driving trunk.
    for sl,frequencies,drag in [(AY,9.4-6.65*S**1.47,.83),(AR,11.5-8.1*S,.76)]:
        v[:,sl]=spring(v[:,sl],frequencies,drag,loop)
    v[:,R]=spring(v[:,R],9.6-3.9*T,.89,loop)
    if loop:v[-1]=v[0]
    return v

def bridge(start,stop):
    # Start flows into frame zero of travel. The stop pose is a compression +
    # release target; runtime brings in the actual moving S from any phase.
    n=20 if start else 42
    f=np.arange(n+1,dtype=float)
    u=f/n
    g=stride(f-n if start else f*.39)
    v=np.tile(stop,(len(f),1))
    # Start with a neck lead, then release the mass from the tail.
    for sl,x,lo,hi in [(Y,T,.00,.81),(P,T,.00,.81),(R,T,.03,.86),(AY,S,.045,.87),
                        (AR,S,.04,.88),(AP,S,.07,.90)]:
        amt=rise(u[:,None]-.08*x,lo,hi) if start else 1.-rise(u[:,None]-.08*x,.0,.81)
        if not start:amt*=.26
        v[:,sl]+=(g[:,sl]-stop[sl])*amt
    strength=beat(u,0,.35,.46,1.)
    amount=rise(u,0,.93) if start else .21*(1.-rise(u,0,.78))
    v[:,:2]+=(g[:,:2]-v[:,:2])*amount[:,None]
    v[:,1]+=strength*(3.4 if start else -6.4)
    v[:,P]+=strength[:,None]*np.array([1.,2.5,3.,.7,-1.,-2.,-3.,-4.])*(1. if start else -1.)
    if not start:v[:,P]+=beat(u,.27,.59,.65,.94)[:,None]*T*3.5
    v[:,PIN]=.28*(1.-amount)
    v[:,LIFT]=1.1+.61*amount
    return v

def bake():
    full={}
    raw={'Idle':idle(),'Slither':stride(np.arange(109.)),'Pursuit':stride(np.arange(109.),True)}
    for name,v in raw.items():
        full[name]=rig.solve(follow(v,True),cyclic=True)
    anchor=full['Idle']['angles'][0]
    full['IdleToSlither']=rig.solve(follow(bridge(True,anchor),False),anchor,full['Slither']['angles'][0])
    full['SlitherToIdle']=rig.solve(follow(bridge(False,anchor),False),None,anchor)
    full['FangBite']=rig.solve(follow(bite(),False),anchor,anchor)
    markers={'Idle':dict(scent_left=91,scent_right=224,bronze_rattle=257),
             'Slither':dict(surge_a=27,surge_b=81),'Pursuit':dict(surge_a=27,surge_b=81),
             'IdleToSlither':dict(release=7),'SlitherToIdle':dict(brace=12,settle=34),
             'FangBite':dict(load=19,lock=23,open=29,contact=33,release=60,recover=83)}
    spec=dict(version=5,phase=1,fps=60,root_motion=False,stride_cm=416,
              reference=sha(REF),basis=sha(PREV/'A_Belltail_FangBite.npz'),clips=[])
    for name,d in full.items():
        fn=PREFIX+name
        np.savez(SAMPLES/(fn+'.npz'),**d)
        spec['clips'].append(dict(name=fn,intervals=len(d['q'])-1,loop=name in raw,
              fbx=fn+'.fbx',event_frames=markers[name]))
    save(SAMPLES/paths.CONTRACT,spec)
    # Derived tooth sockets are an input to the authoritative collision, not a separate timer.
    m=full['FangBite']['mat'][29:35,9]
    points=[]
    # V4/read_reach_ue.py gives the bind sockets in mesh space. FBX reverses Y,
    # actor yaw is -90 degrees, so actor (forward,right) is (-Blender Y,-Blender X).
    for tooth in [(8.1615,-276.5534,12.1151),(-8.4043,-276.5604,12.1246)]:
        xyz=m@np.r_[tooth,1.]
        points.append(np.stack([-xyz[:,1],-xyz[:,0],xyz[:,2]],axis=-1).round(3))
    result=[dict(frame=29+i,left=x.tolist(),right=y.tolist()) for i,(x,y) in enumerate(zip(*points))]
    save(OUT/'fangs.json',result)
    print('Fang track',result,flush=True)
    print('Baked',list(full),SAMPLES,flush=True)
