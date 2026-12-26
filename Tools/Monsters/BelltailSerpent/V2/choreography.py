"""Centimetres, degrees, +Z up. Poses are absolute segment bearings, not joint rotations.

The two chains point outwards. Bank always uses the same anatomical axis (+Y).
Channels 0:3 hip, 3:27 thorax, 27:90 abdomen/rings, 90:95 jaws/tongue,
95 planted-tail fraction, 96 minimum hammer clearance, 97 skull settling.
"""
from functools import lru_cache
from math import sin, cos, pi, tau

import numpy as np
from scipy.interpolate import PchipInterpolator

T = np.linspace(0, 1, 8)
S = np.linspace(0, 1, 21)
Y, P, R = slice(3, 11), slice(11, 19), slice(19, 27)
AY, AP, AR = slice(27, 48), slice(48, 69), slice(69, 90)
J, PIN, LIFT, SETTLE = 90, 95, 96, 97
REST = np.zeros(98)
REST[:3] = [0, 16, 0]
REST[Y] = [-14, -16, -11, -4, 5, 5, 2, 0]
REST[P] = [16, 47, 78, 101, 87, 55, 22, -4]
REST[R] = [0, 1, 3, 4, 3, 2, 1, 0]
REST[AY] = [14,12,-5,-26,-50,-75,-99,-120,-135,-141,-143,-139,-133,-124,-111,-95,-78,-62,-47,-38,-32]
REST[AP] = [.1,.1,0,-.6,-.4,-.3,-.5,-.9,-.4,-.8,0,1,2,3,4,4,4,3,2,1,0]
REST[J] = 9
REST[PIN] = 1
REST[LIFT] = .5


def ease(x):
    x = np.clip(x, 0., 1.)
    return x*x*x*(10+x*(6*x-15))


def rise(t, a, b):
    return ease((t-a)/(b-a))


def beat(t, a, b, c, d):
    return rise(t, a, b)*(1-rise(t, c, d))


@lru_cache(None)
def interpolator(k):
    # Extended flat ends remove initial and terminal velocities.
    x, y = np.array(k, float).reshape(-1, 2).T
    return PchipInterpolator(np.r_[x[0]-.1, x, x[-1]+.1], np.r_[y[0], y, y[-1]])


def key(t, *knots):
    return interpolator(knots)(np.clip(t, knots[0], knots[-2]))


def mix(a, b, f):
    return a+(np.asarray(b)-a)*f


def taste(v, t, start, duration=.38, power=1.):
    u = (t-start)/duration
    if 0 < u < 1:
        w = beat(u, 0, .25, .68, 1)*power
        v[91:95] += w*np.array([9., 7*sin(tau*1.8*u), -13+5*sin(tau*2.3*u), -12*sin(tau*1.8*u-.55)])
        v[J] -= 7*w


def rattle(v,t,start,stop,strength):
    # Short buzz travelling through the bronze segments. The heavy casting
    # is the low-amplitude end of the oscillation, never a second pendulum.
    u = (t-start)/(stop-start)
    amp = strength*beat(u,0,.26,.67,1)
    phase = tau*(8.2+1.7*u)*(t-start)-7.4*S
    v[AR] += amp*np.sin(phase)*np.sin(np.pi*rise(S,.43,1))
    v[AY] += amp*.18*np.cos(phase)*np.sin(np.pi*rise(S,.48,1))


def idle(t):
    # Longer quiet intervals between scent tests; motion below the collar
    # precedes the head. A slight independent turn follows a sound off-axis.
    v = REST.copy()
    w = tau*t/5.6
    live = sin(w/2)**2
    sniff = beat(t, .91, 1.24, 1.58, 2.16)
    follow = beat(t, 2.76, 3.37, 3.51, 4.38)
    v[0] += 2.8*live*sin(w+.7)
    v[1] += 1.3*live*sin(2*w-.2)
    v[P] += live*(2.6*np.sin(2*w-.5*T)*np.cos(pi*T)+.8*np.sin(3*w+.5*T))
    v[Y] += 5*live*np.sin(w-.58*T)*np.cos(pi*T)+(7*sniff-10*follow)*T**2
    v[R] += (3*live*sin(w)-4*sniff+6*follow)*T
    v[AY] += live*2.6*np.sin(2*w-3*S)*np.sin(pi*S)
    v[J] -= live*(3+2*sin(2*w))
    taste(v,t,1.29,.45)
    taste(v,t,3.6,.28,.65)
    rattle(v,t,2.93,3.56,5.5)
    return v


def slither(t):
    # Arc coordinate increasing toward the tail. Opposite chain directions
    # require opposite yaw signs at the hub. One body wave per stride.
    v = REST.copy()
    phase = tau*t/1.8
    f = np.array([15,45,75,103,131,160,187,245])
    b = np.array([17,50,82,112,142,170,198,225,251,280,303,320,338,355,372,390,406,422,438,454,504])
    wave = tau/416
    v[:2] = [-33*sin(phase), 3.5*sin(2*phase-.32)]
    v[Y] = -np.cos(-wave*f-phase)*[30,30,29,26,23,18,11,4]
    v[P] = [5,13,21,21,13,4,-2,-4]+np.sin(phase-.8*T)*1.6
    v[R] = 2.5*np.sin(-wave*f-phase)
    v[AY] = (30+6*np.sin(pi*S)-13*rise(S,.72,1))*np.cos(wave*b-phase)
    v[AR] = 3*np.sin(wave*b-phase)*(1-S)
    v[AP][10:] += 1.6*np.sin(phase-4*S[10:])*np.sin(np.linspace(0,pi,11))
    v[PIN] = 0
    v[LIFT] = 3+1.2*cos(2*phase)
    v[J] = 6+1.8*sin(phase)
    taste(v,t,.31,.43)
    return v


def stun(t):
    v = REST.copy()
    w = tau*t/2.4
    v[P] = [8,22,39,34,19,7,-4,-7]+np.sin(2*w-.53*T)*3.2
    v[Y] = REST[Y]*.8+(3+11*T)*np.sin(w-.64*T)+3*T*np.sin(2*w)
    v[R] = (3+11*T)*np.cos(w-.5*T)-6*T
    v[AY] += 2.4*np.sin(w-2*S)
    v[J] = -13-4*sin(2*w-.4)
    v[91:95] = [3,2*sin(w),-7,6*cos(w)]
    v[1] += 8+2*sin(w)
    return v


def charge(t):
    v = REST.copy()
    w = tau*t/1.6
    breath = np.sin(2*w-.5*T)
    v[P] = [18,49,81,103,91,68,42,17]+breath*(2+3*T)
    v[Y] += (3+3*T)*np.sin(w-.6*T)
    v[R] += 6*T*np.cos(w-.45*T)
    v[AY] = np.array([12,1,-8,-14,-18,-15,-10,-7,-4,-2]+[0]*11)+5*np.sin(w-2*S)
    v[AP] = np.array([0,0,3,12,27,44,61,74,83,88,91,93,95,100,106,112,118,124,126,122,117],float)
    v[AP] += rise(S,.18,.9)*(3.4*np.sin(2*w-.9*S)+.8*np.sin(10*w-5*S))
    v[AR] = 7*np.cos(w-S)*S
    v[J] = -25-6*sin(2*w-.7)
    v[PIN] = 0
    return v


LOOPS = {"Idle": (idle,5.6), "Slither": (slither,1.8), "Stun": (stun,2.4),
         "ResonanceCharge": (charge,1.6)}
BRIDGES = {"Slither": (1.03,1.16), "Stun": (.46,.72), "ResonanceCharge": (1.19,1.26)}


def bridge(t, name, duration, entering):
    loop, period = LOOPS[name]
    phase = (t-duration if entering else t) % period
    v = loop(phase)
    u = (t if entering else duration-t)/duration
    a = mix(REST,v,rise(u,.02,.95))
    # Follow through along the spine. The ends evaluate the real neighbouring
    # loop samples so the incoming & outgoing velocities match at the cut.
    for group in (P,Y,R):
        a[group] = mix(REST[group],v[group],rise(u,.01+.14*T,.80+.17*T))
    for group in (AP,AY,AR):
        a[group] = mix(REST[group],v[group],rise(u,.02+.12*S,.82+.15*S))
    if name == "Stun":
        a[P] += T*beat(u,.1,.24,.27,.47)*10
        a[R] -= T*beat(u,.15,.31,.46,.75)*11
    if name == "ResonanceCharge":
        a[Y] -= 9*T*beat(u,.08,.38,.48,.84)
    if name != "Stun":
        a[PIN] = 1-rise(u,.02,.38)
    return a


def awaken(t):
    v = REST.copy()
    lift = rise(t-.105*T,.44,1.11)
    stir = beat(t,.12,.33,.47,.88)
    roar = beat(t-.05*T,.64,1.05,1.19,1.65)
    v[P] = mix([1,3,7,8,6,5,2,1],REST[P],lift)+stir*T**2*11+roar*T*26
    v[Y] = mix([25,43,60,71,76,74,65,53],REST[Y],lift)+stir*T*10
    v[R] += stir*T*8-11*roar*T
    v[AY] = mix([-24,-42,-61,-82,-105,-124,-146,-163,-175,-182,-186,-185,-179,-168,-154,-140,-123,-108,-93,-78,-64],
                REST[AY],rise(t-.18*S,.48,1.65))
    v[1] += 13*(1-rise(t,.5,1.14))-10*float(roar[0])
    v[J] = key(t,0,13,.23,10,.49,2,.72,-10,1.08,-36,1.28,-29,1.68,4,1.84,11,2.16,1,2.46,5)
    taste(v,t,.24,.32)
    a = key(t-.03*S,1.12,0,1.5,1,1.59,.97,1.72,.61,1.79,.05,1.8,0,1.86,.044,1.99,0)
    v[AP] += a*rise(S,.36,.68)*(45-16*S)
    v[PIN] = rise(t,1.98,2.46)
    v[P] -= T*beat(t-.07*T,1.82,1.89,1.9,2.13)*5
    return v


def bite(t):
    v = REST.copy()
    load = beat(t,.012,.33,.395,.53)
    throw = key(t-.006*np.arange(8),.39,0,.434,.12,.484,.77,.51,1,.56,1,.74,.82,.94,.74,1.19,.21,1.34,-.022,1.407,0)
    brace = beat(t,.03,.34,.62,1.21)
    tear = key(t,.564,0,.676,.92,.72,1,.814,.1,.90,-.55,1.06,-.36,1.23,.12,1.42,0)
    v[:2] += [-9*load+7*tear,22*load-43*throw[0]+9*tear]
    v[P] = mix(mix(v[P],[24,61,96,115,87,48,12,-9],load),
               [14,27,30,26,20,12,3,-3],throw)
    v[P] += T*(4*beat(t,.55,.585,.595,.69)-7*tear)
    v[Y] = mix(v[Y]-load*T*9,[-5,-4,0,2,3,2,0,0],throw)+tear*19*T
    v[R] += T*(17*tear-7*load)
    v[AY] += 6*np.sin(tau*S)*brace+4*tear*np.sin(pi*S)
    v[J] = key(t,0,5,.19,9,.35,-15,.446,-33,.507,-32,.55,15,.58,14,.91,13,1.024,-12,1.18,0,1.43,5)
    v[91] = -7*beat(t,.36,.49,.96,1.1)
    taste(v,t,1.095,.29,.6)
    rattle(v,t,.06,.392,4.5)
    return v


def lunge(t):
    v = REST.copy()
    coil = beat(t,.01,.37,.495,.669)
    hold = beat(t,.01,.37,.659,.794)
    shoot = key(t-.009*np.arange(8),.48,0,.558,.12,.659,.91,.696,1,.752,1,.85,.88,1.08,.51,1.46,0)
    skid = beat(t,.773,.946,1.08,1.49)
    leap = beat(t,.48,.63,.655,.8)
    v[:3] += [-12*coil+21*skid,43*coil-60*shoot[0]-9*skid,9*leap]
    v[P] = mix(mix(v[P],[14,40,65,67,37,6,-9,-5],hold),
               [17,33,40,37,29,21,12,3],shoot)
    v[Y] = mix(mix(v[Y],[-40,-52,-29,8,38,35,16,0],hold),[-2,-1,1,2,1,0,0,0],shoot)
    v[Y] += skid*T*19
    v[P] -= beat(t-.014*(1-T),.78,.825,.86,1.07)*T*5
    v[R] += -8*coil*T+16*skid*T
    tail_coil = np.array([32,16,-8,-33,-58,-83,-107,-128,-148,-165,-171,-169,-164,-151,-137,-121,-105,-91,-78,-68,-59])
    v[AY] = mix(mix(v[AY],tail_coil,coil),9*np.sin(tau*S-5*t)-20*np.sin(pi*S),
                beat(t-.155*S,.402,.736,.812,1.412))
    v[AY] -= beat(t-.16*S,.8,1.02,1.12,1.44)*12*np.sin(tau*S)
    v[AP] += key(t-.048*S,.50,0,.716,1,.855,.87,.905,.43,.932,0,.988,.11,1.08,0)*rise(S,.27,.64)*7
    v[PIN] = 1-beat(t,.07,.47,1.09,1.62)
    v[J] = key(t,0,5,.24,-7,.418,-16,.59,-34,.715,-32,.782,15,.91,13,1.065,-8,1.32,3,1.63,5)
    taste(v,t,1.22,.31,.42)
    rattle(v,t,.083,.436,6.)
    return v


def shriek(t):
    v = REST.copy()
    draw = beat(t,.015,.374,.405,.585)
    cry = beat(t-.035*T,.382,.553,1.216,1.535)
    sweep = key(t+.045*(1-T),.53,0,.643,-.7,.717,-1,.783,-.96,.956,.50,1.067,1,1.165,.85,1.33,.02,1.47,-.09,1.71,0)
    push = beat(t,.5,.639,.73,.86)+.72*beat(t,.88,1,1.11,1.257)
    shake = beat(t,.54,.61,1.21,1.31)*sin(tau*12*t)
    v[1] += 22*draw-26*cry[0]+6*push
    v[P] = mix(mix(v[P],[19,55,92,112,89,51,14,-10],draw),
               [15,38,49,37,21,10,6,3],cry)+T*(push*4+.7*shake)
    v[Y] += 36*sweep*T**1.6
    v[R] += 11*sweep*T
    v[AY] += 10*draw*np.sin(tau*S)-5*push*np.sin(pi*S)
    v[AP] += key(t,.19,0,.62,1,1.22,.89,1.486,.08,1.54,0,1.61,.05,1.71,0)*rise(S,.41,.72)*22
    v[AR] += shake*rise(S,.52,.86)*3
    v[PIN] = 1-beat(t,.09,.55,1.41,1.81)
    v[J] = key(t,0,5,.36,12,.47,6,.56,-35,.71,-39,.86,-32,1.05,-39,1.28,-34,1.4,9,1.59,-1,1.83,5)+shake*1.4
    return v


def react(t, heavy=False):
    v = REST.copy()
    if heavy:
        impact = key(t,0,0,.067,1,.22,.72,.46,-.16,.63,.1,.88,0)
        load = beat(t,.055,.32,.61,1.076)
        v[1] += 19*impact+9*load
        v[P] = mix(v[P],[11,29,54,66,49,27,6,-8],load)+11*impact*T
        v[Y] += T*(-17*impact+8*load)
        v[R] += (-11*impact-7*load)*T
        v[AY] += 12*beat(t-.16*S,.055,.29,.51,.92)*np.sin(tau*S)
        v[J] = key(t,0,5,.09,-23,.24,-9,.62,11,.86,0,1.075,5)
    else:
        w = key(t-.065*(1-T),0,0,.061,.59,.13,1,.232,.41,.345,-.13,.53,.055,.617,0)
        recoil = beat(t,.072,.197,.21,.474)
        v[1] += 7*recoil
        v[Y] -= (3+13*T)*w
        v[P] += (3+8*T)*w
        v[R] += 10*T*w
        v[AY] += 3*recoil*np.sin(tau*S)
        v[J] = key(t,0,5,.083,-12,.15,-9,.31,9,.56,5)
    return v


def exposed(t):
    v = REST.copy()
    hit = key(t,0,0,.08,1,.165,.62,.32,0)
    collapse = beat(t-.06*T,.105,.42,2.967,3.5)
    pant = beat(t,.48,.77,2.68,2.93)*sin(2*pi*(t-.46)*1.21)
    heave = beat(t,1.09,1.217,1.24,1.47)-.78*beat(t,1.97,2.15,2.211,2.45)
    recover = beat(t,3.04,3.19,3.26,3.56)
    v[1] += 12*hit+9*collapse[0]-4*recover
    v[P] = mix(v[P],[10,23,33,30,19,13,8,7],collapse)
    v[P] += 19*hit*T+(2*pant+4*heave)*np.cos(pi*T)+3*recover
    v[Y] = mix(v[Y],[-10,-8,0,6,8,5,0,0],collapse)
    v[Y] += T*(16*hit+2*heave+2*pant+11*recover*sin(tau*4*t))
    v[R] += T*(-12*hit+8*heave+2*pant)
    v[AY] += (8*hit+4*pant+10*heave)*np.sin(tau*S)
    v[J] = key(t,0,5,.083,-34,.28,-19,.45,-38,2.99,-38,3.066,12,3.295,-8,3.57,5)-2.3*pant
    v[91:95] = [4*pant,5*heave,-7*collapse[-1],6*pant]
    return v


def death(t):
    v = REST.copy()
    recoil = key(t,0,0,.14,1,.3,.4,.54,.85,.82,0)
    thrash = key(t-.07*T,0,0,.2,-.67,.47,.91,.71,.69,.96,0)
    release = rise(t,.78,1.52)
    fall = rise(t-.242*T,.732,1.258)
    v[0] += 36*release
    v[1] += 13*recoil-9*release
    v[P] = mix(REST[P]+recoil*(6+16*T), [1,1,0,0,0,1,2,-8],fall)
    # Let the underside take the load before dropping the skull and collar.
    v[P] += key(t,1.04,0,1.258,6.5,1.352,6.1,1.452,3.7,1.483,0,
                1.547,2.4,1.576,2.1,1.706,0)*np.sin(pi*T)
    v[Y] = mix(REST[Y]+thrash*T*30,[9,25,43,57,52,35,14,1],fall)
    # Opposed arms of the split rig share one anatomical roll frame.
    v[R] = mix(REST[R]+thrash*T*19,64+18*T,rise(t-.26*T,.68,1.32))
    v[AY] = mix(v[AY],[-7,-20,-31,-34,-30,-20,-6,10,21,28,32,33,29,25,18,9,2,-5,-9,-10,-10],rise(t-.46*S,.74,1.63))
    v[AR] = 64*(1-rise(S,.04,.85))*rise(t-.37*S,.68,1.32)
    v[AP] -= 2.65*np.sin(np.pi*rise(S,.01,.48))*rise(t,.76,1.42)
    v[AP] += rise(S,.34,.72)*key(t-.044*S,.17,0,.55,16,.97,31,1.32,24,1.398,29,1.642,23,1.833,11,1.886,0,1.948,1.8,2.12,0)
    v[AY] += S*(11*sin(8*t)*beat(t,.2,.66,1.41,1.94)+2.5*beat(t,2.14,2.22,2.25,2.42))
    v[J] = key(t,0,5,.14,-32,.35,-14,.52,-33,1.25,-18,1.48,4,1.64,-8,2.28,-13,2.676,-16)
    v[SETTLE] = rise(t,1.46,1.483)*(1-beat(t,1.483,1.54,1.64,1.717))
    v[Y] += 2.7*T*rise(t,1.48,1.86)-1.35*T*rise(t,2.08,2.6)
    v[PIN] = 1-rise(t,.05,.31)
    return v


# The rear chain wraps around the left flank. A short near-vertical coil lets
# the striker pass the snout from below without spinning the whole character.
HOOK = np.array([-11,-35,-59,-83,-107,-131,-153,-172,-185,-198,
                 -205,-209,-212,-214,-215,-215,-215,-215,-215,-215,-215.])


def slam(t):
    v = REST.copy()
    lift = key(t-.05*S,.017,0,.21,.21,.395,.78,.554,1,.626,.99,.707,.89,.797,.57,.85,0)
    wrap = key(t-.058*S,.022,0,.252,.21,.511,.49,.711,.74,.83,1,1.285,1,
               1.47,.89,1.769,.48,2.141,.039,2.25,0)
    # Delay the shoulder of the arc, then converge to a single impact time.
    fall = key(t,.63,1,.71,.93,.795,.64,.861,.26,.884,.105,.9,0)
    if t > .63:
        lift = mix(lift,fall,rise(t,.63,.76))
    tuck = beat(t,.02,.42,1.36,2.175)
    echo = beat(t,.90,.942,.948,1.048)
    pry = beat(t,1.285,1.423,1.57,2.137)
    hit = beat(t,.817,.924,.964,1.183)
    v[:2] += [20*tuck, -29*tuck+6*pry]
    v[P] = mix(v[P],[14,41,71,94,79,44,14,-4],tuck)
    v[P] += (10*lift[0]-8*hit+5*echo+6*pry)*T
    v[Y] = mix(v[Y],[12,24,29,23,13,4,-7,-10],tuck)
    v[Y] += beat(t,.46,.766,.894,1.167)*np.array([14,18,16,13,14,19,29,35])
    v[R] += T*(12*tuck-7*hit)
    v[AY] = mix(v[AY],HOOK,wrap)
    v[AP] += np.array([0,1,4,10,19,30,46,61,76,86,88,82,73,62,52,42,30,20,12,5,0])*lift
    v[AP] += rise(S,.32,.65)*(1.2*echo+6*pry)
    v[AR] += (-11*lift+3*pry)*np.sin(pi*S)
    v[PIN] = 1-beat(t,.003,.17,2.06,2.35)
    rattle(v,t,.26,.677,8.)
    v[J] = key(t,0,5,.375,-5,.631,-11,.86,-26,1.03,-18,1.265,3,1.46,-9,1.91,5)
    return v


def sweep(t):
    v = REST.copy()
    load = beat(t,.01,.331,.364,.672)
    drive = beat(t,.27,.57,.96,1.56)
    drag = beat(t,1.037,1.132,1.188,1.48)
    # Catch the exact front bearing at frame 43; the distal chain follows
    # the initial turn and continues into a hooked, decelerating brake.
    arm = key(t-.033*S,0,0,.168,-.055,.35,-.08,.51,.158,.653,.83,.71,1,
              .818,1,.92,.97,1.14,.749,1.349,.31,1.562,0)
    crack = key(t,.63,0,.687,0,.771,21,.86,29,.919,25,1.145,0)
    v[AY] = mix(v[AY],HOOK,arm)-crack*rise(S,.13,.68)
    v[AP] += key(t,.312,0,.465,.36,.648,1,.827,.99,.962,.74,1.046,.36,1.083,0,1.14,.06,1.28,0)*np.array(
        [0,0,0,2,6,11,15,18,19,16,13,11,9,6,4,2,0,-1,-2,-2,0])
    v[AR] += 11*drive*np.sin(pi*S)
    v[:2] += [13*drive,16*load-25*drive]
    v[P] += T*(4*load+8*drive-6*drag)
    v[Y] = mix(v[Y],[12,20,27,24,12,-4,-14,-20],drive)
    v[Y] += T*(22*load+1.25*crack)
    v[R] += T*(12*load-10*drive+6*drag)
    v[PIN] = 1-beat(t,.005,.16,1.41,1.598)
    v[J] = key(t,0,5,.26,-8,.58,-21,.77,-26,.98,-7,1.164,10,1.51,5)
    return v


def bell(t):
    v = REST.copy()
    dip = beat(t,.025,.356,1.29,1.865)
    prep = beat(t,.07,.43,.52,.797)
    contact = beat(t,.697,.872,.899,1.212)
    rebound = beat(t,.882,1.058,1.07,1.373)
    slap = beat(t,1.564,1.618,1.627,1.762)
    ring = beat(t,.155,.269,.461,.596)*sin(tau*(8*t+2*t*t))
    v[:2] += [-10*prep+7*rebound, -24*prep+11*contact]
    v[P] = mix(v[P],[13,30,45,52,41,17,10,16],dip)+T*(13*contact-7*rebound-6*slap)
    v[Y] += T*(-12*prep+11*rebound)
    v[R] -= T*(7*prep+9*rebound)
    arch = np.array([0,3,11,29,48,68,80,87,91,93,94,95,95,95,96,97,98,100,101,103,106])
    u = key(t-.031*S,.036,0,.319,.039,.499,.151,.663,.391,.789,.765,.864,1,.889,.978,
            1.055,.713,1.195,.668,1.349,.456,1.552,0,1.614,.013,1.72,0)
    v[AP] += u*arch
    v[AP] += rise(S,.52,.92)*(10*prep-26*beat(t,.59,.667,.735,.881)
                               -22*rebound+1.05*ring)
    v[AY] = mix(v[AY],[12,4,-4,-8,-10,-8,-5,-3,-1,0]+[0]*11,
                beat(t,.083,.669,1.16,1.908))
    v[AY] += S*(beat(t,1.041,1.404,1.515,1.903)*21+2*ring*rise(S,.55,.9))
    v[AR] += S*ring*5
    v[PIN] = 1-beat(t,.02,.26,1.752,1.94)
    v[J] = key(t,0,5,.339,-9,.627,-15,.88,-31,1.05,-16,1.56,8,1.726,0,1.938,5)
    return v


ONCE = dict(Awaken=awaken, FangBite=bite, TailGroundSlam=slam, TailHammerSweep=sweep,
            BellStrike_Whip=bell, SonicShriek=shriek, CoilLunge=lunge, Stun_WeakpointOpen=exposed,
            HitReact=react, Pushback=lambda t: react(t,True), Death=death)
