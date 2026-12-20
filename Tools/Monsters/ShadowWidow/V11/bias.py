"""Fit the two sleeve roots to the real release poses with skin clearance and distortion energy."""
from pathlib import Path
import os,numpy as np
from scipy.spatial import cKDTree
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation
from scipy.optimize import minimize
from concurrent.futures import ProcessPoolExecutor
r=Path(os.environ['SW_DIR'])/'Study'
rig=np.load(r/'rig.npz');names=rig['names'].tolist();bind=rig['rest']
s=dict(np.load(r/'surface.npz'));x=s['xyz'].astype('d');ix=s['indices'];W=s['weights'];l=s['labels'];fc=np.load(r/'faces.npz')
S=np.load(r/'invocation.npz')['SW_Cast01']
def skin(M,ids):
 return np.einsum('ik,ikjr,ir->ij',W[ids],M[ix[ids],:3],np.c_[x[ids],np.ones(len(ids))])
def model(side):
 left=side=='Left';sg=1 if left else -1
 h=[names.index(side+'Fold%d_%d'%(i,k)) for i in range(2) for k in (0,1)]
 body=np.where((l==0)&(x[:,2]>1.01)&(x[:,0]*sg>-.065))[0]
 ids=[];edges=[];weight=[];near=[]
 for i in ([21,23,6] if left else [22,24,8]):
  c=np.flatnonzero(l==i);f=fc[str(s['parts'][i])]
  # The actual edges of the quad strips and both layers of the tailored insert.
  if i in (6,8):c=c[:180*15]
  else:c=c[:len(c)//2]
  f=f[f.max(1)<len(c)]
  e=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[0,2]]]),axis=1),axis=0)
  size=180 if i in (6,8) else (47 if i in (21,22) else 33)
  span=abs(e[:,1]-e[:,0])
  e=e[(span==1)|(span==size)]
  near.extend(np.arange(0,len(c),2)+len(ids))
  edges.extend(e+len(ids));ids.extend(c)
  weight.extend([.66 if size==180 else 1.7]*len(e))
 ids=np.array(ids);u,v=np.asarray(edges).T
 lengths=np.linalg.norm(x[ids[u]]-x[ids[v]],axis=1)
 ws=np.column_stack([((ix[ids]==i)*W[ids]).sum(axis=1) for i in h])
 return h,body,ids,ws,u,v,lengths,np.array(weight),np.array(near)
def solve(M,model):
 h,body,ids,ws,u,v,L,importance,near=model
 P=skin(M,ids)
 ref=skin(M,body);tree=cKDTree(ref)
 J=np.zeros((len(ids),3,24))
 scale=np.ravel([[a,a,a,b,b,b] for a,b in [(.014,.12),(.021,.14),(.010,.076),(.018,.093)]])
 for j,k in enumerate(h):
  X=(x[ids]-bind[k,:3,3])@M[k,:3,:3].T
  x0,y0,z0=X.T
  off=j*6
  J[:,:,off:off+3]=np.eye(3)
  J[:,0,off+4]=z0;J[:,0,off+5]=-y0;J[:,1,off+3]=-z0;J[:,1,off+5]=x0;J[:,2,off+3]=y0;J[:,2,off+4]=-x0
  J[:,:,off:off+6]*=ws[:,j,None,None]
 J*=scale[None,None,:]
 D=(J[u]-J[v])/L[:,None,None]
 edge=(P[u]-P[v])/L[:,None]
 active=np.linalg.norm(edge,axis=1)>1.056
 z=np.zeros(24);safety=[];gaps=[]
 for it in range(4):
  q=P[near]+J[near]@z
  dist,j=tree.query(q)
  use=dist<.018
  sel=near[use];G=ref[j[use]]
  nearest=(q[use]-G)/np.maximum(dist[use,None],1.e-9)
  safety.extend(np.einsum('ijk,ij->ik',J[sel],nearest)/.007)
  gaps.extend((.011-np.einsum('ij,ij->i',P[sel]-G,nearest))/.007)
  B=np.asarray(safety).reshape(-1,24);d=np.asarray(gaps)
  A=D[active].reshape(-1,24);v0=edge[active];w=importance[active]
  def func(z):
   xy=v0+(A@z).reshape(-1,3);norm=np.sqrt(np.einsum('ij,ij->i',xy,xy)+1.e-12)
   a=np.maximum(0,norm-1.065);b=np.maximum(0,norm-1.131);c=np.minimum(0,norm-.74)
   e=np.maximum(d-B@z,0)
   Y=xy*((a+9*b+.8*c)*w/norm)[:,None]
   return .5*(w@(a*a+9*b*b+.8*c*c)+1.9*(e@e)+.18*(z@z)),A.T@Y.ravel()-1.9*B.T@e+.18*z
  z=minimize(func,z,jac=True,method='L-BFGS-B',bounds=[(-1.,1.)]*24,options={'maxiter':40,'ftol':2.e-8}).x
  new=np.linalg.norm(edge+D@z,axis=1)>1.061
  if not np.any(new&~active) and it>0:break
  active|=new
 return (z*scale).reshape(4,6)
def fit(side):
 st=model(side);h=st[0]
 F=np.unique(np.r_[np.arange(0,187,5),np.arange(68,104,2),186])
 z=CubicSpline(F,[solve(S[i],st) for i in F])(np.arange(len(S)))
 z=gaussian_filter1d(z,1.62,axis=0)
 u=np.clip((np.minimum(np.arange(187),np.arange(186,-1,-1))-5.)/15.,0.,1.)
 z*=(u*u*(3.-2*u))[:,None,None]
 result=S[:,h].copy()
 for j,k in enumerate(h):
  old=result[:,j,:3,:3].copy()
  Q=Rotation.from_rotvec(z[:,j,3:]).as_matrix()@old
  result[:,j,:3,:3]=Q
  result[:,j,:3,3]+=z[:,j,:3]+(old-Q)@bind[k,:3,3]
 print('Adjusted',side,flush=True)
 return h,result
if __name__=='__main__':
 with ProcessPoolExecutor(2) as pool:
  for h,q in pool.map(fit,['Left','Right']):S[:,h]=q
 np.savez(r/'reactions.npz',SW_Cast01=S)
