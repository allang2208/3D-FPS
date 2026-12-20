import os,numpy as np
from pathlib import Path
O=Path(os.environ['S12K_WORK'])
d=np.fromfile(O/'drop.bin','<f').astype(float).reshape(-1,3,12)
n=d[:,:,3:6]
a=d[:,1]-d[:,0];b=d[:,2]-d[:,0]
s=np.where(a[:,6]*b[:,7]-a[:,7]*b[:,6]<0.,-1.,1.)[:,None]
tx=((a[:,:3]*b[:,7:8]-b[:,:3]*a[:,7:8])*s)[:,None]
ty=((b[:,:3]*a[:,6:7]-a[:,:3]*b[:,6:7])*s)[:,None]
t=tx-n*np.sum(tx*n,axis=-1,keepdims=True)
t=np.where((np.linalg.norm(t,axis=2)<1e-9)[:,:,None],np.cross(n,np.eye(3)[np.abs(n).argmin(2)]),t)
t/=np.linalg.norm(t,axis=2,keepdims=True)
v=np.cross(n,t)
v*=np.where(np.sum(v*ty,axis=2,keepdims=True)<0.,-1.,1.)
np.concatenate([t,v],axis=2).astype('<f').tofile(O/'basis.bin')
