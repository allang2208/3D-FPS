"""Join independently retopologized shells and write FBX using the original R3 coordinate convention."""
from core import *
def select(work,m):
    passes=['accurate','balanced','distance']
    choices=[]
    for key in passes:
        root=work/key
        reports=load(root/'surface.json')
        order=[]
        for level in range(3):
            sizes=[q['stages'][level]['faces']for q in reports]
            arr=np.fromfile(root/('corners%d.bin'%level),dtype='<u4').reshape(-1,3)
            need(len(arr)==sum(sizes),'Corner count')
            order.append(np.split(arr,np.cumsum(sizes)[:-1]))
        choices.append((key,reports,order))
    sizes=[]
    reports=[]
    for lod,cap in enumerate([.045,.145,.370,.85]):
        merged=[];detail=[]
        for i,original in enumerate(m['groups']):
            # Do not merge disconnected pieces. Keep full printing, wooden joins and display lettering.
            old=choices[0][1][i];mat=old['mat']
            limit=cap*(.71 if 6<=mat<=11 else 1)
            options=[]
            for name,reps,orders in choices:
                sample=reps[i];need(len(original)==sample['faces'],'Component changed')
                if name=='distance' and mat not in (2,6,7,8,9,10,11,13):continue
                if mat==13 and not lod:continue
                for l in range(min(3,lod+1)):
                    test=sample['stages'][l];faces=test['faces']
                    if faces>=len(original) or test['deviation'][0]>limit:continue
                    tri=orders[l][i]
                    options.append((faces,test['deviation'][0],name,l,tri,test['deviation']))
            if not options:
                chosen=original[:,None]*3+np.arange(3)
                err=(0,0,0);name='retained';level=0
            else:
                _,_,name,level,chosen,err=min(options,key=lambda v:(v[0],v[1]))
            merged.append(chosen)
            detail.append(dict(shell=i,slot=mat,triangles=len(chosen),prior=len(original),plan=name,solution=level,
                               maxDistanceMm=10.*err[0],p99Mm=10.*err[1],samples=err[2]))
        output=np.concatenate(merged)
        sizes.append(output)
        reports.append(detail)
    return sizes,reports

def remap(m,corners):
    # Keep the original UV island. Pick incident face at each retained vertex
    # using its geometric normal. This disambiguates hard and painted splits.
    old=m['ids'];points=m['points'];vid=old.ravel()
    key=(vid.astype('<i8')<<32)+m['uid']
    new=vid[corners];nn,len2=triangles(points,new)
    need((len2>1.e-12).all(),'Degenerate collapse')
    normals,area=triangles(points,old)
    oldcorners=np.flatnonzero(np.repeat(m['good'],3))
    bykey=oldcorners[np.argsort(key[oldcorners],kind='stable')]
    values=key[bykey]
    k=key[corners.ravel()]
    start=np.searchsorted(values,k);size=np.searchsorted(values,k,'right')-start
    result=np.empty_like(k)
    need(size.min()>=1,'Lost corner')
    for count in np.unique(size):
        at=np.flatnonzero(size==count)
        for a in range(0,len(at),4096):
            target=at[a:a+4096];neighbors=bykey[start[target,None]+np.arange(count)]
            score=np.einsum('ij,ikj->ik',nn[target//3],normals[neighbors//3])
            result[target]=neighbors[np.arange(len(target)),np.argmax(score,axis=1)]
    # All original triangles can use their exact recorded corner values.
    old_order=np.flatnonzero(m['good'])
    old_ids=old[old_order]
    factor=np.int64(len(points)+1)
    def ids(f):return (f[:,0]*factor+f[:,1])*factor+f[:,2]
    old_values=ids(old_ids); order=np.argsort(old_values,kind='stable')
    vals=old_values[order]
    exact=np.zeros(len(new),bool)
    for shift in range(3):
        value=ids(np.roll(new,shift,axis=1))
        where=np.minimum(np.searchsorted(vals,value),len(vals)-1)
        match=vals[where]==value
        exact|=match
        result.reshape(-1,3)[match]=old_order[order[where[match]],None]*3+np.roll(np.arange(3),-shift)
    result=result.reshape(-1,3)
    need(np.array_equal(vid[result],new),'Lost vertex')
    mat=m['material'][result//3]
    need((mat==mat[:,:1]).all(),'Material seam')
    sm=vec(child(m['g'],'LayerElementSmoothing'),'Smoothing')
    smooth=(np.sum(sm[result//3],axis=1)>=2).astype('<i4')
    # Preserve custom normals for smooth and unchanged faces. Flat faces on
    # the new bevel angles need an updated face normal at all three corners.
    normals_new=m['N'][m['nid'][result]].copy()
    flat=~exact & (smooth==0)
    normals_new[flat]=nn[flat,None,:]
    return new,result.ravel(),mat[:,0],smooth,normals_new.reshape(-1,3),exact

def arrays(m,corners):
    triangles,kept,materials,smooth,normals,exact=remap(m,corners)
    vertices,local=np.unique(triangles.ravel(),return_inverse=True)
    local=local.astype('<i4')
    v=m['points'][vertices]
    for fn in [np.min,np.max]:need(np.array_equal(fn(v,axis=0),fn(m['points'],axis=0)),'Bounds changed')
    pairs=np.sort(np.column_stack((local,np.roll(local.reshape(-1,3),-1,1).ravel())),axis=1)
    edges=np.unique(pairs,return_index=True,axis=0)[1]
    local[2::3]=~local[2::3]
    plain={'Vertices':v,'PolygonVertexIndex':local,'Edges':np.sort(edges),'Smoothing':smooth,'Materials':materials}
    normal_table,normal_index=np.unique(normals,axis=0,return_inverse=True)
    plain.update(Normals=normal_table,NormalsIndex=normal_index)
    for table,idx,key,field in [('UV','UVIndex','U','uid'),('Colors','ColorIndex','C','cid')]:
        selected,remap_indices=np.unique(m[field][kept],return_inverse=True)
        plain[table]=m[key][selected];plain[idx]=remap_indices
    for table in ('Tangents','Binormals'):
        a=vec(child(m['g'],'LayerElement'+table[:-1]),table).reshape(-1,3)
        plain[table]=a[kept]
    return plain,dict(triangles=len(triangles),points=len(vertices),preservedTriangles=int(exact.sum()),
                      bySlot={k:int((materials==n).sum())for n,k in enumerate(m['mats'])},extentCm=np.ptp(v,axis=0).tolist())

def export(source,work,delivery,ordered):
    parser,_=register();m=model(source,parser)
    panels(m,work)
    sizes,choices=select(work,m)
    records=[]
    for lod,corners in enumerate(sizes):
        dest=delivery/('SM_AlchemyBody_LOD%d.fbx'%lod)
        plain,metrics=arrays(m,corners)
        index=np.array([ordered.index(k)for k in m['mats']])
        plain['Materials']=index[plain['Materials']]
        np.savez(work/('edit%d.npz'%lod),**plain)
        need(all(v>0 for v in metrics['bySlot'].values()),'Lost section')
        metrics.update(lod=lod,file=dest.name,deviationMm=max(x['maxDistanceMm'] for x in choices[lod]),
                       samples=sum(x['samples']for x in choices[lod]),shells=len(choices[lod]))
        print(str(metrics)[:192],flush=True);records.append(metrics)
    save(delivery/'selection.json',choices)
    return records
