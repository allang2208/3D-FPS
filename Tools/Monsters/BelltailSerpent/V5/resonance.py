"""V5 continuous neck and hammer choreography, 60 Hz in cm and absolute degrees."""
import numpy as np
from phase3 import SAMPLES,OUT,paths,save,sha,PREFIX
from author import PREV
from heavy import G,GUARD,keys,mix,actor
from flow import rig,curve,spring
from choreography import T,S,Y,P,R,AY,AP,AR,J,PIN,LIFT,rise,beat

DRUM=paths.BASE/'Motion_V4_I_20261224/Samples/A_Belltail_TailDrum.npz'
ROAR=PREV/'A_Belltail_SonicShriek.npz'
LANDS=list(range(36,900,90))
PULSES=[34,44,57,67]

def solve(v,free):
    # Plate roll travels a little behind the vertebrae. Do not filter the
    # acoustic mouth aperture or add twist to a planted casting.
    for sl,hz,w in [(AR,10.-6.7*S,.52*S),(R,11.-5*T,.47*T),(AY,10.-6.*S,.34*S)]:
        v[:,sl]+=(spring(v[:,sl],hz,.82,False)-v[:,sl])*free[:,None]*w
    inertia=v.copy()
    rig.inertia(inertia,False)
    v[:,AR]-=(inertia[:,AR]-v[:,AR])*(1.-free[:,None])
    v[:,PIN]=0
    v[:,LIFT]=.5+(G[LIFT]-.5)*free
    return rig.solve(v,G,G)

def drum():
    f=np.arange(901.)
    hit=np.load(DRUM)['angles'][36].copy()
    # One fixed metal/stone patch. Preserve the original 15-second horizon,
    # with ten different arches, counterbalances and directions of recoil.
    hold=beat(f,0,30,855,900)
    v=mix(G,hit,hold[:,None])
    coil=beat(f[:,None]-4.1*S,0,25,851,895)
    v[:,AY]=mix(G[AY],hit[AY],coil)
    v[:,AP]=mix(G[AP],hit[AP],coil)
    v[:,AR]=mix(G[AR],hit[AR],coil)
    v[:,Y]=mix(G[Y],np.array([16,29,38,34,19,4,-8,-11]),hold[:,None])
    v[:,P]=mix(G[P],np.array([12,36,62,80,69,39,14,-9]),hold[:,None])
    v[:,R]=mix(G[R],np.array([0,3,6,9,10,8,6,4]),hold[:,None])
    v[:,J]=mix(G[J],3.,hold)
    arch=np.array([0,0,0,0,1,3,8,15,25,40,53,64,74,80,83,82,76,66,53,40,28])
    free=np.ones(len(f))
    for i,at in enumerate(LANDS):
        t=f-at
        side=(1,-.62,-1,.45,1,-.55,.78,-1,-.38,.88)[i]
        amp=(.98,.86,.94,1.02,.89,1.01,.93,1.04,.95,1.09)[i]
        start=-35 if not i else -68
        crest=(-14,-12,-16,-14,-13)[i%5]
        # The proximal rings pick up first. A faster final arc carries the
        # rigid head into the floor without easing to a stop in mid-air.
        q=t[:,None]
        lag=q-4.6*S
        hoist=curve(lag,start,0,-27,.43 if not i else .67,crest-5,.92,crest,1,-6,.96,0,0)
        fall=curve(q,-19,1,-14,.995,-10,.92,-7,.80,-4,.57,-2,.33,-1,.176,0,0)
        lift=mix(hoist,fall,rise(q,-13,-8))*amp
        v[:,AP]+=lift*arch
        v[:,AY]+=lift*(15+5*side)*rise(S,.19,.9)
        v[:,AR]-=lift*np.sin(np.pi*S)*(12+4*side)
        # A short rebound flexes the collar, then the heavy end seats again.
        after=q-3.*(1.-S)
        v[:,AP]+=beat(after,0,4,5,14)*rise(S,.42,.85)*(2.4+.72*side)
        v[:,AR]+=beat(after,0,3,4,17)*np.sin(.68*after)*np.sin(np.pi*S)*7.8
        v[:,AY]+=beat(after,0,6,7,19)*np.sin(2*np.pi*S)*2.1*side
        load=beat(t,start,crest,-9,0)
        letgo=beat(t,7,21,24,48)
        v[:,0]+=load*(6+6*side)-letgo*5.
        v[:,1]+=load*26.+letgo*8.
        # Load through the breast, head opposite the cast; the chin dips
        # after impact, with the eyes already turning toward the next lift.
        c=q-3.*T
        brace=beat(c,-11,2,3,22)
        sight=beat(q-3.*(1.-T),start,crest,-8,11)
        v[:,P]+=sight*np.array([1,4,7,12,15,16,14,10])
        v[:,P]-=brace*np.array([1,5,9,15,17,16,13,10])
        v[:,P]+=beat(c,8,17,18,31)*T*5
        v[:,Y]+=sight*(4.+side*13.)*T-brace*(5+side*8)*T
        v[:,Y]+=beat(c,6,18,22,44)*np.sin(T*np.pi)*side*8.
        v[:,R]+=T*(brace*(8+side*7)-sight*(4+side*6))
        v[:,J]-=load*9.+beat(t,-9,2,4,24)*(19.+side*3.)
        free*=1.-beat(t,-8,-1,2,13)
    # Unwind after the last contact, not as a rigid turn of the whole animal.
    v[:,AY]+=beat(f[:,None]-5*S,855,869,872,894)*np.sin(S*np.pi*2)*9.
    v[:,Y]-=beat(f[:,None]-2*T,858,871,874,894)*T*9.
    return solve(v,free)

def roar():
    f=np.arange(112.)
    old=np.load(ROAR)['angles']
    # Compress into the throat, inhale through a rising S, then project with
    # the mandible already opening. Preserve original directions at the accents.
    bow=G.copy()
    bow[:2]=[-7,10]
    bow[Y]=[-12,-17,-16,-4,12,19,11,1]
    bow[P]=[6,18,38,54,46,19,-2,-16]
    bow[R]-=T*6.
    breath=G.copy()
    breath[:2]=[9,29]
    breath[Y]=[-9,-9,3,16,19,13,2,-3]
    breath[P]=[18,48,85,111,94,63,38,22]
    breath[R]+=7*T
    release=mix(breath,old[34],.24)
    release[:2]=[7,6]
    release[P]=[13,36,68,92,85,62,39,24]
    exhale=old[34].copy()
    exhale[P]+=[0,1,3,5,5,4,3,7]
    right=old[44].copy()
    middle=old[57].copy()
    left=old[67].copy()
    for p in (right,middle,left):p[P]+=[0,1,2,3,4,4,1,3]
    recover=mix(G,left,.32)
    recover[:2]=[9,-10]
    recover[P]=[7,22,43,57,47,18,-3,-13]
    # A continuous sweep with neck and jaw pumping on the four vocal attacks.
    # Avoid recentering or shutting the jaw between breaths.
    v=keys(f,(0,G),(8,bow),(20,breath),(25,release),(30,mix(release,exhale,.57)),
        (34,exhale),(39,mix(exhale,right,.54)),(44,right),(48,mix(right,middle,.13)),
        (57,middle),(63,mix(middle,left,.72)),(67,left),(71,mix(left,recover,.16)),
        (80,recover),(89,mix(recover,G,.58)),(99,mix(breath,G,.86)),(111,G))
    v[:,J]=curve(f,0,G[J],8,12,15,6,22,-6,28,-25,34,-47,39,-32,44,-46,51,-29,57,-44,
                 62,-34,67,-48,72,-40,78,-22,84,-4,89,10,98,5,111,G[J])
    # Coil enough to brace a roar without lifting the hammer like a strike.
    brace=G.copy()
    brace[AY]=[17,22,17,1,-21,-44,-65,-80,-90,-92,-83,-70,-51,-30,-15,-6,-7,-13,-24,-31,-34]
    brace[AR]=np.sin(np.pi*S)*-7.
    for sl in (AY,AP,AR):
        v[:,sl]=mix(G[sl],brace[sl],beat(f[:,None]-6*S,1,26,69,103))
    v[:,AY]+=np.sin(f[:,None]*.11-5*S)*beat(f[:,None],8,32,73,105)*5.*np.sin(np.pi*S)
    v[:,P]+=beat(f[:,None]-3*T,10,16,18,27)*np.array([0,1,4,7,9,7,4,1])
    v[:,Y]+=beat(f[:,None]-3*T,72,82,83,99)*T*11.
    for at,side in zip(PULSES,[1.,-.8,-1.,.85]):
        q=f[:,None]-at
        pulse=beat(q-2.25*T,0,3,3.3,8)
        v[:,P]+=pulse*np.array([1,3,6,9,10,8,6,4])
        v[:,R]+=pulse*T*side*6.
        v[:,1]+=beat(f-at,0,3,3.4,8)*11.
        v[:,AR]+=beat(q-7*S,1,5,6,13)*np.sin(np.pi*S)*side*5.
    return solve(v,1.-beat(f,23,32,70,87))

def tracks(dr,voice):
    # Calibrated V2 upper/lower lip vertices, the lower one follows the jaw.
    upper=voice['mat'][:,9]@np.array([0,-290.5508,31.0163,1])
    lower=voice['mat'][:,10]@np.array([0,-278.5232,-11.3716,1])
    lip=actor(.5*(upper+lower))
    d=lip-actor(voice['centers'][:,9])
    yaw=np.degrees(np.arctan2(d[:,1],d[:,0]))
    pitch=np.degrees(np.arctan2(d[:,2],np.linalg.norm(d[:,:2],axis=1)))
    mouth=np.column_stack((lip[:,:2],yaw,lip[:,2],pitch))
    metal=rig.V[rig.labels==34]
    clouds=dr['mat'][LANDS,34]
    pos=metal@clouds[:,:,:3].transpose(0,2,1)+clouds[:,None,:,3]
    patches=np.array([actor(p[p[:,2]<=p[:,2].min()+1.5].mean(0)) for p in pos])
    # Keep the descent light on the moving bronze centre even on actors whose
    # previous skeletal tick was culled. The hit itself uses the traced floor.
    centers=actor(dr['centers'][:,34:36].mean(1))
    def row(p):return ','.join(f'{x:.3f}f' for x in p)
    lines=['// Generated by V5/resonance.py. 60 Hz, actor space cm, degrees.',
           '#pragma once','','#include "CoreMinimal.h"','','namespace BelltailShriek','{',
           '    struct FMouth { float Forward, Right, Yaw, Height, Pitch; };',
           '    inline constexpr int32 Begin = 9;',
           '    inline constexpr FMouth Aperture[] = {']
    lines+=['        {'+row(p)+'},' for p in mouth[9:86]]
    lines+=['    };',
            '    inline const FMouth& Pose(int32 Frame)',
            '    {',
            '        return Aperture[FMath::Clamp(Frame-Begin,0,int32(UE_ARRAY_COUNT(Aperture))-1)];',
            '    }','}','','namespace BelltailDrum','{',
            '    inline const FVector LocalPatch('+row(patches.mean(0)[:2])+',0.f);',
            '    inline constexpr float Descent[10][37][3] = {']
    for f in LANDS:
        lines+=['        {',*['            {'+row(p)+'},' for p in centers[f-36:f+1]],'        },']
    lines+=['    };','}']
    path=OUT/'BelltailV5Resonance.h'
    text='\n'.join(lines)+'\n'
    path.write_text(text,encoding='utf8')
    save(OUT/'contacts.json',dict(drums=LANDS,patch_cm=patches.round(3).tolist(),launches=PULSES,
        lip_forward_right_yaw_height_pitch=mouth.round(3).tolist()))
    print('Launch sites',mouth[PULSES].round(2),'Patch',patches.mean(0),flush=True)

def bake():
    spec=dict(version=5,phase=3,fps=60,root_motion=False,
        sources={str(x.relative_to(paths.BASE)):sha(x) for x in (GUARD,DRUM,ROAR)},clips=[])
    d=drum()
    r=roar()
    marks={f'contact_{i+1:02d}':at for i,at in enumerate(LANDS)}
    marks.update({f'release_if_uncountered_{i+1:02d}':at+15 for i,at in enumerate(LANDS)})
    cry=dict(draw=9,crest=20,lock=26,front=34,right=44,centre=57,left=67,release=80,end_wave=88)
    for suffix,track,events in [('TailDrum',d,marks),('SonicShriek',r,cry)]:
        name=PREFIX+suffix
        np.savez(SAMPLES/(name+'.npz'),**track)
        spec['clips'].append(dict(name=name,intervals=len(track['q'])-1,loop=False,
                                  fbx=name+'.fbx',event_frames=events))
    save(SAMPLES/paths.CONTRACT,spec)
    tracks(d,r)
