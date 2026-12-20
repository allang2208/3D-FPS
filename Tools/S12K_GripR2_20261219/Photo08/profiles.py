import bpy as b,bmesh,os,numpy as np,math,sys,random,json
from pathlib import Path
from math import pi,tau,cos,sin,sqrt,atan2,exp
from mathutils import Vector,Matrix,Quaternion
Z=Path(__file__).resolve().parent.parent
P=Z.parents[1];O=P/'Work'/Z.name;G=O/'Game07';W=O/'Photo08'
base=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=base/'SourceAssets/Weapons'/Z.name;dest=A/'Photo08';rev=base.parent/'ArtReviews'/Z.name/'Photo08'
b.ops.wm.open_mainfile(filepath=str(A/'Photo07/S12K_Photo07.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;sc.frame_set(1)
old=b.data.objects['Saiga12K_SurfaceRebuilt']
def islands(bm):
 seen=set()
 for v in bm.verts:
  if v in seen:continue
  bag=[v];seen.add(v)
  for w in bag:
   for e in w.link_edges:
    t=e.other_vert(w)
    if t not in seen:seen.add(t);bag.append(t)
  xyz=np.array([v.co[:] for v in bag])
  yield bag,xyz.min(0),xyz.max(0),{f.material_index for v in bag for f in v.link_faces}

bm=bmesh.new();bm.from_mesh(old.data)
for i,(bag,lo,hi,ids)in enumerate(islands(bm)):
 if i not in [2,41,42,44,50]:continue
 v=np.array([v.co[:]for v in bag]);print(i)
 if i==2:print(np.unique(v[:,1:].round(1),axis=0)[::4].round(2));continue
 from mathutils.bvhtree import BVHTree
 faces={f for v in bag for f in v.link_faces};vs=list(bag);ix={v:k for k,v in enumerate(vs)};tree=BVHTree.FromPolygons(v,[[ix[t]for t in f.verts]for f in faces])
 for a in {41:[-15,-10,-5,0,6,7.1],42:[-19,-20,-22,-24,-26,-30,-35,-38,-40,-41],44:[0,-.6,-1.3,-1.8,-2,-3,-4,-5,-6,-7,-8,-8.8,-9.1],50:[8.1,9,11,14,17,19,22,24,27,28,29]}[i]:
  z=i==44
  def hit(a,bv,s):
   pt=(.08,a,10*s) if not z else (.08,20*s,a)
   u=(0,0,-s) if not z else (0,-s,0)
   if bv==2:
    p=tree.ray_cast(pt,u)[0];return round(p[2-int(z)],3) if p else None
   p=tree.ray_cast((10,bv,a) if z else (10,a,bv),(-1,0,0))[0]
   return round(p.x-.08,3)if p else None
  l,h=[hit(a,2,s)for s in [-1,1]]
  if h is not None and l is not None:print(a,l,h,[hit(a,bv,1) for bv in np.linspace(l+.1,h-.1,9)])
bm.free()
