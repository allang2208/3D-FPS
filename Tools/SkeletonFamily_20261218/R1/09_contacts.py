from pathlib import Path
import bpy,sys,json,numpy as np
from mathutils.bvhtree import BVHTree
t=Path(__file__).resolve().parent;w=t.parents[2]/'Work'/t.parent.name/t.name
stage=sys.argv[-1]
stats=json.loads((w/(stage+'_contact.json')).read_text())
for k,row in stats.items():
 a=np.load(w/(stage+'_geo')/(k+'.npz'))
 v=a['v'];f=a['f'];p=a['p'];s=a['t']
 def bvh(q,g):
  return BVHTree.FromPolygons(q.tolist(),g.tolist(),all_triangles=True,epsilon=.000001)
 # Outside the intentionally concealed fitting, no surface crossings should remain.
 A=bvh(v,f);B=bvh(p,s);pairs=A.overlap(B)
 if pairs:
  pts=p[s[np.unique(np.array(pairs)[:,1])].ravel()]
  a0=pts[:,0].min();a1=pts[:,0].max()
  row.update(crossings=len(pairs),interval=[float(a0),float(a1)])
 else:
  tries=p[p[:,0]<p[:,0].min()+2.5]
  best=min(A.find_nearest(tuple(pt))[3] for pt in tries)
  row.update(crossings=0,gap=best)
 print(k,len(pairs),row.get('interval',row.get('gap')),flush=True)
(w/(stage+'_bvh.json')).write_text(json.dumps(stats,indent=2))
