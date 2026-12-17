"""Compare evaluated UE skin and the moving relief for every pose in the sampled window."""
import numpy as np,bpy,sys,struct,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
work=Path(__file__).resolve().parents[3]/'Work/ASH12RoseLine_Slim_20261217'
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

source=work/'Package/ASH12_RoseLine_Slim.blend'
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
geo={}
for ob in bpy.context.scene.objects:
 if not ob.get('atlas') or ob.name.split()[0] not in ('05','06','07','10','11','16'):continue
 me=ob.data;me.calc_loop_triangles()
 verts=np.empty(len(me.vertices)*3,np.float32)
 faces=np.empty(len(me.loop_triangles)*3,np.int32)
 me.vertices.foreach_get('co',verts);me.loop_triangles.foreach_get('vertices',faces)
 coords=verts.reshape(-1,3)*[100.,-100.,100.]
 geo[ob.name]=(BVHTree.FromPolygons(coords,faces.reshape(-1,3),all_triangles=True),coords.min(0),coords.max(0))
# The previous V7 arm skin and the animation frame remain unchanged.
keys=list(raw['frames'])+[str(500+i) for i in range(5)]
hits={}
for key in keys:
 d=read(p/'Samples'/('%04d.bin'%int(key)))
 for slot in (7,8):
  for a,tr in d[slot]:
   mask=(a['k']>=1)&(a['k']<=6)
   if not mask.any():continue
   valid=tr[mask[tr].all(1)]
   v=a['p'][mask];mi=v.min(0);ma=v.max(0)
   hand=None
   for name,(mesh,lo,hi) in geo.items():
    if (ma<lo).any() or (mi>hi).any():continue
    if hand is None:hand=tree(a,valid)
    ov=mesh.overlap(hand)
    if ov:hits.setdefault(key,{})[name]=len(ov)
info=dict(pose_source='UE V7 LOD0',poses=len(keys),revised_surfaces=list(geo),overlap=hits)
(work/'Records/hand_clearance.json').write_text(json.dumps(info,indent=2))
print('Samples',len(keys),'surfaces',len(geo),'contacts',len(hits),list(hits)[:7])
