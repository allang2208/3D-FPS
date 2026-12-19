from common11 import *
from thumb11 import blend_rot
# Correct the palm heel as contact transfers from fingers to the bottom rim, then remove
# a small discontinuity where the interpolated forearm meets the untouched tail.
def solve():
    a=np.load(root11/'emptyInitial.npz');p=a['p'];b=a['bones'];m=a['m']
    for i in range(173,204):
        h=inv(m[i,3]);v=xform(p[i],h)
        x,y,z=v.T
        amp=smooth(173.,179.,i)*smooth(204.,194.,i)
        strength=smooth(.8,-.13,z)*smooth(-2.4,-1.0,z)*smooth(4.1,2.0,abs(y))*smooth(3.,1.22,abs(x))*(~right)
        near=np.flatnonzero(strength>.005)
        u=v[near]
        if not len(u):continue
        g=sdf(u)
        normal=unit(np.array([sdf(u+j)-sdf(u-j) for j in np.eye(3)*.045]).T)
        delta=np.zeros_like(v);delta[near]=-normal*np.clip(g-.062,0.,.29)[:,None]*strength[near,None]
        for _ in range(6):delta+=.43*(W@delta-delta)
        p[i]+=delta@m[i,3,:3,:3].T*amp
    sub=slice(173,204);tmp=p[sub].copy()
    project(tmp,m[sub],.041,(3,0,3),5);envelope(tmp,m[sub],(3,0),.059)
    p[sub,~right]=tmp[:,~right]
    src=np.load(w9/'empty.npz');base=src['p'];old=src['bones'];matr=src['m']
    for f in range(324,350):
        t=smooth(324.,349.,f)
        rot=matr[f,0]@inv(m[f,0])
        R=blend_rot(np.eye(3),rot[:3,:3],t)
        anchor=np.array([0,35.,-13.,1.])
        center=(m[f,0]@anchor)[:3]
        offset=(matr[f,0]@anchor)[:3]-center
        mat1=mat(R,center+t*offset-R@center)
        p1=xform(p[f],mat1)
        p0=xform(base[f],mat1@inv(rot))
        p[f]=p1+(p0-p1)*t
        q=mat1@b[f];end=mat1@inv(rot)@old[f]
        b[f,:,:3,:3]=turn(q[:,:3,:3],end[:,:3,:3],t)
        b[f,:,:3,3]=q[:,:3,3]+t*(end[:,:3,3]-q[:,:3,3])
        m[f,:4]=mat1@m[f,:4]
        m[f,5,:3,:3]=blend_rot(m[f,5,:3,:3],matr[f,5,:3,:3],t)
        m[f,5,:3,3]+=t*(matr[f,5,:3,3]-m[f,5,:3,3])
    np.savez(root11/'empty.npz',p=p,bones=b,m=m,contact=a['contact'])
if __name__=='__main__':
    if not (root11/'emptyInitial.npz').exists():shutil.copyfile(root11/'empty.npz',root11/'emptyInitial.npz')
    solve()
