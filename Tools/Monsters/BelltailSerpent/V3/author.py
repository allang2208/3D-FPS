"""Bake V3 from frame-domain poses; keep the gameplay clock independent of timing accents."""
import json
import os
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from attacks import ATTACKS
from acting import LOOPS, ONCE, bridge
from choreography import REST, J, Y, AY, P, T, rise
from paths import (SAMPLES, PREVIOUS, RECEIPT, PREFIX, FPS, CLIPS, CONTRACT, OLD_CLIPS,
                   RIG, ANIMS, FBX)
from solve import solve, tail, support, V, ids, weights, labels, fk, pos


def relative(path):
    return Path(os.path.relpath(path,CLIPS)).as_posix()


def make_room(a,name):
    """Clear the path of the iron casting before its arrival.

    Approximate the head and jaw by spheres along the bone axes. Raise the
    throat for the sweep and move it to the right of the vertical chop.
    Broaden corrections over time to anticipate the passing mass.
    """
    for _ in range(5):
        rot,c = fk(a)
        def along(bone):
            d = rot[:,bone]@(tail[bone]-pos[bone])
            return c[:,bone,None]+d[:,None]*np.linspace(0,1,5)[None,:,None]
        face = np.concatenate((c[:,6:9],along(9),along(10)),axis=1)
        rear = np.concatenate((c[:,23:34],along(34)),axis=1)
        radii = np.r_[[33,34,40],[39]*5,[29]*5][:,None]+np.r_[26,[19]*10,24,33,40,33,24]
        overlap = radii-np.linalg.norm(face[:,:,None]-rear[:,None],axis=-1)
        amount = np.maximum(0,overlap.max((1,2))+4.)
        if amount.max()<.2:
            break
        lead = gaussian_filter1d(maximum_filter1d(amount,7),2.5)
        correction = np.minimum(lead*.3,6.)
        a[:,Y if name=="TailGroundSlam" else P] += correction[:,None]*np.sin(T*np.pi*.93)


def shape(clip):
    n = clip["intervals"]
    name = clip["name"][len(PREFIX):]
    fn = ATTACKS.get(name) or LOOPS.get(name) or ONCE.get(name)
    if fn is None:
        def fn(f):
            return bridge(f,n,clip["entry"],clip["exit"])
    a = np.stack([fn(f) for f in range(n+1)])
    if name not in LOOPS:
        # Ease the jaw out of the rest pose even for source clips
        # whose original mouth was slightly open on their first key.
        for side,idx in (("entry",0),("exit",-1)):
            if clip[side]=="Idle":
                ramp = 1-rise(np.arange(n+1),0,6)
                a[:,J] += (REST[J]-a[idx,J])*(ramp if idx==0 else ramp[::-1])
    # Distribute the turn at the split over the three flexible segments on
    # either side. Yaws use opposite sign conventions on the two branches.
    bend = a[:,Y.start]+a[:,AY.start]
    turn = (bend-np.clip(bend,-14,14))[:,None]
    for axis, weight in ((Y,.56),(AY,.44)):
        a[:,axis.start:axis.start+3] -= weight*turn*np.array([1,.52,.17])
    if name in ("TailGroundSlam","TailHammerSweep"):
        make_room(a,name)
    return a


def motion(data):
    c = data["centers"]
    points = {"nose":data["mat"][:,9]@np.r_[tail[9],1.],
              "hammer":(c[:,34]+c[:,35])*.5}
    result = {}
    for label,xyz in points.items():
        step = np.linalg.norm(np.diff(xyz,axis=0),axis=1)
        result[label] = dict(span_cm=np.ptp(xyz,axis=0).round(2).tolist(),
                             peak_frame=int(step.argmax()+1),peak_cm_per_frame=round(float(step.max()),2),
                             path_cm=xyz.round(3).tolist())
    return result


def bake_all():
    spec = json.loads((OLD_CLIPS/CONTRACT).read_text(encoding="utf8"))
    spec.update(version=3,rig_blend=relative(RIG),anim_blend=relative(ANIMS),
                skeletal_mesh_directory=relative(FBX),sample_rate_hz=FPS)
    anchors = {}
    summary = {}
    for item in sorted(spec["clips"],key=lambda x:not x["loop"]):
        name = item["name"][len(PREFIX):]
        raw = shape(item)
        if item["loop"]:
            raw[-1] = raw[0]
            anchors[name] = solve(raw,cyclic=True)["angles"][0]
        data = solve(raw,anchors.get(item["entry"]),anchors.get(item["exit"]),item["loop"])
        m = item["event_frames"]
        if name=="BellStrike_Whip":
            item["bell_contact_hammer_cm"] = data["centers"][m["bell_contact"],35].tolist()
        if name=="TailHammerSweep":
            item["suggested_hit_window_frames"] = [38,50]
        if name=="CoilLunge":
            item["suggested_hit_window_frames"] = [43,49]
        with np.load(PREVIOUS/(item["name"]+".npz")) as prior:
            before = motion(prior)
        now = motion(data)
        now["hammer_clearance_cm"] = support(data["mat"],V,ids,weights,labels)[:,34].round(3).tolist()
        summary[name] = dict(V2=before,V3=now)
        print(name,'  '.join(f"{p}: {now[p]['span_cm']} peak F{now[p]['peak_frame']} "
              f"{now[p]['peak_cm_per_frame']} cm/f" for p in ("nose","hammer")),flush=True)
        for event,i in m.items():
            if event in ("contact","bell_contact","slam_contact","hammer_stuck_end","hammer_crash",
                         "hammer_drop_slap","hammer_ground_skid","hammer_skid_slap","tail_thud"):
                print(event,i,now["nose"]["path_cm"][i],now["hammer"]["path_cm"][i],
                      "casting z",now["hammer_clearance_cm"][i],flush=True)
        np.savez(SAMPLES/(item["name"]+".npz"),**data)
    (SAMPLES/CONTRACT).write_text(json.dumps(spec,indent=2),encoding="utf8")
    (RECEIPT/"trajectories.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
