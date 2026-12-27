"""Cross-check the surviving donor corners and CPD/relief masks against UE soft vertices, at each original level."""
from audit import *
def colors(ref,levels):
    raw=np.memmap(cache/'Masks'/(key(ref)+'.rgba'),'u1','r').reshape(-1,4)
    return np.split(raw,np.cumsum([len(x['v'])for x in levels[:-1]]))
def compare(r):
    donor,base=unpack(key(r['source']))
    dest,revised=unpack(key(r['dest']))
    if donor!=dest:raise ValueError('ref pose drift '+r['id'])
    pairs=[]
    delta=np.memmap(r['file'],'f','r').reshape(-1,3)
    offset=0
    for i,(a,z,cin,cout)in enumerate(zip(base,revised,colors(r['source'],base),colors(r['dest'],revised))):
        keep=np.arange(len(a['v']))
        c=len(a['v'])
        if r.get('split'):
            v,t,m,w=mesh(a,red(r['source'],i),i)
            keep=np.concatenate([np.arange(sl.start,sl.stop)+shift for (sl,p),shift in zip(w,np.r_[0,np.cumsum([len(p)for s,p in w])[:-1]])])
            c=len(v)
        expect=a['v']+delta[offset+keep];offset+=c
        # Only count original vertices used by intact faces.
        q=expect[a['t']].astype(float)
        unmodified=a['v'][a['t']]
        def size(q):
            return np.linalg.norm(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]),axis=1)
        src=np.unique(a['t'][(size(q)>1.1e-7)&(size(unmodified)>1.1e-7)])
        bones=np.union1d(a['w']['b'],z['w']['b'])
        def get(q):
            x=np.zeros((len(q['v']),len(bones)),'f')
            w=q['w'];x[w['v'],np.searchsorted(bones,w['b'])]=w['w']
            return x
        orig=get(a);new=get(z)
        tree=cKDTree(z['v'])
        distances,idx=tree.query(expect[src],workers=2)
        mask=(cin[src]!=cout[idx]).any(1)
        diff=np.max(abs(orig[src]-new[idx]),axis=1)
        check=np.where(mask|(diff>.00004))[0]
        if len(check):
            # A hard edge may have multiple vertices at one position. Require a single matching source tuple.
            _,nn=tree.query(expect[src[check]],k=12,workers=2)
            invalid=(cin[src[check],None,:]!=cout[nn]).any(2)
            error=np.max(abs(orig[src[check],None,:]-new[nn]),axis=2)
            far=np.linalg.norm(expect[src[check],None,:]-z['v'][nn],axis=2)>.00012
            mask[check]=(invalid|far).all(1)
            diff[check]=np.where(far|invalid,1.,error).min(1)
        rec=dict(original_corners=len(src),moved_more_than_1um=int((distances>.00012).sum()),cpd_mismatch=int(mask.sum()),
                 skin_delta_over_4e5=int((diff>.00004).sum()),max_delta=float(diff.max()),uv_layers=z['uv'],bones=len(bones),range_bgra=[cout.min(0).tolist(),cout.max(0).tolist()])
        pairs.append(rec)
    return pairs
def report():
    out=cache/'donor_corners.json'
    results=read(out) if out.exists() else {}
    jobs=[r for r in aliases()if r['skin']]
    for i,r in enumerate(jobs):
        k=key(r['dest'])
        if not (work/'Mesh'/(k+'.bin')).exists() or k in results:continue
        results[k]=compare(r)
        if i%6==0:save(out,results);print(i,r['id'],flush=True)
    save(out,results)
    final={key(r['dest']):results[key(r['dest'])]for r in jobs if key(r['dest'])in results}
    if len(final)==len(jobs):save(art/'After/corners.json',final)
    print(len(final),{name:sum(l[name] for levels in final.values()for l in levels)for name in ['original_corners','moved_more_than_1um','cpd_mismatch','skin_delta_over_4e5']})
if __name__=='__main__':report()
