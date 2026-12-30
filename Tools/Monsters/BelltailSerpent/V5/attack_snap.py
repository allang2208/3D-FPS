"""Belltail V5.1. Recut wind-up and rebuild the short power stroke in absolute
skeletal bearings. Frame references inside the choreography use the original
audio timeline; remove only the leading intervals specified in TRIM on export.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from impact import OUT,paths,SAMPLES,save,sha
from author import PREV
from heavy import G,GUARD,actor,drop,mix,keys
from flow import rig,curve
from choreography import Y,P,R,AY,AP,AR,J,PIN,T,S,beat,rise

BT='A_BT51_'
A=paths.BASE/'Motion_V5_Phase1_20261229/Samples'
B=paths.BASE/'Motion_V5_Phase2_20261230/Samples'
C=paths.BASE/'Motion_V5_Phase3_20261230/Samples'
D=paths.BASE/'Motion_V4_D_20261224/Samples'
TRIM=dict(FangBite=6,CoilLunge=7,TailHammerSweep=3,TailSlamDoubleBite=10,SonicShriek=0,TailDrum=0)
LANDS=list(range(36,900,90))
PULSES=[34,44,57,67]
sources={}
def load(root,name):
    path=root/(('A_BT5_' if root in (A,B,C) else 'A_Belltail_')+name+'.npz')
    sources[path.relative_to(paths.BASE).as_posix()]=sha(path)
    return np.load(path)['angles']

def start(name,where,join):
    data=load(where,name)
    cut=TRIM[name]
    f=np.arange(cut,len(data),dtype=float)
    clock=f-cut*(1.-rise(f,cut,join))
    return f,PchipInterpolator(np.arange(len(data)),data)(clock)

def bake_angles(v):
    # Source tracks already contain the substepped torsion. Keep it exactly
    # once, recalculate support from the animated metal and mandible.
    v[:,PIN]=0
    lag=v.copy()
    rig.inertia(lag,False)
    v[:,AR]-=lag[:,AR]-v[:,AR]
    return rig.solve(v,G,G)

def phrase(v,f,sl,*poses):
    # Only replace the requested chain. Place matching outer knots so the
    # chest can brake while the bronze and lower plates continue to travel.
    mask=(f>=poses[0][0])&(f<=poses[-1][0])
    v[mask,sl]=keys(f[mask],*poses)[:,sl]

def sample(v,f,at):
    return v[at-int(f[0])].copy()

def bite():
    f,v=start('FangBite',A,21)
    old=load(PREV,'FangBite')
    # Load much deeper, delay the actual spring until the neck folds over.
    folded=mix(sample(v,f,22),old[23],.66)
    folded[2]=G[2]
    catch=old[33].copy()
    rip=mix(old[40],sample(v,f,42),.50)
    rip[0]+=9.
    rip[Y]+=T*8.
    rip[R]+=T*6.
    phrase(v,f,slice(0,27),(6,G),(14,mix(G,folded,.48)),(21,folded),
        (25,mix(folded,old[25],.33)),(27,old[27]),(29,old[29]),(30,old[30]),
        (31,old[31]),(32,old[32]),(33,catch),(35,old[35]),(40,rip),
        (46,sample(v,f,46)),(53,sample(v,f,53)))
    v[:,J]=curve(f,6,G[J],13,6,20,-7,24,-12,27,-29,29,-44,30,-43,31,-36,32,1,
                 33,15,38,15,43,10,48,-10,56,-4,67,11,78,6,87,G[J])
    # A short shoulder hitch is followed by a transverse tug; the jaw stays
    # clamped through that tug, never freezes the full skeleton.
    v[:,P]-=beat(f[:,None]-1.2*T,33,35,36,41)*np.sin(T*np.pi)*3.1
    v[:,AY]+=beat(f[:,None]-6.*S,29,34,35,49)*np.sin(S*np.pi*2.)*4.5
    return bake_angles(v)

def lunge():
    f,v=start('CoilLunge',B,27)
    old=load(PREV,'CoilLunge')
    # Match the root's committed travel, but do not creep forward with
    # the neck during the entire chase step.
    brace=mix(sample(v,f,26),old[25],.52)
    brace[2]=G[2]
    preload=mix(brace,old[38],.55)
    preload[2]=6.
    phrase(v,f,slice(0,27),(7,G),(15,mix(G,brace,.53)),(23,brace),
        (31,mix(brace,preload,.22)),(36,preload),(39,old[38]),(41,old[40]),
        (42,mix(old[41],old[42],.51)),(43,old[43]),(44,old[44]),(46,old[46]),
        (48,old[48]),(51,old[52]),(56,sample(v,f,56)),(58,sample(v,f,58)))
    v[:,J]=curve(f,7,G[J],16,2,24,-9,32,-14,37,-21,42,-43,44,-45,45,-30,
                  46,2,47,15,52,15,56,5,61,-9,71,-3,84,10,99,G[J])
    v[:,R]+=beat(f[:,None]-T,46,50,51,57)*T*7.4
    return bake_angles(v)

def sweep():
    f,v=start('TailHammerSweep',B,25)
    old=load(PREV,'TailHammerSweep')
    # Start from a coiled guard; accelerate through centre, let the outer
    # end run out past the target, preserve the original floor strike.
    phrase(v,f,slice(0,90),(22,sample(v,f,22)),(28,old[28]),(33,old[33]),
         (35,old[35]),(37,old[37]),(39,old[39]),(41,old[41]),(43,old[43]),
         (46,sample(v,f,46)),(52,sample(v,f,52)))
    return bake_angles(v)

def double():
    f,v=start('TailSlamDoubleBite',B,54)
    old=load(D,'TailSlamDoubleBite')
    # Restore the older steep final fall. It now passes through the previous
    # last five poses in six frames. Keep the V5 compression after the crash.
    phrase(v,f,slice(0,90),(54,sample(v,f,54)),(64,old[64]),(70,old[70]),
           (74,old[75]),(76,old[77]),(78,old[78]),(79,old[79]),(80,sample(v,f,80)),
           (82,sample(v,f,82)),(85,sample(v,f,85)))
    for at,side in [(109,1.),(149,-1.)]:
        # The two bites track different headings. Kick off on alternating
        # shoulders, snap shut, maintain contact briefly and rake outwards.
        coil=old[at-12].copy()
        coil[1]+=10
        coil[R]-=T*5.*side
        rip=mix(sample(v,f,at+9),old[at+10],.68)
        rip[Y]+=T*side*7.
        rip[0]+=side*8.
        phrase(v,f,slice(0,27),(at-22,sample(v,f,at-22)),(at-13,coil),
           (at-8,mix(coil,old[at-10],.33)),(at-6,old[at-9]),
           (at-4,old[at-7]),(at-2,old[at-4]),(at,old[at]),
           (at+2,old[at+2]),(at+4,old[at+4]),(at+9,rip),
           (at+15,sample(v,f,at+15)),(at+17,sample(v,f,at+17)))
        q=f-at
        w=beat(q,-18,-12,10,16)
        v[:,J]=mix(v[:,J],curve(q,-18,5,-13,1,-9,-9,-6,-23,-4,-42,-3,-47,-2,-44,
            -1,-31,0,1,1,15,6,15,11,4,16,-7),w)
        v[:,P]-=beat(q[:,None]-T,0,3,4,9)*T*5.4
    return bake_angles(v)

def voice():
    f,v=start('SonicShriek',C,20)
    old=load(PREV,'SonicShriek')
    # The hiss has a fixed printed transient on F34. Pull the chin back
    # instead of leaking the forward travel into the inhale.
    high=mix(v[20],old[23],.41)
    phrase(v,f,slice(0,27),(12,v[12]),(19,v[19]),(25,high),
        (28,mix(high,old[29],.4)),(30,old[30]),(32,mix(old[31],old[32],.77)),
        (34,v[34]),(36,v[36]),(39,v[39]))
    mask=(f>=18)&(f<=34)
    v[mask,J]=curve(f[mask],18,v[18,J],24,-4,28,-11,31,-30,33,-45,34,-47)
    return bake_angles(v)

def drum():
    f,v=start('TailDrum',C,23)
    # Leave the full 30-frame counter window and each impact pose in place.
    # Delay the weight at the crown, then drop it in a compact percussive arc.
    sampler=PchipInterpolator(f,v)
    for hit in LANDS:
        sel=(f>=hit-17)&(f<=hit)
        t=f[sel]-hit
        clock=curve(t,-18,-18,-17,-17,-11,-13.5,-7,-11,-5,-9,-3,-6,-1,-2,0,0)
        v[sel,:90]=sampler(hit+clock)[:,:90]
    return bake_angles(v)

def collision(near,lunge,sweep,slam):
    def vec(p):return 'FVector('+','.join(f'{x:.3f}' for x in p)+')'
    code=['// Generated by Tools/Monsters/BelltailSerpent/V5/attack_snap.py. Actor space above feet, cm.',
          '#pragma once','','#include "BelltailV5Contact.h"','','namespace BelltailV51','{','    using BelltailV5::FFangPair;']
    # Upper fang bind coordinates from the original skeletal mesh.
    teeth=np.array([[8.1615,-276.5534,12.1151,1.],[-8.4043,-276.5604,12.1246,1.]])
    for name,data,first,last in [('Bite',near,23,28),('Lunge',lunge,35,42),('FirstFang',slam,95,103),('SecondFang',slam,135,143)]:
        pairs=actor((data['mat'][first:last+1,9]@teeth.T).transpose(0,2,1))
        code.append(f'    inline const FFangPair {name}[] = {{ // F{first}..{last}')
        for left,right in pairs:code.append('        {'+vec(left)+', '+vec(right)+'},')
        code.append('    };')
    code.append('    inline const FVector Hammer[] = { // F34..47')
    for p in actor(sweep['centers'][34:48,34:36].mean(1)):code.append('        '+vec(p)+',')
    code.append('    };')
    for name,data,frame in [('RearDrop',lunge,51),('SweepDrop',sweep,60),('SlamDrop',slam,70)]:
        code.append(f'    inline const FVector {name} = {vec(drop(data,frame))}; // F{frame}')
    code.append('}')
    source='\n'.join(code)+'\n'
    path=paths.PROJECT/'Source/FPSGAME/Monsters/BelltailV51Strikes.h'
    (OUT/path.name).write_text(source,encoding='utf8')
    if path.exists() and path.read_text(encoding='utf8')!=source:
        raise FileExistsError('Preserve the live strike table and merge the new output separately.')
    if not path.exists():path.write_text(source,encoding='utf8')
    print(path,flush=True)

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
    lines=['// Generated by V5/attack_snap.py. 60 Hz, actor space cm, degrees.',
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
    path=paths.PROJECT/'Source/FPSGAME/Monsters/BelltailV51Resonance.h'
    text='\n'.join(lines)+'\n'
    (OUT/path.name).write_text(text,encoding='utf8')
    if path.exists() and path.read_text(encoding='utf8')!=text:
        raise FileExistsError('Keep the previous table, merge the new output manually.')
    if not path.exists():path.write_text(text,encoding='utf8')
    save(OUT/'contacts.json',dict(drums=LANDS,patch_cm=patches.round(3).tolist(),launches=PULSES,
        lip_forward_right_yaw_height_pitch=mouth.round(3).tolist()))
    print('Launch sites',mouth[PULSES].round(2),'Patch',patches.mean(0),flush=True)

def bake():
    events=[
      dict(lock=23,start=30,snap=32,withdraw=36),
      dict(lock=21,drive=42,start=43,snap=46,plant=58),
      dict(lock=26,start=38,crest=43,plant=63),
      dict(lock=64,plant=80,lock_left=99,left=109,lock_right=139,right=149),
      dict(lock=26,front=34,right=44,centre=57,left=67),
      {f'impact_{i+1}':at for i,at in enumerate(LANDS)}]
    spec=dict(version='5.1',fps=60,root_motion=False,trim=TRIM,clips=[])
    all_tracks=[]
    for key,make,markers in zip(TRIM,[bite,lunge,sweep,double,voice,drum],events):
        v=make()
        name=BT+key
        np.savez(SAMPLES/(name+'.npz'),**v)
        spec['clips'].append(dict(name=name,intervals=len(v['q'])-1,loop=False,fbx=name+'.fbx',
            event_frames={k:t-TRIM[key] for k,t in markers.items()}))
        all_tracks.append(v)
        print('Authored',name,flush=True)
    spec['sources']=sources
    save(SAMPLES/paths.CONTRACT,spec)
    collision(*all_tracks[:4])
    tracks(all_tracks[5],all_tracks[4])
