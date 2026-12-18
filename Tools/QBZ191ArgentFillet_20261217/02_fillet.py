"""R3.1, retopology of the two cosmetic fins only, using illustration coordinates.
All other assets and their native game transforms come from the R3 project."""
import numpy as np
from surface import *
import surface as S
import trimesh
base=Path("F:/FPSGAMEData/ArtProduction/QBZ191ArgentProw_20261217/Inputs")
old,atlas,stamps,swatches,groups=pickle.load((base/'uv.pkl').open('rb'))
S.charts[:]=atlas
S.palette=swatches
S.names=list(swatches)
S.parts=groups
# Profiles are the two redlined contours in the previous illustration.
outer=np.array([[176.8,21.52,10.23],[209.10,25.73,15.0],[236.72,29.03,20.87],
                [296.7,36.10,14.72],[317.34,35.89,12.68],[330.15,32.40,20.27]])
inner=np.array([[176.8,21.52,10.23],[207.62,2.75,24.84],[263.19,10.78,28.66],
                [296.14,27.31,29.45],[324.15,27.04,26.30],[330.15,32.40,20.27]])
# Quadratic tangent arcs in place of abrupt changes of slope. Preserve free ends.
def guide(x,arr,radii):
 slopes=np.diff(arr[:,1:],axis=0)/np.diff(arr[:,0])[:,None]
 v=arr[0,1:]+slopes[0]*(x-arr[0,0])
 for j,(xx,r) in enumerate(zip(arr[1:-1,0],radii)):
  u=x-xx
  soft=0 if u<-r else u if u>r else ((u+r)**2)/(4*r)
  v=v+(slopes[j+1]-slopes[j])*soft
 return v
def ease(v):
 v=max(0.,min(float(v),1.))
 return v*v*(3-2*v)
def ribbon(x):
 a,w=guide(x,outer,[10.1,15.4,10.2,7.8])
 b,d=guide(x,inner,[4.8,9.2,7.0,3.75])
 z=a-b
 # A rolled shoulder continues into a soft return behind the inset.
 # Its visual radius tapers to zero only at the terminals.
 frac=.32-.1*ease((x-198.)/40.)+.53*ease((x-236.)/63.)-.26*ease((x-302.)/24.)
 m=a-z*frac
 e=w+(d-w)*frac+(.30+1.55*ease((x-222.)/58.))*min(1.,z/9.)
 p=np.array([[a,0],[a,w],[m,e],[b,d],[b,0]],dtype=float)
 # Keep the ridgeline, soften both the convex highlights and the lower elbow.
 def corner(j,len_prev,len_next):
  k=p[j];prior=p[j-1]-k;future=p[j+1]-k
  a=k+prior*min(.463,len_prev/np.linalg.norm(prior))
  b=k+future*min(.47,len_next/np.linalg.norm(future))
  return np.array([(1-t)**2*a+2*t*(1-t)*k+t*t*b for t in np.linspace(0,1,11)])
 first=corner(1,4.4*min(1,z/9.),4.86)
 mid=corner(2,4.2,4.6)
 last=corner(3,1.86,2.17*min(1,z/6.))
 half=np.vstack((p[:1],first,mid,last,p[-1:]))
 return np.vstack((half,half[-2:0:-1]*[1,-1]))
def fin(tag,sign):
 src=next(p for p in old if p['label'].startswith(tag))
 S.start(src['part'],src['label'],src['bone'])
 x0,x1=outer[0,0],outer[-1,0]
 xs=np.r_[x0+np.array([.25,.37,.58,.91,1.31,1.88]),np.linspace(x0+2.5,x1-2.5,115),x1-np.array([1.88,1.31,.91,.58,.37,.25])]
 rings=[]
 for x in xs:
  sec=ribbon(x)
  rings.append(np.column_stack((np.full(len(sec),x),306.22+sign*sec[:,0],sec[:,1])))
 R=np.array(rings);N=len(R[0]);H=N//2
 # Three bands on each side. Unwrap by section arclength. Preserve the
 # existing accent and brushed metal palette without a printed dark crease.
 arc=np.concatenate([np.zeros((len(xs),1)),np.linalg.norm(np.roll(R,-1,axis=1)-R,axis=2).cumsum(axis=1)],axis=1)
 u=np.r_[0,np.linalg.norm(np.diff(R,axis=0),axis=2).mean(axis=1).cumsum()]
 for start0,end0,factor in [(0,7,1.21),(7,30,1.38),(30,H, .73),(H,N-30,.73),(N-30,N-7,1.38),(N-7,N,1.21)]:
  chart=S.chart(factor)
  for i in range(len(xs)-1):
   for j in range(start0,end0):
    q=min(j,N-1-j)
    mat='silver' if sign<0 else 'shade'
    if q>=30:mat='jet'
    elif q>=28:mat='tube'
    pts=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
    face([R[k,l%N] for k,l in pts],[(u[k],arc[k,l]-arc[k,start0]) for k,l in pts],chart,mat)
 # Each slender cut-edge is closed with a separate radial UV island.
 for ring in (R[0],R[-1]):
  c=S.chart(.83);center=ring.mean(0)
  for j in range(N):
   pts=[center,ring[j],ring[(j+1)%N]]
   face(pts,[(p[1],p[2]) for p in pts],c,'tube')
 S.done()
 o=S.pack[-1];tm=trimesh.Trimesh(o['p'],o['f'],process=False)
 tm.fix_normals(multibody=True)
 rev=tm.faces[:,0]==o['f'][:,2]
 o['uv'][rev]=o['uv'][rev,::-1]
 o['f']=np.asarray(tm.faces,dtype='i')
 print(tag,len(tm.faces),tm.is_watertight,tm.is_winding_consistent)
 assert tm.is_watertight and tm.is_winding_consistent
 old[old.index(src)]=o
fin('13.1',-1)
fin('13.2',1)
for ob in old:
 if groups[ob['part']]==1:ob.pop('packed',None)
print('TRIS',sum(len(ob['f']) for ob in old))
with open(WK/'model.pkl','wb') as f:pickle.dump((old,S.charts,stamps,swatches,groups),f,protocol=4)
