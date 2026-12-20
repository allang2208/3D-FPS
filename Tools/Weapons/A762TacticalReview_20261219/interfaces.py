"""Grip to handguard checks at the existing and nearest detached positions."""
import sys,json,numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
out,w,base=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
def bvh(p,t):return BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
report={}
for i,label in enumerate(labels):
    d=source(base,i,1);V,F=raw(d/'receiver.bin')
    V,F=clip(V,F,[-95,-475,-100],[105,-145,150]);host=bvh(V,F);report[label]={}
    for item in sorted(d.glob('*.bin')):
        if item.stem=='receiver':continue
        p,t=raw(item)
        pairs=bvh(p,t).overlap(host)
        def hit(dx):return bvh(p-[0,0,dx],t).overlap(host)
        # Start at installed height. Move down if inside or up if floating.
        a,b=0.,0.
        if pairs:
            while b<25 and hit(b):a=b;b+=.5
        else:
            while a>-20 and not hit(a):b=a;a-=.5
        if hit(b) or not hit(a):raise ValueError('Cannot bracket crown')
        for _ in range(17):
            c=(a+b)/2
            if hit(c):a=c
            else:b=c
        r=dict(pairs=len(pairs),down_mm=round(b,5),residual_after_0p01mm=len(hit(.01)),zmax=round(p[:,2].max(),4))
        if pairs:
            x,y=map(list,zip(*pairs))
            bottom=np.maximum(p[t[x]].min(1),V[F[y]].min(1)).min(0)
            top=np.minimum(p[t[x]].max(1),V[F[y]].max(1)).max(0)
            r['hit_bounds']=[bottom.round(3).tolist(),top.round(3).tolist()]
        report[label][item.stem]=r
        print(label,item.stem,r,flush=True)
(out/'grip_interfaces.json').write_text(json.dumps(report,indent=2))
