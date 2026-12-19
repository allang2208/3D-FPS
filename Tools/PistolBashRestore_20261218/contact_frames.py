from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
def read_track(rig,clip,hand='r'):
 a=np.load(rig)
 c=np.load(clip)
 ns=list(a['names'])
 rest=a['rest'].astype(float)
 P=[ns.index(k) if k else -1 for k in a['parents']]
 d=c['channels']
 rel=np.broadcast_to(np.eye(4),(*d.shape[:2],4,4)).copy()
 rel[:,:,:3,:3]=Rotation.from_quat(d[:,:,[4,5,6,3]].reshape(-1,4)).as_matrix().reshape(*d.shape[:2],3,3)
 rel[:,:,:3,3]=d[:,:,:3]*100
 from functools import lru_cache
 @lru_cache(None)
 def fk(i):
  return (fk(P[i])@np.linalg.inv(rest[P[i]]) if P[i]!=-1 else np.eye(4))@rest[i]@rel[:,i]
 return {n:fk(ns.index(n))[:,:3,3] for n in ['WPN_root','hand_'+hand,'WPN_SOCKET_Magazine'] if n in ns},float(c['fps'])

import json
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'
out=work/here.name
rows=[]
for gun,rig,folder,side in (
    ('1911','Nightjar_Game_20261217','Nightjar_Game_20261217','Single'),
    ('1911','PistolFamily_20261217/M1911','PistolFamily_20261217/M1911','Left'),
    ('PitViper','PistolFamily_20261217/PitViper2011','PistolFamily_20261217/PitViper2011','Single'),
    ('PitViper','PistolFamily_20261217/PitViper2011','PistolFamily_20261217/PitViper2011','Left'),
    ('G18','G18X13_20261218','G18X13_Hands_R2_20261218','Single'),
    ('G18','G18X13_20261218','G18X13_Hands_R2_20261218','Left'),
    ('DE50','DesertEagle_Game_20261217','DE50X_Melee_20261218','Single')):
    tag='l' if side=='Left' else 'r'
    roles=['quickcombat','quickcombat_empty']
    if gun=='DE50':roles=[f'melee_miss_{i:02}'+suffix for i in (1,2,3) for suffix in ('','_empty')]
    if gun=='G18' and side=='Single':roles=['melee_miss_01','melee_miss_02','melee_miss_03','quickcombat_empty']
    for role in roles:
        clip=work/folder/side/(role+'.npz')
        track,hz=read_track(work/rig/'rig.npz',clip,tag)
        grip=track['hand_'+tag]
        duration=(len(grip)-1)/hz
        at=duration*8/39
        current=round(at*hz)
        old=round(((.26/.55) if gun in ('1911','PitViper') else 8/39)*(len(grip)-1))
        forward=-grip[:,1]
        rows.append(dict(gun=gun,side=side,take=role,source=str(clip.relative_to(work)),fps=hz,
            duration=duration,contact_seconds=at,frame=current,previous_sample=old,
            previous_retraction_cm=round(float(forward.max()-forward[old]),4),
            contact_retraction_cm=round(float(forward.max()-forward[current]),4),
            peak=int(forward.argmax()),root_peak=int(track['WPN_root'][:,1].argmin())))
if not all(abs(r['contact_seconds']-8/30)<1e-6 and r['contact_retraction_cm']<=.5 for r in rows):
    print([r for r in rows if r['contact_retraction_cm']>.5]);raise ValueError('check contact')
report={'source_frames':rows,'runtime_tested':False}
(out/'contact_frames.json').write_text(json.dumps(report,indent=2))
print('takes',len(rows),'maximum hand gap cm',max(r['contact_retraction_cm'] for r in rows))
print([(r['gun'],r['previous_sample'],r['frame'],r['previous_retraction_cm'])for r in rows if r['take']=='quickcombat' and r['side']=='Single'])
