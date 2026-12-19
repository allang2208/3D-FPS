from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from pairs6 import *
me=np.load(out/'lever.npz')
flags={}
for n,source in [('last','DE50X_Last_R9_20261217'),('fire','DE50X_Last_R9_20261217'),('inspect','DE50X_Index_R10_20261217'),('reload','DE50X_Last_R9_20261217'),('equip','DE50X_Last_R9_20261217'),('idle','DE50X_Set_R7_20261217')]:
    local=out if n=='equip' else out.parent/source
    data=np.load(local/(n+'.npz') if n!='idle' else local/n/'motion.npz')
    m=data['m'];p=np.load(local/n/'evaluated.npy','r')
    signal=me['last'] if n=='last' else np.zeros(len(m))
    hit=[];verts=me['flat'];delta=me['delta'];ff=me['faces']
    # The catch pivot stays in body space. Restrict the broad phase to triangles meeting its box.
    for i in range(len(p)):
        pts=verts+delta*signal[i]
        q=(p[i]-m[i,0,:3,3])@m[i,0,:3,:3]
        lo=pts.min(0);hi=pts.max(0)
        near=(((q>lo-.84)&(q<hi+.84)).all(1))
        if not np.any(near):continue
        tri=faces[near[faces].any(1)]
        ids,sel=np.unique(tri,return_inverse=True)
        pairs=mk(q[ids],sel.reshape(-1,3)).overlap(mk(pts,ff))
        if pairs:hit.append([i,len(pairs)])
    flags[n]=dict(count=len(p),hits=hit)
    print('lever',n,len(p),len(hit),hit[:3],flush=True)
(out/'Project/LeverCheck.json').write_text(json.dumps(flags,indent=2))
