from pathlib import Path
import os,sys,json,numpy as np,runpy
Z=Path(__file__).resolve().parent;O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
sys.path.insert(0,str(Z.parent))
import field as sdf
sdf.O=O
from hand import *

from grasp import Grasp,minimize
for kind in ['factory','ext']:
 a=source('reload' if kind=='factory' else 'reload_ext','R2/base')[132:133]
 p,r,lp,lr=chain(a);hp,hr=local(p,r,hh,mag)
 x=np.zeros(6+len(fingers)*3)
 for st,pen,it in [(5,1.1,66),(2,6.,87),(1,54.,110)]:
  f=Grasp('drum',st)
  f.lp={n:lp[n][0]for n in fingers};f.lr={n:lr[n][0]for n in fingers}
  f.anchor=hp[0]+[3.26,.66,-.18];f.orient=hr[0];f.margin=.105
  f.fields=[field(kind)]
  result=minimize(f.cost,x,args=(pen,),method='L-BFGS-B',jac=True,bounds=[(-2.43,2.43)]*3+[(-2.2,2.2)]*(len(x)-3),options=dict(maxiter=it,maxcor=20,ftol=1e-9))
  x=result.x
 p,r=f.pose(x)
 print(kind,'at',p[hh],result.fun,x[3:6])
 np.savez(O/('hold_'+kind+'.npz'),pos=p[hh],rot=r[hh],**{n:r[parents[n]].T@r[n] for n in fingers})
 print('mount',R.from_matrix(r[hh].T).as_quat(),-r[hh].T@p[hh]*.01)
