"""Triangle-level interior overlap on exported UV coordinates. Exclude shared edges and exact joins."""
import sys, json, numpy as np,shapely as sh
from pathlib import Path
dest,tmp=map(lambda a:Path(a).resolve(),sys.argv[1:3])
def pairs(uv):
    # A shared edge is allowed. SAT on both triangle sets narrows the exact intersection work.
    shapes=sh.polygons(uv)
    tree=sh.STRtree(shapes)
    ans=[]
    for j in range(0,len(uv),35000):
        l,r=tree.query(shapes[j:j+35000]);l+=j
        mask=l<r;l,r=l[mask],r[mask]
        for i in range(3):
            for u,v in [(0,1),(1,0)]:
                A=uv[(l,r)[u]]
                B=uv[(l,r)[v]]
                O=A[:,i];D=A[:,(i+1)%3]-O;ref=A[:,(i-1)%3]-O
                sign=np.sign(D[:,0]*ref[:,1]-D[:,1]*ref[:,0])
                P=B-O[:,None]
                mask=np.max((D[:,0,None]*P[:,:,1]-D[:,1,None]*P[:,:,0])*sign[:,None],axis=1)>1e-10
                l,r=l[mask],r[mask]
        ans.extend([[int(a),int(b),float(c)] for a,b,c in zip(l,r,sh.area(sh.intersection(shapes[l],shapes[r]))) if c>1e-8])
    return ans
out={}
for key in sys.argv[3:] or ['Guard','Receiver','Emitter']:
    a=np.load(tmp/(key+'.npz'))
    uv=a['uv'].astype('d')*4096
    p=pairs(uv)
    print(key,len(p),sum(c for l,r,c in p),sorted(p,key=lambda x:-x[-1])[:4],flush=True)
    out[key]={'pair_count':len(p),'intersection_sum_px2':sum(c for l,r,c in p),'pairs':p}
(tmp/'pairs.json').write_text(json.dumps(out))
