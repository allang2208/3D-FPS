"""Pack parameterized hard-surface charts with reversible 90 degree rotations,
edge-following skyline and useful texel occupancy reports."""
import os,json,sys,pickle,math
from pathlib import Path
import numpy as np,cv2
from numba import njit
sys.path.insert(0,str(Path(__file__).resolve().parent))
from tight_uv import fit2
from concurrent.futures import ThreadPoolExecutor
tool=Path(__file__).resolve().parent;wk=tool.parents[1]/'Work'/tool.name
pk,ch,labels,pal,groups=pickle.load(open(wk/'model.pkl','rb'))
N=4096;PAD=3
previous=pickle.load((wk/'R2/uv.pkl').open('rb'))[0]
oldstats=json.loads((wk/'R2/uv_stats.json').read_text())
def pack_one(group):
 if group!=2:
  for a,b in zip(pk,previous):
   if groups[a['part']]!=group:continue
   assert a['label']==b['label'] and np.array_equal(a['f'],b['f']) and np.allclose(a['p'],b['p'],atol=.001)
   a['packed']=b['packed']
  return oldstats[group]
 rows=[]
 for o in pk:
  if groups[o['part']]!=group:continue
  order=np.argsort(o['ch']);i0=0
  for idx,n in zip(*np.unique(o['ch'],return_counts=True)):
   ids=order[i0:i0+n];i0+=n
   v=o['uv'][ids].copy().astype('d')
   p=v.reshape(-1,2)
   # Keep flat faces axis-aligned unless their area is substantially smaller at an angle.
   angle=cv2.minAreaRect(p.astype('f'))[-1]*math.pi/180
   c,s=math.cos(angle),math.sin(angle)
   v2=v@np.array([[c,-s],[s,c]])
   extent=np.ptp(p,axis=0);e2=np.ptp(v2.reshape(-1,2),axis=0)
   if np.prod(e2)<np.prod(extent)*.88:v=v2;extent=e2
   v-=v.min(axis=(0,1))
   if extent[0]<extent[1]:
    v=v[:,:,::-1].copy();v[:,:,1]=extent[0]-v[:,:,1];extent=extent[::-1]
   ar=np.abs(np.linalg.det(v[:,1:]-v[:,0:1]))*.5
   assert ar.min()>1e-12,(group,idx,ar.min())
   den=ch[idx][1]
   den=max(den,min(1.9,1./max(.1,extent[1])))
   rows.append((o,ids,v*den,extent*den,ar.sum()*den**2))
 area=sum(z[-1] for z in rows)
 best=None;low=0
 for st in ((.75,.92,.5,.58,.64,.675,.72,.82,.86,.95,.985,.1) if group==2 else (.75,.92,.62,.86,.52,.55,.1,.685,.797,.957,.903,.589,.72)):
  lowst=.0;high=.947
  for factor in [.61,.74,.81,.865,.902]+[None]*5:
   if factor is None:factor=(lowst+high)/2
   if factor>=high:continue
   if best and factor<=best[1]/N**2:lowst=factor;continue
   density=N*math.sqrt(factor/area)
   trial=fit2(rows,density,st)
   if trial:
    lowst=factor
    if best is None or trial[1]>best[1]:best=trial;low=density
   else:high=factor
 if not best:raise RuntimeError('Unpacked '+str(group))
 for ob,idx,uv in best[0]:
  if 'packed' not in ob:ob['packed']=np.zeros_like(ob['uv'])
  ob['packed'][idx]=uv
 print('ATLAS',group,len(rows),round(100*best[1]/N**2,2),'density',round(low,4),flush=True)
 return dict(texels=4096,chart_count=len(rows),polygon_coverage=best[1]/N**2,density=low,edge_pad=2)
with ThreadPoolExecutor(4) as pool:report=list(pool.map(pack_one,range(3)))
(wk/'uv_stats.json').write_text(json.dumps(report,indent=2))
with open(wk/'uv.pkl','wb') as f:pickle.dump((pk,ch,labels,pal,groups),f,protocol=4)
