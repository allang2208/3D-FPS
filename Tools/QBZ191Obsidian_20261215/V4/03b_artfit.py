"""Last side-art pass. Apply one smooth field to all trim, transparent surfaces,
and the underlying display volumes, keeping the UVs and top anchor unchanged."""
from pathlib import Path
import numpy as np, pickle
from scipy.interpolate import PchipInterpolator
tool=Path(__file__).resolve().parents[1]
wk=tool.parents[1]/'Work'/tool.name/'V4'
def ease(a):
 a=np.clip(a,0,1)
 return a*a*(3-2*a)
file=wk/'uv.pkl'
rows=pickle.load(file.open('rb'))
for p in rows[0]:
 if p['part'] not in ('04_MAG','05_GRIP') or 'artfit' in p:continue
 a=p['p']
 x=1347.-a[:,0].astype(float);y=a[:,1].astype(float)
 if p['part']=='04_MAG':
  left=PchipInterpolator([377,400,430,475,515,555,575,600,635,660],[558,563,569,578,590,607,617,632,653,667])(y)
  s=ease((x-left-3.)/96.)
  end=ease((y+.755*(x-662)-609.)/43.)
  # The illustrated cuff leans back slightly and the base steps down in front.
  dx=(-(2.12+1.64*ease((y-502.)/70.))+s*(4.13-2*ease((y-461.)/69.)))*(1-end)+end*(-.5+1.6*s)
  dy=end*(.23+5.06*ease((x-659.)/67.))
  a[:,0]-=dx*ease((y-382.)/21.)
  a[:,1]+=dy
 else:
  k=ease((y-392.)/28.)*(1.-ease((y-514.)/39.))
  w=ease((x+.45*(y-480.)-349.)/61.)
  a[:,0]-=k*((1-w)*1.88-w*2.13*ease((y-443.)/27.))
  a[:,1]-=ease((y-519.)/22.)*(1.-ease((x-325.)/52.))*1.41
 p['artfit']=True
with file.open('wb') as fp:pickle.dump(rows,fp,protocol=4)
