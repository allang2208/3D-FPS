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
 if not ob.get('atlas') or ob.name.startswith(('01','02','09','15a')):continue
 me=ob.data;me.calc_loop_triangles()
 verts=np.empty(len(me.vertices)*3,np.float32)
 faces=np.empty(len(me.loop_triangles)*3,np.int32)
 me.vertices.foreach_get('co',verts);me.loop_triangles.foreach_get('vertices',faces)
 coords=verts.reshape(-1,3)*[100.,-100.,100.]
 geo[ob.name]=(BVHTree.FromPolygons(coords,faces.reshape(-1,3),all_triangles=True),coords.min(0),coords.max(0))
m=np.load(work/'mag.npz')
mag=BVHTree.FromPolygons(m['v'],m['f'],all_triangles=True)
rows={}
for key in list(raw['frames'])+[str(500+i) for i in range(5)]:
 d=read(p/'Samples'/('%04d.bin'%int(key)));hits={}
 for k in (7,8):
  for a,tr in d[k]:
   mask=(a['k']>=1)&(a['k']<=6);valid=tr[mask[tr].all(1)]
   if not len(valid):continue
   hand=tree(a,valid)
   ptr,ptrTri=d[18][0]
   if 244<=int(key)<=350:
    ov=tree(ptr,ptrTri).overlap(hand)
    if ov:hits['15a  Shuttle']=[len(ov)]
   pose=raw['frames'][key] if int(key)<500 else raw['idle'][str(int(key)-500)]
   frame=np.asarray(pose['WPN_SOCKET_Magazine'])
   local=(a['p']-frame[0])@frame[1:].T
   if local[mask,0].min()<2. and local[mask,0].max()>-2.:
    ov=mag.overlap(BVHTree.FromPolygons(local,valid,all_triangles=True))
    if ov:
     hits['mag']=[len(ov),list(map(int,np.unique(a['k'][valid[[j for i,j in ov]]])))]
   fingers={}
   for x in (1,2,3,5,6):
    ix=a['k']==x
    faces=valid[ix[valid].all(1)]
    if not len(faces):continue
    shape=tree(a[ix],(np.cumsum(ix)-1)[faces])
    for y,other in fingers.items():
     crossed=other.overlap(shape)
     if crossed:hits['self%d%d'%(y,x)]=[len(crossed)]
    fingers[x]=shape
   v=a['p'][mask];mi=v.min(0);ma=v.max(0)
   for name,(mesh,l,h) in geo.items():
    if (mi>h).any() or (ma<l).any():continue
    ov=mesh.overlap(hand)
    if ov:
     slots=np.array([a['k'][valid[f[1],0]] for f in ov])
     hits[name]=[len(ov),list(map(int,np.unique(slots)))]
 if hits:rows[key]=hits
for kind in sorted({k for r in rows.values() for k in r}):
 f=[int(i)*.5 for i,r in rows.items() if kind in r]
 print(kind,len(f),f[:10],f[-5:])
(work/'Records/shell.json').write_text(json.dumps(rows,indent=2))
