from common_batch import *
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from functools import lru_cache
R12=Rotation.from_euler('y',5,degrees=True).as_matrix()
shot=np.array([[-1.,0,0],[0,0,-1.],[0,-1.,0]])
small={'akm_0','svd_0','pkm_lowpoly_0','lmg201_0','m249_0','saiga12k_0','a762_0'}
def rigid(M):
    u,s,vt=np.linalg.svd(M);return u@vt
def fit_affine(X,Y):
    a=np.linalg.lstsq(np.c_[X,np.ones(len(X))],Y,rcond=None)[0]
    return a[:3].T,a[3]
def project(x,m,t):return x@m.T+t
def axis(name):return shot if name in ['m870_0','super90_0'] else np.eye(3)
def unique(v):return np.unique(v.round(3),axis=0)
def initial(name):
    if name in small:
        sk=np.diag([.08840665/.08040275,.06467137/.08127178,.07302904/.08222627])
        return (R12.T if name=='m249_0' else np.eye(3))@np.diag([-1.,-1.,1.])@sk@R12
    if name=='rsh12_0':return Rotation.from_euler('x',-3.57,degrees=True).as_matrix()
    if name=='qbz191_0':return R12
    return np.eye(3)
def register(name,master):
    a,_=raw(old/name/'grip.bin')
    ax=axis(name)
    target=unique(a@ax.T)
    R=initial(name);p=master@R.T
    z=target[:,2].min()-p[:,2].min()
    u=target[target[:,2]<target[:,2].min()+29.]
    t=p[p[:,2]<p[:,2].min()+29.]
    delta=(u.max(0)+u.min(0)-t.max(0)-t.min(0))*.5;delta[2]=z
    low=master[master[:,2]<-21.]
    low=low[::max(1,len(low)//6500)]
    tree=cKDTree(target)
    for j in range(30):
        pred=project(low,R,delta)
        dist,ids=tree.query(pred)
        if np.median(dist)<.0015:break
        k=dist<=np.quantile(dist,.94)
        if j<7:delta+=np.mean(target[ids[k]]-pred[k],axis=0)
        else:R,delta=fit_affine(low[k],target[ids[k]])
    q=rigid(R)
    if name in small:q=q@R12.T@np.diag([-1.,-1.,1.])@R12
    # Position the wider four-finger opening below the original mounting crown.
    center=np.array([10.,177.,-2.])
    offset=project(center,R,delta)-q@center
    if name in small:offset-=q[:,1]*28.5
    print(name,'median/95',np.quantile(dist,[.5,.95]).round(4),'scales',np.linalg.svd(R,compute_uv=False).round(3),'anchor',offset.round(2),flush=True)
    return dict(reg=(ax.T@R).tolist(),loc=(ax.T@delta).tolist(),turn=(ax.T@q).tolist(),anchor=(ax.T@offset).tolist())
def main():
    master=unique(raw(old/'ash12_0'/'grip.bin')[0])
    plan=info();jobs={};cases={}
    for name in plan['grips']:
        jobs[name]=register(name,master)
        save(batch/'registration.json',jobs)
    for name,entry in plan['catalog'].items():
        key=entry['grip']
        kp=raw(old/key/'grip.bin')[0];p=raw(old/name/'grip.bin')[0]
        rot,t=fit_affine(kp[::30],p[::30])
        cases[name]=dict(turn=(rot@jobs[key]['turn']).tolist(),anchor=(rot@jobs[key]['anchor']+t).tolist(),old_shift=t.tolist(),old_rot=rot.tolist())
    save(batch/'mounts.json',cases)
if __name__=='__main__':main()
