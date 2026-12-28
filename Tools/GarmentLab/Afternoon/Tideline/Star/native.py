"""Preserve Kaitlin's native bone axes and the pinned first and terminal keys in UE."""
import numpy as np
import json,os,hashlib
from pathlib import Path
src=Path(os.environ['STAR'])
d=np.load(src/'Tracks/Star.npz')
names=d['joint_names'].tolist()
pos=d['local_positions']
rot=d['local_rotations_xyzw']
tracks={}
for k,name in enumerate(names):
    t=np.c_[pos[:,k],rot[:,k]]
    if np.array_equal(t,np.broadcast_to(t[0],t.shape)):t=t[:1]
    tracks[name]=t.tolist()
cues={'Pin':48,'Zenith':94,'Veil':113,'Plant':137,'Ease':157,'Guard':168}
meta=dict(rate=int(d['fps']),intervals=len(pos)-1,cues=cues,source='Tideline/R1/Candidates/Tide_v03.npz',
          rig='/Game/Characters/Afternoon/Garments/R15/SK_Afternoon_Traveler_Carry_Kaitlin',
          based_on=hashlib.sha256((Path(os.environ['TIDE_SRC'])/'Candidates/Tide_v03.npz').read_bytes()).hexdigest(),
          file='Tracks/Star.npz',content=hashlib.sha256((src/'Tracks/Star.npz').read_bytes()).hexdigest())
(src/'action.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
(src/'Tracks/UE.json').write_text(json.dumps(tracks,separators=(',',':'),allow_nan=False),encoding='utf8')
print('Wrote native Kaitlin motion',len(names),len(pos))
