"""CPU derivation from a single V10 master. Bind poses and weapon geometry stay native."""
from meshio10 import *
from sculpt import unit, geom, normals, turn
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from collections import Counter
from functools import lru_cache
from contextlib import nullcontext
import traceback

layout=load(W/'layout.json')
master=np.load(R/'Master/sculpt.npz')
T=master['tri'];U=master['uv'];X=master['rest'];N=master['normal'];D=master['delta']
uvtree=cKDTree(U.reshape(-1,2));ptree=cKDTree(X)
keys=list(layout);base=Mesh(keys[0])
cor=dict(np.load(R/'Master/joints.npz'))
same=np.eye(3)
def values(a,mean=False):
    d,ix=uvtree.query(a.uv.reshape(-1,2))
    ids=a.t.ravel()
    matched=np.full(len(a.p),-1,int)
    good=d<.00004
    matched[ids[good]]=T.ravel()[ix[good]]
    dis=np.linalg.norm(a.p-X[matched],axis=1)
    aligned=np.median(dis[matched>=0])<.02
    if aligned:
        near=ptree.query(a.p)
        use=(matched<0)|((dis>.15)&(near[0]<.02))
        matched[use]=near[1][use]
        return matched,None
    # Fit each rest neighbourhood in the local frame of the target (asymmetric native binds).
    ok=matched>=0;j=matched.copy()
    nearest=np.flatnonzero(ok)[cKDTree(a.p[ok]).query(a.p[~ok])[1]]
    j[~ok]=j[nearest]
    off=np.roll(ids.reshape(-1,3),1,1).ravel()
    cov=np.zeros((len(j),3,3))
    B=a.p[ids]-a.p[off];A=X[j[ids]]-X[j[off]]
    h=unit(B)[:,:,None]*unit(A)[:,None,:]
    for v in [ids,off]:np.add.at(cov,v,h)
    # Normal observations constrain rank-deficient seam neighbourhoods.
    nn=a.n.reshape(-1,3)
    normal_ref=N.reshape(-1,3)[ix]
    np.add.at(cov,ids[good],(nn[:,:,None]*normal_ref[:,None,:])[good])
    l,_,r=np.linalg.svd(cov)
    l[:,:,2]*=np.sign(np.linalg.det(l@r))[:,None]
    rot=l@r
    rot[~ok]=rot[nearest]
    return j,rot
def rotate(vec,rot):return np.einsum('...ij,...j->...i',rot,vec) if rot is not None else vec
def tan(p,t,n,uv):
    e=p[t[:,1:]]-p[t[:,0,None]];q=uv[:,1:]-uv[:,0,None]
    axis=unit((e[:,0]*q[:,1,1:]-e[:,1]*q[:,0,1:])*np.where(np.linalg.det(q)>=0,1,-1)[:,None])
    det=np.linalg.det(q)
    # Smooth tangents only across corners that share a UV and an orientation.
    binor=unit((e[:,1]*q[:,0,0,None]-e[:,0]*q[:,1,0,None])*np.where(det>=0,1,-1)[:,None])
    key=(t.astype(np.int64)*2+(det>=0)[:,None])*10000000000+np.rint(uv[:,:,0]*80000).astype(np.int64)*100000+np.rint(uv[:,:,1]*80000).astype(np.int64)
    _,rev=np.unique(key.ravel(),return_inverse=True)
    tang=np.zeros((rev.max()+1,3));np.add.at(tang,rev,np.repeat(axis,3,axis=0))
    tang=tang[rev].reshape(n.shape);tang-=np.sum(tang*n,-1,keepdims=True)*n
    dead=np.linalg.norm(tang,axis=-1)<1e-7
    if dead.any():
        h=n[dead];tang[dead]=np.cross(h,np.eye(3)[np.argmin(abs(h),axis=1)])
    tang=unit(tang)
    sign=np.where((np.cross(n,tang)*binor[:,None,:]).sum(2)<0,-1.,1.)
    return tang,sign

def repair_uv(uv,p,tri,mapped):
    # Correct atlas spill at small patched triangles locally, selecting a single island per triangle.
    uv=uv.copy()
    def errors():
        q=uv[:,1:]-uv[:,0,None]
        area=np.linalg.norm(geom(p,tri),axis=1)
        density=np.sqrt(np.abs(np.linalg.det(q))/np.maximum(1.e-9,area))*4096
        return ((uv<0)|(uv>1)).any((1,2))|(np.linalg.norm(q,axis=2).max(1)>.10)|(density>175)|(density<3)
    bad=np.flatnonzero(errors())
    if len(bad):
        match=default_uv()
        for i in bad:
            ids=mapped[tri[i]]
            cand=np.unique([j for v in ids for j in match[v]])
            r=X[ids].mean(0)
            j=cand[np.argmin(np.linalg.norm(X[T[cand]].mean(1)-r,axis=1))]
            ref=X[T[j]];b=ref[1:]-ref[0]
            coeff=(X[ids]-ref[0])@np.linalg.pinv(b)
            bary=np.c_[1-coeff.sum(1),coeff]
            projected=bary@U[j]
            if np.unique(ids).size<3 or abs(np.linalg.det(projected[1:]-projected[0]))<1e-10:
                projected=U[j].mean(0)+(U[j]-U[j].mean(0))*.28
            shrink=max(1.,float(-bary.min()*3.3+1))
            uv[i]=U[j].mean(0)+(projected-U[j].mean(0))/shrink
    # Bound extremely small patch UVs to the physical scale of their surface.
    for i in np.flatnonzero(errors()):
        px=p[tri[i]]
        e=px[1:]-px[0]
        l=np.linalg.norm(e[0])
        if l<1.e-7:continue
        u=e[0]/l;v=unit(np.cross(unit(np.cross(*e)),u))
        shape=np.column_stack(((px-px.mean(0))@u,(px-px.mean(0))@v))
        ref=mapped[tri[i,0]];ids=default_uv()[ref]
        j=ids[np.argmin(np.linalg.norm(X[T[ids]].mean(1)-X[ref],axis=1))]
        center=U[j].mean(0)
        uv[i]=center+shape*min(.0095,.0028/max(.001,np.abs(shape).max()))
    return uv,len(bad),len(np.flatnonzero(errors()))
@lru_cache(maxsize=1)
def default_uv():
    rows=[[] for _ in X]
    for j,t in enumerate(T):
        for v in t:rows[v].append(j)
    return rows

def guard_skin(p,t,n,w,sgn):
    """Minimum displacement under local front-facing constraints. Keep UV seams welded."""
    from scipy.optimize import minimize
    q=geom(p,t)*sgn;vn=unit(n.mean(1))
    mask=(unit(q)*vn).sum(1)<.025
    if not mask.any():return p
    patch=np.unique(w[t[mask]])
    near=np.flatnonzero(np.isin(w[t],patch).any(1))
    local=t[near];fixed=p[local];norm=vn[near]*sgn
    index=np.full(w.max()+1,len(patch));index[patch]=np.arange(len(patch));ix=index[w[local]]
    area=np.linalg.norm(q[near],axis=1)
    def constraints(x):
        pc=fixed+np.vstack([x.reshape(-1,3),np.zeros(3)])[ix]
        delta=np.cross(pc[:,1]-pc[:,0],pc[:,2]-pc[:,0])
        return (delta*norm).sum(1)-.065*np.maximum(area,np.linalg.norm(delta,axis=1))-.000015
    z=np.zeros(3*len(patch))
    res=minimize(lambda x:x@x,z,jac=lambda x:2*x,method='SLSQP',bounds=[(-.165,.165)]*len(z),
        constraints={'type':'ineq','fun':constraints},options={'ftol':1.e-10,'maxiter':65})
    delta=np.vstack([res.x.reshape(-1,3),np.zeros(3)])[index[w]]
    if constraints(res.x).min()>-5e-6:
        return p+delta
    raise ValueError(('local guard',len(patch),res.message,constraints(res.x).min()))

def derive(a):
    mapped,rot=values(a)
    # Keep split vertices coincident. Derive original and deformed geometric normals together.
    _,v,w=np.unique(a.p.round(5),axis=0,return_index=True,return_inverse=True)
    t=w[a.t];x=a.p[v];sign=np.sign((geom(a.p,a.t)*a.n.mean(1)).sum())
    displacement=rotate(D[mapped],rot)[v]
    f0=unit(geom(x,t))*sign
    oldn=normals(x,t,sign)
    for i in range(18):
        p=x+displacement
        n1=normals(p,t,sign)
        fn=unit(geom(p,t))*sign
        ang=(f0*fn).sum(1)
        bad=((ang<.90)&(np.linalg.norm(f0,axis=1)>.5)) | (((fn*n1[t].mean(1)).sum(1)<.005)&((f0*oldn[t].mean(1)).sum(1)>.005))
        if not bad.any():break
        displacement[np.unique(t[bad])]*=.45
    p=a.p+displacement[w]
    # The earlier steel hammer has two collapsed patch edges at the thumb saddle.
    # Open the low-valence points by 0.12 mm toward their own fan centres.
    if a.k=='e265bf95206c':
        for vi in (4921,5167):
            fan=np.flatnonzero((a.t==vi).any(1))
            assert len(fan)==4
            p[vi]+=.012*unit(p[np.unique(a.t[fan])].mean(0)-p[vi])
            assert (unit(geom(p,a.t[fan]))*sign*a.n[fan].mean(1)).sum(1).min()>.8
        fn=unit(geom(p,a.t))*sign
    nn=turn(oldn[t],n1[t],a.n)
    sm=unit(nn*.78+n1[t]*.22)
    guide=np.linalg.norm(D[mapped],axis=1)[a.t]*100
    nn=unit(nn+(sm-nn)*np.clip(guide,0,1)[...,None])
    # Keep the approved surface normals where a pre-existing thin patch is marginal.
    nn[(nn*fn[:,None,:]).sum(2).mean(1)<.02]=a.n[(nn*fn[:,None,:]).sum(2).mean(1)<.02]
    p=guard_skin(p,a.t,nn,w,sign)
    uv,count,remain=repair_uv(a.uv,p,a.t,mapped)
    shapes={}
    for name,d in cor.items():
        if name[-1].lower() not in layout[a.k]['sides']:continue
        new=rotate(d[mapped],rot)
        if name in a.morph:
            if name.startswith('JC_Elbow'):continue
            old=a.delta(name)
            # Retain the pose-specific component and add the new volume response.
            factor=.32 if rot is not None else .75
            new=old*(1-factor)+new*factor
        if np.linalg.norm(new,axis=1).max()>.01:shapes[name]=new
    from flex_solve import adjust
    guard=adjust(a,p,nn,shapes,layout[a.k]['sides'])
    return p,nn,uv,shapes,dict(flex=guard,repaired=count,uv_warn=remain,rot=rot is not None,move_mm=round(float(np.linalg.norm(p-a.p,axis=1).max()*10),4))

def write_deltas(f,shapes,ids):
    for name,d in shapes.items():
        b=name.encode('ascii')
        mask=np.linalg.norm(d,axis=1)>1e-5
        assert mask.any() and np.isfinite(d).all(),name
        f.write(struct.pack('<i',len(b))+b+struct.pack('<i',int(mask.sum())))
        rows=np.empty(mask.sum(),dtype=[('v','i4'),('d','3f4')])
        rows['v']=ids[mask];rows['d']=d[mask];rows.tofile(f)
def examples(k):
    f=W/'examples'/(k+'.npz')
    if not f.exists():return {}
    shapes=dict(np.load(f))
    parked=W/'parked'/(k+'.npz')
    if parked.exists():shapes.update(dict(np.load(parked)))
    return shapes
def regular(a, stream=None):
    p,n,uv,shapes,report=derive(a)
    shapes.update(examples(a.k))
    delta=W/'slivers'/(a.k+'.npy')
    if delta.exists():p+=np.load(delta)
    if a.k in group('gloves'):
        rows=load(W/'rims.json')[a.k]
        rim=np.asarray(rows['shared'])
        if len(rim):
            dist=cKDTree(rim).query(a.p)[0]
            lock=dist<.0002
            if lock.sum()<len(rim)*.85:raise RuntimeError('rim lookup '+a.k)
            # Exact leather boundary and smooth transition to the new hand surface.
            band=np.clip((dist-.0002)/.51,0,1);band=band*band*(3-2*band)
            p=a.p+(p-a.p)*band[:,None]
            n=unit(a.n+(n-a.n)*band[a.t,None])
            for name,d in shapes.items():
                old=a.delta(name) if name in a.morph else np.zeros_like(p)
                shapes[name]=old+(d-old)*band[:,None]
            report.update(leather_lock=int(lock.sum()))
    tg,sgn=tan(p,a.t,n,uv)
    order=np.arange(a.c.size)
    if len(np.unique(a.c['id']))<a.c.size:order=np.unique(a.c['id'],return_index=True)[1]
    dst=W/'patch'/(a.k+'_0.bin')
    dst.parent.mkdir(exist_ok=True)
    with (dst.open('wb') if stream is None else nullcontext(stream)) as f:
        f.write(struct.pack('<4i',101023,len(p),len(order),len(shapes)))
        rows=np.empty(len(p),dtype=[('v','i4'),('p','3f4')]);rows['v']=a.v['id'];rows['p']=p;rows.tofile(f)
        c=np.empty(a.t.shape,dtype=[('id','i4'),('n','3f4'),('uv','2f4'),('tg','3f4'),('s','f4')])
        c['id']=a.c['id'];c['n']=n;c['uv']=uv;c['tg']=tg;c['s']=sgn
        c.reshape(-1)[order].tofile(f)
        write_deltas(f,shapes,a.v['id'])
    return dict(**report,updated=list(shapes),source=a.k)
@lru_cache(maxsize=1)
def atlas():
    # Align the live M4 mesh-description corners to the atlas by UV, including seams.
    master_id=values(base)[0]
    idx=uvtree.query(base.uv)[1]//3
    region=master['region'][np.median(idx,axis=1).astype(int)]
    assert list(np.bincount(region))==[5946,7750,23390],np.bincount(region)
    channel=np.fromfile(W/'channels.bin',dtype='f4').reshape(-1,4,3,2).transpose(0,2,1,3).reshape(-1,4,2)
    dist,ic=cKDTree(channel[:,0]).query(base.uv)
    aux=channel[ic]
    aux[:,:,0]=base.uv
    assert np.mean(dist<.0002)>.995
    p,n,uv,_,_=derive(base)
    tg,sign=tan(p,base.t,n,uv)
    return master_id,region,aux,p,n,tg,sign

def swap(a, stream=None):
    item=layout[a.k]
    assert item['bind_delta']<.002 and item['bind_angle']<.01 and not item['missing']
    mapped,region,aux,p,n,tg,sign=atlas()
    rows=np.ones(len(base.t),bool)
    if len(item['sides'])==1:
        rows=(base.p[base.t].mean(1)[:,0]<0)==(item['sides'][0]=='l')
    keep=np.unique(base.t[rows])
    inv=np.full(len(base.p),-1,int);inv[keep]=np.arange(len(keep))
    v=base.v[keep].copy();v['p']=p[keep];v['id']=np.arange(len(v))
    for idx in np.unique(v['bone'][v['w']>0]):
        # The source and destination joint indices need not coincide.
        select=(base.v['bone'][keep]==idx)&(v['w']>0)
        v['bone'][select]=a.bones[base.names[idx]]['index']
    assert np.all(np.abs(v['w'].sum(1)-1)<.001)
    slots=np.unique(a.c['mat']);assert len(slots) in (2,3)
    orig=np.array([np.sum(a.c['mat'][:,0]==slot)for slot in slots])
    assert orig[0] in (5946,2973) and (len(slots)==2 or orig[1] in [7750,3875])
    slot_ids=slots[np.minimum(region[rows],len(slots)-1)]
    shapes={name:d[mapped[keep]] for name,d in cor.items() if name[-1].lower() in item['sides']}
    if a.morph:
        # Transfer the tools' authored grip fixes by surface correspondence.
        assert all(k.startswith('JC_') for k in a.morph)
        current=base.p[keep]
        near,ids=cKDTree(a.p).query(current)
        ds,ii=uvtree.query(a.uv)
        map_v=np.full(len(X),-1,int)
        good=ds<2e-5
        map_v[T.ravel()[ii[good]]]=a.t[good]
        ix=map_v[mapped[keep]]
        use=(ix>=0)&(np.linalg.norm(a.p[ix]-current,axis=1)<.22)
        ids[use]=ix[use]
        for name in a.morph:
            if name in shapes:continue
            vals=a.delta(name)
            copy=vals[ids].copy()
            if np.linalg.norm(copy,axis=1).max()<.001:
                nonzero=np.where(np.linalg.norm(vals,axis=1)>.00001)[0]
                assert len(nonzero),name
                kd=cKDTree(current);_,to=kd.query(a.p[nonzero]);copy[to]=vals[nonzero]
            shapes[name]=copy
    shapes.update(examples(a.k))
    delta=W/'slivers'/(a.k+'.npy')
    if delta.exists():v['p']+=np.load(delta)
    dst=W/'swap'/(a.k+'_0.bin');dst.parent.mkdir(exist_ok=True)
    corners=np.empty(len(slot_ids),dtype=[('mat','i4'),('tri',[('id','i4'),('n','3f4'),('tg','3f4'),('s','f4'),('uv','8f4')],3)])
    corners['mat']=slot_ids;c=corners['tri']
    c['id']=inv[base.t[rows]];c['n']=n[rows];c['tg']=tg[rows];c['s']=sign[rows];c['uv']=aux[rows].reshape(len(c),3,8)
    assert np.isfinite(c['uv']).all()
    with (dst.open('wb') if stream is None else nullcontext(stream)) as f:
        f.write(struct.pack('<4i',101024,len(v),len(corners),len(shapes)))
        v.tofile(f);corners.tofile(f)
        write_deltas(f,shapes,v['id'])
    return dict(source=base.k,skin_rebuilt=True,updated=list(shapes),expected_triangles=len(corners))
def process(k):
    try:
        x=Mesh(k)
        result=regular(x) if layout[k]['fraction']>.93 else swap(x)
        save(W/'derivation'/(k+'.json'),result)
        return k,result.get('uv_warn',0)
    except Exception as exc:
        return k,traceback.format_exc()
if __name__=='__main__':
    import multiprocessing
    keys_sel=[k for k in group('main') if (sys.argv[1]=='all' or (sys.argv[1]=='regular' and layout[k]['fraction']>.93) or (sys.argv[1]=='legacy' and layout[k]['fraction']<=.93) or k in sys.argv[1:])]
    with multiprocessing.Pool(4) as pool:
        for i,(k,x) in enumerate(pool.imap_unordered(process,keys_sel)):
            if x or (i+1)%10==0: print(i+1,k,x,flush=True)
