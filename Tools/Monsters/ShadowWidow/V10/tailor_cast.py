"""Joint fit of both rails to the animated collision surface and to fabric edge lengths."""
import os
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.optimize import minimize
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
r=Path(os.environ['SW_DIR'])/'Study'
a=np.load(r/'cast_base.npy')
s=np.load(r/'surface.npz')
B=np.load(r/'poses.npz');bones=B['names'].tolist();rest=B['rest']
X=s['xyz'].astype(float);W=s['weights'].astype(float);I=s['indices'];L=s['labels'];parts=s['parts'].tolist()
T=dict(np.load(r/'faces.npz'))
def skin(Q,i):
 return np.einsum('nk,nkqd,nd->nq',W[i],Q[I[i],:3],np.c_[X[i],np.ones(len(i))])
def normals(p,f):
 u,v,w=[p[f[:,i]] for i in range(3)]
 n=np.cross(v-u,w-u)
 N=np.array([np.bincount(f.ravel(),np.repeat(n[:,k],3),minlength=len(p)) for k in range(3)]).T
 return N/np.maximum(1.e-10,np.linalg.norm(N,axis=1,keepdims=True))
def prepare(side):
 left=side=='Left';sg=1 if left else -1
 hs=[bones.index(side+'Fold%d_%d'%(i,j)) for i in range(10) for j in range(2)]
 # Exclude all cross-shell thickness edges. The outer sheet and lining are solved together.
 ids=[];edges=[];near=[]
 for i in ([6,7,19,21,23] if left else [8,9,20,22,24]):
  base=len(ids);subset=np.flatnonzero(L==i);q=X[subset]
  faces=T[parts[i]]
  e=np.concatenate([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]])
  e=np.unique(np.sort(e,axis=1),axis=0)
  le=np.linalg.norm(q[e[:,0]]-q[e[:,1]],axis=1)
  e=e[(le>.0032)&(le<.035)]
  if i in [6,8,7,9]:e=e[np.abs(e[:,0]-e[:,1])<=180]
  ids.extend(subset);edges.extend(e+base)
  # Use the full shoulder, forearm and both sides of the facing, including embroidery anchors.
  near.extend(base+np.flatnonzero((q[:,2]>1.02)&(np.abs(q[:,0])<.46))[::2])
 ids=np.array(ids);e=np.array(edges);p=np.array(near)
 lengths=np.linalg.norm(X[ids[e[:,0]]]-X[ids[e[:,1]]],axis=1)
 C=np.array([((I[ids]==j)*W[ids]).sum(axis=1) for j in hs]).T
 weights=np.array([[.028,.044],[.024,.058],[.012,.068],[.008,.08],[.006,.09],[.006,.09],[.005,.09],[.005,.095],[.006,.105],[.008,.11]]).ravel()
 C*=weights
 D=(C[e[:,0]]-C[e[:,1]])/lengths[:,None]
 # Longest permissible edge ratio is strongest on the lining and upper yoke.
 priority=np.where(np.isin(L[ids[e[:,0]]],[7,9,21,22,23,24]),1.12,.83)
 pivot=bones.index('mixamorig:'+side+'Arm')
 bx=np.flatnonzero((L==0)&(sg*X[:,0]>-.06)&(X[:,2]>.87))
 rev=np.full(len(X),-1);rev[bx]=np.arange(len(bx));tri=rev[T[parts[0]]];tri=tri[(tri>=0).all(axis=1)]
 return hs,ids,e,lengths,C,D,p,priority,weights,bx,tri
def solve(Q,st):
 hs,ids,e,L0,C,D,p,pri,reg,bx,tri=st
 start=skin(Q,ids);body=skin(Q,bx)
 B=(start[e[:,0]]-start[e[:,1]])/L0[:,None]
 tree=cKDTree(body);N=normals(body,tri)
 z=np.zeros((20,3))
 M=np.diff(np.eye(20)[1::2],n=2,axis=0)
 R=np.eye(20)*1.65+M.T@M*1.25
 active=np.linalg.norm(B,axis=1)>1.16
 for iteration in range(5):
  q=start[p]+C[p]@z
  dist,ind=tree.query(q)
  offset=q-body[ind];signed=(offset*N[ind]).sum(axis=1)
  # True skin normals can be noisy close to the silhouette. Keep newly touching points.
  excl=((dist<.037)&(signed<.014)&(np.linalg.norm(C[p],axis=1)>.001))
  rows=p[excl];nn=N[ind[excl]]
  margin=(.009-((start[rows]-body[ind[excl]])*nn).sum(axis=1))/.010
  F=C[rows]/.010
  x=B[active];d=D[active];k=pri[active]
  def energy(flat):
   h=flat.reshape(-1,3)
   v=x+d@h
   ratio=np.sqrt((v*v).sum(axis=1)+1.e-12)
   long=np.maximum(ratio-1.16,0);hard=np.maximum(ratio-1.36,0)
   err=np.maximum(margin-((F@h)*nn).sum(axis=1),0)
   cost=k@(long**2+16*hard**2)+np.sum(h*(R@h))+6.*err@err
   grad=d.T@(v*(k*(long+16*hard)/ratio)[:,None])+R@h-6.*F.T@(nn*err[:,None])
   return .5*cost,grad.ravel()
  z=minimize(energy,z.ravel(),jac=True,method='L-BFGS-B',options={'maxiter':58,'ftol':1.e-8}).x.reshape(20,3)
  limits=np.array([.067 if i<3 else .018 if i%2==0 else .152 for i in range(20)])
  z*=np.minimum(1.,limits/(np.linalg.norm(z,axis=1)*reg+1e-8))[:,None]
  more=np.linalg.norm(B+D@z,axis=1)>1.17
  if not (more&~active).any() and not (dist<.006).any():break
  active|=more
 return z*reg[:,None]
def fix(side):
 st=prepare(side)
 F=sorted(set(range(0,151,5))|set(range(69,101,2)))
 offsets=[]
 for f in F:
  offsets.append(solve(a[f],st) if f>0 and f<150 else np.zeros((20,3)))
  if f%50==0:print('fit',side,f,flush=True)
 delta=CubicSpline(F,offsets)(np.arange(151))
 delta=gaussian_filter1d(delta,1.27,axis=0,mode='nearest')
 delta*=np.clip(np.minimum(np.arange(151),np.arange(150,-1,-1))/12.,0.,1.)[:,None,None]
 a[:,:,:3,3][:,st[0]]+=delta
if __name__=='__main__':
 for side in ['Left','Right']:fix(side)
 np.savez(r/'reactions.npz',SW_Cast01=a)
