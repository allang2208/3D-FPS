"""Compare evaluated UE skin and the moving relief for every pose in the sampled window."""
import numpy as np,bpy,sys,struct,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
work=Path(__file__).resolve().parents[3]/'Work/ASH12RoseLine_Contact_20261216'
p=Path('F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/Hex_20261216/Preview/Work/ASH12RoseLine_Contact_20261216')
raw=json.loads((p/'Gallery/new.json').read_text())
def read(f):
 blob=f.read_bytes();i=0;parts={}
 while i<len(blob):
  slot,N,M=struct.unpack_from('<iii',blob,i);i+=12
  a=np.frombuffer(blob,dtype=np.dtype([('p','<f4',3),('k','<i4')]),count=N,offset=i)
  i+=16*N
  tri=np.frombuffer(blob,dtype='<i4',count=M,offset=i).reshape(-1,3);i+=4*M
  parts.setdefault(slot,[]).append((a,tri))
 return parts
def tree(a,tri):return BVHTree.FromPolygons(a['p'],tri,all_triangles=True)

source=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12RoseLine_20261215/Hex_20261216/ASH12_RoseLine_Hex.blend')
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
geo={}
for ob in bpy.context.scene.objects:
 if not ob.get('atlas') or not ob.name.startswith(('04 ','05 ','15 ')):continue
 me=ob.data;me.calc_loop_triangles()
 verts=np.empty(len(me.vertices)*3,np.float32)
 faces=np.empty(len(me.loop_triangles)*3,np.int32)
 me.vertices.foreach_get('co',verts);me.loop_triangles.foreach_get('vertices',faces)
 coords=verts.reshape(-1,3)*[100.,-100.,100.]
 geo[ob.name]=(BVHTree.FromPolygons(coords,faces.reshape(-1,3),all_triangles=True),coords.min(0),coords.max(0))
from time import time
for i in (276,280,290,296,302,308,311):
 d=read(p/'Samples'/('%04d.bin'%i));key=str(i)
 ptr,t=d[18][0];slider=tree(ptr,t)
 for a,tr in d[8]:
  mask=(a['k']>=1)&(a['k']<=6);valid=tr[mask[tr].all(1)]
  if not len(valid):continue
  lab=a['k'][valid[:,0]]
  v=a['p'];search=v[mask];ref=np.cumsum(mask)-1;ti=ref[valid]
  print(i/2.,'axis')
  for label,b in [('dynamic',slider)]+[(name,mesh) for name,(mesh,l,h) in geo.items()]:
   ov=b.overlap(tree(a,valid))
   if not ov:continue
   pt=[j for k,j in ov];print(label,len(pt),np.unique(lab[pt]),v[valid[pt]].mean((0,1)).round(2))
  for dv in ([0,1,0],[0,1,.5],[.4,1,.1],[-.25,1,.4],[.5,.45,-.22],[0,0,1]):
   stops=[]
   for dist in [.25,.5,.75,1,1.25,1.5,1.75,2.,2.5,3.]:
    cand=BVHTree.FromPolygons(search+np.array(dv)*dist,ti,all_triangles=True)
    if not any(m.overlap(cand) for m in [slider]+[g for g,_,__ in geo.values()]):break
   print(dv,dist,end='  ')
  print()
