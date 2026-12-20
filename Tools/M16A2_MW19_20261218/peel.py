"""Plan the release from the solved V9 grip, respecting the M16 barrel and clamp."""
from refine import *
import concurrent.futures
R=Rot
def compute(tag):
    v,grip=tag.split('_',1)
    raw=field(v,grip)
    def g(u,deriv=False):
        if not deriv:return raw(u)
        return np.column_stack([(raw(u+a)-raw(u-a))/.018 for a in np.eye(3)*.009])
    base=fitpose(v,grip)
    # Projection in native optical space. Keep the MCP location and the wrist fixed relative to each other.
    origin=base[H,:3,3]
    def goal(x):
        z=x.copy(); r=R.from_rotvec(np.radians(z[3:6])).as_matrix()
        o=base[H,:3,3]*.48+base[m.bidx['middle_01_l'],:3,3]*.52
        z[:3]+=(r-np.eye(3))@(o-origin)
        return change(base,z)
    low=np.array([-.15,-.15,-5.8]) if grip=='base' else np.array([-6.,-.2,-1.7])
    if grip=='angled':low=[-6.,-1.,-2.2]
    if grip=='canted':low=[-6.7,-.2,-1.2]
    initial=np.r_[low,[0.,0.,0.],[-8.,-9.,-5.,0.],[-13.,-20.,-10.,0.]*4]
    if grip in ('vertical','tactical_vertical','angled') or tag=='RL_canted':
        initial=np.r_[[-4.3,.1,-1.6],[-1.,4.,-3.],[-7.,-6.,-4.,-15.],[-26.,-32.,-15.,0.]*4]
        if tag=='RL_canted':initial=np.r_[[-4.,0.,-2.],[-1.,2.,-3.],[-9.,-6.,-4.,-9.],[-24.,-32.,-15.,0.]*4]
        if grip=='angled':initial=np.r_[[-4.,-.6,-1.4],[-1.,1.,-3.],[-7.,-6.,-4.,-8.],[-27.,-32.,-15.,0.]*4]
    lim=np.r_[[1.8,1.5,1.8,8.,8.,8.],[12.,9.,9.,9.],[12.,15.,8.,7.]*4]
    times=np.array([.05,.14,.29,.47,.65,.84,1.])
    seedfile=W/'mount_exit.npz'
    if grip!='base':
        initial=np.load(seedfile)[grip]
    pp=coeff@base[5:25,:3].transpose(0,2,1).reshape(-1,3)
    mat=coeff[np.unique(np.round(pp/.17),axis=0,return_index=True)[1]]
    def bones(x):
        return np.stack([goal(t*x)[5:25,:3].transpose(0,2,1).reshape(-1,3) for t in times])
    def fun(x):
        b=bones(x)
        p=mat@b
        d=g(p.reshape(-1,3)).reshape(len(times),-1)
        margin=np.minimum(.145,times*1.4)[:,None]
        y=(d-margin).clip(max=0.)
        kk,j=np.nonzero(y<0)
        fun.info=b,kk,j,g(p[kk,j],True)
        return np.r_[y.ravel(),(x-initial)/lim*.14]
    def jac(x):
        b,k,j,grad=fun.info

        record=np.empty((len(j),26))
        for i,step in enumerate(.0003*np.eye(26)):
            delta=(bones(x+step)-b)/.0003
            for h in range(len(times)):
                mask=k==h
                record[mask,i]=((mat[j[mask]]@delta[h])*grad[mask]).sum(1)
        # Collapse inactive samples before QR.
        z=np.zeros((len(times)*len(mat)+26,26))
        z[k*len(mat)+j]=record
        z[-26:]=np.diag(.14/lim)
        return z
    sol=least_squares(fun,initial,jac=jac,bounds=(initial-1.25*lim,initial+1.25*lim),max_nfev=18,xtol=.0005,ftol=.001)
    z=sol.x
    d=np.array([g(mat@goal(t*z)[5:25,:3].transpose(0,2,1).reshape(-1,3)).min() for t in np.linspace(0.,1.,21)])
    print(tag,round(sol.cost,4),z[:6].round(2),d.round(2),flush=True)
    pg=goal(z)
    hand=mat@pg[5:25,:3].transpose(0,2,1).reshape(-1,3)
    prefs=[(0.,-.15),(0.,0.),(0.,-.4),(0.,.12),(.16,-.15),(-.16,-.15),(.3,-.25),(-.3,-.25),(0.,-.7),(-.6,0.),(.6,0.),(.05,.22)]
    def score(a,b):
        points=np.arange(.11,8.2,.22)[:,None,None]*np.array([-1.,a,b])+hand[None,:,:]
        return float(np.min(g(points.reshape(-1,3))))
    scores=[min(.4,score(a,b))-.09*(abs(a)+abs(b)) for a,b in prefs]
    best=prefs[np.argmax(scores)]
    dump(W/'Fits'/(tag+'_exit.json'),dict(x=z.tolist(),torso=pg[[H]+FI].tolist(),slope=best,score=max(scores),minimum=float(d.min())))
if __name__=='__main__':
    tags=sys.argv[1:] or [v+'_'+f for v in variants for f in families]
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        for future in [pool.submit(compute,key) for key in tags]:future.result()
