"""Split unsupported belt chords using shared edge midpoints on the original section and weight domain."""
from draft import *
import struct
def section(v,f,mask,limit):
    p=v[f]
    need=(np.max(np.linalg.norm(p[:,:,:2]-np.roll(p[:,:,:2],1,axis=1),axis=2),axis=1)>limit)&(np.min(p[:,:,2],1)>86.)
    if not need.any():return v,f,mask,[],None
    points=[];masks=[];pairs=[];tris=[];new={}
    def vertex(i):return v[i]if i<len(v)else points[i-len(v)]
    def w(i):return mask[i]if i<len(v)else masks[i-len(v)]
    stack=f[need].tolist()
    while stack:
        tri=stack.pop()
        i,j,k=tri
        a=vertex(i)[:2];b=vertex(j)[:2];c=vertex(k)[:2]
        l=[np.linalg.norm(a-b),np.linalg.norm(b-c),np.linalg.norm(c-a)]
        if max(l)<=limit:
            tris.append(tri);continue
        q=l.index(max(l));i,j,k=(tri[q:]+tri[:q])
        key=(min(i,j),max(i,j))
        if key not in new:
            mid=len(v)+len(points)
            new[key]=mid
            points.append((vertex(i)+vertex(j))*.5)
            masks.append(np.rint((w(i)+w(j))*127.5)/255.)
            pairs.append([i,j])
        mid=new[key]
        stack.extend([(i,mid,k),(mid,j,k)])
    faces=np.vstack([f[~need],tris]).astype('i')
    return np.vstack([v,points]),faces,np.r_[mask,masks],pairs,faces
def mesh(a,mask,lod,writer=None):
    vs=[];ts=[];ms=[];wv=[];offset=0
    for slot,start,nt,first,n,hidden in a['sec']:
        s=slice(first,first+n)
        ff=a['t'][start//3:start//3+nt]-first
        v,t,m,p,f=section(a['v'][s],ff,mask[s],[2.6,3.4,4.7][min(2,lod)])
        if writer:
            writer.write(struct.pack('<ii',len(p),0 if f is None else len(f)))
            if f is not None:
                writer.write(np.asarray(p,dtype='<i4').tobytes())
                writer.write(f.astype('<i4').tobytes())
        vs.append(v);ts.append(t+offset);ms.append(m)
        wv.append((s,p));offset+=len(v)
    return np.vstack(vs).astype('f8'),np.vstack(ts),np.concatenate(ms),wv
def posed(ref,sex,role,lod,wv):
    p,a,b=dressed(ref,sex,role,'waist',lod)
    result=[]
    for s,pairs in wv:
        data=list(p[s]) if pairs else p[s]
        for i,j in pairs:data.append((data[i]+data[j])*.5)
        result.append(data)
    return np.vstack(result)
def compute(r):
    dest=author/'Recipes'/(r['id']+'.json')
    row=read(dest)
    if row.get('version')==3:return
    ref=r['source'];sex=r['sex'];quiver=r['item']==belts[-1]
    groups=[g for g in sets if g['id']in r['sets']]
    raw=cache/'Delta3'/(r['id']+'.bin.split');raw.parent.mkdir(parents=True,exist_ok=True)
    layers=[];stats=[]
    with raw.open('wb')as f:
        for l,a in enumerate(unpack(key(ref))[1]):
            mask=red(ref,l) if quiver else np.zeros(len(a['v']))
            v,t,m,wv=mesh(a,mask,l,f)
            if l==0:
                env=[];frames=[];radii=[]
                for pose in poses_to_fit:
                    field=np.maximum.reduce([fields('Before',sex,g,pose)['waist']for g in groups])
                    pos=posed(ref,sex,pose,l,wv) if pose!='rest'else v
                    env.append(maximum_filter(field,(2,2),mode=('nearest','wrap')))
                    frames.append(pos)
                    radii.append(radial(pos,t,False))
                def deficit(views,h):
                    results=[]
                    for q,surface in zip(views,env):
                        vent=np.roll(surface,-h,axis=0)
                        valid=(q>3.)&(vent>4.)&(zgrid[:,None]>86.)&(zgrid[:,None]<112.)
                        results.append(np.max(np.where(valid,vent-q,-12),axis=0))
                    a0,b0,c0=results
                    req=np.maximum(a0+.22,np.minimum(b0+.12,a0+1.5))
                    req=np.maximum(req,np.minimum(c0+.08,a0+2.2))
                    return req
                options=[0] if quiver else [0,-2,-4,-6]
                if 'heavy_tactical'in r['sets']and not quiver:options.extend([-8,-10,-12,-14,-16])
                trials=[]
                for h in options:
                    req=deficit(radii,h)
                    req[req<-10]=np.nan
                    p=continuous(req,.78)
                    p=np.maximum(p,gaussian_filter1d(p,3.3,mode='wrap'))
                    p=gaussian_filter1d(maximum_filter1d(p,3,mode='wrap'),1.95,mode='wrap')
                    score=np.mean(np.abs(p))+.24*np.max(p)+.025*abs(h)+.26*np.max(abs(np.diff(p)))
                    trials.append((score,h,np.clip(p,-5.,8.2)))
                _,height,band=min(trials,key=lambda x:x[0])
                height=height*STEP
            # Allow leather to follow the arc. Preserve subassemblies up to the size of individual buckles.
            idx,mid,size,rigid=components(v,t,m if quiver else None)
            picked=(rigid&(size<6.8))[idx]
            def apply(band):
                d=np.zeros_like(v)
                d[:,:2]=norm(v[:,:2])*at(band,circle(v))[:,None]
                base=norm(mid[:,:2])*at(band,circle(mid))[:,None]
                d[picked,:2]=base[idx[picked]]
                d[:,2]=height
                return d*(1-m[:,None])
            move=apply(band)
            if l==0:
                for rep in range(2):
                    check=[radial(q+move,t,False)for q in frames]
                    req=deficit(check,0)
                    req=np.maximum(-.09,np.minimum(2.,req))
                    req=gaussian_filter1d(maximum_filter1d(req,3,mode='wrap'),1.3,mode='wrap')
                    band=np.clip(band+req*.83,-4.9,8.6)
                    move=apply(band)
            layers.append(move)
            stats.append(dict(faces=len(t),added_vertices=len(v)-len(a['v']),rigid_parts=int(rigid.sum())))
    row.update(version=3,band_cm=band.tolist(),height=height,levels=stats,split=sha(raw))
    row.pop('finetune_cm',None)
    save_delta(row,layers);save(dest,row)
    print(row['id'],np.round([height,band.min(),band.max()],2),stats[0]['added_vertices'],flush=True)
def trial():
    for pose in poses_to_fit:
        res={};backs={}
        for r in plans():
            row=read(author/'Recipes'/(r['id']+'.json'))
            sex=r['sex'];ref=r['source']
            a=shape(ref)[1];v,t,m,wv=mesh(a,red(ref),0)
            if pose!='rest':v=posed(ref,sex,pose,0,wv)
            v+=proposed(row)[:len(v)]
            _,hip,sp=poses(sex,pose)
            view=rear(transform(v,np.linalg.inv(sp)@hip),t,-1.)
            for g in sets:
                if g['id']not in r['sets']:continue
                env=fields('Before',sex,g,pose)['waist']
                res['/'.join([sex,g['id'],r['item']])]=gaps(v,dict(t=t),env,sex)
                backs.setdefault(sex+'_'+g['id'],[]).append(view)
        save(cache/'BeltR3'/(pose+'.json'),res)
        np.savez_compressed(cache/'BeltR3'/(pose+'.npz'),**{k:np.stack(q)for k,q in backs.items()})
        print(pose,flush=True)
if __name__=='__main__':
    for r in plans():compute(r)
    trial()
