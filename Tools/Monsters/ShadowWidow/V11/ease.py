"""Fit the shared underarm field across the complete pose library. Keep the sewn rows exact."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import numpy as np,json,sys,concurrent.futures
from scipy.optimize import minimize
from numba import njit
r=Path(os.environ['SW_DIR'])/'Study'
@njit(cache=True)
def cost(w,XYZ,E,di,F,ref):
 grad=np.zeros_like(w);total=0.
 for f in range(XYZ.shape[0]):
  M=XYZ[f];x=np.zeros((len(w),3))
  for i in range(len(w)):
   for k in range(4):
    for c in range(3):x[i,c]+=M[i,k,c]*w[i,k]
  for e in range(len(E)):
   i,j=E[e];dx=x[i,0]-x[j,0];dy=x[i,1]-x[j,1];dz=x[i,2]-x[j,2]
   length=(dx*dx+dy*dy+dz*dz+1.e-22)**.5;ratio=length*di[e]
   t=ratio-1;v=max(ratio-1.07,0.);u=max(ratio-1.185,0.);g=min(ratio-.62,0.)
   total+=.015*t*t+v*v+16*u*u+1.2*g*g
   h=(.015*t+v+16*u+1.2*g)*di[e]/length
   for k in range(4):
    grad[i,k]+=h*(dx*M[i,k,0]+dy*M[i,k,1]+dz*M[i,k,2])
    grad[j,k]-=h*(dx*M[j,k,0]+dy*M[j,k,1]+dz*M[j,k,2])
  # Penalize local collapse before a pleat changes orientation.
  for id in range(len(F)):
   i,j,h=F[id]
   ax,ay,az=x[j,0]-x[i,0],x[j,1]-x[i,1],x[j,2]-x[i,2]
   bx,by,bz=x[h,0]-x[i,0],x[h,1]-x[i,1],x[h,2]-x[i,2]
   nx,ny,nz=ref[f,id,0],ref[f,id,1],ref[f,id,2]
   gx,gy,gz=by*nz-bz*ny,bz*nx-bx*nz,bx*ny-by*nx
   error=(gx*ax+gy*ay+gz*az)-.295
   if error<0:
    total+=21*error*error
    hx,hy,hz=ny*az-nz*ay,nz*ax-nx*az,nx*ay-ny*ax
    for k in range(4):
     grad[i,k]-=21*error*(M[i,k,0]*(gx+hx)+M[i,k,1]*(gy+hy)+M[i,k,2]*(gz+hz))
     grad[j,k]+=21*error*(M[j,k,0]*gx+M[j,k,1]*gy+M[j,k,2]*gz)
     grad[h,k]+=21*error*(M[h,k,0]*hx+M[h,k,1]*hy+M[h,k,2]*hz)
 return total*.5,grad
def read(side):
 d=dict(np.load(r/(side+'.npz')))
 ix0=np.arange(940).reshape(20,47)
 ix1=np.arange(940,940+1320).reshape(2,20,33)
 index=np.r_[np.arange(940),np.arange(940,2260)]
 index[ix1[0,:,0]]=ix0[:,0];index[ix1[1,:,0]]=ix0[:,-1]
 unique,rep=np.unique(index,return_inverse=True)
 X=np.concatenate([d['X0'][:940],d['X1'][:1320]])[unique]
 W=np.concatenate([d['W0'][:940],d['W1'][:1320]])[unique]
 assert np.allclose(X[rep],np.concatenate([d['X0'][:940],d['X1'][:1320]]))
 F=rep[np.concatenate([d['F0'],940+d['F1']])]
 E=rep[np.concatenate([d['E0'],940+d['E1']])]
 length=np.linalg.norm(X[E[:,1]]-X[E[:,0]],axis=1)
 rows=np.r_[np.repeat(np.arange(20),47),np.tile(np.repeat(np.arange(20),33),2)][unique]
 return d,X,W,F,E,length,rows,rep
def evalpose(x,w,p):
 return (np.c_[x,np.ones(len(x))][:,None,:]*w[:,:,None]).reshape(len(x),16)@p.transpose(1,3,0,2).reshape(16,-1)
def diagnostics(d,X,W,E,length,rep):
 poses=evalpose(X,W,d['P']).reshape(len(X),-1,3)
 out=[]
 for n,(lo,hi) in enumerate([(0,len(d['E0'])),(len(d['E0']),len(E))]):
  i,j=E[lo:hi].T;z=length[lo:hi]
  st=np.linalg.norm(poses[i]-poses[j],axis=-1)/z[:,None]
  st=st[z>.001];_,f=np.unravel_index(np.argmax(st),st.shape)
  out.append((round(float(st.max()),4),str(d['poses'][f]),round(float(np.percentile(st,99,axis=0).max()),4)))
 return out
def solve(side):
 d,X,w,F,E,L,rows,rep=read(side)
 print('baseline',side,diagnostics(d,X,w,E,L,rep),flush=True)
 indices=d['sel']
 XYZ=np.einsum('fkjc,ic->fikj',d['P'][indices],np.c_[X,np.ones(len(X))],optimize=True).copy(order='C')
 variable=rows>0;reg=(.055+.31*(rows/19.)**6)[:,None]
 rest=np.einsum('fkic,ki->fkc',XYZ,w)
 p=rest[:,F]
 norm=np.cross(p[:,:,1]-p[:,:,0],p[:,:,2]-p[:,:,0])
 ref=np.ascontiguousarray(norm/(np.sum(norm*norm,axis=2,keepdims=True)+1.e-18))
 raw=w.copy()
 def objective(v):
  raw[variable]=v.reshape((-1,4));den=raw.sum(axis=1,keepdims=True)+1.e-13;cur=raw/den
  value,grad=cost(cur,XYZ,E,1./L,F,ref)
  dif=cur-w;value+=.5*np.sum(dif**2*reg);grad+=reg*dif
  gv=(grad-(grad*cur).sum(axis=1,keepdims=True))/den
  return value,gv[variable].ravel()
 m=minimize(objective,w[variable].ravel(),jac=True,method='L-BFGS-B',bounds=[(0,1)]*np.count_nonzero(variable)*4,options={'maxiter':230,'maxcor':14,'ftol':2e-9})
 objective(m.x);target=raw/np.maximum(raw.sum(axis=1,keepdims=True),1.e-9)
 target[~variable]=w[~variable]
 print('optimized',side,diagnostics(d,X,target,E,L,rep),m.fun,flush=True)
 np.save(r/(side+'_weight.npy'),target[rep])
if __name__=='__main__':
 with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:list(pool.map(solve,['Left','Right']))
