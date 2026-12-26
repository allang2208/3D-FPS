"""The hammer and both jaws operate on one 60 Hz clock. F1500 is game F0."""
import json
import numpy as np
from scipy.ndimage import maximum_filter1d,gaussian_filter1d

import run
from choreography import Y,P,R,AY,AP,AR,J,T,S,beat,key,mix,rise
from solve import solve,fk,tail,pos

BEATS = {1580:("impact","落锤命中"),1586:("stun","眩晕中 · 昂首蓄咬"),
         1598:("snap1","第一口撕咬"),1618:("cross","拧颈换侧"),
         1625:("release","眩晕结束 · 侧闪"),1637:("snap2","第二口撕咬"),
         1662:("recoil","收颈回防"),1690:("pry","拔锤收势"),1738:("guard","重新锁定")}
MARKS = dict(stun_end_nominal=1625,slam_bite_a=1610,slam_bite_b=1650,recovery=1662)


def blocking(f,base,player,yaw):
    # This take depicts a hit without resistance and a successful second dodge.
    # The player stops on impact. Camera direction can still follow the face.
    w = beat(f,563,600,721,788)
    player[:,0] = mix(player[:,0],key(f,563,476,595,517,620,538,665,538,
                                     691,565,720,557,756,535,788,562),w)
    player[:,1] = mix(player[:,1],key(f,563,-177,595,-171,620,-166,665,-166,
                                     691,-331,720,-357,753,-317,788,-272),w)
    hold = beat(f,546,562,714,761)
    base[:] = mix(base,[175,-162],hold[:,None])
    yaw[:] = mix(yaw,90,hold)


def choreograph(f,v):
    t = f[:,None]
    # Keep the head clear of the descending metal. The first coils unwind
    # sideways immediately after contact, leaving a lane for the fangs.
    guard = beat(t,597,615,700,730)
    v[:,P] = mix(v[:,P],[21,52,86,106,94,69,36,-7],guard)
    v[:,Y] = mix(v[:,Y],[-14,-29,-41,-43,-25,1,18,24],guard)
    v[:,R] = mix(v[:,R],-10*T,guard)
    v[:,0] = mix(v[:,0],key(f,621,-22,641,-10,652,1,669,-10,690,7,710,-5),guard[:,0]*rise(f,620,627))
    v[:,1] = mix(v[:,1],key(f,621,-55,639,-8,650,-37,658,-30,673,1,690,-43,702,-15,719,12),
                 beat(f,621,637,699,731))
    shed = key(t-2*S,620,0,624,.12,632,.84,639,1,653,1,675,.95,699,1,717,.66,738,0)
    v[:,AY] -= shed*(10+37*rise(S,0,.46))
    v[:,AR] += key(t-2*S,618,0,622,8,627,-5,633,2,641,0)*np.sin(np.pi*S)
    v[:,AP] += beat(t-2*S,624,628,629,635)*rise(S,.3,.85)*3.4
    v[:,J] = mix(v[:,J],key(f,609,-21,620,-34,628,10,637,2,645,-47,
        647,-45,650,15,657,12,666,-8,675,4,685,-46,687,-44,690,16,
        698,11,707,-16,720,10,735,7),beat(f,608,619,712,736))
    for hit,side in ((650,-1),(690,1)):
        u = t-1.6*T
        draw = beat(u,hit-28,hit-16,hit-12,hit-3)
        fire = beat(u,hit-13,hit-2,hit+3,hit+19)
        tear = beat(u,hit-1,hit+8,hit+10,hit+22)
        v[:,Y] = mix(v[:,Y],side*np.array([11,34,52,49,23,-8,-35,-32]),draw)
        v[:,P] = mix(v[:,P],[22,57,91,107,89,64,29,-8],draw)
        # The first hook is level with the chest, the second crosses higher.
        v[:,Y] = mix(v[:,Y],side*np.array([7,20,26,23,14,3,-8,-17]),fire)
        v[:,P] = mix(v[:,P],[11,21,31,34,28,17,10,0] if side<0 else
                               [14,29,39,41,32,25,14,-4],fire)
        v[:,Y] -= side*tear*(3+23*T)
        v[:,R] += side*T*(-18*draw+22*fire+11*tear)
        v[:,P] += tear*[2,6,8,7,6,6,4,2]
    v[:,P] += beat(t,702,711,716,732)*[0,2,4,6,4,3,1,-3]
    # Move the tail arc outwards if an interior ring would graze the jaw.
    block = v[588:742]
    for _ in range(5):
        rot,xyz = fk(block)
        def along(i):
            arm = rot[:,i]@(tail[i]-pos[i])
            return xyz[:,i,None]+arm[:,None]*np.linspace(0,1,5)[None,:,None]
        face = np.concatenate([xyz[:,6:9],along(9),along(10)],axis=1)
        rear = np.concatenate([xyz[:,23:34],along(34)],axis=1)
        radius = np.r_[33,34,40,[39]*5,[29]*5][:,None]+np.r_[26,[19]*10,24,33,40,33,24]
        gap = radius+6-np.linalg.norm(face[:,:,None]-rear[:,None],axis=-1)
        lead = gaussian_filter1d(maximum_filter1d(np.maximum(0,gap.max((1,2))),7),2.)
        block[:,AY] -= np.minimum(lead[:,None]*.31,7.)*rise(S,.03,.41)*beat(t[588:742],619,631,710,740)


def game_clip(v):
    # The studio take comes from a right turn. Mirror local bearings to enter
    # directly from the game's planted V3 idle without rotating the trunk 300°.
    raw = v[540:781].copy()
    for k in (0,Y,R,AY,AR):
        raw[:,k] *= -1
    with np.load(run.rig.BASE/"Motion_V3_20261224/Samples/A_Belltail_Idle.npz") as idle:
        anchor = idle["angles"][0]
    frames = np.arange(len(raw))
    raw[:] = mix(anchor,raw,beat(frames[:,None],0,25,192,240))
    raw[:,95] = 0
    data = solve(raw,anchor,anchor)
    np.savez(run.STRIKE_TAKE,**data)
    def actor(p):
        return np.column_stack([-p[:,1],-p[:,0],p[:,2]])
    nose = actor(data["mat"][:,9]@np.r_[tail[9],1.])
    hammer = actor(data["centers"][:,[34,35]].mean(1))
    strikes = dict(slam=[80,82],bite_a=[106,113],bite_b=[146,153])
    export = dict(name=run.STRIKE,fps=60,intervals=240,lock=50,windows=strikes,stun_seconds=.75,
                  nose=nose.round(3).tolist(),hammer=hammer.round(3).tolist())
    (run.RECEIPT/"attack.json").write_text(json.dumps(export),encoding="utf8")
    root = "/Game/Monsters/BelltailSerpent"
    job = dict(source_fbx=str(run.STRIKE_FBX),destination_path=root+"/Animations",
               asset_name=run.STRIKE,skeleton=root+"/SK_BelltailSerpent_Skeleton",
               preview_mesh=root+"/SK_BelltailSerpent",fps=60,loop=False,
               enable_root_motion=False,force_root_lock=True,
               metadata={"Source":"Belltail V4D / Blender 5.1","ImpactFrames":"80,110,150"})
    (run.RECEIPT/"import_spec.json").write_text(json.dumps(dict(animations=[job]),indent=2),encoding="utf8")
    for name,(a,b) in strikes.items():
        track = hammer if name=="slam" else nose
        print(name,track[a-1:b+1].round().astype(int).tolist())
