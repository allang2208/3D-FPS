import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from seats import *
for key in ('OT','EX','RL'):
 g=body(key);data={}
 for x in np.arange(-310,-141,2):
  x=int(x)
  top=[]
  for y in np.arange(-28.,28.1,.5):
   z,n=high(g,x/1000.,(y+.35)/1000.)
   top.append(z*1000)
  ys=[]
  for z in np.arange(-88.,-32.1,1.):
   span=[]
   for side in (1,-1):
    hit=0.
    for nm,b in g:
     p=b.ray_cast((x*.001,.00035+side*.062,z*.001),(0.,-side,0.),.062)[0]
     if p:hit=max(hit,(p.y-.00035)*side*1000)
    span.append(hit)
   ys.append(max(span))
  data[x]=dict(top=top,ys=ys)
  if x%10==0:print(key,x,'z',round(max(top),2),'side',[(d,round(max(ys[88+d:]),2)) for d in (-76,-68,-62,-55)])
 (work/(key+'_surface.json')).write_text(json.dumps(data))
