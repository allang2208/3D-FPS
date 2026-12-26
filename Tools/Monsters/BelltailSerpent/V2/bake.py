"""Bake the complete Belltail set; fixed 60 Hz clock with inclusive endpoints."""
import json
import sys

import numpy as np
from choreography import LOOPS, ONCE, BRIDGES, bridge, rise, J, REST
from paths import BASE, SAMPLES, RECEIPT, PREFIX, FPS, CONTRACT
from solve import solve, tail, V, ids, weights, labels, support


def clips():
    old = json.loads((BASE/"FBX/Animations"/CONTRACT).read_text(encoding="utf8"))
    for item in old["clips"]:
        key = item["name"][len(PREFIX):]
        events = item["events_sec"]
        if key in LOOPS:
            fn,dur = LOOPS[key]
            events = {
                "Idle": dict(inhale_peak=217/FPS,tongue_flick=1.51,exhale_low=121/FPS,tongue_flick_2=3.74),
                "Slither": dict(wave_left=.45,wave_right=1.35),
                "Stun": dict(sway_right=38/FPS,sway_left=122/FPS),
                "ResonanceCharge": events,
            }[key]
            yield key,fn,dur,events,key,key
        else:
            duration = item["duration_s"]
            if key == "TailGroundSlam":
                duration = 2.4
                events.update(recover=2.3)
            elif key == "Stun_WeakpointOpen":
                events.update(jaw_clench=184/FPS)
            elif key == "BellStrike_Whip":
                events.update(hammer_drop_slap=93/FPS)
            elif key == "TailHammerSweep":
                events.update(hammer_ground_skid=64/FPS)
            yield key,ONCE[key],duration,events,("Dormant" if key=="Awaken" else "Idle"),(
                "Corpse" if key=="Death" else "Idle")
    for state,(up,down) in BRIDGES.items():
        for start,end,dur,on in (("Idle",state,up,True),(state,"Idle",down,False)):
            def transition(t, target=state, seconds=dur, entering=on):
                return bridge(t,target,seconds,entering)
            yield start+"To"+end,transition,dur,{},start,end


def diagnostics(key,data,events):
    c = data["centers"]
    tip = c[:,35]
    hm = (tip+c[:,34])/2
    nose = (data["mat"][:,9]@np.r_[tail[9],1.])
    pts = np.concatenate([c[:,35:14:-1],c[:,1:2],c[:,3:10],nose[:,None]],axis=1)
    link = np.diff(pts,axis=1)
    link /= np.linalg.norm(link,axis=2,keepdims=True)
    bend = np.degrees(np.arccos(np.clip((link[:,1:]*link[:,:-1]).sum(2),-1,1)))
    qa = dict(min_z=float(data["floor"].min()), nose_step=np.linalg.norm(np.diff(nose,axis=0),axis=1).max(),
              hammer_step=np.linalg.norm(np.diff(hm,axis=0),axis=1).max(), hub_bend=bend[:,20].max(),
              max_bend=bend.max(), tip_range=np.ptp(tip,axis=0).tolist())
    # Separation of non-adjacent branches. Check the middle of the long skull
    # and casting too: a pair of endpoints can miss a crossing.
    front = np.concatenate((c[:,3:10],(nose[:,None]+c[:,9:10])/2,nose[:,None]),axis=1)
    rear = np.concatenate((c[:,16:35],hm[:,None],tip[:,None]),axis=1)
    radius = np.array([30]*9+[19]*10+[39,32])
    gap = np.linalg.norm(front[:,:,None]-rear[:,None],axis=3)-32-radius
    i,j,k = np.unravel_index(gap.argmin(),gap.shape)
    print(f"{key:29} floor {qa['min_z']:.2f} step {qa['nose_step']:4.1f}/{qa['hammer_step']:4.1f}"
          f" bend {qa['hub_bend']:.0f}/{qa['max_bend']:.0f} clearance {gap.min():5.1f} @{i}/{j}/{k}"
          f" pin {np.ptp(tip[:,:2],axis=0).max():5.1f}",flush=True)
    heights = support(data["mat"],V,ids,weights,labels)
    for name,i in events.items():
        if name in ("contact","slam_contact","bell_contact","hammer_crash","tail_thud",
                    "head_slam","hammer_drop_slap","hammer_ground_skid","hammer_skid_slap",
                    "sweep_left","sweep_right","hammer_stuck_end"):
            print(" ",name,i,"nose",nose[i].round(1),"hammer",hm[i].round(1),
                  "low jaw+skull,hammer",heights[i,8:13].min().round(2),heights[i,34].round(2))
    qa["min_hammer_cm"] = float(heights[:,34].min())
    qa["min_jaw_cm"] = float(heights[:,10].min())
    qa["nose_span_cm"] = np.ptp(nose,axis=0).tolist()
    if key == "Stun_WeakpointOpen":
        qa["throat_window_span_cm"] = np.ptp(c[events["weakpoint_start"]:events["weakpoint_end"]+1,13],axis=0).tolist()
    if key == "TailGroundSlam":
        stuck = slice(events["slam_contact"],events["hammer_stuck_end"]+1)
        qa["hold_max_clearance_cm"] = float(heights[stuck,34].max())
        qa["hold_xy_range_cm"] = np.ptp(hm[stuck,:2],axis=0).tolist()
    qa["contact_points"] = {name:dict(nose=nose[i].tolist(),hammer_center=hm[i].tolist(),
                                     hammer_tip=tip[i].tolist(),hammer_clearance=float(heights[i,34]))
                            for name,i in events.items()}
    return qa


def main():
    items,summary = [],{}
    cuts = {key:solve(fn(0)[None])["angles"][0] for key,(fn,_) in LOOPS.items()}
    for key,fn,duration,events,start,end in clips():
        if len(sys.argv)>1 and key not in sys.argv[1:]:
            continue
        frames = round(duration*FPS)
        raw = np.stack([fn(i*duration/frames) for i in range(frames+1)])
        if key in ONCE:
            for ix,state in ((0,start),(-1,end)):
                if state == "Idle":
                    window = 1-rise(np.arange(len(raw)),0,12)
                    raw[:,J] += (REST[J]-raw[ix,J])*(window if ix==0 else window[::-1])
        data = solve(raw,cuts.get(start),cuts.get(end),key in LOOPS)
        marks = {k:round(t*FPS) for k,t in sorted(events.items(),key=lambda e:e[1])}
        assert all(0 <= x <= frames for x in marks.values())
        summary[key] = diagnostics(key,data,marks)
        np.savez(SAMPLES/(PREFIX+key+".npz"),**data)
        item = dict(name=PREFIX+key, fps=FPS, frames=frames+1, intervals=frames,
                    duration_s=frames/FPS, loop=key in LOOPS, entry=start, exit=end,
                    events_sec={k:v/FPS for k,v in marks.items()},event_frames=marks,
                    fbx=PREFIX+key+".fbx", root_motion=False)
        if key == "Slither":
            item["nominal_speed_cm_s"] = 382/(frames/FPS)
        if key == "BellStrike_Whip":
            item["bell_contact_hammer_cm"] = data["centers"][marks["bell_contact"],35].tolist()
        if key in BRIDGES or key in LOOPS:
            item["phase_anchor_frame"] = 0
        if start in BRIDGES and start != end:
            item["exit_from_loop"] = dict(sync_frame=0,interrupt_blend_frames=12)
        if start=="Idle" and key != "Idle":
            item["entry_from_idle"] = dict(sync_frame=0,interrupt_blend_frames=(
                3 if key in ("HitReact","Pushback","Stun_WeakpointOpen","Death") else 8))
        if key in ("FangBite","CoilLunge","TailHammerSweep","SonicShriek","TailGroundSlam"):
            item["suggested_hit_window_frames"] = dict(FangBite=[30,34],CoilLunge=[42,48],
                TailHammerSweep=[36,51],SonicShriek=[34,77],TailGroundSlam=[53,55])[key]
        items.append(item)
    if len(sys.argv)==1:
        spec = dict(version=2,total_clips=len(items),fps=FPS,first_frame=0,
                    rig_blend="../../Rig/BelltailSerpent_Rig_V2.blend",
                    anim_blend="../../Rig/BelltailSerpent_Anims_V2.blend",
                    paths_relative_to="contract_directory",
                    transition_notes="Sync at frame 0. Mid-cycle interrupts: inertialize from current pose; keep event clock continuous.",
                    loop_endpoint="inclusive duplicate, wrap at intervals/fps",
                    distance_owner="actor",forward="-Y",units="cm",clips=items)
        (SAMPLES/CONTRACT).write_text(json.dumps(spec,indent=2),encoding="utf8")
        RECEIPT.mkdir(parents=True,exist_ok=True)
        (RECEIPT/"diagnostics.json").write_text(json.dumps(summary,indent=2,default=float),encoding="utf8")


if __name__=="__main__":
    main()
