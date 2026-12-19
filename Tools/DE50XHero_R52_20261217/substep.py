from base import *
from scipy.spatial.transform import Slerp
from scipy.interpolate import PchipInterpolator,CubicSpline
d=np.load(out/'locked.npz');m=d['m'].astype('d');p=d['p']
def evaluate(subdiv):
    t=np.arange(127);ss=np.arange(126*subdiv+1,dtype='d')/subdiv
    a=np.tile(np.eye(4),(len(ss),6,1,1))
    for j in range(6):
        sel=t[norm(m[:,j,:3,0])>.5];ts=np.clip(ss,sel[0],sel[-1])
        a[:,j,:3,:3]=Slerp(sel,Rotation.from_matrix(m[sel,j,:3,:3]))(ts).as_matrix()
        a[:,j,:3,3]=PchipInterpolator(sel,m[sel,j,:3,3])(ts)
        a[(ss<sel[0])|(ss>sel[-1]),j]=M(np.eye(3)*1.e-5,[0,0,-90])
    sel=np.arange(29,len(t));tau=ss[ss>=29.]
    relative=invert(m[sel,0])@m[sel,4]
    z=np.tile(np.eye(4),(len(tau),1,1))
    z[:,:3,:3]=Slerp(sel,Rotation.from_matrix(relative[:,:3,:3]))(tau).as_matrix()
    z[:,:3,3]=PchipInterpolator(sel,relative[:,:3,3])(tau)
    a[ss>=29,4]=a[ss>=29,0]@z
    a[ss<12.001,3]=a[ss<12.001,0]@rest
    a[ss>=72.,4]=a[ss>=72.,0]@rest
    # Preserve rotation at subframes instead of linearly shrinking skin around the edge of a curved path.
    u=transform(p,invert(m[:,0]))
    q=np.empty((len(ss),V,3),'f')
    for i in range(0,V,1720):
        e=slice(i,i+1720)
        q[:,e]=PchipInterpolator(t,u[:,e])(ss)
    q=transform(q,a[:,0]).astype('f')
    # The left hand has a separate transport space in the middle interval.
    sel=np.arange(29,79)
    k=np.where((ss>=29)&(ss<=78))[0]
    for i in range(0,len(LI),1960):
        ix=LI[i:i+1960]
        sub=transform(p[sel][:,ix],invert(m[sel,4]))
        new=transform(PchipInterpolator(sel,sub)(ss[k]),a[k,4])
        q[k[:,None],ix]=new
    a[::subdiv]=m;q[::subdiv]=p
    return q,a.astype('f')
if __name__=='__main__':
    p,m=evaluate(3)
    np.savez(out/'motion.npz',p=p,m=m)
    ix=np.r_[0:len(m)];ix=ix[ix%3!=0]
    np.savez(out/'interp.npz',p=p[ix],m=m[ix],ids=ix)
