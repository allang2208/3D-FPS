from core import *
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares
from time import monotonic
def finger_axes(T):
    m=T[:,:3,3]
    axis=[]
    for j,(a,b,c) in enumerate(chains):
        u=unit(m[b]-m[a]);v=unit(m[c]-m[b])
        hinge=unit(np.cross(u,v));apart=unit(np.cross(hinge,u))
        axis.append(np.stack([hinge,apart,u]))
    return np.stack(axis)
def mat(C,R):
    t=np.eye(4);t[:3,:3]=R;t[:3,3]=C-R@C
    return t
def fk(T,axes,x):
    # Gun-local wrist translation and swing. Fingers articulate around their own joint centres.
    origin=T[ix['middle_01_l'],:3,3]*.64+T[0,:3,3]*.36
    deg=np.pi/180.
    R=Rotation.from_rotvec(deg*x[3:6]).as_matrix()
    tr=mat(origin,R);tr[:3,3]+=x[:3]
    f=x[6:31].reshape(5,5)
    rots=Rotation.from_rotvec(np.concatenate([np.einsum('ni,nij->nj',f[:,:3],axes),f[:,3:4]*axes[:,0],f[:,4:5]*axes[:,0]])*deg).as_matrix().reshape(3,5,3,3)
    G=tr@T
    for j,(a,b,c) in enumerate(chains):
        grip=tr
        if j==3:
            grip=tr@mat(T[13,:3,3],Rotation.from_rotvec([0,x[31]*deg,x[32]*deg]).as_matrix())
            G[13]=grip@T[13]
        T1=grip@mat(T[a,:3,3],rots[0,j]);G[a]=T1@T[a]
        T2=T1@mat(T[b,:3,3],rots[1,j]);G[b]=T2@T[b]
        T3=T2@mat(T[c,:3,3],rots[2,j]);G[c]=T3@T[c]
    return G
def neighbours(hand):
    v=hand.skin(hand.T)
    idx=np.arange(len(v));pairs=[]
    for i in range(5):
        a=idx[np.isin(hand.group,chains[i])]
        for j in range(5):
            if i==j:continue
            b=idx[np.isin(hand.group,chains[j])]
            dist,ni=cKDTree(v[b]).query(v[a],k=3)
            valid=(dist<16)&(dist>.12)
            row,col=np.where(valid)
            pairs.extend(zip(a[row],b[ni[row,col]]))
    L,J=np.unique(np.sort(np.asarray(pairs),axis=1),axis=0).T
    d=v[L]-v[J];gap=np.linalg.norm(d,axis=1)
    return L,J,d/gap[:,None],np.minimum(.92*gap,1.62)
def load_fit(n,scale):
    db=np.load(w/f'grip_{n}_{scale}.npz')
    d,lo,step=db['d'],db['lo'],db['step']
    def measure(p):
        return map_coordinates(d,((p-lo)/step).T,order=1,mode='nearest',output=np.float64)
    return measure
def run(n,sc,tag,base=None,margin=.85,verbose=True):
    start=monotonic();hand=Hand(n);T=hand.T
    hs=[hand,Hand(n,'skin')]
    axes=finger_axes(T)
    measure=load_fit(n,sc)
    vs=np.concatenate([h.A for h in hs]);groups=np.concatenate([h.group for h in hs])
    segs=[];offset=0
    for item in hs:
        a,b,e,l=neighbours(item)
        segs.append((a+offset,b+offset,e,l));offset+=len(item.group)
    a,b,e,l=map(np.concatenate,zip(*segs))
    # Limit the residual count without losing the closest points to each adjacent digit.
    ordered=np.arange(len(a));keep=(ordered%3==0)|(l<1.3)
    a,b,e,l=[k[keep] for k in (a,b,e,l)]
    prior=T[:,:3,3]
    lim=np.array([19,19,16,17,18,18]+[25,15,17,27,21]*3+[32,34,24,35,29]+[36,28,26,29,24]+[17,13],float)
    # Projected knuckle spacing and crease positions are protected even when solving for a thinner palm.
    dir0=unit(prior[chains[2,2]]-prior[chains[0,2]])
    skin_in=[np.flatnonzero(hand.group==k) for k in chains[:3,1:].ravel()]
    skin_in += [np.where(np.isin(hand.group,[1,5,9]))[0],np.where(np.isin(hand.group,chains[-1,1:]))[0]]
    X0=np.zeros(len(lim))
    X0[21:26]=[-16.,16.,0.,-18.,-8.]
    X0[31:]=[-7.,-4.]
    X0[19]=-11.
    target=prior[chains[3:]].copy()
    target[0]+=np.array([[5.,2.,-7.],[-5.,2.,-11.],[-9.,-4.,-15.]])
    target[1]+=np.array([[4.,2.,1.],[3.,6.,3.],[0.,10.,0.]])
    scale=np.array([[.19,.15,.17],[.14,.12,.19],[.16,.18,.22],[.095,.1,.1],[.10,.11,.115],[.16,.16,.15]])
    pen=np.r_[np.full(21,2.55),np.full(5,5.),np.full(5,3.2),3.4,3.5]
    pen[[9,19]]=6.
    X0[9]=-13.
    X0[21]=-23.
    X0[22]=19.
    X0[19]=-12.
    pen[21]=16.
    pen[22]=9.
    pen[9]=10.
    pen[19]=8.
    target[0]+=np.array([[3.,2.,-2.],[1.,-.5,-2.],[3.,-1.,2.]])
    def pose(x):return fk(T,axes,x)
    def details(x):
        G=pose(x);p=vs@G[:,:3].transpose(0,2,1).reshape(-1,3)
        gap=measure(p)
        return p,G,gap
    def costs(x):
        p,G,gap=details(x)
        # Active contact pairs use the original tangent plane in the moving palm frame.
        C=G[0,:3,:3]@T[0,:3,:3].T
        dp=np.einsum('ij,ij->i',p[a]-p[b],e@C.T)
        v=G[:,:3,3]
        mid=v[chains[:3]]
        sep=np.diff(mid,axis=0)@dir0
        key=mid-prior[chains[:3]]
        pads=np.array([np.partition(gap[g],6)[:6].mean() for g in skin_in])
        return np.concatenate([np.minimum(gap-margin,0.)*3.,np.minimum(dp-l,0.)*1.5,
            np.minimum(sep-[18.,22.,22.],0.).ravel()*4.5,
            np.maximum(pads-[1.8,1.0,1.8,1.0,1.8,1.,1.,2.],0.)*[.42,.85,.42,.85,.42,.85,1.3,.42],
            np.maximum(mid[:,2,0]-(prior[chains[:3,2],0]+6.),0.)*.9,
            (key*[.08,.2,.20]).ravel(),((v[chains[3:]]-target).reshape(-1,3)*scale).ravel(),(x-X0)/lim*pen])
    def jac(x):
        # Exact LBS Jacobian is linear in the small set of component-space joint matrices.
        p,G,gap=details(x)
        j=np.zeros((len(x),len(G),3,4))
        h=.0002
        for k in range(len(x)):
            xx=x.copy();xx[k]+=h
            j[k]=(pose(xx)[:,:3]-G[:,:3])/h
        g=np.zeros((len(x),len(p)+len(a)+6+8+3+27+18+len(x)))
        active=np.flatnonzero(gap<=margin+.02)
        # Distance direction in grip coordinates.
        grad=np.array([(measure(p[active]+delta)-measure(p[active]-delta))/.18 for delta in np.eye(3)*.09]).T
        def dv(idx):return (vs[idx]@j.transpose(1,3,0,2).reshape(len(T)*4,-1)).reshape(len(idx),-1,3)
        g[:,active]=np.einsum('ij,ikj->ki',grad,dv(active))*3.
        of=len(p)
        C=G[0,:3,:3]@T[0,:3,:3].T
        dp=np.einsum('ij,ij->i',p[a]-p[b],e@C.T)
        act=np.flatnonzero(dp<=l+.015)
        if len(act):
            ids=a[act];ids2=b[act];V=p[ids]-p[ids2]
            dC=j[:,0,:,:3]@T[0,:3,:3].T
            g[:,of+act]=(np.einsum('ikj,ij->ki',dv(ids)-dv(ids2),e[act]@C.T)+np.einsum('ij,kjl,il->ki',V,dC,e[act]))*1.5
        of+=len(a)
        v=G[:,:3,3];mid=v[chains[:3]]
        dvj=j[:,:,:,3];m=dvj[:,chains[:3]]
        g[:,of:of+6]=((np.diff(m,axis=1)@dir0)*((np.diff(mid,axis=0)@dir0)<=[18.,22.,22.])).reshape(len(x),6)*4.5
        of+=6
        for i,xs in enumerate(skin_in):
            ids=xs[np.argpartition(gap[xs],6)[:6]]
            if gap[ids].mean()>[1.8,1.,1.8,1.,1.8,1.,1.,2.][i]:
                dg=np.array([(measure(p[ids]+delta)-measure(p[ids]-delta))/.18 for delta in np.eye(3)*.09]).T
                g[:,of+i]=np.einsum('ij,ikj->k',dg,dv(ids))/6*[.42,.85,.42,.85,.42,.85,1.3,.42][i]
        of+=8;g[:,of:of+3]=m[:,:,2,0]*(mid[:,2,0]>=prior[chains[:3,2],0]+6.)*.9
        of+=3;g[:,of:of+27]=(m*[.08,.2,.20]).reshape(len(x),27)
        of+=27;g[:,of:of+18]=(dvj[:,chains[3:]].reshape(len(x),6,3)*scale).reshape(len(x),18)
        of+=18;g[:,of:]=np.diag(pen/lim)
        return g.T
    x=X0.copy() if base is None else np.asarray(base)
    res=least_squares(costs,x,jac=jac,bounds=(-lim,lim),max_nfev=95,ftol=.00007,xtol=.00004)
    p,G,gap=details(res.x)
    name=n+'_'+tag
    np.savez(w/(name+'.npz'),T=G,x=res.x,sc=sc,loss=res.cost,gloves=p[:len(hand.v)],skin=p[len(hand.v):])
    print(name,'cost',round(res.cost,2),'gap',gap.min().round(2),'step',res.nfev,'elapsed',round(monotonic()-start,1),flush=True)
    if verbose:print('x',res.x.round(2),'pads',np.array([gap[g].min() for g in skin_in]).round(2),'sep',(np.diff(G[chains[:3],:3,3],axis=0)@dir0).round(2),flush=True)
    return res.x
if __name__=='__main__':
    for n in NAMES:
        for j in (91,98,83):
            ref=np.load(w/'ash12_0_C910.npz')['x']
            run(n,200+j,'D'+str(j),ref,.72 if n=='m4a1_0' else .53,verbose=False)
