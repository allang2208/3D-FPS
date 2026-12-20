"""Save moving poses in rear sight space for an independent swept contact check."""
from release import *
out=W/'Moving'
out.mkdir(exist_ok=True)
for kind in ['skin','gloves']:
    p,w,bind,t,ma=meshdata(kind)
    valid=w[:,5:25].sum(1)>.45
    t=t[valid[t].all(1)]
    ids,ids2=np.unique(t,return_inverse=True)
    w=w[ids,:27]
    w/=w.sum(1,keepdims=True)
    coeff=(w[:,:,None]*np.column_stack([p[ids],np.ones(len(ids))])[:,None,:]).reshape(len(ids),-1)
    np.savez(out/(kind+'.npz'),coeff=coeff,bind=m.inv(bind[:27]),t=ids2.reshape(-1,3))
if '--weights' in sys.argv:sys.exit(0)
for v in variants:
    names,lo,raw=load(v)
    g,ix=rig(v,'idle')
    basis=m.inv(g[0,ix['WPN_root']])@rail(g[:1],ix)[0]
    released=np.array([k.startswith(('inspect','melee')) or 'super_sprint' in k for k in names])
    for f,grip in enumerate(families):
        tag=v+'_'+grip
        clips=[]
        z=mats(raw[:,f,8:36].astype('d'))
        poses=m.inv(basis)@m.inv(z[:,-1])[:,None]@z[:,:-1]
        still=poses[lo['idle'],5:25,:3,3]
        moving=norm(poses[:,5:25,:3,3]-still).max(1)>.0001
        # Include the pose closest to the rail for each steady action as a wrist skin check.
        idx=list(np.flatnonzero(moving&released))
        for k,start in lo.items():
            if released[start]: continue
            subset=poses[names==k]
            idx.append(start+int(subset[:,2,2,3].argmax()))
        idx=np.array(idx)
        dist=norm(poses[idx,5,:3,3]-np.array([0.,30.,-15.]))
        idx=idx[dist<42.]
        # A held palm never changes relative to the rifle. For identical free poses
        # retain one sample at a resolution of 0.01 mm in joint translation.
        _,order=np.unique(poses[idx,2:25,:3,3].round(3).reshape(len(idx),-1),axis=0,return_index=True)
        idx=idx[sorted(order)]
        for i in idx:clips.append(str(names[i])+'@'+str(i-lo[names[i]]))
        np.savez(out/(tag+'.npz'),poses=poses[idx],keys=np.array(clips))
        print(tag,len(idx),flush=True)
