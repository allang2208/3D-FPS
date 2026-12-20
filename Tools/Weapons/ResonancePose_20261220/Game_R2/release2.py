from joint import *
from trajectory import *
def optimize(n,T,rest_pose,fn,previous,margin=.88,stay=False):
    start=monotonic();hand=Hand(n)
    hs=[hand,Hand(n,'skin')]
    axes=finger_axes(rest_pose)
    measure=fn
    vs=np.concatenate([h.A for h in hs]);groups=np.concatenate([h.group for h in hs])
    segs=[];offset=0
    for item in hs:
        item.T=rest_pose
        a,b,e,l=neighbours(item)
        segs.append((a+offset,b+offset,e,l));offset+=len(item.group)
    a,b,e,l=map(np.concatenate,zip(*segs))
    # Limit the residual count without losing the closest points to each adjacent digit.
    ordered=np.arange(len(a));keep=(ordered%3==0)|(l<1.3)
    a,b,e,l=[k[keep] for k in (a,b,e,l)]
    tube=n in ('super90_0','m870_0')

    pen=np.array([.54,.4,.42,.45,.45,.45]+[.16,.17,.14,.13,.16]*4+[.18,.14,.16,.16,.19]+[.32,.24])
    lim=np.array([6.,8.,8.,9.,8.,9.]+[14.,14.,14.,18.,15.]*5+[9.,9.])
    axis=unit(np.array([0.,.46,-.89]))
    wanted=np.array([[18.,22.,22.],[18.,20.,20.],[16.,19.,19.]])
    if n in ('m870_0','super90_0'):
        wanted=np.array([[17.2,20.,20.],[16.,19.,19.],[14.,17.,17.]])
    l*=.91
    def pose(x):return fk(T,axes,x)
    def details(x):
        G=pose(x);p=vs@G[:,:3].transpose(0,2,1).reshape(-1,3)
        gap=measure(p)
        return p,G,gap
    # Diagonal order in side projection and a relaxed little-finger curl.

    sequence=chains[:4]
    def costs(x):
        p,G,gap=details(x)
        C=G[0,:3,:3]@T[0,:3,:3].T
        dp=np.einsum('ij,ij->i',p[a]-p[b],e@C.T)
        sep=np.diff(G[sequence,:3,3],axis=0)@axis
        return np.concatenate([np.minimum(gap-margin,0.)*3.,np.minimum(dp-l,0.)*2.8,
            np.minimum(sep-wanted,0.).ravel()*2.4,x*pen,(x-previous)*pen*.5])
    def jac(x):
        # Exact LBS Jacobian is linear in the small set of component-space joint matrices.
        p,G,gap=details(x)
        j=np.zeros((len(x),len(G),3,4))
        h=.0002
        for k in range(len(x)):
            xx=x.copy();xx[k]+=h
            j[k]=(pose(xx)[:,:3]-G[:,:3])/h
        g=np.zeros((len(x),len(p)+len(a)+9+len(x)*2))
        active=np.flatnonzero(gap<=margin+.02)
        # Distance direction in grip coordinates.
        grad=np.array([(measure(p[active]+delta)-measure(p[active]-delta))/.18 for delta in np.eye(3)*.09]).T
        def dv(idx):return (vs[idx]@j.transpose(1,3,0,2).reshape(len(T)*4,-1)).reshape(len(idx),len(x),3)
        g[:,active]=np.einsum('ij,ikj->ki',grad,dv(active))*3.
        of=len(p)
        C=G[0,:3,:3]@T[0,:3,:3].T
        dp=np.einsum('ij,ij->i',p[a]-p[b],e@C.T)
        act=np.flatnonzero(dp<=l+.025)
        if len(act):
            ids=a[act];ids2=b[act];V=p[ids]-p[ids2]
            dC=j[:,0,:,:3]@T[0,:3,:3].T
            g[:,of+act]=(np.einsum('ikj,ij->ki',dv(ids)-dv(ids2),e[act]@C.T)+np.einsum('ij,kjl,il->ki',V,dC,e[act]))*2.8
        of+=len(a)

        sep=np.diff(G[sequence,:3,3],axis=0)@axis
        g[:,of:of+9]=((np.diff(j[:,:,:,3][:,sequence],axis=1)@axis)*(sep<wanted)).reshape(len(x),9)*2.4
        of+=9
        g[:,of:of+len(x)]=np.diag(pen);g[:,of+len(x):]=np.diag(pen*.5)
        return g.T
    r=least_squares(costs,previous*.5,jac=jac,bounds=(-lim,lim),max_nfev=24,ftol=.0002,xtol=.00012)
    p,G,gap=details(r.x)
    return G,r.x,float(gap.min())
def go(n):
    start=held(n)
    fn=load_fit(n,0)
    if n=='lmg201_0':start=np.load(tmp/(n+'_K0.npz'))['T']
    if n in ('super90_0','m870_0'):start=np.load(tmp/'m870_0_K0.npz')['T']
    if n=='lmg201_0':
        start,xx,m=optimize(n,start,orient('ash12_0'),fn,np.zeros(33),.55,True)
    if n in ('m249_0','pkm_lowpoly_0','akm_1'):
        fg=sdf(n);fb=sdf(n,True)
        fn=lambda p:np.minimum(fg(p),fb(p)-.8)
    seed=initial(n,start)
    prev=np.zeros(33);poses=[start];best=[]
    for j,T in enumerate(seed[1:7]):
        G,prev,d=optimize(n,T,start,fn,prev,1.03)
        poses.append(G);best.append(round(d,2))
    last=poses[-1].copy(); last[:,:3,3]+=[38.,0.,-3.]
    poses.append(last);stack=np.stack(poses)
    np.save(tmp/(n+'_route.npy'),stack)
    print(n,best,flush=True)
if __name__=='__main__':
    for n in sys.argv[1:] or ['akm_1','m249_0','pkm_lowpoly_0','super90_0','m870_0','lmg201_0']:go(n)
