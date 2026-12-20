from joint import *
from trajectory import align
def tune(n):
    start=np.load(tmp/(n+'_route.npy'))
    out=[]
    gl=Hand(n);sk=Hand(n,'skin')
    fn=load_fit(n,0)
    face0=gl.f
    edge=np.unique(np.sort(np.concatenate([face0[:,[0,1]],face0[:,[1,2]],face0[:,[2,0]]]),axis=1),axis=0)
    gl.A=np.concatenate([gl.A,gl.A[edge].mean(1),gl.A[face0].mean(1)])
    gl.group=np.r_[gl.group,gl.W[edge].mean(1).argmax(1),gl.W[face0].mean(1).argmax(1)]
    for j,G in enumerate(start):
        if j not in (0,1,2,4):
            out.append(G);continue
        groups=[]
        for i in range(3):
            a,b=np.where(np.isin(gl.group,chains[i]))[0],np.where(np.isin(gl.group,chains[i+1]))[0]
            p=gl.skin(G)
            # Transverse profile of each adjacent phalanx; separate surfaces along a fixed local direction.
            axis=unit(np.array([0.,.45,-.89]))
            def lateral(q):return q-(q@axis)[:,None]*axis
            near=cKDTree(lateral(p[a])).sparse_distance_matrix(cKDTree(lateral(p[b])),1.62,output_type='coo_matrix')
            xx=a[near.row];yy=b[near.col]
            diff=(p[yy]-p[xx])@axis
            ok=(diff<2.)&(diff>-6.)&(np.linalg.norm(p[yy]-p[xx],axis=1)>.02)
            groups.append((xx[ok],yy[ok],near.data[ok]))
        def modified(x):
            v=G.copy()
            for i,(a,b,c) in enumerate(chains[:4]):
                for k,ids in [(0,[a-1,a,b,c]),(1,[a,b,c])]:
                    axis1=np.r_[0.,x[4*i+2*k:4*i+2*k+2]]*np.pi/180
                    R=Rotation.from_rotvec(axis1).as_matrix()
                    v[ids]=mat(v[ids[0],:3,3],R)@v[ids]
            return v
        def cost(x):
            v=modified(x);p=gl.skin(v)
            h=fn(np.vstack((p,sk.skin(v))))
            pts=[np.minimum((p[y]-p[u])@axis-(.67-.11*l*l),0.)*1.8 for u,y,l in groups]
            return np.concatenate([x*.63,*pts,np.minimum(h-.32,0.)*5.])
        r=least_squares(cost,np.zeros(16),bounds=(-6,6),diff_step=.0001,ftol=.0006,xtol=.0003,max_nfev=16)
        out.append(modified(r.x))
        print(n,j,r.x.round(1),r.cost,flush=True)
    np.save(tmp/(n+'_smooth.npy'),np.stack(out))
tune('m870_0')
np.save(tmp/'super90_0_smooth.npy',np.load(tmp/'m870_0_smooth.npy'))
