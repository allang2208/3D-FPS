"""Contact fields for the two animated hands in the presentation scene."""
from pathlib import Path
import numpy as np
from scipy.ndimage import distance_transform_edt as edt, gaussian_filter, map_coordinates
from numba import njit
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).parent.name
O=np.array([-5.05,25.41,-23.06]);step=.054
@njit
def heights(points,faces):
    nx,ny,nz=190,352,313
    field=np.zeros((nx,ny,nz),np.int16)
    for t in faces:
        ax,ay,az=points[t[0]]
        bx,by,bz=points[t[1]]
        cx,cy,cz=points[t[2]]
        det=(by-ay)*(cz-az)-(bz-az)*(cy-ay)
        if abs(det)<1.e-7:continue
        for j in range(max(0,int(np.ceil(min(ay,by,cy)))),min(ny,int(max(ay,by,cy))+1)):
            for k in range(max(0,int(np.ceil(min(az,bz,cz)))),min(nz,int(max(az,bz,cz))+1)):
                a=((j-ay)*(cz-az)-(k-az)*(cy-ay))/det
                b=((by-ay)*(k-az)-(bz-az)*(j-ay))/det
                if min(a,b)>=0 and a+b<=1:
                    i=int(np.ceil(ax+(bx-ax)*a+(cx-ax)*b))
                    if i<nx:field[max(i,0),j,k]+=1 if det<0 else -1
    return field
def volume(label):
    mesh=np.load(out/'props.npz')
    hits=heights((mesh[label]-O)/step,mesh['tri'])
    inside=hits.cumsum(axis=0)>0
    d=edt(~inside).astype('f')-edt(inside).astype('f')
    d=(d-.5*np.sign(d))*step
    np.save(out/(label+'.npy'),gaussian_filter(d,.97))
class Surface:
    def __init__(self,label='R3'):
        self.d=np.load(out/(label+'.npy'))
        self.g=np.gradient(self.d,step)
    def sample(self,p,gradient=True):
        q=((p-O)/step).T
        d=map_coordinates(self.d,q,order=1,mode='constant',cval=5.)
        if not gradient:return d
        v=np.stack([map_coordinates(g,q,order=1,mode='nearest') for g in self.g],axis=1)
        v/=np.maximum(np.linalg.norm(v,axis=1)[:,None],.0001)
        return d,v
if __name__=='__main__':
    for tag in ['R3','R2']:volume(tag)
