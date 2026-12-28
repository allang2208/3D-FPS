"""Fit small pose-driven shape deltas to genuine sampled sequences. Do not edit clips."""
from motion import *
from scipy.sparse import csr_matrix
def fit(k):
    a=Mesh(k);view=View(a,True)
    prev=W/'examples'/(k+'.npz')
    if prev.exists():
        for name in np.load(prev).files:
            view.morph.pop(name,None)
        view.driver=jc.Driver(a.bones,view.morph)
    assert len(view.p)>18000
    files=[load(f) for f in (W/'poses').glob('*.json')if key(load(f)['mesh'])==k]
    sig={'l':[],'r':[]}
    xyz=[];basis=[]
    for data in files:
        for fr in data['frames'].values():
            pose={b:(np.array(v[:3]),v[3:])for b,v in fr.items()}
            for s in 'lr':sig[s].append(view.driver.signature(pose,s))
            p,_,_=view.deform(fr)
            xyz.append(p);basis.append(view.linear)
    xyz=np.array(xyz);basis=np.array(basis);t=view.t;P=view.p
    slots={}
    for s in 'lr':
        if not len(xyz):continue
        sigs=np.array(sig[s])
        # The right hand is parked below the camera during bow inspection. Avoid
        # extrapolating any visible shape into an intentionally reversed hold.
        keep=np.where(np.max(abs(sigs[:,1:3]),axis=1)<96)[0]
        sigs=sigs[keep]
        near=np.linalg.norm(P-a.bones['hand_'+s]['t'],axis=1)<21
        main=near[t].all(1)
        faces=t[main]
        weld=view.weld
        def dots(x):
            g=geom(x,faces)*view.sign
            vn=np.zeros_like(x)
            for v in weld[faces].T:np.add.at(vn,v,g)
            return (unit(g)*unit(vn)[weld[faces]].mean(1)).sum(1)
        before=np.stack([dots(xyz[j])for j in keep])
        worst=before.min(0)
        if worst.min()>=0:continue
        patch=np.unique(weld[faces[worst<.105]])
        # Spatial support, all immediate fans and an outer ring for smooth normals.
        patch=np.unique(weld[faces[np.isin(weld[faces],patch).any(1)]])
        ring=patch
        for _ in range(2):
            inside=np.isin(weld[faces],ring).any(1)
            ring=np.unique(weld[faces[inside]])
        local=faces[inside]
        vi,tri=np.unique(local,return_inverse=True);tri=tri.reshape(-1,3)
        w,idx=np.unique(weld[vi],return_inverse=True)
        selected=np.isin(w,patch);fn_idx=idx[tri]
        moving=selected[fn_idx].any(1)
        # One RBF centre per significantly different bend/hold.
        ds=sigs[:,None,:]-np.rint(sigs)[None,:,:];ds[:,:,3]=(ds[:,:,3]+180)%360-180
        dist=np.sqrt(np.square(ds/jc.POSE_SIGMA).sum(-1))
        centers=[]
        for i in np.argsort((before<0).sum(1))[::-1]:
            if not (before[i]<0).any():continue
            if centers and dist[i,centers].min()<.625:continue
            if jc.pose_name(s,sigs[i]) in view.morph:continue
            centers.append(i)
            if len(centers)>=40:break
        if not centers:continue
        G=np.exp(-.5*np.square(dist[:,centers]));G[G<.001]=0
        mode=np.zeros((len(centers),len(w),3))
        pos=xyz[keep][:,vi];A=basis[keep][:,vi]
        # Only solve poses with support. Positions are in the target native reference.
        fs=np.flatnonzero(G.max(1)>.035)
        v0,v1,v2=tri.T
        incidence=csr_matrix((np.ones(fn_idx.size),(fn_idx.ravel(),np.repeat(np.arange(len(local)),3))),shape=(len(w),len(local)))
        best=(1.e9,mode.copy())
        for it in range(104):
            fails=0;loss=0;proposal=np.zeros_like(mode);denom=np.zeros(mode.shape[:2]+(1,))
            for i in fs:
                weights=G[i]
                offset=(weights@mode.reshape(len(centers),-1)).reshape(-1,3)[idx]
                points=pos[i]+np.einsum('nij,nj->ni',A[i],offset)
                g=np.cross(points[v1]-points[v0],points[v2]-points[v0])
                vnorm=unit(incidence@g)
                fn=unit(vnorm[fn_idx].mean(1))
                score=(g*fn).sum(1)
                thresh=.115*np.linalg.norm(g,axis=1)+.000035
                bad=np.flatnonzero((score<thresh)&moving)
                if not len(bad):continue
                fails+=int((score[bad]<0).sum());loss+=float(np.maximum(0,thresh[bad]-score[bad]).sum())
                ids=tri[bad];corners=points[ids]
                grad=np.cross(corners[:,[1,2,0]]-corners[:,[2,0,1]],fn[bad,None])
                grad=np.einsum('nkji,nkj->nki',A[i][ids],grad)
                local_ids=idx[ids]
                grad*=selected[local_ids,None]
                step=grad*((thresh[bad]-score[bad])*1.58/(np.square(grad).sum((1,2))+1.e-10))[:,None,None]
                corr=np.zeros((len(w),3));np.add.at(corr,local_ids,step)
                cnt=np.bincount(local_ids.ravel(),minlength=len(w))
                affected=np.nonzero(cnt)[0]
                corr[affected]/=cnt[affected,None]
                length=max(float(weights@weights),.16)
                proposal[:,affected]+=weights[:,None,None]*corr[None,affected]/length
                denom[:,affected]+=weights[:,None,None]
            if fails+loss<best[0]:best=(fails+loss,mode.copy())
            if not fails and loss<.001:break
            mode+=proposal/np.maximum(denom,1)
            mode*=np.minimum(1,.265/np.maximum(1.e-8,np.linalg.norm(mode,axis=-1,keepdims=True)))
            peak=np.linalg.norm((G@mode.reshape(len(centers),-1)).reshape(len(G),-1,3),axis=-1).max(axis=0)
            mode*=np.minimum(1,.245/np.maximum(1.e-8,peak))[None,:,None]
        for j,center in enumerate(centers):
            delta=np.zeros_like(P);li=np.zeros_like(P);li[w]=best[1][j];delta[:]=li[weld]
            if np.max(np.linalg.norm(delta,axis=1))<.005:continue
            slots[jc.pose_name(s,sigs[center])]=delta
        print(k,s,'baseline',int((before<0).sum()),'target',round(best[0],3),'shapes',len(slots),flush=True)
    (W/'examples').mkdir(exist_ok=True)
    np.savez_compressed(W/'examples'/(k+'.npz'),**slots)
if __name__=='__main__':
    import multiprocessing
    with multiprocessing.Pool(3) as pool:pool.map(fit,list(group('actions')))
