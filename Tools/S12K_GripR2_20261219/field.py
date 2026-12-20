"""Voxelise triangle surfaces by signed scan conversion along three independent axes. Coordinates in UE cm."""
from pathlib import Path
import sys,os,json
import numpy as np
from numba import njit
from scipy.ndimage import distance_transform_edt, map_coordinates, binary_fill_holes
Z=Path(__file__).resolve().parent;P=Z.parents[1];O=P/'Work'/Z.name
Q=P/'SourceAssets'
def read(f):return json.loads(f.read_text('utf-8-sig'))
@njit(cache=True)
def raster(v,t,out):
 for face in t:
  p,q,r=v[face[0]],v[face[1]],v[face[2]]
  a=q-p;b=r-p
  det=a[0]*b[1]-b[0]*a[1]
  if abs(det)<1.e-10:continue
  for i in range(int(np.ceil(min(p[0],q[0],r[0]))),int(np.floor(max(p[0],q[0],r[0])))+1):
   for j in range(int(np.ceil(min(p[1],q[1],r[1]))),int(np.floor(max(p[1],q[1],r[1])))+1):
    u=((i-p[0])*b[1]-(j-p[1])*b[0])/det;w=((j-p[1])*a[0]-(i-p[0])*a[1])/det
    if min(u,w,1-u-w)<0.:continue
    z=p[2]+u*a[2]+w*b[2];out[i,j,int(np.ceil(z))]+=1 if det>0 else -1
def build(name,v,t,h):
 lo=v.min(0)-.9-np.array([.023,.011,.009]);shape=np.ceil((v.max(0)-lo+.95)/h).astype(int)
 pts=(v-lo)/h;votes=np.zeros(shape,dtype='i1')
 for k in range(3):
  order=np.roll(np.arange(3),k)
  a=np.zeros(shape[order],dtype='i2')
  raster(np.ascontiguousarray(pts[:,order]),np.asarray(t),a)
  votes+=np.transpose(a.cumsum(axis=2,dtype='i2')!=0,np.argsort(order))
 inside=binary_fill_holes(votes>=2)
 d=np.where(inside,.5-distance_transform_edt(inside),distance_transform_edt(~inside)-.5)*h
 np.savez(O/(name+'_field.npz'),sdf=d.astype('f'),lo=lo,h=h)
 print(name,shape,round(inside.sum()*h**3,2),flush=True)
class Field:
 def __init__(self,name):
  a=np.load(O/(name+'_field.npz'));self.vox=a['sdf'];self.lo=a['lo'];self.h=float(a['h'])
 def __call__(self,p):
  x=(p.reshape(-1,3)-self.lo)/self.h
  return map_coordinates(self.vox,x.T,order=1,mode='constant',cval=5.).reshape(p.shape[:-1])
 def grad(self,p):
  return np.stack([(self(p+d)-self(p-d))/(2*self.h) for d in np.eye(3)*self.h],-1)
if __name__=='__main__':
 for name in ['fore','drum','angled','vertical','canted','prism','tactical_vertical','body']:
  if (O/(name+'_field.npz')).exists():continue
  if name in ('fore','body'):
   j=read(Q/'Saiga12KClosure20261018/Authoring/active_ue_gun.json')
   v=np.array(j['positions']);t=np.array(j['triangles'])
   filt=['Handguard','GasTube'] if name=='fore' else ['Body','Bolt','ReceiverCover','MagRelease','Trigger','RearGrip','Safety']
   t=t[np.isin(j['parts'],filt)];un,idx=np.unique(t,return_inverse=True);v=v[un];t=idx.reshape(-1,3)
  else:
   if not (O/(name+'.json')).exists():continue
   j=read(O/(name+'.json'));v=np.array(j['positions']);t=np.array(j['triangles'])
  build(name,v,t,.066 if name=='drum' else .11 if name=='body' else .05)
