from matrix import *
import matrix
guard=ctypes.CDLL(str(D/'guard_scan.dll'));guard.scan.argtypes=dll.scan.argtypes+[ctypes.c_int,ctypes.c_int,ctypes.c_void_p]
@lru_cache(maxsize=5)
def compact(k,leader,phase,mask_path=None,full=False):
    v=linked(k,leader,phase)
    import copy
    r=copy.copy(v)
    folder=mask_path or ('lod_mask' if phase=='lod' else phase+'_counts')
    hits=np.load((D/folder)/(k+'.npy'))
    assert len(hits)==len(v.m.t)
    tri=v.face[:,:3]
    scored=(hits[v.faceid]>0)
    wt=v.weld[tri]
    mark=np.zeros(v.weld.max()+1,bool);mark[wt[scored]]=1
    r.no=int(mark.sum())
    # Vertices sharing a triangle with a displaced vertex are included, as are
    # all their adjacent triangles needed to reconstruct true one-ring normals.
    check=mark[wt].any(1)
    one=mark.copy();one[wt[check]]=1
    watch=one[wt].any(1)
    two=one.copy();two[wt[watch]]=1
    support=two[wt].any(1)
    if full:support[:]=True;watch[:]=True
    ids,t=np.unique(tri[support],return_inverse=True)
    r.pts=ids
    cut=v.weld[ids];unique,inv=np.unique(cut,return_inverse=True)
    rank=np.argsort(np.argsort(~mark[unique],kind='stable'))
    r.weld=np.ascontiguousarray(rank[inv],dtype='i4')
    r.faceid=v.faceid[support]
    r.face=np.ascontiguousarray(np.c_[t.reshape(-1,3),np.where(watch[support],v.face[support,3],0)],'i4')
    # Only the proximal forearm can use the 3.2 mm allowance. Wrist and
    # fingertip travel remains limited to 2.25 mm.
    dom=v.m.dom[v.ids[ids]]
    arm=np.char.startswith(dom,'lowerarm')
    refdist=np.minimum.reduce([np.linalg.norm(v.m.p[v.ids[ids]]-v.m.bones['hand_'+s]['t'],axis=1) for s in 'lr' if 'hand_'+s in v.m.bones])
    large=(arm&(refdist>=12.))[t.reshape(-1,3)].all(1)
    r.face[large,3]=3*np.sign(r.face[large,3])
    r.p=v.p[ids];r.skin=v.skin[ids];r.ids=v.ids[ids]
    remap=np.full(len(v.ids),-1);remap[ids]=np.arange(len(ids))
    keep=remap[v.delta['v']]>=0
    r.index=np.r_[0,np.cumsum(keep)][v.index].astype('i4')
    r.delta=v.delta[keep];r.delta['v']=remap[r.delta['v']]
    r.spec=v.spec
    r.out=np.full(len(v.weld),-1,'i4');r.out[ids]=r.weld
    r.out[r.out>=r.no]=-1
    return r
def simulate(v,x,steps=12):
    count=len(x)
    met=np.zeros(count,metrics);totals=np.zeros(len(v.face),'i4')
    diag=np.zeros((count,3),'f4')
    if not len(v.p):return met,totals,diag
    args=(v.parents,v.ix,v.refs,x,v.p,v.skin,v.face,v.weld,v.spec,v.index,v.delta,met,totals)
    rc=guard.scan(count,v.nb,len(v.p),len(v.face),len(v.spec),*[t.ctypes.data for t in args],None,None,v.no,steps,diag.ctypes.data)
    assert rc==0,(rc,v.k)
    return met,totals,diag
def job(pair,paths,phase,report,steps,full=False):
    k,l=pair.split('_')
    v=compact(k,l,phase,None,full)
    totals=np.zeros(len(v.m.t),'i8')
    def inner(n):
        a=Anim(n);x=v.inputs(a)
        m,tot,diag=simulate(v,x,steps)
        bad=m['l']+m['r'];wr=m['wl']+m['wr']
        return dict(mesh=k,leader=l,path=n,keys=a.n,frames_bad=int((bad>0).sum()),total=int(bad.sum()),max=int(bad.max()),wr=int(wr.sum()),worst=int(bad.argmax()),front=int(m['front'].sum()),wfront=int(m['wfront'].sum()),peak_mm=float(diag[:,1].max()*10),max_active=int(diag[:,2].max()),corrected_frames=int((diag[:,0]>0).sum()),points=len(v.p),outputs=v.no),tot
    ans=[]
    for row,h in pool.map(inner,paths):
        ans.append(row);totals[v.faceid]+=h
    if report:
        f=report/(k+'.npy')
        if f.exists():totals+=np.load(f)
        np.save(f,totals)
    return ans
if __name__=='__main__':
    phase=sys.argv[1]; report=D/(sys.argv[2]+'_counts');report.mkdir(exist_ok=True)
    steps=int(sys.argv[3]);full=int(sys.argv[4]);fil=sys.argv[5:]
    start=time.time();n=0
    routes=load(D/'routes.json')
    with ThreadPoolExecutor(9)as pool,(D/(sys.argv[2]+'.jsonl')).open('w')as f:
        for pair in sorted(routes):
            if fil and pair[:12] not in fil:continue
            rows=job(pair,routes[pair],phase,report,steps,bool(full))
            for row in rows:f.write(json.dumps(row)+'\n')
            f.flush();n+=len(rows)
            print(pair,n,int(time.time()-start),sum(x['total']for x in rows),max(x['max']for x in rows),rows[0]['points'],rows[0]['outputs'],flush=True)
    print('DONE',n,time.time()-start)
