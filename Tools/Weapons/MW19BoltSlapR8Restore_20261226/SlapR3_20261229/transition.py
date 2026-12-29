"""Estimate M16 transition speeds from the previous compressed local take readback.
The game blends local rotations, so these receiver-space values only flag candidate joints.
"""
from pathlib import Path
import json, numpy as np, sys
from scipy.spatial.transform import Rotation as R
tracks=json.loads(Path(sys.argv[1]).read_text('utf-8-sig'))
def calc(n):
    rec=tracks[n];x=np.array(rec['rows'])
    m=np.tile(np.eye(4),(len(x),x.shape[1],1,1))
    m[:,:,:3,:3]=R.from_quat(x[:,:,3:].reshape(-1,4)).as_matrix().reshape(len(x),-1,3,3)
    m[:,:,:3,3]=x[:,:,:3]
    return {k:m[:,j] for j,k in enumerate(rec['bones'])},rec['first']

frames=np.arange(92,103)
def ramp(begin,end):
    u=np.clip((frames-begin)/(end-begin),0,1)
    return (u*u*(3-2*u))[:,None]
def peak(x):
    return round(np.linalg.norm(np.diff(x,axis=0),axis=1).max()*60,2)
table={}
for key in tracks:
    if not key.endswith('_drum'):continue
    a,i=calc(key[:-5]);b,j=calc(key)
    result={}
    for bone in ['middle_01_l','lowerarm_l']:
        def local(x):
            return (np.linalg.inv(x['WPN_root'])@x[bone])[:,:3,3]
        u,v=local(a)[frames-i],local(b)
        v=np.stack([np.interp(133+(frames-84)*82/60-j,np.arange(len(v)),r) for r in v.T],axis=-1)
        result[bone]={'original':peak(v),'97_to_100':peak(u+ramp(97,100)*(v-u)),
                      '94_to_96':peak(u+ramp(94,96)*(v-u))}
    table[key]=result
out=Path(sys.argv[2])/'transition.json'
out.write_text(json.dumps(table,indent=2),'utf8')
print('candidate count',len(table))
for key in ['A_QBZ191_MW19_reload_empty_drum','A_M16_OT_base_reload_empty_drum']: print(key,table[key])
