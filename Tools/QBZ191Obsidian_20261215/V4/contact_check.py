import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parents[1]
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name/'V4'
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V4'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V4'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'

import pickle
from mathutils.bvhtree import BVHTree
pk=pickle.load(open(wk/'uv.pkl','rb'))[0]
items=[]
def join(p,a,b):
 a=parent(p,a);b=parent(p,b)
 if a!=b:p[max(a,b)]=min(a,b)
def parent(p,a):
 while p[a]!=a:
  p[a]=p[p[a]];a=p[a]
 return a
for b in pk:
 v,f=b['p'],b['f'];idx=list(range(len(v)))
 for i,j,k in f.tolist():join(idx,i,j);join(idx,i,k)
 comp=np.array([parent(idx,i) for i in range(len(idx))])
 which=comp[f[:,0]]
 for i in np.unique(which):
  t=f[which==i];ids,tlocal=np.unique(t.ravel(),return_inverse=True)
  a=v[ids];items.append((b['part'],b['label'],a.min(0),a.max(0),BVHTree.FromPolygons(a.tolist(),tlocal.reshape(-1,3).tolist(),all_triangles=True),a))
at=np.array([o[2] for o in items]);end=np.array([o[3] for o in items])
adj=list(range(len(items)));touches=set()
for i,ob in enumerate(items):
 overlaps=np.all((at<=end[i]+.14)&(end>=at[i]-.14),axis=1)
 for j in np.nonzero(overlaps[:i])[0]:
  if parent(adj,i)==parent(adj,j) and items[i][0]==items[j][0]:continue
  aa=ob[4];bb=items[j][4]
  hit=bool(aa.overlap(bb))
  if not hit:
   # Interleaved collars may be fully nested at a joint.
   for z,w in [(ob,items[j]),(items[j],ob)]:
    v=z[5][::max(1,len(z[5])//12)]
    if np.any((v< w[2]-.14)|(v>w[3]+.14)) and not np.any(np.all((v>=w[2]-.14)&(v<=w[3]+.14),axis=1)): continue
    dis=[w[4].find_nearest(vv,.14)[3] for vv in v]
    if any(d is not None for d in dis):hit=True;break
  if hit:
   join(adj,i,j)
   if ob[0]!=items[j][0]:touches.add(tuple(sorted([ob[0],items[j][0]])))
cc={}
for i,ob in enumerate(items):cc.setdefault(parent(adj,i),[]).append(i)
print('ISLANDS',len(items),'clusters',len(cc),'links',sorted(touches))
for ix in sorted(cc.values(),key=len,reverse=True):
 print('cluster',len(ix),','.join({items[k][1][:2] for k in ix}),np.round(at[ix].min(0),1),np.round(end[ix].max(0),1))
