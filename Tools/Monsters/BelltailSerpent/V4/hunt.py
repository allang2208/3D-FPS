"""Direction and acting curves for the Belltail. Z up, cm, continuous 60 Hz.

The pelvis follows the floor route. The outgoing chains use opposite anatomical
bearings. Preserve their history across attacks, including when travelling back
towards the oncoming player. All contact times here are proposed acting beats.
"""
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation

import run
from choreography import REST, T, S, Y, P, R, AY, AP, AR, J, PIN, LIFT, HOOK
from choreography import beat, rise, mix, key, taste, rattle
from solve import solve, back, length, tail, pos, fk

F = np.arange(961, dtype=float)
BEATS = {
    0: ("watch","昂首追视"), 100: ("flank","侧游试探"),
    234: ("compress","伏低蓄力"), 282: ("rush","第一次扑击"),
    326: ("carve","弧线折返"), 453: ("gather","回身蓄力"),
    488: ("return","第二次扑击"), 536: ("brake","压身急停"),
    584: ("cast","重锤横扫"), 642: ("drag","落锤卸力"),
    703: ("stalk","二次逼近"), 814: ("snap","近身反咬"),
    883: ("recover","抬颈回防")
}
MARKS = dict(lock_a=275, bite_a=306, lock_b=482, bite_b=505,
             sweep_pass=619, hammer_settle=656, close_bite=845)
if run.FAST:
    import sweep_b
    BEATS.pop(642)
    BEATS.update({595:("drive","腰腹发力"),603:("lash","甩锤横扫"),
                  611:("carry","甩过身侧"),625:("drag","落锤卸力")})
    BEATS[584] = ("load","拧身蓄力")
    BEATS = dict(sorted(BEATS.items()))
    MARKS.update(sweep_load=584,sweep_drive=595,sweep_pass=608,hammer_settle=625)
if run.EXTENDED:
    import combo
    BEATS.update(combo.BEATS)
    MARKS.update(combo.MARKS)


def smooth(x, frames):
    return gaussian_filter1d(x,frames,axis=0,mode="nearest")


def route(knots, width):
    t, x, y = np.array(knots).T
    return smooth(PchipInterpolator(t, np.c_[x,y])(F), width)


def placement():
    # Each bend is part of the actual route. Deceleration and loading are
    # timed separately from the motion of the jaw, not hidden by a camera cut.
    base = route([
        (0,-194,543),(30,-184,535),(66,-174,527),(96,-148,521),
        (117,-95,534),(149,-8,569),(165,44,565),(189,134,533),
        (207,181,526),(226,228,496),(240,237,454),(253,203,414),
        (269,151,400),(281,134,395),(289,107,365),(296,76,288),
        (305,51,109),(315,40,-111),(327,37,-318),(340,64,-454),
        (358,145,-566),(375,259,-599),(393,391,-566),(409,490,-497),
        (426,535,-372),(439,530,-297),(454,497,-237),
        (475,452,-210),(487,439,-201),(496,411,-155),
        (505,362,-46),(515,302,110),(526,270,219),(541,265,285),
        (558,249,316),(577,211,338),(597,203,336),(606,195,324),
        (617,152,302),(628,120,305),(639,113,314),(656,122,331),
        (681,149,340),(707,140,342),(735,86,361),(764,6,370),
        (791,-78,325),(813,-136,269),(828,-143,258),
        (837,-153,246),(845,-222,181),(857,-244,168),
        (876,-242,158),(906,-225,147),(934,-202,149),(960,-187,153)
    ],2.3)
    player = route([
        (0,38,106),(39,-7,164),(69,-45,177),(109,-94,145),
        (139,-100,92),(181,-40,30),(214,12,-69),
        (261,57,-172),(284,55,-181),(294,58,-186),(307,143,-208),
        (322,246,-207),(353,275,-148),(391,289,-39),(445,292,111),
        (476,320,180),(484,316,191),(501,182,211),(521,91,216),
        (558,-4,227),(584,-30,229),(601,-56,229),(620,-177,175),
        (638,-226,168),(683,-218,171),(732,-244,157),(782,-339,69),
        (820,-393,1),(833,-412,-19),(850,-488,-103),(871,-516,-119),
        (918,-529,-128),(960,-515,-92)
    ],2.8)
    return base, player


def trail(base, initial):
    """Interpolate the continuous bearing of planted ventral plates by arc length.
    A pre-roll path sets the initial loop behind the elevated neck."""
    past = np.vstack((initial, base))
    distance = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(past,axis=0),axis=1))]
    grid = np.arange(0.,distance[-1]+2.)
    x,y = [np.interp(grid, distance, a) for a in past.T]
    dx,dy = np.gradient(smooth(np.c_[x,y],33.),axis=0).T
    angles = np.rad2deg(np.unwrap(np.arctan2(dx,-dy)))
    angles -= 360*round(angles[round(distance[len(initial)])]/360)
    station = np.cumsum(length[back]) - length[back]*.5
    d = distance[len(initial):,None] - station[None,:]
    return -np.interp(d,grid,angles), d


def steering(base, player):
    # Never keep aiming through the dodge. A missed attack has to continue
    # down the old line before the leading vertebrae can come around.
    yaw = key(F,0,23,70,13,127,-5,174,-19,228,-20,253,-13,275,-5,
              303,-1,311,0,324,13,343,49,366,97,392,144,420,183,
              452,207,480,195,502,196,515,199,537,229,562,271,584,291,
              600,288,618,288,637,301,666,293,704,277,757,291,
              798,307,826,316,841,316,853,308,872,292,916,303,960,310)
    tracking = (1 - beat(F,256,276,400,440) - beat(F,461,481,541,574)
                - beat(F,576,606,655,701) - beat(F,814,830,876,914))
    dx,dy = (player-base).T
    aim = np.degrees(np.arctan2(dx,-dy))
    return yaw+tracking*((aim-yaw+180)%360-180),tracking


def rear(v, base, yaw):
    history,arc = trail(base,[[103,447],[113,678],[53,779],[-164,822],[-359,783],
                              [-460,721],[-471,635],[-430,582],[-332,576],[-268,575]])
    lag_station = S[None,:]
    t = F[:,None]
    delay = t-9*lag_station
    # Direction in actor space = historic course relative to today's bearing.
    # The sweep lays the heavy end down on a new arc. Do not thread the
    # abdomen through the small backwards skid or rewind the path on recoil.
    reset = 706
    recovered,arc[reset:858] = trail(base[reset:858],[[504,-76],[511,49],[469,183],[390,257],
                                                         [271,326],[213,346],[181,347]])
    history[reset:858] = recovered-360.
    history[858:] = history[857]
    arc[858:] = arc[857]
    course = history+yaw[:,None]
    # Pass a lateral wave down the plates by distance. A short pause in the
    # approach leaves the last bend planted, instead of sliding the tip sideways.
    stride = beat(t,50,120,206,249)+beat(t,701,759,819,850)
    course += stride*np.sin(arc*(2*np.pi/362.))*(14+8*np.sin(np.pi*S))
    course = gaussian_filter1d(smooth(course,1.8),.78,axis=1,mode="nearest")
    # Avoid turning the front of the abdomen inside out during broadside travel.
    step = np.clip((course[:,0]-np.clip(course[:,0],-72,72)), -65,65)
    course -= step[:,None]*(1-rise(S,0,.27))
    wave = np.sin(t*.046-lag_station*7.2)
    coil = beat(delay,228,265,282,310)+beat(delay,437,474,488,511)
    course += (4+coil*18)*wave*np.sin(np.pi*lag_station)
    course += 3.8*np.cos(t*.072-lag_station*4.8)*rise(lag_station,.5,1)
    # Slow muscular contractions continue under the raised hood.
    course += 5*np.sin(t*.049-3*lag_station)*beat(t,0,34,86,144)
    whip = beat(delay,540,583,600,620)
    fan = np.array([-13,7,25,44,61,77,89,97,102,103,101,98,95,92,88,84,80,77,74,72,71])
    parking = np.array([8,20,33,44,56,67,79,92,107,119,129,139,148,153,153,149,143,137,130,124,118])
    parked = beat(t,603,639,706,754)
    course = mix(course,parking,parked)
    course = mix(course,fan,whip)
    # Fan to hooked C, then continue beyond the player before the casting drops.
    release_t = t-2.25*lag_station
    release = key(release_t,589,0,596,.035,603,.16,609,.44,615,.88,617,1,626,1,
                  639,.86,667,.5,693,.12,716,0)
    carry = key(release_t,615,0,619,.25,623,.86,629,1,636,.93,649,.64,667,.17,689,0)
    v[:,AY] = mix(course,-HOOK,release)+carry*(22+9*lag_station)
    v[:,AY] += 13*beat(t-11*S,850,874,902,951)*np.sin(2*np.pi*S)
    # Pull the rings back to the outside after the last bite, leaving the
    # shoulder poised for a sidestep instead of translating a straight tail.
    gather = rise(t+10*S,863,953)
    v[:,AY] = mix(v[:,AY],[-5,7,22,41,59,73,80,79,67,53,32,12,-6,-25,
                             -40,-52,-62,-65,-64,-58,-50],gather)
    v[:,AP] += (2+2*wave)*rise(lag_station,.42,.97)
    v[:,AP] += rise(lag_station,.39,.87)*(19*whip+3*coil)
    v[:,AP] += beat(release_t,600,619,631,652)*np.array([0,0,0,1,2,5,8,10,12,16,18,18,17,15,12,8,6,4,2,1,0])
    v[:,AP] += (13*beat(delay,286,303,313,329)+12*beat(delay,489,507,517,529))*rise(S,.58,.94)
    v[:,AP] = mix(v[:,AP],REST[AP],beat(t,639,652,669,703))
    v[:,AP] += beat(t-2*S,653,658,659,665)*rise(S,.33,1)*3.5
    v[:,AR] = (4*np.sin(.069*t-5*S) + 13*whip - 22*release)*np.sin(np.pi*S)
    v[:,PIN] = 0
    v[:,LIFT] = .45


def front(v, yaw, tracking, base, player):
    t = F[:,None]
    # A rising hood, interrupted by a short, still, false start. Even in
    # lateral travel the muzzle leads the torso and tracks the player's eyes.
    phase = .042*t - 1.75*T
    alert = key(t+3*T,0,.67,25,.92,47,.57,71,1,92,.98,120,.55,151,.85,
                178,.21,187,.16,211,.66,231,.83,277,.15,362,.2,433,.95,
                490,.54,557,.72,604,.99,632,.99,674,.09,711,.42,
                752,1,773,.96,802,.13,831,.58,887,.12,925,.68,960,.95)
    v[:,P] = mix(np.array([9,26,51,66,53,27,6,-4]),
                 [26,59,86,102,95,70,34,-7],alert)
    v[:,P] += np.sin(phase*1.36)*[2,4,4,3,3,2,2,1]
    v[:,R] = (5+8*T)*np.sin(.054*t-1.8*T)
    bow = -v[:,AY.start,None]
    flank = key(t,0,-35,32,-41,83,-18,129,29,159,21,183,-21,203,-16,
                237,28,280,8,354,-7,440,-23,478,-6,545,6,578,-33,620,-8,
                642,12,682,25,732,17,772,-27,803,-10,835,-19,897,20,960,-27)
    v[:,Y] = bow*(1-rise(T,0,.84)) + flank*np.sin(np.pi*T)+5*T*np.sin(phase*1.9)
    v[:,Y] += 10*np.sin(1.34*phase+T*6)*np.sin(np.pi*T)*beat(t,35,93,194,238)
    v[:,J] = key(F,0,6,35,10,61,12,90,7,153,10,166,0,179,-25,183,-23,
                 193,14,217,11,245,3,269,-12,283,-17,294,-43,302,-47,306,14,
                 316,10,328,-3,360,8,406,4,434,-8,456,4,479,-7,491,-22,
                 497,-46,501,-44,505,16,524,10,539,-12,558,4,584,12,
                 608,-11,617,-37,635,-29,649,9,675,3,713,10,749,6,779,11,
                 802,-8,813,8,828,-14,838,-47,842,-43,845,16,856,13,874,-16,
                 893,10,921,5,960,10)
    for start,hold,go,impact,end,sign in [(229,266,282,306,323,1),(440,473,488,505,528,-1)]:
        # The belly sets and the upper neck settles a few frames later.
        delayed = t-3*T
        store = beat(delayed,start,hold,go,go+12)
        launch = beat(delayed,go-5,go+11,impact+4,end+14)
        v[:,Y] = mix(v[:,Y],sign*np.array([-54,-65,-44,-11,29,51,37,5]),store)
        v[:,P] = mix(v[:,P],[7,20,37,37,17,2,-10,-4],store)
        v[:,Y] = mix(v[:,Y],np.array([0,-6,-10,-8,-2,5,6,1])*sign,launch)
        attack = [6,14,19,17,14,9,3,-1] + np.zeros_like(t)
        attack += beat(delayed,go+4,impact-4,impact,end)*[0,7,15,20,20,19,11,4]
        v[:,P] = mix(v[:,P],attack,launch)
        v[:,R] += sign*T*(-17*store+13*launch)
        v[:,P] -= beat(delayed,impact-1,impact+4,impact+6,end)*T*12
    turn = beat(t+4*T,308,337,392,434)
    v[:,Y] = mix(v[:,Y],np.array([-33,-25,-14,-3,9,17,24,30]),turn)
    v[:,P] = mix(v[:,P],[8,15,23,30,23,12,5,1]+6*np.sin(phase),turn)
    v[:,R] -= turn*(9+15*T)
    brake = beat(t,511,544,570,604)
    v[:,Y] += 24*brake*T
    v[:,R] -= 24*brake*T
    # Neck tucks out of the inner circle of the hammer. Open flank after
    # the cast; the head continues to scan while the last rings unwind.
    wind = beat(t,556,586,602,620)
    swing = beat(t-2*T,596,617,635,672)
    v[:,Y] = mix(v[:,Y],[13,12,-6,-23,-35,-40,-37,-29],wind)
    v[:,Y] = mix(v[:,Y],[-15,-26,-31,-21,-5,16,34,43],swing)
    v[:,Y] -= (12+48*T)*beat(t-2*T,617,628,640,664)
    v[:,P] = mix(v[:,P],[22,64,96,109,94,71,40,3],swing)
    v[:,R] += (28*swing-21*wind)*T
    # Final close threat uses a short forward surge, not the long pass.
    tuck = beat(t-1.4*T,794,822,834,842)
    bite = beat(t-1.4*T,831,843,850,884)
    v[:,Y] = mix(v[:,Y],[-22,-47,-50,-19,17,39,23,9],tuck)
    v[:,P] = mix(v[:,P],[18,50,84,113,100,68,21,-8],tuck)
    v[:,P] = mix(v[:,P],[14,25,32,34,28,21,12,0],bite)
    v[:,Y] = mix(v[:,Y],[-5,-3,-1,2,4,2,1,0],bite)
    v[:,Y] += key(t-1.8*T,846,0,855,18,859,17,872,-16,879,-14,901,0)*(T+.28)
    v[:,R] += T*(20*tuck-16*bite)
    # Share steering at the waist; avoid snapping the joint if the head
    # brakes against the motion of a still-travelling ring chain.
    delta = v[:,Y.start]+v[:,AY.start]
    bend = (delta-np.clip(delta,-12,12))[:,None]
    v[:,Y.start:Y.start+4] -= .64*bend*[1,.66,.32,.11]
    v[:,AY.start:AY.start+4] -= .36*bend*[1,.61,.28,.1]
    # Aim from the skull, not the actor origin. Ease off when the line is locked.
    c,s = np.cos(np.radians(yaw)),np.sin(np.radians(yaw))
    dx,dy = (player-base).T
    for _ in range(2):
        head = fk(v)[1][:,9]
        relative = np.c_[dx*c+dy*s,dy*c-dx*s,154+0*dx]-head
        wanted = np.degrees(np.arctan2(relative[:,0],-relative[:,1]))
        pitch = np.degrees(np.arctan2(relative[:,2],np.linalg.norm(relative[:,:2],axis=1)))
        weight = tracking*(1-.85*beat(F,520,550,580,596))
        v[:,Y] += ((np.clip(wanted,-60,60)-v[:,Y.stop-1])*weight)[:,None]*T**3
        v[:,P] += ((np.clip(pitch,-22,14)-v[:,P.stop-1])*weight)[:,None]*T**4
    for f,pose in enumerate(v):
        for at in (24,117,412,716,925):
            taste(pose,f/60,at/60,.32,.9)
        for at in (198,250,456,578,784):
            rattle(pose,f/60,at/60,(at+30)/60,6.5)


def opening():
    base, player = placement()
    yaw, tracking = steering(base,player)
    v = np.tile(REST,(len(F),1))
    v[:,:3] = 0.
    rear(v,base,yaw)
    front(v,yaw,tracking,base,player)
    if run.FAST:
        sweep_b.cast(F,v,base,yaw)
    v[:,3:90] = smooth(v[:,3:90],.9)
    data = solve(v)
    return place(data,base,yaw,player)


def place(data,base,yaw,player):
    frame = Rotation.from_euler("z",yaw[:,None],degrees=True).as_matrix()
    xyz = np.c_[base,np.zeros(len(base))]
    world = frame[:,None]@data["mat"]
    world[:,:,:,3] += xyz[:,None]
    centers = data["centers"]@frame.transpose(0,2,1)+xyz[:,None]
    nose = world[:,9]@np.r_[tail[9],1.]
    hammer = world[:,34]@np.r_[(tail[34]+pos[34])*.5,1.]
    data.update(world=world,root=xyz,yaw=yaw,player=player,stations=centers,
                nose=nose,hammer=hammer)
    return data


def bake():
    from lenses import cameras
    if run.EXTENDED:
        data = combo.extend(place)
    else:
        data = opening()
        data.update(cameras(data,fast=run.FAST))
    if run.LETTER=="B":
        sweep_b.tracks(data)
    run.TAKE.parent.mkdir(parents=True,exist_ok=True)
    np.savez(run.TAKE,**data)
    intervals = len(data["root"])-1
    export = dict(version=run.VERSION,fps=60,units="cm",forward="-Y",up="Z",duration=intervals/60,
                  intervals=intervals,beats=BEATS,markers=MARKS,
                  tracks={k:data[k].round(4).tolist() for k in ("root","yaw","nose","hammer","player")})
    (run.RECEIPT/"motion.json").write_text(json.dumps(export,ensure_ascii=False),encoding="utf8")
    print("Baked",run.TAKE,intervals+1,"poses",flush=True)
    for f,(_,label) in BEATS.items():
        if not run.EXTENDED or f>=960:
            print(f,label,"root",data["root"][f,:2].round(),"player",data["player"][f].round(),
                  "head",data["nose"][f].round(),"tail",data["hammer"][f].round())
