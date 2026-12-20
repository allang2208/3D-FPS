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
    sequence=chains[:4]
    dir0=unit(np.array([0.,.475,-.88]))
    prior=T[:,:3,3].copy();reference=np.load(before/(n+'_R1.npz'))['T']
    goal=reference[chains,:3,3].copy()
    goal[0]+=[0.,1.,1.]
    goal[1]+=[0.,1.,2.]
    goal[2]+=[0.,0.,4.]
    off=prior[0]-Hand('ash12_0').T[0,:3,3]
    goal[3]=np.array([[34.,211.,-78.],[-4.,213.,-86.],[-9.,193.,-96.]])+off
    scale=np.array([[[.075,.115,.13]]]*3+[[[.22,.21,.24]],[[.12,.12,.12]]])
    thresh=np.array([1.8,1.,1.8,1.,1.8,1.,1.5,.88,1.1,.7])
    proximity=np.array([.3,1.,.3,1.,.33,1.25,.55,1.4,1.05,1.8])
    skin_in=[np.flatnonzero(hand.group==i) for i in sequence[:,1:].ravel()]
    skin_in+=[np.flatnonzero(np.isin(hand.group,[1,5,9])),np.flatnonzero(np.isin(hand.group,chains[-1,1:]))]
    X0=np.load(before/(n+'_R1.npz'))['x'].copy()
    X0[21:26]=[-5.,5.,-2.,-13.,-5.]
    X0[31:]=[9.,5.]
    X0[3:6]=[1.,6.,-2.]
    pen=np.array([2.,2.,2.,3.2,3.2,3.2]+[2.,3.,2.,4.,3.]*4+[2.,2.,2.,2.,2.]+[1.2,1.2])
    X0[9]=-13.;X0[19]=-13.;X0[23]=-4.;X0[21]=1.5
    X0[3:6]=[2.,5.,1.]
    pen[[9,19,23,4,5,3,24]]=[10.,13.,5.8,6.2,6.,5.,6.]
    lim[31:]=[24.,22.]
    sep0=np.array([[18.,21.7,21.5],[18.,21.,20.8],[15.,19.,19.]])
    depth=np.array([-14.,-15.,-10.,-5.])+off[0]
    diag=np.array([.64,.6,.93,1.6])
    def pose(x):return fk(T,axes,x)
    def details(x):
        G=pose(x);p=vs@G[:,:3].transpose(0,2,1).reshape(-1,3)
        gap=measure(p)
        return p,G,gap
    # Diagonal order in side projection and a relaxed little-finger curl.
    def hold(v):
        mip=v[chains[:4]]
        yz=mip[:,2,1:]-mip[:,1,1:]
        prev=mip[:-1,2,1:];nx=mip[1:,2,1:]
        return np.r_[(yz@np.array([.46,-.89])-0.25)*[.48,.46,.63,.83],((nx-prev)@np.array([.48,-.88])-[24.,23.,20.5])*[.56,.63,1.12]]
    def costs(x):
        p,G,gap=details(x)
        C=G[0,:3,:3]@T[0,:3,:3].T
        dp=np.einsum('ij,ij->i',p[a]-p[b],e@C.T)
        v=G[:,:3,3]
        mid=v[sequence]
        sep=np.diff(mid,axis=0)@dir0
        pads=np.array([np.partition(gap[g],6)[:6].mean() for g in skin_in])
        return np.concatenate([np.minimum(gap-margin,0.)*3.,np.minimum(dp-l,0.)*1.5,
            np.minimum(sep-sep0,0.).ravel()*4.6,
            np.maximum(pads-thresh,0.)*proximity,
            np.maximum(mid[:,2,0]-depth,0.)*diag,((v[chains]-goal)*scale).ravel(),(x-X0)/lim*pen,hold(v)])
    def jac(x):
        # Exact LBS Jacobian is linear in the small set of component-space joint matrices.
        p,G,gap=details(x)
        j=np.zeros((len(x),len(G),3,4))
        h=.0002
        for k in range(len(x)):
            xx=x.copy();xx[k]+=h
            j[k]=(pose(xx)[:,:3]-G[:,:3])/h
        g=np.zeros((len(x),len(p)+len(a)+9+10+4+45+len(x)+7))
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
        mid=G[sequence,:3,3];dvj=j[:,:,:,3];m=dvj[:,sequence]
        g[:,of:of+9]=((np.diff(m,axis=1)@dir0)*((np.diff(mid,axis=0)@dir0)<=sep0)).reshape(len(x),9)*4.6
        of+=9
        for i,xs in enumerate(skin_in):
            ids=xs[np.argpartition(gap[xs],6)[:6]]
            if gap[ids].mean()>thresh[i]:
                dg=np.array([(measure(p[ids]+delta)-measure(p[ids]-delta))/.18 for delta in np.eye(3)*.09]).T
                g[:,of+i]=np.einsum('ij,ikj->k',dg,dv(ids))/6*proximity[i]
        of+=10;g[:,of:of+4]=m[:,:,2,0]*(mid[:,2,0]>=depth)*diag
        of+=4;g[:,of:of+45]=(dvj[:,chains]*scale).reshape(len(x),45)
        of+=45;g[:,of:of+len(x)]=np.diag(pen/lim)
        V=G[:,:3,3]
        g[:,-7:]=np.stack([hold(V+dv)-hold(V) for dv in dvj])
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
        for s in [259,274,288,100,65]:
            if (w/f'grip_{n}_{s}.npz').exists():
                for k in [65,100]:
                    x=np.load(w/f'{n}_A{k}.npz')['x']
                    run(n,s,'B'+str(s)+'_'+str(k),x,.48,False)
