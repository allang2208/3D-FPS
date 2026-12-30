"""Heavy attacks on the V5 guard. Frame times are in the source 60 Hz clock.

Use the calibrated poses at the weapon contacts, not the old coiled transitions.
Angles are absolute bearings. A negative bearing beyond -180 is intentional.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from author import PREV,SAMPLES as FIRST
from phase2 import SAMPLES,OUT,paths,save,sha,PREFIX
from flow import curve,spring,rig
from choreography import Y,P,R,AY,AP,AR,J,PIN,LIFT,S,T,rise,beat

GUARD=FIRST/'A_BT5_Idle.npz'
G=np.load(GUARD)['angles'][0]
LUNGE=PREV/'A_Belltail_CoilLunge.npz'
SWEEP=PREV/'A_Belltail_TailHammerSweep.npz'
SLAM=paths.BASE/'Motion_V4_D_20261224/Samples/A_Belltail_TailSlamDoubleBite.npz'
FRONT=slice(0,27)
REAR=slice(27,90)

def mix(a,b,w):
    return a+(b-a)*w

def keys(f,*poses):
    # Flat tangents at rest only. Intermediate poses can carry velocity through a knot.
    t,x=zip(*poses)
    return PchipInterpolator([t[0]-1,*t,t[-1]+1],np.stack([x[0],*x,x[-1]]))(f)

def finish(v,free):
    # Main armature drives the armour. The smaller, delayed counter-twist rides
    # on top of the authored arc; it never filters the actual contact points.
    wave=free[:,None]
    for part,hz,damping,share in [(AY,11.-7.6*S**1.8,.87,.33*S),
                                  (AR,10.-6.8*S,.74,.48*S),
                                  (R,12.-5.*T,.87,.49*T)]:
        v[:,part]+=(spring(v[:,part],hz,damping,False)-v[:,part])*share*wave
    v[:,PIN]=0. # Guard already contains the pin solution. Never pin a moving weapon.
    v[:,LIFT]=.5+(G[LIFT]-.5)*free
    return rig.solve(v,G,G)

def lunge():
    f=np.arange(100.)
    src=np.load(LUNGE)['angles']
    # Compress down and back on the outside hip. Unwind the chest before the
    # head, keep the sight line on the target and land on the breastplate first.
    load=mix(G,src[24],.72)
    load[:3]=[-19,60,G[2]]
    load[Y]=[-34,-49,-34,-12,21,39,26,2]
    load[P]=[7,21,42,55,42,13,-11,-9]
    reach=mix(load,src[46],.23)
    reach[:3]=[-17,21,9]
    reach[P]+=[1,3,5,6,4,2,3,5]
    v=keys(f,(0,G),(9,mix(G,load,.34)),(23,load),(29,mix(load,reach,.12)),
            (35,reach),(39,mix(reach,src[42],.64)),(42,src[42]),(44,mix(src[43],src[44],.72)),
            (46,src[46]),(49,src[49]),(54,src[54]),(60,src[60]),
            (70,mix(src[68],G,.26)),(83,mix(src[80],G,.62)),(99,G))
    v[:,2]=curve(f,0,G[2],28,G[2],34,5,39,16,43,14,46,5.5,48,.4,56,.4,99,G[2])
    v[:,J]=curve(f,0,G[J],12,4,23,-11,33,-25,40,-41,43,-44,45,-26,46,1,47,15,
                  51,14,57,2,61,-9,71,-3,84,10,99,G[J])
    v[:,P]+=beat(f[:,None]-2.7*T,23,30,31,42)*np.array([1,3,5,7,6,3,1,0])
    v[:,P]-=beat(f[:,None]-2*T,49,52,53,60)*np.array([.7,2,4,5,6,5,3,3])
    v[:,Y]+=beat(f[:,None]-2*T,62,72,73,92)*T*(-11.)
    # Do not whip the full hammer into the legacy tight loop during wind-up.
    # Plant it behind the body, drag it free after the chest launches, then drop.
    base=G.copy()
    base[AY]=[23,31,29,13,-8,-31,-53,-69,-79,-79,-68,-51,-33,-18,-6,1,-2,-11,-24,-32,-35]
    base[AR]=np.sin(np.pi*S)*(-8.)
    whip=mix(base,src[50],.59)
    whip[AP]=src[44,AP]
    back=keys(f,(0,G),(8,mix(G,base,.13)),(26,base),(34,mix(base,src[50],.05)),
              (39,mix(base,whip,.39)),(45,whip),(51,src[51]),(55,src[55]),(58,src[58]),
              (61,src[60]),(72,mix(src[59],G,.16)),(86,mix(src[59],G,.88)),(99,G))
    v[:,REAR]=back[:,REAR]
    # The downward load goes through the collar, then into the first flexible rings.
    v[:,AR]+=beat(f[:,None]-2*(1.-S),58,60,61,69)*np.sin(S*np.pi)*6.
    v[:,AY]+=beat(f[:,None]-5*S,61,68,70,83)*np.sin(2*np.pi*S)*5.
    return finish(v,1-beat(f,32,42,61,76))

def sweep():
    f=np.arange(97.)
    src=np.load(SWEEP)['angles']
    # Head counters the wind-up and leads the change of direction while the
    # outer bronze end still trails left. Keep a continuous unwrapped sweep.
    wind=src[26].copy()
    wind[P]=[9,25,46,59,48,24,4,-10]
    wind[Y]=[-14,-12,4,19,32,31,20,8]
    guide=mix(G,wind,.45)
    guide[AY]=mix(G[AY],wind[AY],.22+.48*(1.-S))
    guide[AP]=mix(G[AP],wind[AP],.13)
    catch=mix(src[74],G,.28)
    catch[P]=[10,29,52,70,55,24,1,-9]
    v=keys(f,(0,G),(11,guide),(23,wind),(29,mix(wind,src[37],.19)),
           (34,mix(wind,src[37],.61)),(37,src[37]),(39,mix(src[39],src[40],.15)),
           (41,mix(src[40],src[41],.85)),(43,src[43]),(46,src[46]),(50,src[50]),
           (55,mix(src[54],src[58],.47)),(60,src[60]),(63,src[63]),(66,src[65]),
           (74,src[74]),(81,catch),(88,mix(catch,G,.8)),(96,G))
    # Shape the heavy arc separately from the neck. Keep angular momentum
    # beyond centre instead of a stop immediately on passing the player.
    back=keys(f,(0,G),(11,guide),(22,wind),(28,mix(wind,src[37],.10)),
        (33,mix(wind,src[37],.42)),(37,src[37]),(39,mix(src[39],src[40],.15)),
        (41,mix(src[41],src[42],.12)),(43,src[43]),(46,mix(src[44],src[45],.89)),
        (51,src[50]),(55,mix(src[50],src[59],.19)),(60,src[60]),(63,src[63]),
        (66,src[65]),(74,src[75]),(80,mix(src[75],G,.38)),(89,mix(src[75],G,.91)),(96,G))
    v[:,REAR]=back[:,REAR]
    v[:,J]=curve(f,0,G[J],10,11,21,-4,33,-22,41,-34,47,-31,57,-10,64,11,73,5,87,8,96,G[J])
    v[:,Y]-=beat(f[:,None]-2*(1-T),16,29,30,39)*T*19.
    v[:,P]+=beat(f[:,None]-2*T,39,47,48,59)*T*3.5
    v[:,P]-=beat(f[:,None]-2*T,61,66,67,76)*np.array([0,3,7,10,9,5,2,2])
    # Tip digs in on F63. Let the collar roll over it, then progressively
    # open the body to the side while the weight scrapes back along the floor.
    v[:,AR]-=beat(f[:,None]-3*(1-S),63,65,66,75)*S*7
    v[:,AY]+=beat(f[:,None]-4*S,66,75,77,91)*np.sin(np.pi*2*S)*8.
    v[:,Y]+=beat(f[:,None]-2*T,69,80,82,93)*T*8.
    return finish(v,1-beat(f,24,37,66,78))

def slam():
    f=np.arange(241.)
    src=np.load(SLAM)['angles']
    # Fold into a compact brace. Store the force in the rear chain first,
    # then unfurl the crest and tip over the balance point before lock.
    brace=mix(G,src[20],.56)
    brace[P]=[7,24,47,57,49,21,2,-12]
    brace[AY]=mix(G[AY],src[20,AY],.68-.41*S)
    brace[AP]=mix(G[AP],src[20,AP],.25)
    high=src[47].copy()
    high[AP]+=np.sin(np.pi*S)*2.6
    high[P]-=T*4.
    cushion=mix(src[80],src[94],.19)
    cushion[P]-=[3,6,11,13,12,9,6,5]
    # Opposed attacks share a single reversal: the first bite rolls out
    # through its own shoulder, sweeps low across centre and loads the other.
    recoil=mix(src[94],G,.25)
    recoil[P]=[12,34,66,86,81,45,12,-12]
    cross=mix(src[128],G,.43)
    cross[Y]=[4,9,6,-8,-23,-28,-20,-6]
    cross[P]=[10,32,56,67,51,21,-2,-11]
    cross[R]=[0,3,5,9,13,14,12,10]
    reload=mix(src[138],G,.19)
    reload[P]=[14,41,74,91,73,39,11,-12]
    # Keep the tooth placement at both closing poses. Avoid straightening
    # all eight links at once between the two separate target locks.
    v=keys(f,(0,G),(13,brace),(26,src[24]),(42,high),(55,src[55]),
        (64,src[67]),(72,src[75]),(80,src[80]),(85,cushion),(95,recoil),
        (100,mix(recoil,src[105],.31)),(105,src[105]),(107,src[107]),
        (109,src[109]),(112,src[112]),(117,src[117]),(127,cross),(136,reload),
        (141,mix(reload,src[145],.45)),(145,src[145]),(147,src[147]),(149,src[149]),
        (152,src[152]),(157,src[157]),(167,mix(src[166],G,.35)),
        (179,mix(src[181],G,.62)),(195,mix(src[189],G,.77)),(217,mix(src[208],G,.88)),(240,G))
    v[:,J]=curve(f,0,G[J],12,3,27,-13,42,-24,56,-17,71,-25,80,-34,87,1,92,5,
        99,-20,105,-46,107,-44,108,-27,109,1,110,15,115,13,122,-2,131,-6,139,-24,
        145,-46,147,-43,148,-27,149,1,150,16,155,14,163,-8,171,-10,192,9,212,5,240,G[J])
    v[:,Y]+=beat(f[:,None]-3*(1-T),44,55,57,68)*T*7.
    v[:,P]+=beat(f[:,None]-3*T,87,96,98,102)*T*6.
    v[:,P]-=beat(f[:,None]-2*T,114,121,122,130)*T*6.
    v[:,Y]+=beat(f[:,None]-3*T,120,130,131,141)*T*12.
    v[:,Y]-=beat(f[:,None]-3*(1-T),153,162,163,182)*T*13.
    v[:,P]+=beat(f[:,None]-4*T,171,188,192,215)*np.sin(np.pi*T)*5.3
    # Extend the last 3 source intervals of the old crash to eight.
    # Phantom contact just below the floor sets a nonzero impact velocity.
    # After F80 the planted pose takes over; only the armour flexes.
    plant=src[80].copy()
    through=plant.copy()
    through[AP]-=(src[79,AP]-plant[AP])*.38
    up=keys(f[:81],(0,G),(13,brace),(24,src[20]),(33,src[29]),(45,high),
             (54,src[55]),(61,src[70]),(67,src[74]),(72,src[77]),(75,src[78]),
             (77,src[79]),(80,plant),(81,through))
    v[:81,REAR]=up[:,REAR]
    drag=src[109].copy()
    drag[AY]=mix(drag[AY],G[AY],.09)
    turn=mix(drag,G,.19)
    turn[AP]=drag[AP]
    turn[AR]+=np.sin(S*np.pi)*4.
    down=keys(f[80:],(80,plant),(83,src[82]),(88,src[86]),(102,drag),
            (115,mix(drag,turn,.2)),(132,turn),(151,mix(turn,G,.08)),
            (165,mix(turn,G,.13)),(186,mix(turn,G,.5)),(209,mix(turn,G,.9)),(240,G))
    v[80:,REAR]=down[:,REAR]
    v[:,AR]+=beat(f[:,None]-3*(1-S),80,82,83,93)*np.sin(S*np.pi)*10.
    for at,sign in [(109,1.),(149,-1.)]:
        v[:,AY]+=beat(f[:,None]-5*S,at-12,at,at+2,at+14)*sign*np.sin(np.pi*S)*4.
        v[:,AR]-=beat(f[:,None]-6*S,at-9,at+1,at+2,at+13)*sign*np.sin(np.pi*S)*7.
    v[:,AY]+=beat(f[:,None]-8*S,158,180,185,222)*np.sin(np.pi*2*S)*8.
    return finish(v,(1-beat(f,58,74,84,98))*(1-beat(f,98,105,114,124))*(1-beat(f,137,145,154,170)))

def actor(xyz):
    x,y,z=np.moveaxis(xyz,-1,0)
    return np.stack([-y,-x,z],axis=-1)

def drop(data,frame):
    # Skin the actual bronze shell, including the ends of the side studs.
    pick=rig.labels==34
    vertices=np.column_stack((rig.V[pick],np.ones(pick.sum())))
    xyz=np.zeros((len(vertices),3))
    for link,w in zip(rig.ids[pick].T,rig.weights[pick].T):
        mask=w>0
        xyz[mask]+=np.einsum('nij,nj->ni',data['mat'][frame,link[mask]],vertices[mask])*w[mask,None]
    p=actor(xyz[xyz[:,2]<=xyz[:,2].min()+4].mean(0))
    p[2]=data['centers'][frame,34:36,2].mean()
    return p

def collision(lunge,sweep,slam):
    def vec(p):return 'FVector('+','.join(f'{x:.3f}' for x in p)+')'
    code=['// Generated by Tools/Monsters/BelltailSerpent/V5/heavy.py. Actor space above feet, cm.',
          '#pragma once','','#include "BelltailV5Contact.h"','','namespace BelltailV5','{']
    # Upper fang bind coordinates from the original skeletal mesh.
    teeth=np.array([[8.1615,-276.5534,12.1151,1.],[-8.4043,-276.5604,12.1246,1.]])
    for name,data,first,last in [('Lunge',lunge,42,49),('FirstFang',slam,105,113),('SecondFang',slam,145,153)]:
        pairs=actor((data['mat'][first:last+1,9]@teeth.T).transpose(0,2,1))
        code.append(f'    inline const FFangPair {name}[] = {{ // F{first}..{last}')
        for left,right in pairs:code.append('        {'+vec(left)+', '+vec(right)+'},')
        code.append('    };')
    code.append('    inline const FVector Hammer[] = { // F37..50')
    for p in actor(sweep['centers'][37:51,34:36].mean(1)):code.append('        '+vec(p)+',')
    code.append('    };')
    for name,data,frame in [('RearDrop',lunge,58),('SweepDrop',sweep,63),('SlamDrop',slam,80)]:
        code.append(f'    inline const FVector {name} = {vec(drop(data,frame))}; // F{frame}')
    code.append('}')
    source='\n'.join(code)+'\n'
    path=OUT/'BelltailV5Strikes.h'
    path.write_text(source,encoding='utf8')
    print(path,flush=True)

def bake():
    spec=dict(version=5,phase=2,fps=60,root_motion=False,
              sources={str(x.relative_to(paths.BASE)):sha(x) for x in [GUARD,LUNGE,SWEEP,SLAM]},clips=[])
    tracks=[]
    for name,make,marks in [
        ('CoilLunge',lunge,dict(lock=21,release=30,drive_end=42,close=46,armour=47,rear_drop=58,recover=61)),
        ('TailHammerSweep',sweep,dict(lock=26,drive_end=37,sweep_in=38,pass_centre=43,sweep_out=50,sweep_drop=63,drag=68)),
        ('TailSlamDoubleBite',slam,dict(crest=45,lock=64,slam=80,lock_left=99,left=109,exchange=127,lock_right=139,right=149,recover=166))]:
        track=make()
        tracks.append(track)
        fn=PREFIX+name
        np.savez(SAMPLES/(fn+'.npz'),**track)
        spec['clips'].append(dict(name=fn,intervals=len(track['q'])-1,loop=False,fbx=fn+'.fbx',event_frames=marks))
        print('Authored',fn,flush=True)
    save(SAMPLES/paths.CONTRACT,spec)
    collision(*tracks)
