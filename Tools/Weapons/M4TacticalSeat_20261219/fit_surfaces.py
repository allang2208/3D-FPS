"""Resolve very small face offsets by direct overlap of the posed mesh triangles, not bounds."""
import bpy,numpy as np,json,sys
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from pathlib import Path
base,work=[Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]]
src=base/'RedLaser_20261219/Game_R4/Rails'
def raw(p):
    with p.open('rb') as f:
        n,i=np.fromfile(f,'<i4',2)
        vertices=np.fromfile(f,'<f4',n*3).reshape(-1,3)
        faces=np.fromfile(f,'<u4',i).reshape(-1,3)
    return vertices,faces
def bvh(v,f):
    return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)
def nearest(tree,v):
    return min(tree.find_nearest(p)[3] for p in v.tolist())
def move(v,t):
    return v*[-1.,1.,-1.]+[t[0],-t[1],t[2]]
solution=json.loads((work/'solution.json').read_text())
for record in solution:
    b=record['source'];d=record['device'];shift=record['position'];folder=src/f'ue_m4a1__{b}_1'
    data=np.load(work/('Light1.npz' if d=='Light' else f'{d}_{b}_1.npz'))
    gun,tri=raw(folder/'receiver.bin')
    H=bvh(gun,tri)
    p=move(data['p'],shift);f=data['f']
    for step in range(21):
        mount=bvh(p,f);collisions=mount.overlap(H)
        if not collisions:break
        p[:,0]-=.025;shift[0]=round(shift[0]-.025,4)
    record['guard_intersections']=len(collisions)
    record['grip_intersections']={}
    record['sampled_grip_gap_mm']={}
    for g in sorted(folder.glob('*.bin')):
        if g.stem=='receiver':continue
        gv,gf=raw(g);gr=bvh(gv,gf)
        record['grip_intersections'][g.stem]=len(mount.overlap(gr))
        record['sampled_grip_gap_mm'][g.stem]=round(min(nearest(mount,gv),nearest(gr,p)),3)
    for step in range(1,41):
        inward=p+[step*.025,0,0]
        if bvh(inward,f).overlap(H):break
    record['bearing_clearance_bound_mm']=round(step*.025,4)
    print(record['name'],d,shift,len(collisions),round(step*.025,4),sum(record['grip_intersections'].values()),min(record['sampled_grip_gap_mm'].values()),flush=True)
(work/'rail-fit.json').write_text(json.dumps(solution,indent=2))
