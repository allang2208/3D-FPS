"""Estimate occupied volume from actual mounted meshes and measured hand skin."""
from motion import *
from scipy.ndimage import distance_transform_edt, map_coordinates,binary_fill_holes,maximum_filter
from numba import njit
step=.001
low=np.array([-.06,-.29,-.16])
size=(155,225,200)
@njit
def vox(points,tri,vol):
    mn=np.full((vol.shape[1],vol.shape[2]),10000.)
    mx=np.full(mn.shape,-10000.)
    for f in tri:
        a,b,c=points[f[0]],points[f[1]],points[f[2]]
        v=b-a;w=c-a
        det=v[1]*w[2]-v[2]*w[1]
        if abs(det)<1.e-10:continue
        for i in range(max(0,int(min(a[1],b[1],c[1]))),min(vol.shape[1],int(max(a[1],b[1],c[1]))+1)):
            for j in range(max(0,int(min(a[2],b[2],c[2]))),min(vol.shape[2],int(max(a[2],b[2],c[2]))+1)):
                r=((i-a[1])*w[2]-(j-a[2])*w[1])/det
                s0=((j-a[2])*v[1]-(i-a[1])*v[2])/det
                if r<-.0001 or s0<-.0001 or r+s0>1.0001:continue
                p=a[0]+v[0]*r+w[0]*s0
                mn[i,j]=min(mn[i,j],p);mx[i,j]=max(mx[i,j],p)
    for i in range(vol.shape[1]):
        for j in range(vol.shape[2]):
            for k in range(max(0,int(np.round(mn[i,j]))),min(vol.shape[0],int(np.round(mx[i,j]))+1)):
                vol[k,i,j]=1
def points(p):
    w=R['w']
    return np.einsum('vij,vj->vi',(w@(p@inv(rest)).reshape(len(ns),16)).reshape(-1,4,4),np.column_stack((R['co'],np.ones(len(w)))))[:,:3]
def field(fam):
    path=D/('shape_'+fam+'.npy')
    if path.is_file():return np.load(path)
    b=R['w'].argmax(1);a,_,_=load(fam)
    m=points(inv(a[g])@a);vol=np.zeros(size,'u1')
    for j,n in enumerate(ns):
        if n.startswith('WPN_') and n!='WPN_Loader':
            tri=R['tri'][(b[R['tri']]==j).all(1)]
            if len(tri):vox((m-low)/step,tri,vol)
    for k in ([fam,'tactical_vertical'] if fam=='vertical' else [fam]):
        e=np.load(D/('grip_'+k+'.npz'))
        vox((e['co']-low)/step,e['tri'],vol)
    dist=(distance_transform_edt(1-vol)-distance_transform_edt(vol)).astype('f')
    np.save(path,dist)
    return dist
def depth(dist,pts):
    return map_coordinates(dist,((pts-low)/step).T,order=1,cval=32.,mode='constant')
def mesh():
    w=R['w'];co=R['co']
    mask=np.isin(w.argmax(1),fingers+[h])
    name=np.array([ns[i].split('_')[0] for i in w[mask].argmax(1)])
    w=w[mask];ids=np.where(w.max(0)>0)[0]
    w=w[:,ids].astype('d')
    x=np.c_[co[mask],np.ones(len(w))]
    def skin(p):
        m=(w@(p[ids]@inv(rest[ids])).reshape(len(ids),16)).reshape(-1,4,4)
        return np.einsum('vij,vj->vi',m,x)[:,:3]
    return name,skin
if __name__=='__main__':
    labels,skin=mesh()
    for f in families:
        dist=field(f);q,t=create(f)
        print(f,'PAD  thumb index middle ring pinky hand     depth(mm)',flush=True)
        for i in [0,2,3,4,5,6,7,8,9,10]:
            pts=skin(inv(q[i,g])@q[i]);dd=depth(dist,pts)
            peaks=[round(float(dd[labels==k].min()),1)for k in (*digits,'hand')]
            print(i,peaks,'sum_sq',int(np.sum(np.minimum(dd,0)**2)),flush=True)
