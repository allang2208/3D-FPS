"""Write the hand-relative transforms used while the outgoing S12K magazine owns its socket."""
import json
import numpy as np
from fit import W, chain, R, inv, in_frame

mounts={}
for k in ('reload','reload_empty','reload_ext','reload_empty_ext','reload_empty_drum'):
    f=45 if k.endswith('drum') else 47 if 'empty' in k else 55
    with np.load(W/'Tracks'/(k+'.npz')) as data:
        pose=np.concatenate([data[x] for x in ('pos','rot','scl')],-1).astype(float)
    p,r,_,_=chain(pose)
    h='hand_l'
    m='WPN_SOCKET_Magazine'
    rot=R.from_matrix(inv(r[h][f])@r[m][f]).as_quat()
    t=in_frame(p,r,m,h)[f]/100.
    mounts[k]=dict(q=rot.tolist(),p=t.tolist(),frame=f,scale=.01)
(W/'magmounts.json').write_text(json.dumps(mounts,indent=1),'utf8')
