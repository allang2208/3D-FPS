"""Axial anatomy at the radius, wrist and MCP joints. Preserve coverage and original seam twins."""
from pathlib import Path
import numpy as np,os
from scipy.spatial import cKDTree
r=Path(os.environ['SW_DIR'])/'Study'
rig=np.load(r/'poses.npz');rest=rig['rest'];names=rig['names'].tolist()
s=dict(np.load(Path(os.environ['SW_V9'])/'Study/surface.npz'));x=s['xyz'].astype('d');ix=s['indices'];w=s['weights'];l=s['labels']
def unit(q):return q/np.linalg.norm(q)
def smooth(u):
 u=np.clip(u,0,1)
 return u*u*(3.-2.*u)
def store(i,d):
 row=sorted([(v,h) for h,v in d.items() if v>1.e-6],reverse=True)[:4]
 total=sum(v for v,h in row)
 if not total:return
 w[i]=0;ix[i]=0
 for k,(v,h) in enumerate(row):ix[i,k]=h;w[i,k]=v/total
for side,sg in [('Left',1),('Right',-1)]:
 key='mixamorig:'+side
 arm,el,hand=[names.index(key+v) for v in ['Arm','ForeArm','Hand']]
 helper=[names.index('SW_'+side+k) for k in ['ProximalRoll','Pronation','DistalRoll','WristArc']]
 O=rest[hand,:3,3];E=rest[el,:3,3]
 u=unit(O-E);L=np.linalg.norm(O-E)
 rel=x-O;dist=rel@u;rad=np.linalg.norm(rel-dist[:,None]*u,axis=1)
 zone=np.flatnonzero((l==0)&(rad<.086)&(dist>-.225)&(dist<.18)&np.isin(ix[:,0],list(range(el,hand+16))+helper))
 for i in zone:
  t=dist[i];d=dict((int(h),float(v)) for h,v in zip(ix[i],w[i]) if v>0)
  if t>.067:
   # Remove distal cross-finger leakage without hardening the common webbing.
   b=ix[i,0]
   if hand<b<=hand+15:
    digit=(b-hand-1)//3;f=smooth((t-(.073 if digit==4 else .119))/.032)
    for j in list(d):
     if hand<j<=hand+15 and (j-hand-1)//3!=digit:
      amount=d[j]*f;d[j]-=amount;d[b]+=amount
    store(i,d)
   continue
  mass=smooth((t+.225)/.041)*(1-smooth((t-.035)/.032))
  if mass<=0: continue
  preserve={k:z for k,z in d.items() if k not in [hand,el]+helper}
  avail=1-sum(preserve.values())
  # Local section roll in the first three stations, continuous flexion through the carpus.
  knots=np.array([-L,-.153,-.082,-.037,.001,.037])
  pts=[el]+helper+[hand]
  if t<-.037:
   j=int(np.clip(np.searchsorted(knots,t)-1,0,2))
   h=np.clip((t-knots[j])/(knots[j+1]-knots[j]),0,1)
   h=.82*h+.18*smooth(h)
   ww={pts[j]:1-h,pts[j+1]:h}
  else:
   h=smooth((t+.037)/.074)
   ww={helper[2]:(1-h)**2,helper[3]:2*h*(1-h),hand:h*h}
  result=preserve.copy()
  for j in pts:result[j]=avail*mass*ww.get(j,0)+d.get(j,0)*(1-mass)
  store(i,result)
 # The innermost satin return runs behind the elbow. Share its hinge with the anatomical
 # upper arm. Leave the outer mouth, facing seam and all embroidered return twins attached.
 lid=s['parts'].tolist().index('SW_15_'+side+'Facing')
 sel=np.flatnonzero(l==lid);q=sel.reshape(2,33,180)
 orig=x[sel].copy()
 base=rest[arm,:3,3];tangent=unit(E-base)
 for row in range(1,33):
  blend=.26*smooth(row/32.)
  for i in q[:,row].ravel():
   v=x[i]-E;v-=tangent*np.dot(v,tangent)
   x[i]+=.011*blend*unit(v)
   # Shift the inner lip from the hanging rail toward the elbow rail without
   # introducing a fifth influence and without changing either seam edge.
   z=dict((int(h),float(q)) for h,q in zip(ix[i],w[i]) if q>0)
   for h in list(z):
    if names[h].endswith('_1') and h-1 in z:
     amount=z[h]*.34*blend
     z[h]-=amount;z[h-1]+=amount
   store(i,z)
 braid=np.flatnonzero(l==s['parts'].tolist().index('SW_12_Braid'))
 ds,ids=cKDTree(orig).query(x[braid])
 for i,k in zip(braid[ds<.004],ids[ds<.004]):
  if k%5940//180<1:continue
  j=sel[k];x[i]+=x[j]-orig[k];ix[i]=ix[j];w[i]=w[j]
# Add a little bias ease in the front shoulder inset. Both shells and their return
# use the same displacement. Its lower and side sleeve seams stay pinned.
insert=np.flatnonzero(l==s['parts'].tolist().index('SW_18_LeftInset')).reshape(2,2,20,33)
for row in range(1,19):
 for col in range(1,33):
  a=insert[:,0,row,col]
  u=smooth((col-13)/19.)*np.sin(np.pi*row/19.)**2
  x[a]+=np.array([.008,-.019,.002])*u
# Preserve a compatible affine map across the two narrow webs of the scanned hands.
# Neighbor smoothing is restricted to the same skin sheet by geodesic adjacency.
T=np.load(r/'faces.npz')['SW_Ivory']
for patch,dist in [([75507,37265,37298,37149,37221,37142],.007),([75549,75136,75096,75150,75279,75240],.005)]:
 ref={}
 for v0 in patch:
  for j,h in zip(ix[v0],w[v0]):
   if h>0:ref[int(j)]=ref.get(int(j),0.)+float(h)/len(patch)
 near=set(patch)
 for ring1 in range(2):near.update(T[np.isin(T,list(near)).any(axis=1)].ravel().tolist())
 for i in near:
  alpha=1-smooth(np.min(np.linalg.norm(x[patch]-x[i],axis=1))/dist)
  if alpha<=0:continue
  row={j:v*alpha for j,v in ref.items()}
  for j,h in zip(ix[i],w[i]):
   if h>0:row[int(j)]=row.get(int(j),0.)+(1-alpha)*h
  store(i,row)
s['xyz']=x.astype('f')
np.savez(r/'surface.npz',**s)
