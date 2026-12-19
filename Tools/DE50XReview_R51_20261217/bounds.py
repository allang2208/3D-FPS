from core import *
from scipy.spatial import ConvexHull
mx=np.load(w/'mx.npy')
q=np.zeros((N,2,2))
for i in [0,1]:
    v=np.load(w/(names[i]+'.npz'))['co'];v=v[ConvexHull(v).vertices]
    u=transform(v,invert(mx[:,5])@mx[:,i])
    t=u[:,:,:2]*np.array([29./18,29./10.125])/-u[:,:,2:]
    if i==0:q[:,0]=t.min(1);q[:,1]=t.max(1)
    else:q[:,0]=np.minimum(q[:,0],t.min(1));q[:,1]=np.maximum(q[:,1],t.max(1))
np.save(w/'bounds.npy',q)
