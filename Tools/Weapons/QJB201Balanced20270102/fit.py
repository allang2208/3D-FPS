"""Offline QJB201 grip reduction. Never writes to the game package."""
import numpy as np
from pathlib import Path
import sys,json,subprocess,hashlib
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from collections import Counter
HERE=Path(__file__).resolve().parent
def write(p,q):p.write_text(json.dumps(q,indent=2,ensure_ascii=False),encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def surface(v,t):
 a,b,c=v[t[:,0],:3],v[t[:,1],:3],v[t[:,2],:3]
 n=np.cross(b-a,c-a);size=np.linalg.norm(n,axis=1)
 return n/np.maximum(1e-14,size[:,None]),size*.5
def partition(v,t):
 p,key=np.unique(v[:,:3],axis=0,return_inverse=True);key=key.ravel();faces=key[t]
 assert np.all(faces!=np.roll(faces,1,axis=1))
 n,grp=connected_components(coo_matrix((np.ones(faces.size,dtype=np.int8),(faces.ravel(),np.roll(faces,1,axis=1).ravel())),shape=(len(p),)*2),directed=False)
 labels=grp[key];stats=Counter(labels[t[:,0]].tolist())
 lock=np.zeros(len(p),bool);normals=np.zeros_like(p)-np.inf;other=np.zeros_like(p)+np.inf
 np.maximum.at(normals,key,v[:,3:6]);np.minimum.at(other,key,v[:,3:6])
 sharp=np.max(normals-other,axis=1)>.25
 for j,num in stats.items():
  a=np.flatnonzero(grp==j)
  lock[a[np.argmin(p[a],axis=0)]]=1;lock[a[np.argmax(p[a],axis=0)]]=1
 # Preserve the entire shoulder (cut at -28 mm), not just an outer row.
 collar=p[:,2]>=-2.80001
 ring=(p[:,2]>.59999)|(np.abs(p[:,2]+2.8)<.00001)
 mask=np.zeros(len(p),bool);mask[key[(v[:,14]>1e-5)&(v[:,14]<.99999)]]=1
 locks=[(lock|collar|mask|sharp)[key], (lock|ring|sharp)[key],(lock|ring)[key],(lock|(p[:,2]>.59999))[key]]
 return labels,locks,stats
def create(master,dir,policy,feedback=None):
 src=np.load(master);v=src['attributes'];t=src['faces']
 assert dir.resolve()==dir.absolute() and not dir.exists()
 dir.mkdir(parents=True)
 labels,locks,stats=partition(v,t);print('shells',len(stats),'locks',list(map(np.count_nonzero,locks)),flush=True)
 if feedback is not None:
  force=np.load(feedback)
  pos,key=np.unique(v[:,:3],axis=0,return_inverse=True);key=key.ravel()
  hit=np.isin(key,key[force])
  region=key[t[hit[t].any(axis=1)]].ravel()
  locks[0]|=np.isin(key,region)
 for i,l in enumerate(locks):l.astype('u1').tofile(dir/f'lock{i}.bin')
 v.tofile(dir/'vertices.bin');t.tofile(dir/'source.bin');labels.astype('<i4').tofile(dir/'shells.bin')
 write(dir/'policy.json',policy)
 stabilize(v,t,labels,locks,stats,dir,policy)
 return v,t,labels,stats
# Geometric boundaries are tested after undoing UV/normal splits, not by corner index.
def topology(key,t):
 a=key[t].astype('int64')
 E=np.sort(np.stack([a,np.roll(a,1,axis=1)],axis=-1).reshape(-1,2),axis=1)
 packed=(E[:,0]<<32)+E[:,1]
 eid,first,count=np.unique(packed,return_index=True,return_counts=True)
 return eid[count!=2],E[first[count!=2]],count[count!=2]
def facekey(t,n):
 a=np.sort(t.astype(np.int64),axis=1)
 return ((a[:,0]*n)+a[:,1])*n+a[:,2]
def protected(v,t,locks):
 p,key=np.unique(v[:,:3],axis=0,return_inverse=True);key=key.ravel()
 original,edges,counts=topology(key,t)
 keep=np.zeros(len(p),bool);keep[edges.ravel()]=True
 normal,area=surface(v,t)
 # Keep pre-existing thin folds/hard normal junctions, without smoothing them away.
 angle=np.sum(normal*v[t,3:6].mean(axis=1),axis=1)
 keep[key[t[angle>-.30]].ravel()]=True
 locks[0]|=keep[key]
 hard=np.zeros(len(p),bool);hard[edges[counts>2].ravel()]=True
 locks[1]|=hard[key]
 return key,original,counts,facekey(t,len(v))
def candidate(v,t,labels,stats,root,policy):
 oldfaces=facekey(t,len(v))
 for tag,*_ in policy:
  path=root/(tag+'.tri')
  ids=np.fromfile(path,'<i4').reshape(-1,3)
  preserved=set(labels[ids[:,0]].tolist())
  restore=sorted(set(stats)-preserved)
  if restore:
   add=t[np.isin(labels[t[:,0]],restore)]
   ids=np.vstack((ids,add))
  assert np.all(labels[ids[:,0]]==labels[ids[:,1]]) and np.all(labels[ids[:,0]]==labels[ids[:,2]])
  ids.astype('<i4').tofile(path)
def stabilize(v,t,labels,locks,stats,root,policy):
 key,e,c,oldfaces=protected(v,t,locks)
 baseuv=np.ptp(v[t,6:8],axis=1).max(axis=1)
 badsrc=oldfaces[baseuv>.25]
 for i in range(1,16):
  for j,l in enumerate(locks):l.astype('u1').tofile(root/f'lock{j}.bin')
  subprocess.run(['node',HERE/'collapse.mjs',root],check=True,stdout=subprocess.DEVNULL)
  candidate(v,t,labels,stats,root,policy)
  first=np.fromfile(root/'lod0.tri','<i4').reshape(-1,3)
  normal,area=surface(v,first)
  reverse=np.sum(normal*v[first,3:6].mean(axis=1),axis=1)>-.1
  corner=v[first,6:8].astype('f8')
  a,b=corner[:,1]-corner[:,0],corner[:,2]-corner[:,0]
  det=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])
  # Densify stars where UE's safe-normal threshold would zero the tangent basis.
  disagree=reverse | (2*area < .000101) | (det<1.e-9) | (np.ptp(corner,axis=1).max(axis=1)>.25)
  bad=first[disagree];bad=bad[~np.isin(facekey(bad,len(v)),oldfaces)]
  post,bnd,cnt=topology(key,first)
  new=bnd[~np.isin(post,e)]
  lost=e[~np.isin(e,post)]
  orient=np.stack((first,np.roll(first,1,axis=1)),axis=2).reshape(-1,2)
  eid=orient[:,0].astype('int64')*len(v)+orient[:,1]
  repeats=np.unique(eid,return_counts=True)
  duplicate=orient[np.isin(eid,repeats[0][repeats[1]>1])]
  badvert=np.unique(np.concatenate([key[bad].ravel(),new.ravel(),key[duplicate].ravel(),lost>>32,lost&0xffffffff]))
  print('step',i,len(first),'strain',len(bad),'new boundary edges',len(new),'lost',len(lost),'lock',len(badvert),flush=True)
  if len(badvert)==0:break
  # Fall back locally. Protect the full source star of a problematic collapse.
  hit=np.isin(key,badvert);region=key[t[hit[t].any(axis=1)]].ravel()
  add=np.isin(key,region)
  if not np.any(add & ~locks[0]):
   # If the straight edge itself is already frozen, include its opposite one-ring.
   for depth in range(3):
    region=key[t[add[t].any(axis=1)]].ravel()
    add=np.isin(key,region)
    if np.any(add & ~locks[0]):break
   if not np.any(add & ~locks[0]):break
  locks[0]|=add
 assert not len(badvert) and len(first)<204000,'unresolved structural exception'
 assert len(np.unique(np.sort(first,axis=1),axis=0))==len(first)
 # The same source triangles, with the same UV4 ramps and normals.
 mount=lambda tri:np.sort(facekey(tri[v[tri,2].max(1)>-2.79999],len(v)))
 assert np.array_equal(mount(first),mount(t))
 assert (v[first,:3].max(axis=(0,1))==v[:,:3].max(0)).all()and (v[first,:3].min(axis=(0,1))==v[:,:3].min(0)).all()
 write(root/'features.json',dict(newBoundaries=len(new),lostBoundaries=len(lost),newSuspectFaces=len(bad),shells=len(stats),locked=int(locks[0].sum())))
# Only the near field is authored here. Distance meshes use UE's split-aware reducer.
policy=[['lod0',.16,.014,.018,.055,'lock0.bin','mount']]
def export(v,root,dest):
 t=np.fromfile(root/'lod0.tri','<i4').reshape(-1,3)
 used,remap=np.unique(t.ravel(),return_inverse=True)
 verts=v[used];faces=remap.reshape(-1,3).astype('<i4')
 assert len(np.unique(faces,axis=0))==len(faces)
 with dest.open('xb')as fd:np.savez_compressed(fd,attributes=verts,faces=faces)
 print(dest,len(t),len(verts),sha(dest),flush=True)
if __name__=='__main__':
 master=Path(sys.argv[1]);root=Path(sys.argv[2]).absolute()
 v,t,labels,stats=create(master,root,policy,Path(sys.argv[3])if len(sys.argv)>3 else None)
 export(v,root,root/'model.npz')
