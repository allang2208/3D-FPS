from rig import *
def umat(a):
    m=np.zeros(a.shape[:-1]+(4,4))
    m[...,3,3]=1.
    m[...,:3,3]=a[...,:3]
    m[...,:3,:3]=Rotation.from_quat(a[...,3:7].reshape(-1,4)).as_matrix().reshape(m.shape[:-2]+(3,3))*a[...,None,7:]
    return m
def live():
    info=read(work/'sampled.json.gz')
    order=[info['bones'].index(b) for b in names]
    unbind=np.linalg.inv(umat(np.array(info['ref'])[order]))
    return {k:umat(np.array(s)[:,order])@unbind@bind for k,s in info['clips'].items()}
