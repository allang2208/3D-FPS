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
        wanted=np.array([[16.,19.,18.],[16.,19.,18.],[14.,17.,17.]])
    # Rebuild directed contact constraints between adjacent fingers excluding the metacarpal web.
    L=[];J=[];E=[];threshold=[]
    start=0
    for item in hs:
        v=item.skin(T)
        g=item.group
        for j in range(3):
            aa=np.flatnonzero(np.isin(g,chains[j]));bb=np.flatnonzero(np.isin(g,chains[j+1]))
            q1=v[aa];q2=v[bb]
            close=cKDTree(q1).sparse_distance_matrix(cKDTree(q2),6.,output_type='coo_matrix')
            xx,yy=aa[close.row],bb[close.col];r=v[yy]-v[xx]
            d=unit(T[chains[j+1,1],:3,3]-T[chains[j,1],:3,3])
            along=r@d
            tangent=np.linalg.norm(r-along[:,None]*d,axis=1)
            ok=(tangent<2.25)&(along>-.98)&(along<3.)&(np.linalg.norm(r,axis=1)>.05)
            if not ok.any():continue
            L.extend(yy[ok]+start);J.extend(xx[ok]+start);E.extend([d]*int(ok.sum()))
            threshold.extend((.72-.08*tangent[ok]**2).clip(.3,.72))
        start+=len(v)
    a=np.array(L,int);b=np.array(J,int);e=np.array(E,float).reshape(-1,3);l=np.array(threshold)
    pen*=1.65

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

for n in ['m870_0','super90_0']:
    out=[]
    route=np.load(tmp/(n+'_route.npy'))
    fn=load_fit(n,0)
    for j,T in enumerate(route):
        if j in (0,1,2,4):
            g,x,d=optimize(n,T,route[0],fn,np.zeros(33),.56)
            print(n,j,x[:6].round(2),d,flush=True)
            out.append(g)
        else:out.append(T)
    np.save(tmp/(n+'_smooth.npy'),np.stack(out))
