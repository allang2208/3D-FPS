"""Analytic UV charts for two continuous cosmetic mouldings. Keep the seams off the broad faces."""
from nest import *
from scipy.spatial import cKDTree
objects=json.loads((W/'shapes.json').read_text())
for atlas,obname,part,cache in [('B_Shell','10  Tail','Sculpted back roll','tail'),('D_Silk','12  Grip','Continuous grip','grip')]:
 d=dict(np.load(W/(atlas+'.npz')))
 j=str(list(d['names']).index(obname))
 t=d[j+'tri'];p=d[j+'xyz'];uv=d[j+'uv']
 vertex=np.array(next(row[3] for row in objects if row[1]==part))
 stats=json.loads((W/(cache+'_topology.json')).read_text())
 N,M=stats['N'],stats['M']
 dist,src=cKDTree(vertex).query(p)
 mask=(dist[t]<.000095).all(axis=1)
 group=t[mask]
 J=src[group];ii=J//N;kk=J%N
 edge=np.ptp(ii,axis=1)>0
 ff=group[edge]
 i=ii[edge];k=kk[edge]
 assert len(ff)==2*N*(M-1),(len(ff),2*N*(M-1))
 k[(np.ptp(k,axis=1)>2)[:,None]&(k==0)]=N
 strip=vertex.reshape((M,N,3))
 ds=np.linalg.norm(np.roll(strip,-1,axis=1)-strip,axis=2).mean(0)
 dt=np.linalg.norm(np.diff(strip,axis=0),axis=2).mean(1)
 s=np.r_[0,np.cumsum(ds)];v=np.r_[0,np.cumsum(dt)]
 # Separate the left and right sheets at the tangent line.
 for side in [0,1]:
  active=(k.min(1)>=N//2)==bool(side)
  u=np.stack([s[k[active]],v[i[active]]],axis=2)
  if np.median(area(u))<0:u[:,:,0]*=-1
  if np.any(area(u)<=0):raise ValueError('Unfold orientation')
  uv[ff[active]]=u*.001+4.+side
 for v0 in [0,M-1]:
  cap=group[~edge & (ii[:,0]==v0)]
  u=p[cap][:,:,:2].astype(float)
  if np.median(area(u))<0:u[:,:,0]*=-1
  uv[cap]=u*.001+8.+(v0>0)
 print(obname,M,N,len(ff),flush=True)
 np.savez(W/(atlas+'.npz'),**d)
