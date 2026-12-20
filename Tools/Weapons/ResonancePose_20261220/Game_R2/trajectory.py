from kin import *
from scipy.spatial.transform import Rotation
def align(a,b):
    a=unit(a);b=unit(b);return rot(np.r_[np.cross(a,b),1.+a@b])
def interp(A,B,alpha):
    q=Rotation.from_matrix(B[:,:3,:3]@A[:,:3,:3].transpose(0,2,1))
    r=Rotation.from_rotvec(q.as_rotvec()*np.asarray(alpha).reshape(-1,1)).as_matrix()
    out=A.copy();out[:,:3,:3]=r@A[:,:3,:3];return out
def compose(L):
    G=L.copy()
    for i in range(1,20):G[i]=G[parent[i]]@L[i]
    return G
def between(G,H,t):
    a=local(G);b=local(H);c=interp(a,b,t);c[0,:3,3]+=t*(b[0,:3,3]-a[0,:3,3]);return compose(c)
def rest(n,H):
    # Unroll the pads around the inner edge, then extend through the aperture.
    P=H.copy()
    h=Hand(n);surf=h.skin(H)
    aperture=np.array([[187.,-23.],[196.,-45.],[205.,-66.],[211.,-86.]])
    if n.startswith(('super90','m870')):aperture[:,0]+=2.
    for i,(a,b,c) in enumerate(chains):
        xyz=H[[a,b,c],:3,3]
        v=surf[h.group==c]-xyz[2];ids=np.argsort(v@unit(v.mean(0)))[-12:]
        tip=v[ids].mean(0)
        q,h1,h2=xyz[0],xyz[1]-xyz[0],xyz[2]-xyz[1]
        if i==4:
            # The thumb stays outside the rear web.
            for j in (a,b,c):P[j,:3,:3]=Rotation.from_rotvec([.06,-.065,.14]).as_matrix()@H[j,:3,:3]
            continue
        goal=np.r_[0.,aperture[i]]
        U=unit(goal-q)
        V=unit(np.array([-1.,.03,-.035]))
        W=unit(np.array([-1.,-.13,-.07]))
        P[a,:3,:3]=align(h1,U)@H[a,:3,:3]
        P[b,:3,:3]=align(h2,V)@H[b,:3,:3]
        P[c,:3,:3]=align(tip,W)@H[c,:3,:3]
    return P
def initial(n,H):
    P=rest(n,H);L=local(H)
    rows=[]
    for open0,side,move,raise0 in [(0.,0.,0.,0.),(.34,.2,.7,.2),(.72,.85,1.1,.4),(1.,4.,1.55,.6),(1.,24.,1.8,.4),(1.,55.,1.2,0.),(1.,87.,.5,-1.),(1.,125.,0.,-4.)]:
        q=interp(H,P,open0);q[0,:3,3]+=np.array([side,move,raise0])
        for j in range(1,20):q[j,:3,3]=q[parent[j],:3,3]+q[parent[j],:3,:3]@L[j,:3,3]
        rows.append(q)
    return np.stack(rows)
def held(n):
    return np.load(tmp/(n+'_held.npz'))['T']
if __name__=='__main__':
    for n in plan:
        T=held(n)
        np.save(tmp/(n+'_seed.npy'),initial(n,T))
