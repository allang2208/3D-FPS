"""Separate grip-to-host contact at the fastening surface from the test of tactical attachments vs grips."""
import sys,json,numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
def bvh(p,t):return BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
out,w,base=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
summary={}
for i,b in enumerate(labels):
    r=source(base,i,1);v,t=raw(r/'receiver.bin')
    v,t=clip(v,t,[-90,-401,-102],[90,-196,65]);H=bvh(v,t)
    rows={}
    for f in r.glob('*.bin'):
        if f.name=='receiver.bin':continue
        p,tri=raw(f);P=bvh(p,tri);q=P.overlap(H)
        lo,hi=-.05,16.
        for _ in range(15):
            mid=(lo+hi)*.5
            if H.overlap(bvh(p-[0,0,mid],tri)):lo=mid
            else:hi=mid
        levels=[]
        if q:
            a=tri[[j for j,k in q]];d=t[[k for j,k in q]]
            low=np.maximum(p[a][:,:,2].min(axis=1),v[d][:,:,2].min(axis=1))
            high=np.minimum(p[a][:,:,2].max(axis=1),v[d][:,:,2].max(axis=1))
            levels=[round(float(low.min()),3),round(float(high.max()),3)]
        rows[f.stem]=dict(pairs=len(q),grip_top_z=round(float(p[:,2].max()),3),overlap_z=levels,down_to_separate_mm=round(max(0.,hi),4))
        print(b,f.stem,rows[f.stem],flush=True)
    summary[b]=rows
(out/'grip_interfaces.json').write_text(json.dumps(summary,indent=2))
