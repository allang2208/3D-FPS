"""Skin-weighted contact fitting and smooth natural palm orientations."""
from hand import *
from scipy.optimize import minimize
from numba import njit
@njit(cache=True)
def add_sdf(pts,grid,lo,h,d,g):
 nx,ny,nz=grid.shape
 for i in range(len(pts)):
  x,y,z=(pts[i,0]-lo[0])/h,(pts[i,1]-lo[1])/h,(pts[i,2]-lo[2])/h
  a=min(nx-1.00001,max(0.,x));b=min(ny-1.00001,max(0.,y));c=min(nz-1.00001,max(0.,z))
  j,k,m=int(a),int(b),int(c)
  u,v,w=a-j,b-k,c-m
  ax=grid[j,k,m];bx=grid[j+1,k,m];cx=grid[j,k+1,m];dx=grid[j+1,k+1,m]
  ay=grid[j,k,m+1];by=grid[j+1,k,m+1];cy=grid[j,k+1,m+1];dy=grid[j+1,k+1,m+1]
  e=(1-u)*ax+u*bx;f=(1-u)*cx+u*dx;s=(1-u)*ay+u*by;t=(1-u)*cy+u*dy
  a0=e*(1-v)+f*v;b0=s*(1-v)+t*v
  dx0=(1-w)*((bx-ax)*(1-v)+(dx-cx)*v)+w*((by-ay)*(1-v)+(dy-cy)*v)
  dy0=(f-e)*(1-w)+(t-s)*w;dz0=b0-a0
  dr=((x-a)**2+(y-b)**2+(z-c)**2)**.5
  val=(1-w)*a0+w*b0+dr*h
  if val<d[i]:
   d[i]=val
   g[i,0]=dx0/h if x==a else (x-a)/dr
   g[i,1]=dy0/h if y==b else (y-b)/dr
   g[i,2]=dz0/h if z==c else (z-c)/dr
def sdf(pts,fields):
 d=np.full(len(pts),1000.);g=np.empty_like(pts)
 for ff in fields:add_sdf(pts,ff.vox,ff.lo,ff.h,d,g)
 return d,g
class Grasp:
 def __init__(self,f,step):
  self.f=f;self.skin=Skin(step)
  palmshift={'base':[-.10,.01,-1.18],'angled':[1.52,-1.9,-2.7],'vertical':[.55,-.1,-1.1],'tactical_vertical':[.5,-.05,-1.3],'prism':[.42,-.31,-1.46],'canted':[.88,.23,-1.75],'drum':[-1.,.24,-.22]}
  grip='vertical' if f in ('angled','tactical_vertical') else f
  a=track('reload_drum')[88:89] if f=='drum' else track('idle' if f=='base' else 'grip_'+grip)
  p,r,lp,lr=chain(a)
  frame=mag if f=='drum' else root
  hp,hr=local(p,r,hh,frame)
  self.anchor=hp[0]+palmshift[f];self.orient=hr[0];self.lp={n:lp[n][0] for n in fingers};self.lr={n:lr[n][0] for n in fingers}
  self.fields=[field(k) for k in (['fore'] if f=='base' else ['drum'] if f=='drum' else [f,'fore'])]
  self.names=[hh]+fingers;self.scale=np.array([.115]+[.078 if 'meta' in n else .164 for n in fingers])[:,None]
  self.desired=[]
  for i,n in enumerate([hh]+digits):
   match=(self.skin.group==hh) if i==0 else np.char.startswith(self.skin.group,n+'_')
   if i==0:match |= np.char.find(self.skin.group,'meta')>=0
   if f=='prism' and i>=4:continue
   self.desired.append((np.where(match)[0],2.8 if not i else 4.6))
  self.weights={k:v for k,v in self.skin.influences.items() if k in self.names}
  # Freeze any tiny wrist influences to the palm just for fitting.
  for k in self.skin.influences:
   if k in self.names:continue
   i,x,w=self.skin.influences[k]
   self.weights[k]=i,((x@r[k][0].T+p[k][0])-p[hh][0])@r[hh][0],w
 def pose(self,x):
  rot=R.from_rotvec(x[3:].reshape(-1,3)*self.scale).as_matrix()
  p={hh:self.anchor+x[:3]};r={hh:rot[0]@self.orient}
  for i,n in enumerate(fingers):
   parent=parents[n]
   p[n]=p[parent]+r[parent]@self.lp[n];r[n]=r[parent]@self.lr[n]@rot[i+1]
  return p,r
 def cost(self,x,pen):
  p,r=self.pose(x)
  pts=np.zeros((self.skin.count,3));blocks=[]
  for k,(i,xs,w) in self.weights.items():
   if k not in r:k=hh
   v=xs@r[k].T+p[k]
   pts[i]+=v*w[:,None];blocks.append((k,i,v,w))
  d,g=sdf(pts,self.fields)
  reg=np.ones(len(x))*.092;reg[:3]=.21;reg[3:6]=.32
  keep=np.minimum(0.,d-getattr(self,"margin",.075))
  loss=pen*np.dot(keep,keep)+np.dot(reg*x,x)
  dg=2*pen*keep
  for idx,weight in self.desired:
   subset=d[idx];n=min(9,len(idx)-1);loc=idx[np.argpartition(subset,n)[:n]]
   attraction=np.maximum(d[loc]-.10,0.)
   loss+=weight*np.dot(attraction,attraction)/n
   dg[loc]+=2*weight*attraction/n
  # Contact pressure backpropagated as moments about each joint.
  force={k:np.zeros(3) for k in self.names};mom={k:np.zeros(3) for k in self.names}
  for k,i,v,w in blocks:
   df=(dg[i]*w)[:,None]*g[i]
   force[k]+=df.sum(0);mom[k]+=np.cross(v-p[k],df).sum(0)
  for n in reversed(fingers):
   j=parents[n];mom[j]+=mom[n]+np.cross(p[n]-p[j],force[n]);force[j]+=force[n]
  torques=[mom[hh]]+[mom[n]@r[n] for n in fingers]
  grad=np.r_[force[hh],(np.array(torques)*self.scale).ravel()]+2*reg*x
  return loss,grad
def optimize(f):
 x=np.zeros(3+3*(1+len(fingers)))
 for step,coeff,nit in [(6,.66,58),(2,4.,75),(1,32.,68)]:
  fit=Grasp(f,step)
  res=minimize(fit.cost,x,args=(coeff,),method='L-BFGS-B',jac=True,bounds=[(-3.2,3.2)]*3+[(-2.65,2.65)]*(len(x)-3),options=dict(maxiter=nit,maxcor=20,ftol=1e-9))
  x=res.x
 p,r=fit.pose(x);loc={n:r[parents[n]].T@r[n] for n in fingers}
 np.savez(O/('contact_'+f+'.npz'),pos=p[hh],rot=r[hh],**loc)
 print(f,round(res.fun,3),p[hh].round(2),'roll deg',np.round(x[3:6]*.115*57.3,1),flush=True)
if __name__=='__main__':
 for k in sys.argv[1:] or families+['drum']:optimize(k)
