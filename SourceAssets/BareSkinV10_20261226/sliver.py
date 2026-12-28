"""Open sub-millimetre compressed edges across the sampled holds, with shared seam vertices."""
from motion import *
import numpy as np
def fit(k):
    a=Mesh(k);v=View(a,True);t=v.t;w=v.weld;X=v.p
    samples=[(X,np.broadcast_to(np.eye(3),(len(X),3,3)))]
    for f in sorted((W/'poses').glob('*.json')):
        clip=load(f)
        if key(clip['mesh'])!=k:continue
        for frame in clip['frames'].values():
            p,_,_=v.deform(frame);samples.append((p,v.linear))
    area0=np.linalg.norm(geom(X,t),axis=1)
    delta=np.zeros_like(X)
    best=(1.e10,delta.copy())
    saved=[]
    def measure(p):
        g=geom(p,t);vn=np.zeros_like(X)
        for vi in w[t].T:np.add.at(vn,vi,g)
        guide=unit(unit(vn)[w[t]].mean(1))
        return guide,(g*guide).sum(1),np.linalg.norm(g,axis=1)
    for i,(p,A) in enumerate(samples):
        pos=p[t].mean(1)
        mask=v.arm.copy()
        if i:
            mask &= (pos[:,1]<0)&(abs(pos[:,0])< -pos[:,1]*1.732)&(abs(pos[:,2])< -pos[:,1])
        guide,q,area=measure(p)
        saved.append((p,A,mask,guide,q,area))
    allbad=set()
    for attempt in range(10):
        bad=set();loss=0
        for i,(p,A,mask,guide,q,area) in enumerate(saved):
            if attempt:
                z=p+np.einsum('vij,vj->vi',A,delta[w])
                guide,q,area=measure(z)
                saved[i]=(p,A,mask,guide,q,area)
            ids=np.where(mask & (q<0))[0]
            loss+=len(ids)
            bad.update(w[t[ids]].ravel())
        print(k,attempt,loss,len(bad),flush=True)
        if loss<best[0]:best=(loss,delta.copy())
        if not loss:break
        allbad.update(bad)
        patch=np.array(sorted(allbad));selected=np.isin(w[t],patch)
        tests=[]
        for p,A,mask,guide,q,area in saved:
            ids=np.flatnonzero(mask&selected.any(1))
            if not len(ids):continue
            tri=t[ids]
            tests.append((p[tri],A[tri],w[tri],guide[ids],np.maximum(.035*area[ids]+1e-5,.033*area0[ids]),selected[ids]))
        for it in range(45):
            failed=0
            for ps,As,ids,n,threshold,sel in tests:
                z=ps+np.einsum('ntij,ntj->nti',As,delta[ids])
                g=np.cross(z[:,1]-z[:,0],z[:,2]-z[:,0])
                val=threshold-(g*n).sum(1)
                J=np.flatnonzero(val>0)
                if not len(J):continue
                failed+=len(J)
                grad=np.cross(z[J][:,[1,2,0]]-z[J][:,[2,0,1]],n[J,None])
                grad=np.einsum('ntji,ntj->nti',As[J],grad)*sel[J,:,None]
                step=grad*((val[J]*1.18)/(np.square(grad).sum((1,2))+1.e-10))[:,None,None]
                np.add.at(delta,ids[J],step)
                delta[patch]*=np.minimum(1.,.035/np.maximum(np.linalg.norm(delta[patch],axis=1,keepdims=True),1.e-9))
            if not failed:break
    dest=W/'slivers';dest.mkdir(exist_ok=True)
    np.save(dest/(k+'.npy'),best[1][w])
if __name__=='__main__':
    import multiprocessing
    with multiprocessing.Pool(3) as pool:pool.map(fit,sys.argv[1:] or list(group('actions')))
