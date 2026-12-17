"""Compare evaluated UE skin and the moving relief for every pose in the sampled window."""
import numpy as np,bpy,sys,struct,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
work=Path(__file__).resolve().parents[3]/'Work/ASH12RoseLine_Hex_20261216'
p=Path('F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/Hex_20261216/Preview/Work/ASH12RoseLine_Hex_20261216')
raw=json.loads((p/'Gallery/contact.json').read_text())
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
out=[]
for key,frame in raw['frames'].items():
 t=int(key)/2
 d=read(p/'Samples'/('%04d.bin'%int(key)))
 h,f=d[18][0]
 pointer=tree(h,f)
 scores={1:999,2:999,3:999,4:999}
 touches=[]
 for slot in (7,8):
  for a,tri in d[slot]:
   ix=a['k']>0
   if not np.any(ix):continue
   valid=tri[ix[tri].all(axis=1)]
   if len(valid):
    hits=pointer.overlap(tree(a,valid))
    touches.extend([int(a['k'][valid[j,0]]) for i,j in hits])
   for k in scores:
    v=a['p'][a['k']==k]
    if len(v):scores[k]=min(scores[k],min(pointer.find_nearest(Vector(u))[3] for u in v))
 row=dict(frame=t,center=np.mean(h['p'],axis=0).tolist(),skinned=int(np.sum(h['k']==9)),count=len(h),hand=frame['hand_r'],
   anchor=frame['WPN_ChargingHandle'],gaps={name:round(scores[k],5) for k,name in enumerate(['','index','thumb','middle','palm']) if k},contacts=len(touches),groups=sorted(set(touches)))
 out.append(row)
 if t in [127,139,140,141,146,153,154,155,156,157,159,162,165,170,173] or touches:
  print(t,row['gaps'],len(touches),row['groups'],np.round(row['center'],3))
period=[r for r in out if 140.5<=r['frame']<=153]
def dif(field):
 return np.array([np.array(r[field])-np.array(r['center']) for r in period])
report={'sample_count':len(out),'all_rigid':all(r['skinned']==r['count'] for r in out),'intersections':sum(r['contacts']>0 for r in out),
 'grasp_frames':[140.5,153],'wrist_relative_spread':np.ptp(dif('hand'),axis=0).tolist(),'travel':np.ptp([r['center'] for r in period],axis=0).tolist(),'max_index_gap':max(r['gaps']['index'] for r in period),'max_thumb_gap':max(r['gaps']['thumb'] for r in period)}
print(report)
(work/'Records/UE_skin.json').write_text(json.dumps(dict(summary=report,samples=out),indent=1))
