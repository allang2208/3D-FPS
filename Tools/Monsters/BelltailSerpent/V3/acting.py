"""Secondary performances on the serpent's original split backbone. Time in frames."""
from math import sin, cos, tau, pi

import numpy as np
import choreography as old
from choreography import REST, Y, P, R, AY, AP, AR, S, T, J, PIN, key, beat, mix, rise, rattle


def guard(f):
    # Hold the gaze while the trunk breathes, then track two different sounds.
    v = old.idle(f/60)
    look = key(f+3*T,0,0,29,.09,49,.12,56,.67,64,1,84,.93,101,.98,126,.17,
               139,.23,161,.18,179,.04,188,-.79,199,-1,226,-.93,241,-.86,
               256,-.38,270,.11,284,.09,320,0)
    lean = key(f,0,0,46,-.28,67,.22,99,.39,120,.66,143,.43,171,.48,198,-.92,
               216,-1,236,-.75,266,.23,291,.26,333,0)
    v[Y] += look*(2+14*T)
    v[R] -= 8*T*look
    v[P] += lean*np.array([-2,-6,-10,-11,-6,-3,-2,-3])
    v[1] -= 11*lean
    v[0] += 5*look[0]
    v[AY] += np.sin(tau*S)*key(f-9*S,0,0,37,-3,77,5,132,3,189,-5,225,-6,281,2,324,0)
    v[J] -= beat(f,178,194,211,223)*7
    rattle(v,f/60,4.28,4.54,4.2)
    return v


def travel(f):
    # A constant mean stride with two asymmetric pushes. Speed and slope
    # are periodic even when the transition samples the wrap from below.
    phase = tau*f/108
    q = phase-.187*sin(2*phase)+.068*(1-cos(phase))
    v = old.slither(q*1.8/tau)
    v[0] = -46*sin(q)
    v[1] -= 6.7*sin(2*q-.8)
    v[Y] *= 1.29
    v[AY] *= 1.28
    v[P] += (3+1.2*T)*np.sin(q-1.4*T+.48)
    v[R] += 5*T*np.cos(q-T)
    v[Y] += T**2*7*sin(q-.66)
    v[AR] += np.sin(q-6*S)*5*S
    v[AP] += 2.25*rise(S,.54,.98)*(1+sin(2*q-1.2))
    return v


def dizzy(f):
    v = old.stun(f/60)
    slump = key(f,0,0,14,.06,23,.78,30,1,38,.98,48,.61,55,.57,76,0,
                89,.15,103,.79,112,1,124,.68,133,.09,144,0)
    stagger = key(f-3*T,0,0,10,.05,31,.87,37,1,50,.43,55,.44,76,-.19,
                  97,-.21,107,-.74,115,-1,123,-.94,137,0)
    v[0] += 9*stagger[0]
    v[Y] += (3+12*T)*stagger
    v[P] -= (2+6*T)*slump
    v[R] += T*(11*stagger+9*slump)
    v[AY] += np.sin(tau*S)*stagger[0]*8
    v[J] -= 9*slump
    return v


def hum(f):
    v = old.charge(f/60)
    # Pressure builds just behind the head. The second pulse is stronger.
    p = key(f+3*(1-T),4,0,13,-.24,18,-.22,22,.83,24,1,28,.9,35,.06,
            42,0,55,-.48,65,-.46,70,1,72,1.22,75,1.18,83,.08,94,0)
    tail = key(f-3*S,1,0,14,-.58,18,-.54,21,1,24,.91,30,.25,41,0,
               55,-.72,63,-.67,69,1.27,72,1.18,80,.16,92,0)
    v[P] += p*np.array([-2,-8,-14,-17,-12,-3,6,13])
    v[R] -= 10*T*p
    v[Y] += 9*T*sin(tau*f/96)
    v[1] -= 14*p[0]
    v[AP] -= 11*tail*rise(S,.22,.77)
    v[AY] += 7*tail*np.sin(pi*S)
    v[J] -= 11*p[-1]
    rattle(v,f/60,.24,.58,7)
    rattle(v,f/60,.94,1.42,10)
    return v


LOOPS = dict(Idle=guard,Slither=travel,Stun=dizzy,ResonanceCharge=hum)


def bridge(f,n,source,dest):
    # Preserve the neighbouring loop's tempo right up to the cut. The
    # head commits before the weight leaves the ground when moving off.
    entering = source=="Idle"
    state = dest if entering else source
    phase = (f-n if entering else f) % round(60*old.LOOPS[state][1])
    v = LOOPS[state](phase)
    u = (f if entering else n-f)/n
    if state=="Slither":
        neck,coil = (.085,.69),(.16,.93)
    elif state=="Stun":
        neck,coil = (.03,.72),(.14,.84)
    else:
        neck,coil = (.17,.83),(.03,.82)
    a = mix(REST,v,rise(u,.06,.83))
    for group in (Y,P,R):
        a[group] = mix(REST[group],v[group],rise(u-.08*T,*neck))
    for group in (AY,AP,AR):
        a[group] = mix(REST[group],v[group],rise(u-.065*S,*coil))
    if state!="Stun":
        a[PIN] = 1-rise(u,.01,.31)
    if state=="Slither":
        weight = beat(u,.03,.22,.26,.51)
        a[P] += T*12*weight
        a[R] -= T*9*weight
        a[1] += 15*weight
    elif state=="Stun":
        a[P] += T*beat(u,.015,.15,.19,.44)*19
        a[R] -= T*beat(u,.05,.24,.37,.61)*18
        a[Y] += T*beat(u,.11,.29,.32,.6)*15
    else:
        a[1] -= 22*beat(u,.06,.35,.42,.76)
        a[P] -= 13*np.sin(pi*T)*beat(u,.02,.29,.4,.75)
        a[Y] -= 17*T*beat(u,.08,.32,.38,.74)
    return a


def wake(f):
    u = key(f,0,0,8,6,13,13,22,22,34,29,40,33,48,54,54,60,65,65,
            74,69,84,87,92,92,101,97,105,102,109,109,113,110,124,125,145,145,150,150)
    v = old.awaken(float(u)/60)
    flare = beat(f,40,53,65,94)
    v[1] += 29*flare
    v[Y] += T*key(f,0,0,23,8,38,7,50,-17,59,-15,74,6,99,2,111,-7,132,0)
    v[P] += T*(10*flare-17*beat(f,99,110,111,128))
    v[AP] += rise(S,.36,.76)*key(f-2*S,64,0,83,14,91,17,98,15,104,11,107,0)
    v[J] -= 7*flare
    return v


def flinch(f):
    v = REST.copy()
    jerk = key(f-2.5*(1-T),0,0,2,.35,5,.94,7,1,10,.92,15,.03,19,-.24,24,-.19,
               33,.07,38,0)
    catch = beat(f,2,12,15,33)
    v[Y] -= jerk*(4+30*T)
    v[R] += jerk*T*23
    v[P] += jerk*(4+13*T)-catch*np.sin(pi*T)*14
    v[1] += 24*catch
    v[0] -= 12*catch
    v[AY] += np.sin(tau*S)*beat(f-6*S,3,12,16,34)*8
    v[J] = key(f,0,9,4,-24,8,-21,14,9,21,13,29,3,41,9)
    return v


def brake(f):
    u = key(f,0,0,4,4,8,6,15,17,19,19,35,30,37,37,43,39,49,52,55,55,66,66)
    v = old.react(float(u)/60,True)
    thrust = beat(f,0,4,7,17)
    drag = beat(f,3,18,35,54)
    v[0] -= 16*drag
    v[1] += 33*thrust+28*drag
    v[P] += T*(15*thrust-12*drag+10*beat(f,41,49,50,64))
    v[R] -= T*(14*thrust+10*drag)
    v[Y] += T*(-17*thrust+13*drag)
    v[AY] += 6*drag*np.sin(tau*S)
    return v


def stunned(f):
    # Carry the spasms along the flank, leaving the throat targeting interval intact.
    u = key(f,0,0,4,4.8,5,5,11,7,17,11,24,25,27,27,29,29,179,179,184,184,
            187,185,193,193,196,200,202,203,216,216)
    v = old.exposed(float(u)/60)
    hit = beat(f,0,5,11,25)
    release = beat(f,180,194,196,214)
    v[1] += 28*hit-24*release
    v[P] += T*(17*hit+14*release)
    v[Y] += T*(20*hit+release*key(f,181,0,189,-21,194,17,199,-10,211,0))
    v[R] -= T*17*hit
    spasm = beat(f-6*S,62,70,72,91)-1.25*beat(f-6*S,117,126,128,154)
    v[AY] += 11*spasm*np.sin(pi*2*S)
    v[AP] += 11*abs(spasm)*rise(S,.52,.85)
    v[PIN] = 1-beat(f,55,65,96,106)-beat(f,112,124,155,172)
    return v


def collapse(f):
    # Keep the final common roll frame. The belly catches the body before
    # the skull and the bronze end fall on separate arcs.
    u = key(f,0,0,5,6,8,8,14,12,22,16,29,29,31,31,41,36,50,43,59,48,
            65,56,72,72,74,74,79,78,83,83,86,85,89,89,93,92,101,99,109,105,
            115,115,119,117,127,129,137,137,163,163,168,168)
    v = old.death(float(u)/60)
    lash = key(f-3*T,0,0,7,-.81,12,-.86,20,-.62,27,1,33,1,45,.6,56,-.31,69,0)
    v[Y] += lash*(2+22*T)
    v[P] += T*key(f,0,0,7,12,14,7,21,-9,31,11,46,6,62,13,73,0)
    v[R] += T*13*lash
    v[0] += 16*lash[0]
    v[AP] += rise(S,.32,.78)*key(f-3*S,11,0,27,10,39,4,60,19,77,9,
                                  82,15,96,10,108,8,112,0)
    return v


ONCE = dict(Awaken=wake,HitReact=flinch,Pushback=brake,Stun_WeakpointOpen=stunned,Death=collapse)
