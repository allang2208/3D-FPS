"""Fit complete belt variants, preserving independent metal, stitched fittings and suspended quiver frames."""
from fit_scan import *
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.ndimage import maximum_filter1d
import gzip
inputs=read(ac/'Before/inventory.json')['assets']
basepb,baseout,baseitems=read3('Before')
poses_to_fit=['rest','Rifle.Idle','Crouch.Idle']
def profile_word(item):
    return {belts[0]:'Melee',belts[1]:'Tactical',belts[2]:'Arcane',belts[3]:'Quiver'}[item]
def circle(v):return np.mod(np.arctan2(v[:,1],v[:,0]),TAU)*AN/TAU
def at(q,c):return np.interp(c,np.arange(AN+1),np.r_[q,q[0]])
def ring_inside(v,t):
    a=radial(v,t,False)
    return np.where((a>4)&(a<40),a,np.nan)
def continuous(q,rad=2.0):
    good=np.isfinite(q)
    if not good.any():raise RuntimeError('No belt contact')
    a=np.interp(np.arange(len(q)),np.where(good)[0],q[good],period=len(q))
    return gaussian_filter1d(a,rad,mode='wrap')
def envelope(ref,sex,groups,pose):
    v,a,_=dressed(ref,sex,pose,'waist')
    e=np.maximum.reduce([fields('Before',sex,g,pose)['waist']for g in groups])
    e=maximum_filter(e,size=(2,2),mode=('nearest','wrap'))
    return ring_inside(v,a['t']),e
def solution(ref,sex,item,groups):
    trials=[]
    support=[envelope(ref,sex,groups,t)for t in poses_to_fit]
    mode=groups[0]['id'];quiver=item==belts[-1]
    candidates=[0,-3,-6] if not quiver else [0]
    if mode=='heavy_tactical'and not quiver:candidates.extend([-9,-12,-15,-18])
    for steps in candidates:
        limits=[]
        for mid,field in support:
            new=np.roll(field,-steps,axis=0)
            valid=np.isfinite(mid)&(new>4)&(zgrid[:,None]>88.)&(zgrid[:,None]<111.)
            w=np.where(valid,new-mid,-90.)
            lim=np.max(w,axis=0)
            lim[lim<-20]=np.nan
            limits.append(lim)
        p,q,r=limits
        req=np.fmax(p+.24,np.minimum(q+.19,p+1.35))
        req=np.fmax(req,np.minimum(r+.12,p+1.50))
        req=continuous(req,1.05)
        # Convex transitions: spread sharp shoulder/pouch bulges over a band of supple leather.
        blur=gaussian_filter1d(req,3.,mode='wrap')
        req=np.maximum(req,blur)
        req=maximum_filter1d(req,3,mode='wrap')
        for _ in range(2):req=np.maximum(req,gaussian_filter1d(req,2.4,mode='wrap'))
        req=gaussian_filter1d(req,1.5,mode='wrap')
        dl=np.clip(req,-3.7,6.6)
        cost=.11*abs(steps)+.07*np.mean(np.abs(dl))+.27*max(0,np.nanmax(p-dl))+.38*max(0,np.max(req))+.1*np.max(abs(np.diff(dl)))
        trials.append((float(cost),steps*STEP,dl))
    _,height,dl=min(trials,key=lambda t:t[0])
    return dl,float(height)
def components(v,t,am):
    # Merge duplicate UV corners for component identity only. Never weld the authored game mesh.
    q=np.rint(v*1000).astype(np.int64)
    keys=(q[:,0]+200000)*1000000**2+(q[:,1]+200000)*1000000+(q[:,2]+200000)
    _,inverse=np.unique(keys,return_inverse=True);inverse=inverse.ravel()
    f=inverse[t]
    a=coo_matrix((np.ones(len(f)*2,'b'),(f[:,0].repeat(2),f[:,1:].reshape(-1))),shape=(int(inverse.max())+1,)*2)
    count,labels=connected_components(a,directed=False);ids=labels[inverse]
    upper=np.full((count,3),-1e6);lower=np.full((count,3),1e6)
    for j in range(3):
        np.maximum.at(upper[:,j],ids,v[:,j]);np.minimum.at(lower[:,j],ids,v[:,j])
    mid=(upper+lower)*.5
    extent=np.linalg.norm(upper[:,:2]-lower[:,:2],axis=1)
    # Preserve rigid parts as rigid pieces, including rivets, trim, magazines and locks.
    flag=(extent>1.15)&(extent<12.7)
    if am is not None:flag&=(np.bincount(ids,weights=am)/np.bincount(ids)<.98)
    return ids,mid,extent,flag
def deform(v,t,dr,height,mask):
    angles=circle(v)
    d=np.zeros_like(v,dtype=float);d[:,:2]=norm(v[:,:2])*at(dr,angles)[:,None];d[:,2]=height
    idx,mid,size,rigid=components(v,t,mask)
    base=norm(mid[:,:2])*at(dr,circle(mid))[:,None]
    # Keep the rigid hardware sitting on the centre of the matching strap surface.
    pick=rigid[idx]
    d[pick,:2]=base[idx[pick]]
    if mask is not None:
        # Suspension attachment moves with the strap, the quiver, arrow tips and pivot retain their current rigid reference.
        d*=1.-mask[:,None]
    return d,dict(components=len(mid),rigid=int(rigid.sum()))
def plans():
    rows=[]
    for sex in rigs:
        for item in belts:
            branches={}
            for g in sets:
                name=g['id']
                # Crew tops have three distinct waist contacts; share only if the fit stays within the chosen physical clearance.
                k='base'if name in ('modern_tactical','st6_tactical','ranger_field') else name
                branches.setdefault(k,[]).append(g)
            for slug,groups in branches.items():
                paths=[beltref(baseout,sex,item,g['pieces'][1],g['pieces'][2])for g in groups]
                if len(set(paths))!=1:raise RuntimeError(paths)
                rows.append(dict(sex=sex,kind='belt',item=item,source=paths[0],id=profile_word(item)+'_'+sex+'_'+slug,
                                 sets=[g['id']for g in groups],shirts=[g['pieces'][1]for g in groups],default=slug=='base'))
    return rows
def save_delta(row,arrays):
    k=key(row['source'])
    path=cache/('Delta'+str(row.get('version','')))/(row['id']+'.bin')
    path.parent.mkdir(exist_ok=True,parents=True)
    temp=path.with_suffix('.tmp')
    with temp.open('wb') as file:
        for a in arrays:
            if not np.isfinite(a).all():raise ValueError(row['id'])
            np.asarray(a,dtype='<f4').tofile(file)
    temp.replace(path)
    row.update(sha256=inputs[k]['sha256'],patch=sha(path),file=str(path),source_key=k)
def create(r):
    out=author/'Recipes'/(r['id']+'.json')
    if out.exists()and Path(read(out)['file']).exists():return read(out)
    groups=[g for g in sets if g['id']in r['sets']]
    ref=r['source'];sex=r['sex']
    d,h=solution(ref,sex,r['item'],groups)
    b,lo=unpack(key(ref))
    layers=[];info=[]
    for l,t in enumerate(lo):
        mask=red(ref,l) if r['item']==belts[-1] else None
        move,count=deform(t['v'].astype(float),t['t'],d,h,mask)
        layers.append(move);info.append(count)
    r.update(band_cm=d.tolist(),height=h,levels=info)
    save_delta(r,layers)
    save(out,r)
    print(r['id'],np.round([d.min(),d.mean(),d.max(),h],2),flush=True)
    return r
if __name__=='__main__':
    rows=plans()
    if len(sys.argv)>1:rows=[q for q in rows if any(s in q['id'] for s in sys.argv[1:])]
    for q in rows:create(q)
