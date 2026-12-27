from draft import *
def improve(r):
    path=author/'Recipes'/(r['id']+'.json')
    old=read(path)
    if old.get('version')==2:return
    groups=[g for g in sets if g['id']in r['sets']]
    ref,sex=r['source'],r['sex']
    a=shape(ref)[1];D=proposed(old)[:len(a['v'])]
    # Compute a second angular clearance envelope on real deformed faces, including rigid parts.
    limits=[]
    for pose in poses_to_fit:
        y,_=altered(ref,sex,pose,'waist',D,0)
        outer=np.maximum.reduce([fields('Before',sex,g,pose)['waist']for g in groups])
        inside=radial(y,a['t'],False)
        valid=(inside>3.)&(outer>4.)&(zgrid[:,None]>=87.)&(zgrid[:,None]<112.)
        limits.append(np.max(np.where(valid,outer-inside,-9.),axis=0))
    l,m,n=limits
    req=np.maximum(l+.23,np.minimum(m+.18,l+1.65))
    req=np.maximum(req,np.minimum(n+.09,l+2.05))
    # Close compression spots and relax excess circumference until the first supported face.
    req=np.maximum(-1.3,np.minimum(req,6.6))
    req=maximum_filter1d(req,3,mode='wrap')
    req=np.maximum(req,gaussian_filter1d(req,2.3,mode='wrap'))
    req=gaussian_filter1d(req,1.15,mode='wrap')
    if old['item']==belts[-1]:req=np.maximum(req,-.82)
    layers=[];info=[]
    for i,a in enumerate(unpack(key(ref))[1]):
        v=a['v'].astype(float)
        dm=proposed(old)[sum(len(q['v']) for q in unpack(key(ref))[1][:i]):][:len(v)]
        # A continuously differentiable correction on the assembled belt, smaller for pendulum mounts.
        xy=v+dm
        idx,mid,size,rigid=components(v,a['t'],None)
        corr=norm(xy[:,:2])*at(req,circle(xy))[:,None]
        peak=np.full(len(mid),-100.)
        np.maximum.at(peak,idx,at(req,circle(xy)))
        picked=(size<8.5)[idx]
        fixed=norm(mid[:,:2])*peak[:,None]
        corr[picked]=fixed[idx[picked]]
        if r['item']==belts[-1]:corr*=1-red(ref,i)[:,None]
        d=dm.astype(float);d[:,:2]+=corr
        layers.append(d)
    old.update(finetune_cm=req.tolist(),version=2)
    save_delta(old,layers)
    save(path,old)
    print(r['id'],np.round([req.min(),req.max()],2),flush=True)
if __name__=='__main__':
    for r in plans():improve(r)
