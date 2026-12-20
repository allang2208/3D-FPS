"""Supplement free-motion samples with the release curve from 0 to 16 cm in 0.2 cm steps."""
from corridor import *
def trace(v,f):
    fam=families[f]
    key=v+'_'+fam
    fit=json.loads((W/'fits.json').read_text())[key]
    names,lo,raw=load(v)
    g,ix=rig(v,'idle')
    basis=m.inv(g[0,ix['WPN_root']])@rail(g[:1],ix)[0]
    rest=mats(raw[lo['idle'],f,8:36].astype('d'))
    hold=m.inv(basis)@m.inv(rest[-1])@rest[:-1]
    original=change(refpose(v,fam),np.array(fit['x']))
    full=opened(original,np.array(fit['unfold']))@m.mat(R_CONV_T)@F_FLIP
    shift=basis[:3,:3].T@fit['withdraw']
    def smooth(a,b,x):
        t=np.clip((x-a)/(b-a),0.,1.)
        return t*t*(3.-2.*t)
    d=np.arange(0.,16.001,.2)
    u=smooth(.48,6.2,d)
    s=smooth(5.,16.,d)
    def spin(a,b):
        r=R.from_matrix(a.T@b).as_rotvec()
        return a@R.from_rotvec(u[:,None]*r).as_matrix()
    pose=np.broadcast_to(hold,(len(d),*hold.shape)).copy()
    pose[:,H,:3,:3]=spin(hold[H,:3,:3],full[H,:3,:3])
    delta=(full[H,:3,3]-hold[H,:3,3])*u[:,None]+shift*s[:,None]
    delta-=(smooth(.78 if fam=="vertical" else .42,1.,s)*3.)[:,None]*basis[:3,1]
    pose[:,H,:3,3]+=delta
    pose[:,2:5,:3,3]+=delta[:,None]
    for i in F:
        j=m.bind_parents[i]
        x=m.inv(hold[j])@hold[i];y=m.inv(full[j])@full[i]
        pose[:,i]=pose[:,j]@m.mat(spin(x[:3,:3],y[:3,:3]),np.tile(x[:3,3],(len(d),1)))
    return pose
if __name__=='__main__':
    out=W/'Unwrap';out.mkdir(exist_ok=True)
    for v in variants:
        for f,grip in enumerate(families):
            z=trace(v,f)
            np.savez(out/(v+'_'+grip+'.npz'),poses=z,keys=np.arange(len(z))*.2)
