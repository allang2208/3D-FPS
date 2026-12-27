from skirt27 import *
from pathlib import Path
def compute(tag,spec,revision):
    ref=spec['ref']
    ll,cc=raw_source(spec['file'])
    assert len(cc)==1 and cc[0]['owned']==1
    b,a=shape(ref)
    waist=next(v['tf'][:2]for v in b if v['name']=='pelvis')
    d=sources/revision
    d.mkdir(exist_ok=True,parents=True)
    target=d/(tag+'.uvbin')
    maps={j:patch_grid(a,j,1.06 if revision=='Hip02'else .95) for j in (4,9)}
    def point(part,orig,normals,uv):
        new,nn,w,delta,tri=maps[part]
        uv=np.clip(uv[:,::-1],0.,1.)
        mix=np.clip(w(uv),0.,1.)[:,None]
        # Ease nearby low resolution vertices onto the same revised silhouette.
        dst=orig+delta(uv)
        dst=dst+(new(uv)-dst)*smooth(mix*1.3)
        ww=smooth(mix*3.)
        zz=norm(ww*nn(uv)+(1.-ww)*normals)
        return dst,zz,mix[:,0]>.0002
    stats=[]
    with target.open('wb')as file:
        file.write(struct.pack('<i',len(ll)))
        for lod,layer in enumerate(ll):
            z=layer['rows'];updates=[]
            if layer['gen']:
                file.write(struct.pack('<i',0));continue
            for part in (4,9):
                q=z[z['slot']==part]
                if not len(q):continue
                dst,n,keep=point(part,q['p'].astype(float),q['n'],q['uv'])
                # Every UV instance sharing a point must describe the same final location.
                p0,inv=np.unique(q['v'],return_inverse=True);inv=inv.ravel()
                avg=np.stack([np.bincount(inv,weights=x)/np.bincount(inv)for x in dst.T],axis=1)
                pick=np.zeros(len(p0),bool);np.logical_or.at(pick,inv,keep)
                keep=pick[inv]
                out=avg[inv]
                dist=np.linalg.norm(out-q['p'],axis=1)
                assert np.isfinite(n).all() and dist.max()<4.5
                stats.append(dict(level=lod,section=part,corners=int(keep.sum()),points=int(pick.sum()),max_cm=float(dist.max())))
                arr=np.empty(int(keep.sum()),dtype=[('id','<i4',2),('values','<f4',9)])
                arr['id']=np.c_[q['v'],q['i']][keep]
                arr['values']=np.c_[q['p'],out,n][keep]
                updates.append(arr)
            file.write(struct.pack('<i',sum(len(x)for x in updates)))
            for item in updates:item.tofile(file)
        # Transfer by corresponding proxy UV. Preserve the authored difference in ease between simulation and shell.
        c=cc[0];p=c['v'].astype(float);t=c['t']
        def ease(z):return smooth((z-16.)/31.)*smooth((100.-z)/14.)
        reference=p.copy()
        reference[:,:2]+=(p[:,:2]-waist)*ease(p[:,2])[:,None]*[.119,.185]
        proxy=ll[0]['rows'];proxy=proxy[proxy['slot']==9]
        distance,k=cKDTree(proxy['p']).query(reference)
        assert max(distance)<.03 and len(np.unique(proxy[k]['p'],axis=0))==len(p)
        v,n,mask=point(9,reference,c['n'],proxy['uv'][k])
        v[:,:2]=waist+(v[:,:2]-waist)/(1.+ease(v[:,2])[:,None]*[.119,.185])
        v[~mask]=p[~mask]
        normal=np.zeros_like(p)
        face=np.cross(v[t[:,2]]-v[t[:,0]],v[t[:,1]]-v[t[:,0]])
        for j in range(3):np.add.at(normal,t[:,j],face)
        n=norm(normal)
        assert not folds(None,v,t)[0] and np.linalg.norm(n[mask],axis=1).min()>.99
        phys=np.empty(int(mask.sum()),dtype=[('id','<i4'),('values','<f4',9)])
        phys['id']=np.flatnonzero(mask)
        phys['values']=np.c_[p,v,n][mask]
        file.write(struct.pack('<i',len(phys)));phys.tofile(file)
        print(tag,len(phys),stats)
    name='SK_Blue_Kaitlin_'+tag.split('_')[-1]
    dst='/Game/Characters/ModularOutfit20260924/Wardrobe20261226/Contact27/'+revision+'/'+name
    return dict(id=tag,source=ref,source_key=key(ref),dest=dst+'.'+name,sha256=spec['sha256'],file=str(target),patch=sha(target),
      levels=stats,physical_points=len(phys),version=revision,kind='Robe',skin=True,sex='Kaitlin',item=sets[7]['pieces'][1])
def main(version):
    source_rows=read(stage/'dress_sources.json')
    jobs=[compute(tag,spec,version)for tag,spec in source_rows.items()if tag.startswith('Kaitlin_')]
    save(stage/version/'garments.json',jobs)
if __name__=='__main__':main(sys.argv[1])
