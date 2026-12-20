"""Estimate joint-to-new-hardware clearance without altering or playing animations."""
import sys,json
import numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
src,w,batch,base=map(Path,sys.argv[sys.argv.index('--')+1:][:4])
def tree(name):
    g=np.load(w/(name+'.npz'))
    return BVHTree.FromPolygons(g['p'].tolist(),g['f'].tolist(),all_triangles=True)
def original(key):
    with (batch/'Inputs'/(key+'.bin')).open('rb') as h:
        n,t=np.fromfile(h,'<i4',2)
        a=np.fromfile(h,'<f4',n*3).reshape(-1,3)
        b=np.fromfile(h,'<i4',t).reshape(-1,3)
    return BVHTree.FromPolygons(a.tolist(),b.tolist(),all_triangles=True)
def gap(T,bones):
    near=min((T.find_nearest(p)[3],n) for n,p in bones.items())
    return dict(mm=round(near[0],3),joint=near[1])
samples=json.loads((w/'hand_joints.json').read_text());results={}
for label in ['factory','em','amethyst']:
    tracks={d:tree(label+'_'+d) for d in json.loads((batch/'fit.json').read_text())[label]['devices']}
    if label!='amethyst':tracks['rail']=tree(label+'_rail')
    results[label]={}
    for key,bones in samples.items():
        r={k:gap(T,bones) for k,T in tracks.items()}
        r['clamp']=gap(tree(key+'_seat'),bones)
        j=r['clamp']['joint']
        r['old_grip_at_joint']=gap(original(key),{j:bones[j]})
        r['new_grip_at_joint']=gap(tree(key+'_result'),{j:bones[j]})
        results[label][key]=r
        if label=='factory':print(key,j,'old',r['old_grip_at_joint']['mm'],'current',r['new_grip_at_joint']['mm'],'clamp',r['clamp']['mm'])
(batch/'hand_joints.json').write_text(json.dumps(results,indent=2))
