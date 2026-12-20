"""Artist-space contact constraints. Only parent-space translations are baked, no joint scaling."""
import numpy as np,os,json,math
from pathlib import Path
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
from numba import njit
r=Path(os.environ['SW_DIR'])/'Study'
D=dict(np.load(r/'surface.npz'));x=D['xyz'].astype('d');w=D['weights'].astype('d')
ix=D['indices'];labels=D['labels'];parts=D['parts'].tolist()
w=w/np.maximum(np.sum(w,axis=1,keepdims=True),1e-8)
@njit(cache=True)
def zproject(g,x,w,ix):
 out=np.empty(len(x))
 for i in range(len(x)):
  val=0.
  for j in range(4):
   if not w[i,j]:break
   h=g[ix[i,j],2]
   val+=w[i,j]*(x[i,0]*h[0]+x[i,1]*h[1]+x[i,2]*h[2]+h[3])
  out[i]=val
 return out
@njit(cache=True)
def lift(z,ix,w,free,b):
 m=np.zeros(len(free));need=0.
 for i in range(len(z)):
  d=b-z[i]
  if d<0:continue
  total=0.
  for k in range(4):
   if free[ix[i,k]] and w[i,k]>.005:total+=w[i,k]
  if total<.24:continue
  d=d/total
  for k in range(4):
   if w[i,k]>.005 and free[ix[i,k]]:
    j=ix[i,k];m[j]=max(m[j],d)
 return m
def initialize(names):
 free=np.array([n.startswith('Hem') or n.startswith(('LeftFold','RightFold','Mantle_')) for n in names])
 # Weighted centroids define the cloth mass tracked by each driver in world space.
 cent=np.zeros((len(names),3))
 for j in range(3):cent[:,j]=np.bincount(ix.ravel(),weights=(w*x[:,j,None]).ravel(),minlength=len(names))
 cent/=np.maximum(np.bincount(ix.ravel(),weights=w.ravel(),minlength=len(names)),.0001)[:,None]
 return free,cent
def inertia(key,mat,names,cen):
 # Filter an independent mass for every secondary panel on a 480 Hz clock.
 n=len(mat);mode='Dizzy' in key
 ids=[];freq=[];mix=[]
 for j,name in enumerate(names):
  if name.startswith('Hem'):
   u=int(name[3])/6;f=5.3-3.55*u;weight=.36*u
  elif 'Fold' in name and name.endswith('_1'):
   u=int(name[-3])/9;f=4.1-2.3*u;weight=.16+.23*u
  elif name.startswith('Mantle_'):f=5.1;weight=.13
  else:continue
  ids.append(j);freq.append(f);mix.append(weight)
 ids=np.array(ids);weight=np.array(mix)[None,:,None]
 pos=(mat[:,ids,:3,:3]@cen[ids,:,None])[...,0]+mat[:,:,:3,3][:,ids]
 omega=2*math.pi*np.array(freq)[:,None];q=pos[0].copy();vel=q*0
 offsets=np.zeros_like(pos)
 for _ in range(3 if mode else 1):
  for i in range(1,n):
   for sub in range(1,9):
    goal=pos[i-1]+(pos[i]-pos[i-1])*(sub/8)
    vel+=((goal-q)*(omega**2)-1.41*omega*vel)/480.
    q+=vel/480.
   offsets[i]=q-pos[i]
 offsets=offsets*weight
 limit=.073 if 'Death' in key else .061
 offsets*=np.minimum(1,limit/(np.linalg.norm(offsets,axis=2,keepdims=True)+1e-9))
 if mode:offsets[0]=offsets[-1]
 else:
  # At shared boundaries use the same solved seam in both clips.
  fade=np.minimum(1,np.arange(n)[::-1]/min(15,n*.33))
  offsets*=(fade*fade*(3-2*fade))[:,None,None]
 mat[:,:,:3,3][:,ids]+=offsets
