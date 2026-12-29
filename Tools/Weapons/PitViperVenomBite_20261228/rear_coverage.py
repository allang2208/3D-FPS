"""Orthographic coverage helper in the approved Viper artwork frame."""
import numpy as np
def depth(verts,faces,ray,yy,zz):
    # Sight side camera. q is the crossing in the left wall's reference plane.
    side,dy,dz=ray
    q=verts.copy()
    q[:,0]*=side
    q[:,1]-=dy*(q[:,0]-11)
    q[:,2]-=dz*(q[:,0]-11)
    full=np.full((len(zz),len(yy)),-1e5)
    front=full.copy()
    valid=q[faces];lo=valid[:,:,1:].min(1);hi=valid[:,:,1:].max(1)
    for i in np.flatnonzero((lo[:,0]<=yy[-1])&(hi[:,0]>=yy[0])&(lo[:,1]<=zz[-1])&(hi[:,1]>=zz[0])):
        i0=yy.searchsorted(lo[i,0]);i1=yy.searchsorted(hi[i,0],'right')
        j0=zz.searchsorted(lo[i,1]);j1=zz.searchsorted(hi[i,1],'right')
        if i1==i0 or j1==j0:continue
        a,b,c=valid[i];b=b-a;c=c-a;det=b[1]*c[2]-b[2]*c[1]
        if abs(det)<1e-10:continue
        dy_=yy[None,i0:i1]-a[1];dz_=zz[j0:j1,None]-a[2]
        r=(dy_*c[2]-dz_*c[1])/det;s=(dz_*b[1]-dy_*b[2])/det
        val=np.where((r>=-1.e-6)&(s>=-1.e-6)&(r+s<=1.000001),a[0]+b[0]*r+c[0]*s,-1e5)
        full[j0:j1,i0:i1]=np.maximum(full[j0:j1,i0:i1],val)
        if side*det>0:front[j0:j1,i0:i1]=np.maximum(front[j0:j1,i0:i1],val)
    return full,front
YY=np.arange(7.035,59.31,.11);ZZ=np.arange(13.535,34.68,.11)
