"""Sample the geometry visible in the requested offline review, including slow-motion subframes."""
import sys,json
from pathlib import Path
import numpy as np
from mathutils.bvhtree import BVHTree as BV
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths715 import *
d=job/'Film'
a=np.load(d/'hands.npz')
tri=a['vi'][a['tri']]
T=[tri[a['side'][tri[:,0]]==i] for i in (0,1)]
sets=[[set(t)for t in ts] for ts in T]
raw=np.load(d/'metal.npz')
parts=[(int(k.split('_')[0]),raw[k][:,:3]) for k in raw.files]
def bvh(p,t):return BV.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
def selfhits(tree,s):
    return sum(1 for i,j in tree.overlap(tree) if i<j and not s[i].intersection(s[j]))
rows={}
for clip in json.loads((assets/'Timeline.json').read_text())['clips']:
    name=clip['key'];x=dict(np.load(d/(name+'.npz')))
    ids=set(np.linspace(0,len(x['frames'])-1,5).astype(int).tolist())
    if 'charge' in name:ids.update(range(16))
    if name=='draw_first':ids.update((29,33,54,62,73,77,79,83,85))
    if 'melee' in name:ids.update((11,16,18,23))
    r=[]
    for j in sorted(ids):
        p=x['p'][j];m=x['m'][j]
        h=[bvh(p,t) for t in T]
        g=np.concatenate([q@m[i,:3,:3].T+m[i,:3,3]for i,q in parts])
        gun=bvh(g,np.arange(len(g)).reshape(-1,3))
        counts=[len(h[0].overlap(h[1])),selfhits(h[0],sets[0]),selfhits(h[1],sets[1]),len(h[0].overlap(gun)),len(h[1].overlap(gun))]
        r.append([int(x['frames'][j])]+counts)
    rows[name]=r
    print(name,len(r),np.max(np.array(r)[:,1:],axis=0),flush=True)
(d/'contact_samples.json').write_text(json.dumps(dict(columns=['frame','right_left','right_self','left_self','right_715','left_715'],samples=rows)))
