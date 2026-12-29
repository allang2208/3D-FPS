"""Measure the reported return in the game rig and the PKM grip overlay, in camera and gun space."""
from grip_study import *
def metrics(v,tag,grid):
 p0=family(v,tag);g=projected(p0)
 holds=hand_turn(g);pos=local(g,h)
 points=np.arange(240,len(g))
 dt=dotangle(holds[241:],holds[240:-1])
 S,E,H,M=[g[:,j,:3,3] for j in [u,e,h,palm]]
 arm=angle(H-E,M-H)
 lengths=magnitude(np.diff(g[:,[u,e,h]][:,:,:3,3],axis=1))
 check=pose(read('idle')[:1])
 expected=magnitude(np.diff(check[:,[u,e,h]][:,:,:3,3],axis=1))
 stats=dict(max_segment_change_mm=round(float(abs(lengths[240:]-expected).max()*10),4),
   peak_relative_turn_deg=round(float(dt.max()),2),turn_frame=int(dt.argmax()+240),
   peak_wrist_return_deg=round(float(arm[260:315].max()),2),
   elbow_step_cm=round(float(magnitude(np.diff(E[points],axis=0)).max()),2),
   wrist_step_cm=round(float(magnitude(np.diff(H[points],axis=0)).max()),2),
   middle_knuckle_drift_mm=round(float(10*magnitude(local(g,palm)[274:]-local(g,palm)[-1]).max()),4),
   grip_roll_to_idle_deg=round(float(dotangle(holds[274:],holds[-1]).max()),3),
   frame274_elbow_step_cm=round(float(magnitude(E[274]-E[273])),4),frame294_wrist_deg=round(float(arm[294]),2),
   return_peak_step_cm=round(float(magnitude(np.diff(E[266:],axis=0)).max()),4),frame294_elbow_z_cm=round(float(E[294,2]),3))
 for actor in ['Jason','Kaitlin'] if grid else ['Jason']:
  p,f,world=body(actor);left=f[np.all(p[f,0]<0,axis=1)]
  controls=rims(actor)[0];gaps=[];depth=[]
  for j in points if grid else points[::3]:
   armverts=world(g[j]);box=report.past(g[j])
   gaps.append(clearance(box,left,armverts))
   depth.append(np.max(distance(armverts[controls],1.)))
  gaps=np.array(gaps);offset=points if grid else points[::3]
  stats[actor]=dict(min_box_mm=round(float(10*gaps.min()),2),
   box_frames=offset[gaps<0].tolist(),visible_rim=offset[np.array(depth)>0].tolist())
 return stats
if __name__=='__main__':
 full='full' in sys.argv
 output={}
 source='returned' if (work/'returned.bin').exists() else 'return'
 for tag in ['old','stock','angled','canted','vertical','prism']:
  data=read('inspect' if tag=='old' else source)
  m=metrics(data,'stock' if tag=='old' else tag,full)
  output[tag]=m
  print(tag,[(k,info if not isinstance(info,dict) else (info['min_box_mm'],len(info['box_frames']),len(info['visible_rim']))) for k,info in m.items()],flush=True)
 (work/('surface_'+source+'.json')).write_text(json.dumps(output,indent=2),encoding='utf8')
