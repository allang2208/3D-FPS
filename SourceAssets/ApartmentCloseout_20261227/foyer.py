"""Spatial checks against the saved foyer, no mutation to actors or save data."""
import math
starts=[a for a in actors(w) if isinstance(a,u.PlayerStart)]
if len(starts)!=1:raise ValueError('Start count')
a=starts[0];loc=a.get_actor_location()
probes=[];open_slots=[]
for ring in range(3):
    for j in range(8 if ring else 1):
        angle=j*math.pi/4
        probe=loc+u.Vector(round(math.cos(angle)*100*ring,4),round(math.sin(angle)*100*ring,4),0)
        row={'probe':list(probe.to_tuple())}
        probes.append(row)
        hit=u.SystemLibrary.line_trace_single_by_profile(w,probe,probe-u.Vector(0,0,124),'Pawn',False,starts,u.DrawDebugTrace.NONE,True)
        if not hit:continue
        fields=hit.to_tuple()
        point=fields[5];normal=fields[7];floor=fields[9]
        candidate=point+u.Vector(0,0,102)
        row.update(position=list(candidate.to_tuple()),floor=label(floor),normal_z=normal.z)
        if fields[1] or normal.z<.71 or abs(candidate.z-loc.z)>12:continue
        obstacle=u.SystemLibrary.capsule_trace_single_by_profile(w,candidate,candidate+u.Vector(0,0,.1),44.,98.,'Pawn',False,starts,u.DrawDebugTrace.NONE,True)
        if obstacle and obstacle.to_tuple()[0]:
            row['obstacle']=label(obstacle.to_tuple()[9]);continue
        if any(math.dist(existing[:2],row['position'][:2])<96 for existing in open_slots):continue
        open_slots.append(row['position'])
mode=prop(w.get_world_settings(),'default_game_mode') if hasattr(w,'get_world_settings') else None
outcome=dict(mode=str(mode),origin=list(loc.to_tuple()),positions=open_slots,probes=probes)
write(dest/'foyer.json',outcome)
report(('foyer',len(open_slots),mode))
