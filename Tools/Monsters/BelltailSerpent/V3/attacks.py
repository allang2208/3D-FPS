"""Combat acting at 60 Hz. Curves are in frames and anatomical bearings (degrees).
Each strike has its own sequencing; only the last few links reach full extension together.
"""
import numpy as np
from math import sin, tau
from choreography import (REST,T,S,Y,P,R,AY,AP,AR,PIN,J,beat,key,mix,rise,
                          taste,rattle,bell,HOOK)


def fangs(f):
    """Short high guard, reverse hook, snap down and wrench twice against resistance."""
    v = REST.copy()
    draw = key(f,0,0,6,.10,16,.91,21,1,27,.987,29,.83,32,0)
    pull = mix(REST[P],[28,67,106,127,96,58,21,-13],draw)
    rear = mix(REST[Y],[-31,-35,-25,0,21,24,8,-4],draw)
    # Shoulder fires first. Most of the muzzle travel comes during F28..32.
    fire = key(f-1.42*T,24,0,26,.062,28,.26,30,.682,31.55,1,
               35,1,40,.84,45,.815,50,.86,55,.76,61,.73,65,.58,72,.06,77,-.043,86,0)
    snap = key(f-1.1*(1-T),32,0,36,.02,40,.74,43,1,46,.97,49,.41,54,-.78,
               57,-.745,61,-.62,67,.18,72,.12,81,0)
    v[Y] = mix(rear,[-4,-4,-1,1,3,2,1,0],fire)+snap*(9+27*T)
    v[P] = mix(pull,[15,29,32,27,21,12,4,-3],fire)
    v[P] += T*key(f,31,0,33,-3,36,-2.9,42,8,46,7,53,-9,59,-5,65,10,73,-3,83,0)
    v[R] += T*(-12*draw+26*snap+7*beat(f,61,65,67,77))
    v[0] += -23*draw+16*snap[0]
    v[1] += 46*draw-79*fire[0]+16*snap[0]
    v[AY] += np.sin(np.pi*2*S)*key(f-4*S,0,0,18,13,24,14,33,-8,42,5,53,-5,76,0)
    v[J] = key(f,0,9,9,13,17,-6,25,-13,29,-42,31,-40,33,15,36,15,55,13,
               59,14,62,-22,67,-14,76,12,87,9)
    v[91] = -8*beat(f,23,29,56,63)
    taste(v,f/60,1.19,.205,.52)
    rattle(v,f/60,.086,.42,6)
    return v


def lunge(f):
    """Broad low S to a straight, rising breach. Three independent mass centres."""
    v = REST.copy()
    wind = key(f,0,0,8,.08,16,.84,21,1,29,.99,38,.9,41,.71,43,.32,46,0)
    brace = beat(f,3,20,43,51)
    neck = key(f-1.45*T,33,0,38,.027,40,.08,42,.23,44,.8,45.55,1,49,1,54,.84,
               61,.68,66,.655,72,.57,80,.16,86,-.052,97,0)
    spring = key(f,29,0,34,.035,38,.13,41,.37,43,.75,46,.995,47,1,50,.997,55,.91,
                 64,.77,71,.72,79,.29,88,-.04,99,0)
    skid = key(f-1.9*(1-T),48,0,51,.07,56,.96,59,1,66,.54,72,.5,81,-.31,87,-.25,97,0)
    v[:3] += [-25*wind+30*skid[0],73*wind-154*spring,
               key(f,30,0,34,2,38,17,42,15,45,9,48,0)]
    v[Y] = mix(mix(v[Y],[-46,-65,-43,-8,34,51,28,3],brace),
               [-3,-1,2,2,1,-1,-1,0],neck)+skid*(4+24*T)
    v[P] = mix(mix(v[P],[9,26,47,53,29,4,-12,-5],brace),
               [18,32,40,37,30,21,13,3],neck)
    v[P] += T*key(f,32,0,39,9,43,7,47,0,49,0,53,-12,56,-9,65,5,72,4,81,10,88,-3,98,0)
    v[R] += T*(-15*wind+22*skid)
    # Spine extension travels to the cast tip, which trails the bite by 11 frames.
    store = [33,16,-9,-36,-61,-86,-111,-133,-154,-171,-183,-189,-182,-169,-154,-137,-119,-104,-90,-81,-76]
    unroll = key(f-7*S,28,0,32,.03,36,.12,42,.61,49,1,55,.996,63,.89,68,.84,
                 74,.65,83,.14,89,0)
    v[AY] = mix(mix(v[AY],store,wind),-9-19*np.sin(np.pi*2*S),unroll)
    v[AY] += 9*np.sin(np.pi*S)*beat(f-5*S,53,60,65,84)
    v[AP] += rise(S,.24,.72)*key(f-2*S,31,0,36,1,45,17,49,18,53,13,55,6,
                                  56.45,0,59,1.8,63,0)
    v[PIN] = 1-beat(f,6,23,82,98)
    v[J] = key(f,0,9,11,12,21,-9,33,-12,38,-31,42,-43,44,-42,47,15,51,15,57,9,
               60,-21,65,-14,73,2,82,13,99,9)
    rattle(v,f/60,.145,.55,8)
    return v


def slam(f):
    """Hoist to a nearly upright arch; tip keeps climbing after the base checks."""
    v = REST.copy()
    wrap = key(f-2*S,0,0,10,.07,24,.37,32,.55,42,.58,46,.63,50,.87,52,1,78,1,
               83,.995,91,.89,100,.69,111,.25,123,.073,133,0)
    lift = key(f-3.6*S,0,0,8,.03,17,.31,26,.92,32,1,40,.99,45,.96,53,0)
    # Leave the acceleration intact at contact instead of easing into the floor.
    drop = key(f,39,1,43,.984,46,.928,48,.838,50,.657,52,.362,53,.184,54,0)
    lift = mix(lift,drop,rise(f,40,47))
    pry = key(f-2*S,77,0,81,.055,86,.97,88,1,94,.58,103,.39,112,.04,117,0)
    shield = beat(f,6,33,74,103)
    load = beat(f,1,26,42,53)
    strike = beat(f,42,54,77,101)
    heave = beat(f,77,89,94,122)
    v[0] += 37*load+22*strike-18*heave
    v[1] += 28*load-71*strike+12*heave
    v[Y] = mix(v[Y],[31,44,55,45,32,30,27,7],shield)
    v[Y] += T*key(f,0,0,24,-13,37,-11,50,24,54,21,61,6,77,-12,88,-21,101,-12,118,6,140,0)
    v[P] = mix(v[P],[13,32,48,61,49,28,13,-1],strike)
    v[P] += T*key(f-2*T,0,0,15,-12,30,21,40,23,46,19,53,-10,56,-13,63,0,
                  73,-4,80,-7,88,14,95,12,112,-5,132,0)
    v[R] += T*(17*shield-16*heave+10*beat(f,49,55,59,67))
    v[AY] = mix(v[AY],HOOK,wrap)
    v[AP] += np.array([0,2,8,22,40,57,74,87,96,101,104,104,99,94,86,78,70,63,55,47,38])*lift
    v[AP] += rise(S,.26,.76)*pry*18
    v[AR] += np.sin(np.pi*S)*(-19*lift+10*pry)
    v[PIN] = 1-beat(f,1,13,122,143)
    rattle(v,f/60,.38,.735,9)
    v[J] = key(f,0,9,16,-7,28,-21,42,-19,50,-37,54,-40,61,-16,75,10,86,-26,102,-10,120,12,144,9)
    return v


def sweep(f):
    """Unfold laterally, release from the abdomen and wrap past the target."""
    v = REST.copy()
    # Advance the tail alone as it crosses the player. With this rig's arc,
    # the centre of the casting is on the bearing at tail phase 43.484.
    u = f+.484*beat(f,31,39,46,55)
    wind = key(u-3*S,0,0,6,.09,16,.94,20,1,28,.99,32,.95,36,.66,40,.13,42,0)
    lash = key(u-1.2*S,27,0,33,.055,36,.205,38,.35,40,.618,42.4,.943,42.99,1,
               51,1,56,.978,61,.87,64,.82,69,.75,78,.24,85,.045,92,0)
    carry = key(u-1.2*S,40,0,42,.04,43,.28,45,.83,49,.998,53,1,56,.96,61,.39,66,.18,74,0)
    lean = beat(f,2,20,30,40)
    hit = beat(f,29,42.6,55,87)
    drift = key(f,39,0,43,.04,47,.77,50,1,54,.98,60,.52,67,.26,80,0)
    v[:2] += [-28*lean+19*hit+45*drift,37*lean-62*hit-26*drift]
    fan = [10,-12,-30,-49,-65,-77,-88,-97,-101,-100,-99,-96,-92,-87,-83,-80,-78,-76,-75,-75,-75]
    v[AY] = mix(mix(v[AY],fan,wind),HOOK,lash)
    # Most follow-through comes from the proximal curve; do not fold the
    # terminal rings back into the chest for the sake of a wider swing.
    v[AY] -= carry*np.array([17,21,23,24,24,23,22,21,21,22,24,25,26,27,28,29,30,31,31,31,31])
    v[AP] += rise(S,.31,.83)*wind*24
    v[AP] += key(u,30,0,36,.33,43,.93,49,1,54,.92,60,.62,63,.21,64,0,68,.043,73,0)*np.array(
        [0,0,0,2,6,11,15,18,19,16,13,11,9,6,4,2,0,-1,-2,-2,0])
    v[AR] += (16*lash-15*wind)*np.sin(np.pi*S)
    v[Y] = mix(v[Y],[-13,-12,6,23,35,40,37,29],lean)
    counter = key(f-1.2*T,37,0,42,.05,47,.81,50,1,54,.96,61,.42,67,.21,80,0)
    v[Y] = mix(v[Y],[15,26,31,21,5,-16,-34,-43],hit)+counter*(11+51*T)
    v[P] = mix(v[P],[8,27,51,63,49,24,5,-6],lean)
    v[P] += T*key(f,28,0,40,17,46,13,52,19,58,3,64,-14,68,-12,82,5,95,0)
    v[R] += T*(24*lean-21*hit+23*drift)
    v[PIN] = 1-beat(f,0,12,84,95)
    v[J] = key(f,0,9,13,12,23,-8,32,-13,39,-36,47,-33,55,-18,65,12,72,6,96,9)
    return v


def shriek(f):
    """A single inhalation and two asymmetric pulses. Keep the head aim readable."""
    v = REST.copy()
    breath = beat(f,0,20,27,34)
    cry = key(f-1.7*T,24,0,27,.05,30,.39,32.7,1,36,.99,48,.92,52,.75,60,.95,69,.93,
              76,.84,79,.8,86,.34,92,-.06,108,0)
    scan = key(f+2*(1-T),33,0,36,-.105,41,-.92,43,-1,48,-.985,52,-.91,
               56,-.4,60,.72,64,1,70,.96,75,.62,79,.15,85,-.27,93,-.17,108,0)
    pulse = key(f,33,0,39,1,43,.95,50,.03,54,0,61,1,67,.99,75,.1,79,0)
    vibration = beat(f,34,38,74,78)*sin(tau*.182*f)
    v[1] += 39*breath-57*cry[0]+16*pulse
    v[0] += scan[0]*16
    v[P] = mix(mix(v[P],[22,58,94,121,101,65,29,7],breath),
               [11,31,49,43,27,12,3,0],cry)
    v[P] += T*(17*breath+9*pulse+vibration*.6-8*beat(f,74,78,80,85))
    v[Y] += scan*T**1.43*56
    v[R] += scan*T*22
    v[AY] += (12*breath-12*pulse)*np.sin(np.pi*2*S)
    v[AP] += key(f-2*S,10,0,26,15,31,19,41,43,51,35,62,48,74,40,83,30,89,9,90.5,0,
                  94,1.5,100,0)*rise(S,.34,.7)
    v[AR] += (5*vibration+12*scan[0])*rise(S,.43,.82)
    v[PIN] = 1-beat(f,6,30,90,110)
    v[J] = key(f,0,9,23,13,28,10,33,-41,43,-43,52,-28,61,-44,73,-40,77,-35,81,14,90,-9,110,9)+vibration
    return v


def toll(f):
    # Keep the calibrated high contact untouched; pull the arc much farther
    # back, tension it briefly, then drive in and catch the returning weight.
    u = key(f,0,0,9,7,14,14,24,27,32,30,36,32,42,38,46,42,50,48,53,53,55,53.2,
            60,61,64,64,73,68,80,75,86,82,90,88,93,93.6,96,95,103,105,113,113,117,117)
    v = bell(float(u)/60)
    stretch = beat(f,3,23,37,51)
    back = beat(f,54,64,72,91)
    v[0] += -24*stretch+20*back
    v[1] -= 40*stretch+35*back
    v[Y] += T*(-22*stretch+24*back)
    v[P] -= np.sin(np.pi*T)*(26*stretch+16*back)
    v[P] += T*(18*beat(f,31,44,50,56)-15*beat(f,88,94,96,103))
    v[R] += T*(-12*stretch+12*back)
    v[AP] -= rise(S,.28,.82)*(17*beat(f,16,29,39,51)+8*back)
    v[AY] -= S*17*beat(f,14,29,38,52)
    return v


ATTACKS = dict(FangBite=fangs,CoilLunge=lunge,TailHammerSweep=sweep,
               TailGroundSlam=slam,SonicShriek=shriek,BellStrike_Whip=toll)
