"""Fit budget for original component vertices, triangle centres and edge midpoints."""
from pathlib import Path
import bpy, sys, numpy as np, json
from mathutils.bvhtree import BVHTree
from mathutils import Vector
root=Path(sys.argv[-1]);q=np.load(root/'survey.npz');v=q['v']
def points(f,edges):
    p=v[f];samples=[v[np.unique(f)],p.mean(axis=1)]
    if edges:
        a=np.sort(np.stack([f.ravel(),np.roll(f,1,1).ravel()],axis=1),axis=1)
        samples.append(v[np.unique(a,axis=0)].mean(axis=1))
    return np.concatenate(samples)
def distance(p,f):
    ids,ind=np.unique(f,return_inverse=True)
    tree=BVHTree.FromPolygons(v[ids].tolist(),ind.reshape(-1,3).tolist(),all_triangles=True)
    a=np.fromiter((tree.find_nearest(Vector(r))[3]for r in p),float)
    return (float(a.max()),float(np.percentile(a,99)),int(a.size))
entries=json.loads((root/'lineage.json').read_bytes())
offsets=[0]*4
grids=[q['grid'+str(l)]for l in range(4)]
for n,e in enumerate(entries):
    tracks=[]
    for i,k in enumerate([e['faces']]+[t['faces']for t in e['stages']]):
        tracks.append(grids[i][offsets[i]:offsets[i]+k]);offsets[i]+=k
    master=tracks[0];m=points(master,True)
    for i,f in enumerate(tracks[1:]):
        if len(f)==len(master):info=(0.,0.,0.)
        else:
            forward=distance(m,f)
            backward=distance(points(f,True),master)
            info=(max(forward[0],backward[0]),max(forward[1],backward[1]),forward[2]+backward[2])
        e['stages'][i]['deviation']=info
with (root/'surface.json').open('x')as out:json.dump(entries,out)
print('SURFACE SAMPLES',sum(sum(l['deviation'][2]for l in e['stages'])for e in entries))
