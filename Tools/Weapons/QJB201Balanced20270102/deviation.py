import sys, json
import numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
work=Path(sys.argv[-1])
v=np.fromfile(work/'vertices.bin','<f4').reshape(-1,16)
labels=np.fromfile(work/'shells.bin','<i4')
src=np.fromfile(work/'source.bin','<i4').reshape(-1,3)
def pack(t):
 maps={}
 ids=labels[t[:,0]]
 for idx in np.unique(ids):
  group=np.flatnonzero(ids==idx)
  ix=t[group];used,tr=np.unique(ix.ravel(),return_inverse=True)
  co=v[used,:3].copy()
  faces=tr.reshape(-1,3)
  tree=BVHTree.FromPolygons(co.tolist(),faces.tolist(),all_triangles=True)
  maps[int(idx)]=(used,group,tree)
 return maps
anchors=set()
def error(source,target,a,b):
 all_errors=[];flips=[];misses=set()
 for key,(used,group,tree)in a.items():
  if key not in b:
   misses.add(key);continue
  u,g,t=b[key];nearest=t.find_nearest
  pts=v[used,:3];ids=source[group];raw=v[ids,:3];cc=raw.mean(axis=1)
  known=np.isin(used,u,assume_unique=True)
  unchanged=np.zeros(len(v),bool)if len(group)>100 else None
  normal=np.cross(raw[:,1]-raw[:,0],raw[:,2]-raw[:,0])
  normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-16)
  err=np.zeros(len(group)+len(used),dtype=np.float32)
  for j,p in zip(np.where(~known)[0],pts[~known].tolist()):
   near=nearest(p)
   if near[0]is not None:
    err[len(group)+j]=near[3]
    if near[3]>.010:anchors.add(int(used[j]))
  for j,p in enumerate(cc.tolist()):
   hit=nearest(p)
   if hit[0]is None:continue
   err[j]=hit[3]
   if hit[3]>.010 or (hit[1].dot(normal[j])<0.05 and hit[3]>.00012):
    anchors.update(map(int,ids[j]))
   if (hit[1].dot(normal[j])<-.5 and hit[3]>.0002):
    flips.append(int(group[j]))
  all_errors.append(err)
 z=np.concatenate(all_errors)
 return dict(n=len(z),mm=(np.percentile(z,[95,99,99.9,100])*10).round(5).tolist(),missing=sorted(misses),opposite=len(flips))
a=pack(src)
rows={}
for path in sorted(work.glob('lod0.tri')):
 t=np.fromfile(path,'<i4').reshape(-1,3)
 b=pack(t)
 row={'forward':error(src,t,a,b),'back':error(t,src,b,a)}
 rows[path.stem]=row
 print('FITTING',path.stem,row,flush=True)
(work/'dist.json').write_text(json.dumps(rows))

prev=work/'previous.npy'
if prev.exists():anchors.update(map(int,np.load(prev)))
np.save(work/'protect.npy',np.array(sorted(anchors),dtype='<i4'))
print('anchors',len(anchors),flush=True)
