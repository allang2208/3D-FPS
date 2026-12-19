"""Transform the solved clip into local armature curves and separate pre-skin correction shapes."""
from transfer import *
def channels(name):
    folder=work/name
    take=np.load(folder/'motion.npz' if name=='idle' else work/(name+'.npz'))
    m,b=take['m'],take['bones']
    p=np.load(folder/'surface.npy','r') if name=='idle' else take['p']
    data=meta['controls'];joints={n:np.array(data[n]['rest']) for n in data}
    pose={n:b[:,j] for j,n in enumerate(bones)}
    pose['root']=np.tile(np.eye(4),(len(p),1,1))
    for j,key in enumerate(['Display','Crown','Accent','Magazine_A','Magazine_B']):
        pose[key]=m[:,j]@inv(np.array(meta['body_actor_local'][key]))@joints[key]
    pose['Camera_Base']=np.tile(m[0,5],(len(p),1,1))
    pose['Camera_Delta']=m[:,5]
    tracks={}
    for n,q in pose.items():
        if n=='root':continue
        parent=data[n]['parent']
        # P = P_parent @ inv(B_parent) @ B @ matrix_basis
        local=inv(joints[n])@joints[parent]@inv(pose[parent])@q
        rot=Rotation.from_matrix(local[:,:3,:3]).as_quat()[:,[3,0,1,2]]
        rot[1:]*=np.cumprod(np.where((rot[1:]*rot[:-1]).sum(1)<0,-1.,1.))[:,None]
        tracks[n]=np.column_stack((local[:,:3,3],rot)).astype('f')
    np.savez(folder/'tracks.npz',**tracks)
    if name=='idle':
        np.save(folder/'shapes.npy',(ref+np.load(folder/'bind_delta.npy'))[None].astype('f'))
        print(name,'poses',len(m),'constant grip corrective')
        return
    # The PC2 workflow is deliberately not used here. Solve only the residual
    # relative to the live linear skin at each sample, before the armature.
    poses=b@inv(bind)
    correctives=np.lib.format.open_memmap(folder/'shapes.npy',mode='w+',dtype='f',shape=p.shape)
    for j,a in enumerate(poses):
        mix=(wts@a[:,:3].reshape(-1,12)).reshape(-1,3,4)
        jac=mix[:,:,:3];basePose=mv(jac,ref)+mix[:,:,3]
        correctives[j]=ref+np.linalg.solve(jac,(p[j]-basePose)[...,None])[:,:,0]
    correctives.flush()
    print('skeletal curves',len(tracks),'correctives',len(correctives))
if __name__=='__main__':
    for name in sys.argv[1:]:channels(name)
