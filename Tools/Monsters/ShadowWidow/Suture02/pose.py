"""Two pad contacts. Keep the sewn cuffs, carpal roll and pendant tracks of the fitted draft."""
import numpy as np,os
from pathlib import Path
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d
src=Path(os.environ['SW_THREAD_SRC'])/'Study'
rig=np.load(Path(os.environ['SW_V11'])/'Study/rig.npz')
B=rig['rest'].astype(float)
A=np.load(src/'reactions.npz')['SW_Suture02'].astype(float)
def ease(x,a,b):
 t=np.clip((x-a)/(b-a),0.,1.)
 return t*t*(3.-2.*t)
joints=np.array([38,39,40,47,48,49])
end=np.array([[-.57466,-.03143,.84654,1.],[-.47805,-.06419,.88568,1.]])
limits=np.radians([33,42,24,30,27,20])[:,None]
def contact(M):
 centers=(M[joints]@B[joints])[:,:3,3]
 tips=np.einsum('ijk,ik->ij',M[[40,49],:3],end)
 direction=tips[0]-tips[1];direction/=np.linalg.norm(direction)
 def cost(x):
  q=R.from_rotvec(x.reshape(6,3)*limits).as_matrix()
  p=tips.copy()
  for i in (2,1,0):
   k=centers[i::3]
   p=k+np.einsum('ijk,ik->ij',q[i::3],p-k)
  return np.r_[(p[0]-p[1]-.011*direction)/.0015,(p-tips).ravel()/.066,x]
 return least_squares(cost,np.zeros(18),max_nfev=14,ftol=1e-6).x.reshape(6,3)*limits
keys=np.arange(7,173,2)
poses=gaussian_filter1d(np.array([contact(A[i]) for i in keys]),.68,axis=0)
def bend(M,first,last,angles):
 pivot=(M[first]@B[first])[:3,3];Q=R.from_rotvec(angles).as_matrix()
 T=np.eye(4);T[:3,:3]=Q;T[:3,3]=pivot-Q@pivot
 M[first:last+1]=T@M[first:last+1]
for f in range(8,171):
 M=A[f];m=(f-7)//2
 g=ease(f,8,43)*(1-ease(f,72,84))+ease(f,108,133)*(1-ease(f,151,169))
 if g:
  rot=poses[m] if f%2 else .5*(poses[m]+poses[m+1])
  for i in (2,1,0,5,4,3):bend(M,joints[i],40 if i<3 else 49,rot[i]*g)
 # Fingers wrap sequentially as tension travels into the palm.
 for k,delay in [(35,5),(41,2),(44,0)]:
  c=ease(f,117+delay,141+delay)*(1-ease(f,151+delay,164+delay))
  root=(M[k]@B[k])[:3,3]
  ray=(M[k+2]@B[k+2])[:3,3]-root
  palm=(M[47]@B[47])[:3,3]-root
  u=np.cross(ray,palm);u/=np.linalg.norm(u)
  for i,v in enumerate([.15,.32,.14]):bend(M,k+i,k+2,u*(v*c))
np.savez_compressed(Path(os.environ['SW_DIR'])/'Study/reactions.npz',SW_Suture02=A.astype('f'))
