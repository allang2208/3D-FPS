"""V4 B: a planted cross-body cast. Same dodge and clocks outside the sweep."""
import json
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

import run
from choreography import REST, S, T, Y, P, R, AY, AP, AR, J, HOOK, beat, key, mix, rise
from solve import fk, pos, tail


def protect_throat(v):
    """Anticipate the inner swing with the throat while the lower links stay loaded."""
    section = v[575:661]
    for _ in range(5):
        rot,xyz = fk(section)
        def line(i):
            arm = rot[:,i]@(tail[i]-pos[i])
            return xyz[:,i,None]+arm[:,None]*np.linspace(0.,1.,5)[None,:,None]
        neck = np.concatenate([xyz[:,6:9],line(9),line(10)],axis=1)
        weight = np.concatenate([xyz[:,23:34],line(34)],axis=1)
        space = np.r_[33,34,40,[39]*5,[29]*5][:,None]+np.r_[26,[19]*10,24,33,40,33,24]
        squeeze = space+5-np.linalg.norm(neck[:,:,None]-weight[:,None],axis=-1)
        lift = gaussian_filter1d(maximum_filter1d(np.maximum(0.,squeeze.max((1,2))),7),2.)
        section[:,P] += np.minimum(6.,.28*lift[:,None])*np.sin(.93*np.pi*T)*beat(
            np.arange(575,661)[:,None],575,591,642,660)


def cast(f,v,base,yaw):
    # The observer keeps the original escape timing. Plant on the outside of
    # the bend, then push across the line after the head has given way.
    base[:,0] += key(f,569,0,585,11,594,30,601,42,607,36,616,-5,622,-15,628,-9,650,0)
    base[:,1] += key(f,569,0,585,7,596,-3,603,-12,607,-6,614,15,620,18,631,6,650,0)
    yaw += key(f,569,0,584,6,594,9,600,6,604,2,608,-1,614,-8,621,-6,635,1.7,651,0)
    t = f[:,None]
    s = S[None,:]
    zone = beat(t,573,588,635,683)
    # Lead with the throat, clear the weapon, then pull back in the opposite
    # direction. Sample only these local curves; no time scaling on the player.
    clock = PchipInterpolator([568,575,584,590,596,602,606,614,624,641,660,682],
                              [568,575,584,595,604,613,619,632,643,656,666,682])
    local = slice(568,683)
    for channel in (Y,P,R,J):
        v[local,channel] = PchipInterpolator(f,v[:,channel])(clock(f[local]))
    brace = beat(t-1.5*T,573,588,593,605)
    counter = beat(t-2*T,598,606,610,621)
    follow = beat(t-2*T,606,616,620,644)
    v[:,P] -= brace*[4,8,10,11,9,7,4,1]
    v[:,P] += counter*[2,5,5,4,2,1,0,-3]
    v[:,Y] -= (brace*10+follow*9)*np.sin(T*np.pi)
    v[:,R] += T*(-9*brace+12*counter-7*follow)
    v[:,J] += key(f,590,0,605,-6,609,-5,615,14,622,9,635,0)

    # Coil against the direction of travel. The belly starts unwinding while
    # the iron end is still moving back. Taper the lag at full extension.
    u = t-3.1*s
    fan = np.array([-13,7,25,44,61,77,89,97,102,103,101,98,95,92,88,84,80,77,74,72,71])
    draw = beat(u,574,587,590,602)
    lash = key(u,587,0,591,.033,594,.117,597,.262,600,.494,603,.779,
               605.4,.965,606.8,1,616,1,627,.945,641,.76,659,.51,682,.23)
    # Continue accelerating across the guard. A short, heavy overshoot is
    # followed by a much slower drag with the end loaded against the ground.
    carry = key(u,603,0,605,.069,608,.67,611,1,615,.98,622,.82,
                630,.74,637,.66,655,.33,673,0)
    rest = np.array([8,20,33,44,56,67,79,92,107,119,129,139,148,153,153,149,143,137,130,124,118])
    back = mix(fan-draw*(6+11*s),rest,rise(u,611,633))
    horizontal = mix(back,-HOOK,lash)+carry*(25+9*s)
    v[:,AY] = mix(v[:,AY],horizontal,zone)
    # The tip rises on the wind-up, cuts down through the pass and plants
    # hard. Two decaying deflections stop the casting from floating away.
    height = key(u,574,14,584,24,593,29,597,27,601,19,605,3,608,0)
    arc = key(u,590,0,597,.04,601,.59,604,1.24,606,1.34,611,.86,616,.64,
              620,.48,622,0,624,0,627,.174,629,.122,632,0,635,.045,638,0)
    vertical = REST[AP]+height*rise(s,.39,.87)
    vertical += arc*np.array([0,0,0,1,2,5,8,10,12,16,18,18,17,15,12,8,6,4,2,1,0])
    v[:,AP] = mix(v[:,AP],vertical,zone)
    roll = np.sin(np.pi*s)*(22*draw-29*lash+9*carry)
    roll += rise(s,.42,.94)*key(u,619,0,622,-6,625,5,629,-2,634,0)
    v[:,AR] = mix(v[:,AR],roll,zone)
    # The two chains share one hinge with opposite bearing conventions.
    gap = v[:,Y.start]+v[:,AY.start]
    v[:,Y.start:Y.start+4] -= (gap-np.clip(gap,-12.,12.))[:,None]*[1.,.69,.35,.11]
    protect_throat(v)


def tracks(data):
    """Write world-space handle data for the paired motion reel."""
    def extract(take):
        h = take["hammer"]
        step = np.linalg.norm(np.diff(h,axis=0),axis=1)
        peak = np.argmax(step[584:626])+584
        return dict(peak_frame=int(peak+1),peak_cm_per_frame=round(float(step[peak]),2),
                    xyz_cm=h[536:704].round(3).tolist())
    with np.load(run.ORIGINAL) as original:
        info = dict(fps=60,first_frame=536,last_frame=703,A=extract(original),B=extract(data))
    (run.RECEIPT/"sweep.json").write_text(json.dumps(info),encoding="utf8")
    for label in ("A","B"):
        print(label,"hammer peak",info[label]["peak_frame"],info[label]["peak_cm_per_frame"],"cm/frame")
