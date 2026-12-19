"""Offline comparison viewer. Interprets the user's installed viewmodel in memory. Nothing is baked to another rig."""
from reader import *
import runpy
from PIL import Image
from scipy.spatial.transform import Slerp
def source():
    path=Path(__file__).resolve().parent.parent/'GModMotion/study.py'
    old=sys.argv
    try:
        sys.argv=[str(path),'--gma',str(lib/'3529260905/gmpublisher.gma'),'--class-id','mg_iw9_decho','--out',str(work/'Study'),'--sequence','reload','--sequence','idle']
        a=runpy.run_path(str(path))
    finally:sys.argv=old
    frames=[]
    def show(joints):
        x=np.broadcast_to(np.eye(4),(len(joints),4,4)).copy()
        for j,(t,r) in enumerate(joints):x[j,:3,3]=t;x[j,:3,:3]=r
        frames.append(x)
    I,H=a['I'],a['H'];p=a['seq']['reload'];idx=H(p+I(p+60));raw=a['aggregate'](I(184)+100*idx,show)
    if idx!=79 or raw['samples']!=66 or raw['fps']!=30:raise ValueError('Reference branch differs')
    # Interpolate adjacent samples in parent space in the original player rig.
    full=np.array(frames);pr=np.array(a['parents']);ids=np.where(pr>=0)[0]
    local=full.copy();local[:,ids]=np.linalg.inv(full[:,pr[ids]])@full[:,ids]
    rot=Rotation.from_matrix(local[:,:,:3,:3].reshape(-1,3,3)).as_quat().reshape(len(full),-1,4)
    def at(seconds):
        f=np.clip(seconds*raw['fps'],0,len(full)-1)
        i=int(f);j=min(i+1,len(full)-1);v=f-i
        tx=rot[i];ty=rot[j]
        flip=np.where(np.sum(tx*ty,axis=-1)<0,-1.,1.)
        coef=np.abs(np.sum(tx*ty,axis=-1)).clip(0,1)
        alpha=np.maximum(np.arccos(coef),1.e-6)
        interp=(np.sin((1-v)*alpha)[:,None]*tx+np.sin(v*alpha)[:,None]*ty*flip[:,None])/np.sin(alpha)[:,None]
        z=local[i]*(1-v)+local[j]*v
        z[:,:3,:3]=Rotation.from_quat(interp).as_matrix()
        for k in ids:z[k]=z[pr[k]]@z[k]
        return z
    return at,a['names'],a['lua'].decode('utf-8','ignore')
if __name__=='__main__':
    at,n,s=source()
    for t in [0,.4,.9,1.2,1.55,2.1]:
        p=at(t)
        print('time',t,'hand centers',p[[13,65],:3,3].round(2).ravel(),'view',p[[1,112,114,146],:3,3].round(2).ravel(),'camera',Rotation.from_matrix(p[146,:3,:3]).as_euler('xyz',degrees=True).round(2))
    print('end rotation',at(0)[112].round(3))
    print('arms',at(0)[55].round(2))
