"""Project poses to editable local loc/quaternion keys on each Manny hierarchy."""
from rig import *
from effects import cases
def channel(x):
    q=Rot.from_matrix(x[...,:3,:3].reshape(-1,3,3)).as_quat().reshape(x.shape[:-2]+(4,))[...,[3,0,1,2]]
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(-1)<0.,-1.,1.),axis=0)[...,None]
    return np.concatenate([x[...,:3,3],q],axis=-1).astype('f')
def relative(x,parent):
    a=inv(x[...,parent,:,:])@x;a[...,0,:,:]=x[...,0,:,:]
    return a
def pack_mesh(w,side):
    m=np.load(w.folder/'Mesh.npz')
    chosen=w.gunfaces|((w.slot<3)&(w.right[w.t[:,0].clip(0,w.n-1)]==(side=='r')))
    ids,faces=np.unique(w.t[chosen],return_inverse=True)
    p=w.v.copy();p[:w.n]=w.bind
    mask=w.gunfaces&np.isin(w.owner[w.t[:,0]], [w.id(k)for k in ('WPN_Bullet','WPN_Follower','WPN_SOCKET_Magazine')])
    weights=m['weight']
    for target,vert in w.rigid_patch.items():
        weights[vert]=0
        weights[vert,w.id(target)]=1.
    np.savez(job/(w.key+side+'_mesh.npz'),names=w.names,parents=w.parents,rest=w.rest,points=p[ids],tri=faces.reshape(-1,3),uv=w.uv[chosen],w=weights[ids],mat=w.slot[chosen],drop=p[w.t[mask]],duv=w.uv[mask],djoint=w.owner[w.t[mask,0]])
def pack(c):
    folder=studio/c['name']
    np.save(folder/'CameraKeys.npy',channel(np.load(folder/'Camera.npy')))
    for l,side in enumerate('rl'):
        w=weapon(c['guns'][l]);pack_mesh(w,side)
        p=np.load(folder/(side+'.npy')).astype('d')
        parent=w.parents
        local=inv(relative(w.rest,parent))@relative(p,parent)
        values=channel(local)
        # Discard roundoff only at nominal translation or rotation rest. Keep the tiny breathing arcs.
        values[:,:,:3][abs(values[:,:,:3])<2e-5]=0
        np.save(folder/(side+'_local.npy'),values)
        z=np.load(folder/(side+'_props.npz'))
        d={}
        for j,mark in enumerate(c['tracks'][l]['tags']):
            key='drop'+str(j)
            ids=np.nonzero(z['active'+str(j)])[0]
            tr=z[key][ids]@inv(w.rest[w.id('WPN_SOCKET_Magazine')])
            d[key]=channel(tr);d[key+'_t']=ids
        for j,f in enumerate(c['tracks'][l]['eject']):
            key='case'+str(j);source=cases(w,p,dict(eject=[f]))
            d[key]=channel(np.stack([v[0] for v in source.values()]));d[key+'_t']=np.array(list(source))
        np.savez(folder/(side+'_extra.npz'),**d)
if __name__=='__main__':
    for c in json.loads((studio/'Timeline.json').read_text(encoding='utf8')):pack(c)
