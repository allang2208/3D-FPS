from prepare import *
step=.055
grid0=np.array([-5.,-6.,-17.])
def make():
 m=np.load(V/'mag.npz')
 shape=np.ceil(([5.,12.,6.]-grid0)/step).astype(int)
 v=(m['v']-grid0)/step
 a,b=planes(v[:,[1,0,2]][m['f']],shape[1],shape[2])
 x=np.arange(shape[0])[:,None,None]
 occ=(a[None,:,:]<=x)&(b[None,:,:]>=x)
 outside=distance_transform_edt(~occ).astype(np.float32)
 inside=distance_transform_edt(occ).astype(np.float32)
 val=gaussian_filter(((outside-inside)+np.where(occ,.5,-.5))*step,.8).astype(np.float32)
 np.save(V/'field.npy',val)
if __name__=='__main__':make()
field=np.load(V/'field.npy')
def md(v):
 u=(v-grid0)/step;z=np.clip(u,0,np.array(field.shape)-1.001)
 return map_coordinates(field,z.T,order=1)+np.linalg.norm(u-z,axis=1)*step
def info(p):
 d=md(skin(p))
 return np.round([d.min(),*[d[(lab>=k)&(lab<=k+2)].min() for k in (10,13,16,19,22)]],2)
if __name__=='__main__':
 for i in range(0,270,2):
  d=info(local[i])
  if d[0]<1. and (i<=76 or i>=210 or not i%10):print(i/2,d)
