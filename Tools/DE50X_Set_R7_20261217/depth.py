from touch7 import *
from numba import njit,prange
@njit(parallel=True)
def depth(p,tri,ids,idx,mask):
    results=np.zeros((len(idx),2))
    for k in prange(len(idx)):
        a=p[idx[k]]
        largest=0.
        for l in range(len(ids)):
            if mask[k,l]==0:continue
            x,y,z=a[ids[l]]
            best=1.e6
            for q in range(len(tri)):
                i,j,h=tri[q]
                dx=a[i,0]-x;dy=a[i,1]-y;dz=a[i,2]-z
                if abs(dx)>3. or abs(dy)>3. or abs(dz)>3.:continue
                bx=a[j,0]-x;by=a[j,1]-y;bz=a[j,2]-z
                cx=a[h,0]-x;cy=a[h,1]-y;cz=a[h,2]-z
                ex,ey,ez=bx-dx,by-dy,bz-dz
                fx,fy,fz=cx-dx,cy-dy,cz-dz
                t=ex*ex+ey*ey+ez*ez
                r=fx*fx+fy*fy+fz*fz
                s=ex*fx+ey*fy+ez*fz
                u=-ex*dx-ey*dy-ez*dz;v=-fx*dx-fy*dy-fz*dz
                det=r*t-s*s
                if det>1.e-15:
                    e=(u*r-v*s)/det;f=(v*t-u*s)/det
                    if e>=0 and f>=0 and e+f<=1:
                        xx=dx+e*ex+f*fx;yy=dy+e*ey+f*fy;zz=dz+e*ez+f*fz
                        best=min(best,xx*xx+yy*yy+zz*zz)
                        continue
                for step in range(3):
                    ex,ey,ez=bx-dx,by-dy,bz-dz
                    u=min(1.,max(0.,-(ex*dx+ey*dy+ez*dz)/(ex*ex+ey*ey+ez*ez+1.e-15)))
                    xx=dx+u*ex;yy=dy+u*ey;zz=dz+u*ez
                    best=min(best,xx*xx+yy*yy+zz*zz)
                    dx,dy,dz,bx,by,bz,cx,cy,cz=bx,by,bz,cx,cy,cz,dx,dy,dz
            if best>largest:largest=best;results[k,1]=ids[l]
        results[k,0]=largest**.5
    return results
def measure(name):
    pts=np.load(work/name/'evaluated.npy','r') if name=='idle' else np.load(work/(name+'.npz'))['p']
    d=np.load(work/(name+'_inset.npz'));ii=d['ii']
    hits=depth(pts,triR,d['ids'],ii,d['mask'])
    h=np.zeros(len(pts));h[ii]=hits[:,0]
    np.save(work/name/'inset_cm.npy',h)
    print(name,'penetration mm',10*np.percentile(h,[50,95,99,100]),'frame',np.argmax(h),'max vertices',np.max(d['mask'].sum(1)),flush=True)
if __name__=='__main__':
    probe('equip')
    for name in ['equip','idle','inspect','reload']:measure(name)
