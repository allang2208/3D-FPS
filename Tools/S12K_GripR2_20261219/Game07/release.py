from pathlib import Path
import os,sys,json,numpy as np,runpy
Z=Path(__file__).resolve().parent;O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
sys.path.insert(0,str(Z.parent))
import field as sdf
sdf.O=O
from hand import *

from grasp import Grasp,minimize
from escape import rotlerp
from types import SimpleNamespace
def limits(ext):
 # Build a swept volume in box space from both insertion arcs for the oblique rail.
 grid=field('ext' if ext else 'factory')
 v=grid.vox.copy()
 lo=np.array([-5.,.0,-11.]);h=.134
 pts=np.moveaxis(np.indices((76,75,100)),0,-1)*h+lo
 val=np.full(pts.shape[:3],50.)
 for k,span in [('reload',range(110,165,3)),('reload_empty',range(132,194,3))]:
  a=source(k+('_ext' if ext else ''),'R2/angled')
  p,r,_,_=chain(a);q,Q=local(p,r,mag)
  for i in span:
   val=np.minimum(val,field('angled')(pts@Q[i].T+q[i]))
 return SimpleNamespace(h=h,lo=lo,vox=val.astype('f'))
for kind in ['factory','ext']:
 hold=np.load(O/('hold_'+kind+'.npz'))
 free=np.load(O/'exit_drum.npz')
 guard=limits(kind=='ext')
 for side in ['std','angled']:
  models=[Grasp('drum',3),Grasp('drum',1)]
  for fit in models:
   fit.desired=[];fit.fields=[field(kind)]+([guard] if side=='angled' else [])
   fit.anchor=hold['pos'];fit.orient=hold['rot'];fit.lr={k:hold[k]for k in fingers};fit.margin=.107
  x=np.zeros(3+len(fit.names)*3);N=28
  if side=='angled':
   for obj in models:
    res=minimize(obj.cost,x,args=(42.,),method='L-BFGS-B',jac=True,bounds=[(0,0)]*6+[(-3,3)]*(len(x)-6),options=dict(maxiter=110,maxcor=12))
    x=res.x
  p,r=fit.pose(x)
  start={n:r[parents[n]].T@r[n] for n in fingers}
  records=[dict(pos=hold['pos'],rot=hold['rot'],**start)]
  x[:]=0.
  for j in range(1,N+1):
   t=j/N;prev=x.copy();w=ramp(t,0.,1.)
   for obj in models:
    obj.anchor=hold['pos']+np.array([6.6,-.8,-2.4])*w
    obj.margin=.105+.17*np.sin(t*np.pi)**1.4
    obj.lr={k:rotlerp(start[k],free[k][-1],.41*w)for k in fingers}
   def loss(z,model,c):
    reg=np.ones_like(z)*.29;reg[:3]=1.25
    l,g=model.cost(z,c)
    return l+np.dot(reg*(z-prev),z-prev),g+2*reg*(z-prev)
   if j==N:x[:]=0.
   else:
    for obj,c,nit in [(models[0],7.,24),(models[1],52.,32)]:
     res=minimize(loss,x,args=(obj,c),method='L-BFGS-B',jac=True,bounds=[(-3.,3.)]*3+[(-3.,3.)]*(len(x)-3),options=dict(maxiter=nit,maxcor=12))
     x=res.x
   p,r=fit.pose(x)
   records.append(dict(pos=p[hh],rot=r[hh],**{n:r[parents[n]].T@r[n]for n in fingers}))
  np.savez(O/('peel_'+kind+'_'+side+'.npz'),**{k:np.array([line[k]for line in records])for k in records[0]})
  print(kind,side,flush=True)
