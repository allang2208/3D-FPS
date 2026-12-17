"""Chart-aware packing. Preserve concavities, fill voids internally with smaller charts."""
import os, json,sys,time
from pathlib import Path
import scipy.sparse as sp,numpy as np,cv2
from numba import njit
W=Path(__file__).resolve().parents[3]/'Work/ASH12RoseLine_20261215_R3'
def area(u):
 v=u[:,1]-u[:,0];w=u[:,2]-u[:,0]
 if u.shape[2]==3:return np.linalg.norm(np.cross(v,w),axis=1)*.5
 return (v[:,0]*w[:,1]-v[:,1]*w[:,0])*.5
@njit
def seek(occ,run,order,w,h):
 N=len(occ)
 for y in range(N-h+1):
  x=0
  while x<=N-w:
   good=True
   for t in order:
    yy=y+run[t,0];a=run[t,1];b=run[t,2]
    for j in range(x+b,x+a-1,-1):
     if occ[yy,j]:
      end=j+1
      while end<N and occ[yy,end]:end+=1
      x=end-a;good=False;break
    if not good:break
   if good:return x,y
 return -1,-1
@njit
def fill(t,w,h):
 mask=np.zeros((h,w),np.uint8)
 for k in range(len(t)):
  a,b,c=t[k]
  for y in range(max(0,int(min(a[1],b[1],c[1]))),min(h,1+int(max(a[1],b[1],c[1])))):
   x1=1.e8;x2=0.
   for j in range(3):
    p=t[k,j];q=t[k,(j+1)%3]
    if y<=p[1]<y+1:x1=min(x1,p[0]);x2=max(x2,p[0])
    if abs(p[1]-q[1])<1.e-10:continue
    for s in [y,y+1]:
     d=(s-p[1])/(q[1]-p[1])
     if 0<=d<=1:
      x=p[0]+d*(q[0]-p[0]);x1=min(x,x1);x2=max(x,x2)
   for x in range(max(0,int(x1)),min(w,int(x2)+1)):mask[y,x]=1
 return mask
def charts(path):
 f=np.load(path);out=[];pieces=[];start=0
 r=W/(path.stem+'_split.json');conflicts=json.loads(r.read_text()) if r.exists() and '--split' in sys.argv else []
 for j,name in enumerate(f['names']):
  u,ids,v,t=[f[str(j)+x] for x in ['uv','ids','xyz','tri']]
  u=u.astype(float)
  # test winding on exported per-loop primitives
  tex=area(u[t]);physical=area(v[t])
  gap=np.zeros(len(u))
  # Degenerate projection on narrow bevels: independent positive-winding
  # face charts using the local triangle frame.
  for k in np.flatnonzero(tex<=1.e-16):
   ix=t[k]
   if np.isin(ix,t).sum()!=3:raise ValueError(name)
   a,b,c=v[ix].astype(float)
   e=b-a;e/=max(np.linalg.norm(e),1e-18)
   x=np.dot(e,c-a);y=max(np.linalg.norm(np.cross(e,c-a)),1.e-5)
   u[ix]=[(0,0),(max(.00001,np.linalg.norm(b-a)),0),(x,y)]
   gap[ix]=len(t)+k+1
   tex[k]=area(u[ix][None,:,:])[0]
   physical[k]=max(physical[k],1.e-10)
  for left,right in conflicts:
   i1,i2=left-start,right-start
   if i1<0 or i1>=len(t) or i2<0 or i2>=len(t):continue
   chosen=i1 if physical[i1]<physical[i2] else i2
   gap[t[chosen]]=chosen+1
  start+=len(t)
  _,node=np.unique(np.column_stack([ids,u,gap]),axis=0,return_inverse=True);it=node.reshape(-1)[t]
  g=sp.coo_matrix((np.ones(it.size),(it.ravel(),np.roll(it,1,axis=1).ravel())),shape=(it.max()+1,)*2)
  nc,l=sp.csgraph.connected_components(g,directed=False)
  chart=l[it[:,0]]
  order=np.argsort(chart);targets=np.zeros_like(u);out.append(targets)
  for ix in np.split(order,np.flatnonzero(np.diff(chart[order]))+1):
   vi,tri=np.unique(t[ix].ravel(),return_inverse=True);tri=tri.reshape((-1,3))
   a=u[vi]; size=physical[ix].sum()
   if size<=0 or tex[ix].sum()<=0:raise Exception((name,ix))
   a=(a-a.min(0))*np.sqrt(size/tex[ix].sum())
   # material priority for small, first-person surfaces
   fac=.72 if name.startswith('16') else 1.38 if name.startswith(('07','13','15')) else 1.18 if name.startswith(('12','06','11 ')) else .84 if name.startswith('03') else 1.
   if path.stem.startswith('C_') and max(np.ptp(a,axis=0))>110:
    fill_ratio=size/max(np.prod(np.ptp(a,axis=0)),.001)
    if fill_ratio<.155:fac*=.48
    elif fill_ratio<.45:fac*=.78
   a*=fac
   if np.ptp(a[:,1])>np.ptp(a[:,0]):a=np.column_stack([a[:,1],-a[:,0]])
   a-=a.min(0);w,h=a.max(0)
   pieces.append((a,tri,j,vi,size*fac*fac,w,h))
 print(path.name,len(pieces),'charts',flush=True)
 return pieces,out
def nest(path):
 pieces,out=charts(path);N=(2432 if path.stem[0]=='C' else (2660 if path.stem[0]=='D' else 2048));pad=1
 pieces.sort(key=lambda p:-(p[5]**.566*p[6]**.434) if path.stem[0]=='C' else -(p[5]**.72*p[6]**.28))
 area3d=sum(p[4] for p in pieces);l=sum(np.sqrt(p[4]/(p[5]*p[6]))*(p[5]+p[6]) for p in pieces)
 maxscale=min((N-5)/pieces[0][5],N/np.sqrt(area3d))
 maxscale=min(maxscale,(N-5)/max(p[5] for p in pieces))
 def fit(scale):
  occ=np.zeros((N,N),np.uint8);tot=0.;coords=[]
  for k,(uv,t,j,vi,ar,w,h) in enumerate(pieces):
   a=uv*scale+pad+.01
   bw,bh=np.ceil(np.array([w,h])*scale+.02).astype(int)+pad*2
   if bw>N or bh>N:return 0,tot,k
   mask=fill(a[t],bw,bh)
   mask=cv2.dilate(mask,np.ones((3,3),np.uint8))
   def pos(m):
    yy,xx=np.where(np.diff(m,axis=1,prepend=0,append=0)!=0)
    runs=np.column_stack([yy[::2],xx[::2],xx[1::2]-1]).astype(np.int32)
    if len(runs)==0:return (-1,-1)
    q=np.argsort(runs[:,1]-runs[:,2])
    if len(q)>5:q=np.r_[q[0],len(runs)-1,0,len(runs)//2,q[1:]]
    return seek(occ,runs,q,m.shape[1],m.shape[0])
   x,y=pos(mask)
   if x<0 or (y+bh>N*.79 and bh<bw*.65):
    xx,yy=pos(np.rot90(mask))
    if xx>=0 and (x<0 or yy+bw<y+bh):
     x,y=xx,yy;mask=np.rot90(mask);a=np.column_stack([a[:,1],bw-a[:,0]]);bw,bh=bh,bw
   if x<0:return 0,tot,k
   occ[y:y+bh,x:x+bw]|=mask
   tot+=ar*scale**2/N**2;coords.append((a+[x,y])/N)
  for p,z in zip(pieces,coords):out[p[2]][p[3]]=z
  return 1,tot,occ.mean()
 lo=0;hi=maxscale*1.002;scale=min(maxscale,(-3*l+np.sqrt(9*l*l+4*area3d*N*N*.895))/(2*area3d))
 best=0
 for i in range(10):
  ok,rat,used=fit(scale);print(path.stem,i,round(rat,4),ok,round(used,4),flush=True)
  if ok:
   lo=max(lo,scale);best=rat
   np.savez(W/(path.stem+'_UV.npz'),**{str(j):a.astype(np.float32) for j,a in enumerate(out)})
  else:hi=scale
  if lo>0 and hi<lo*1.005:break
  scale=(lo+hi)*.5 if lo else scale*(min(.95,np.sqrt(max(.15,rat)/(.99*area3d*scale**2/N**2))*.965))
 if not best:raise RuntimeError(path)
 (W/(path.stem+'_packing.json')).write_text(json.dumps({'tri_area':best,'chart_count':len(pieces),'texels_per_frame_unit':lo*4096/N}))
if __name__=='__main__':
 for k in [a for a in sys.argv[1:] if len(a)==1] or ['A','B','C','D']:
  nest(next(W.glob(k+'_*.npz')) if False else next(p for p in W.glob(k+'_*.npz') if '_UV' not in p.stem))
