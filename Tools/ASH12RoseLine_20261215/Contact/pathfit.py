from fit import *
from scipy.interpolate import CubicSpline, PchipInterpolator, CubicHermiteSpline
from arc import guess
def S(a,b,x):
 u=max(0.,min(1.,(x-a)/(b-a)))
 return u*u*(3-2*u)
def rz(x):return R.from_rotvec(x,degrees=True).as_matrix()
def vec(m):return R.from_matrix(m).as_rotvec(degrees=True)
def fkf(x,p):
 a=p.copy();r=rz(x[1:])
 for i,j in enumerate(active):
  k=parent[j]
  if j==3:
   a[j,:3,:3]=r[i]@p[j,:3,:3];a[j,:3,3]+=x[0]
  else:
   d=a[k,:3,:3]@p[k,:3,:3].T
   a[j,:3,:3]=d@p[j,:3,:3]@r[i]
   a[j,:3,3]=a[k,:3,3]+d@(p[j,:3,3]-p[k,:3,3])
 return a
def relative(u,p):
 x=np.zeros((21,3));x[0]=p[3,:3,3]-u[3,:3,3];x[1]=vec(p[3,:3,:3]@u[3,:3,:3].T)
 for k,j in enumerate(active[1:],2):
  a=parent[j]
  x[k]=vec((u[a,:3,:3].T@u[j,:3,:3]).T@(p[a,:3,:3].T@p[j,:3,:3]))
 return x
X=np.load(V/'closed.npy')
Z=fkf(X,P)
def f6(f):
 if 16<=f<=156:return np.zeros_like(X)
 return guess(f)
def path(f):
 u=data[round(f*2)]
 prior=f6(f)
 if f<5 or f>130:return prior
 # Use the solved hand shape throughout both contacts, easing each digit out separately.
 q=u[26]@Z
 target=relative(u,q)
 w=S(5.,15.,f)*(1.-S(117,130,f))
 # Wrist reference for the offscreen carry and the moving magazine.
 attached=S(10,17,f)*(1.-S(22,30,f))+S(41,51,f)*(1.-S(113,121,f))
 ramp=S(9,18,f)*(1.-S(21,29,f))+S(43,51,f)*(1.-S(112,122,f))
 if 28<f<51:
  target[1]=vec(cur[102,26,:3,:3]@Z[3,:3,:3]@cur[102,3,:3,:3].T)
  target[0]=cur[102,26,:3,:3]@(Z[3,:3,3]-local[102,3,:3,3])
 x=prior*(1.-w)+target*w
 x[1]=prior[1]*(1.-ramp)+target[1]*ramp
 x[0]=prior[0]*(1.-attached)+target[0]*attached
 # Spread and soften the fingers between the two reaches.
 release=S(21,27,f)*(1.-S(43,51,f))
 open0=S(6,12,f)*(1.-S(13,18,f))
 out=S(111,116,f)*(1.-S(118,124,f))
 for j,a in zip((10,13,19,22),(0.,.35,.75,1.15)):
  k=ind(j)
  x[k:k+3,2]+=np.array([8,3,1])*(open0+out)-np.array([14,12,5])*release
  x[k,1]+=(1.5-a*2.5)*(open0+out)
 x[0]+=u[26,:3,:3]@np.array([-2.5*open0-2.7*out-3.9*release,-2.6*open0-2.2*out-3.25*release,0.])
 return x

def FCurve(keys):
 vel=np.gradient(keys,axis=0)
 return CubicHermiteSpline(np.arange(len(keys)),keys,vel)
def evaluate(keys,label='draft'):
 spl=FCurve(keys);pp=np.stack([fkf(x,p) for x,p in zip(spl(np.arange(397)*.5),data)])
 np.save(V/(label+'.npy'),pp)
 print('minima')
 for i,p in enumerate(pp):
  y=np.linalg.inv(p[26])@p;v=skin(y);d=md(v);v2=skin(p);c=dist(v2)
  if min(c.min(),d.min())<.014 or i in [0,36,140,226,396]:
   print('%5.1f'%(.5*i),'%6.3f'%d.min(),names[lab[d.argmin()]],'%6.3f'%c.min(),names[lab[c.argmin()]])
 if label=='draft':np.save(V/'basekeys.npy',keys)
if __name__=='__main__':
 evaluate(np.stack([path(f) for f in range(199)]))
