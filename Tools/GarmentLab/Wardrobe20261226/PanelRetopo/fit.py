"""Share only compatible render wedges along two-sided manifold edges of one material.
No source point, animation weight, UV chart, cloth surface or proxy is moved.
The UE builder reindexes the continuous tangent islands from the edited source data.
"""
from panels import *
import scipy.sparse as sparse
from scipy.sparse.csgraph import connected_components

sets={
    'soft': {'RobeBody','TorsoLining','RobeSleeves','SleeveLining','RobeCuffs','PG_Cloth','PG_Leather'},
    'edge': {'RobeEmbroidery','RobeBelt','PG_Mail'},
    'metal':{'PG_Plate','PG_Iron','PG_Bronze'}
}
def limits(part,profile):
    # Face-to-face fold boundary; maximum change to an individual normal and tangent.
    soft=(36.,1.55,4.)
    metal=(12.,.55,1.75)
    edge=(20.,.85,2.5)
    result=next((v for k,v in [('soft',soft),('edge',edge),('metal',metal)] if part in sets[k]),None)
    if not result:return None
    a,n,t=result
    if profile=='tailored':
        if part in sets['metal']:return a,.78,3.25
        if part in sets['soft']:return a,1.15,4.
        return a,n,t
    z={'strict':.36,'normal':1.,'wide':1.65}[profile]
    return a,n*z,t*z

patchtype=np.dtype([('v','<i4'),('vi','<i4'),('p','<f4',3),('n','<f4',3),('t','<f4',3)])

def project(vec,normal):
    return norm(vec-(normal*vec).sum(axis=1,keepdims=True)*normal)

def section(q,limits,islands=None):
    if not limits or len(q)<12:return np.empty(0,dtype=patchtype),{}
    fold,n_limit,t_limit=limits
    # Different source IDs may be copies separated only by a smoothing group.
    # No sharing across materials, UV seams, skin splits, vertex colours or handedness.
    n=len(q)
    ii=np.arange(n).reshape(-1,3)
    nxt=ii[:,[1,2,0]].ravel()
    prev=ii[:,[2,0,1]].ravel()
    p=q['p'].astype(float)
    n0=norm(q['n'].astype(float)); t0=norm(q['t'].astype(float))
    f=np.cross(p[nxt]-p,p[prev]-p)
    valid=(np.linalg.norm(f,axis=1)>1e-8)&(np.linalg.norm(q['n'],axis=1)>.9)&(np.linalg.norm(q['t'],axis=1)>.9)
    valid &= (abs((n0*t0).sum(axis=1))<.02)&(abs(q['s'])>.8)
    f=norm(f)
    _,node=np.unique(packed(q,'pucbs'),return_inverse=True)
    node=node.ravel().astype('int64')
    j=node[nxt]
    k=np.minimum(node,j)*np.int64(n)+np.maximum(node,j)
    order=np.argsort(k)
    s=k[order]
    sel=(s[1:]==s[:-1])&np.r_[True,s[1:-1]!=s[:-2]]&np.r_[s[2:]!=s[1:-1],True]
    a,b=order[:-1][sel],order[1:][sel]
    good=(node[a]==node[nxt[b]])&(node[b]==node[nxt[a]])&(node[a]!=node[b])&((f[a]*f[b]).sum(axis=1)>np.cos(np.deg2rad(fold)))
    a,b=a[good],b[good]
    # Both endpoints must belong to compatible, orientable islands.
    src=np.r_[a,nxt[a]];dst=np.r_[nxt[b],b]
    score=np.maximum(angle(n0[src],n0[dst])/n_limit,angle(t0[src],t0[dst])/t_limit)
    weights=np.arccos(np.clip((norm(p[nxt]-p)*norm(p[prev]-p)).sum(axis=1),-1.,1.))
    # A source wedge possibly appears in more than one triangle.
    same=np.argsort(q['vi'])
    mask=q['vi'][same[1:]]==q['vi'][same[:-1]]
    first,second=same[:-1][mask],same[1:][mask]
    claimed=np.zeros(n,bool)
    fans=np.full(n,-1,dtype='i4')
    N=n0.copy();T=t0.copy()
    joined=0
    for factor in [1.45,.87,.48,.24]:
        g=(score<=factor)&valid[src]&valid[dst]&~claimed[src]&~claimed[dst]
        if not g.any():break
        x,y=np.r_[src[g],first],np.r_[dst[g],second]
        adj=sparse.coo_matrix((np.ones(len(x),np.uint8),(x,y)),shape=(n,n))
        size,label=connected_components(adj,directed=False)
        count=np.bincount(label)
        options=np.where((count[label]>1)&~claimed)[0]
        if not len(options):break
        def blend(a):
            return norm(np.column_stack([np.bincount(label,weights=w*weights,minlength=size) for w in a.T]))
        Z=blend(n0);X=project(blend(t0),Z)
        def max_per_vertex(data):
            m=np.zeros(size);np.maximum.at(m,label,data);return m
        ok=(max_per_vertex(angle(Z[label],n0))<=n_limit)&(max_per_vertex(angle(X[label],t0))<=t_limit)
        ok &= (max_per_vertex(~valid)==0)&(np.linalg.norm(X,axis=1)>.99)
        multi=np.zeros(size,bool)
        join=g&(q['vi'][src]!=q['vi'][dst])
        multi[label[src[join]]]=True
        ok &= multi
        use=options[ok[label[options]]]
        N[use]=Z[label[use]];T[use]=X[label[use]]
        anchor=np.full(size,n,dtype='i4')
        np.minimum.at(anchor,label[use],use)
        fans[use]=anchor[label[use]]
        claimed[use]=True;joined+=len(use)-len(np.unique(label[use]))
    _,one=np.unique(q['vi'],return_index=True)
    indices=one[claimed[one]]
    if islands is not None:islands.extend(fans[indices].tolist())
    r=np.empty(len(indices),dtype=patchtype)
    for k in ('vi','v','p'):r[k]=q[k][indices]
    r['n']=N[indices];r['t']=T[indices]
    return r,dict(edges=len(a),wedges=len(indices),joined=joined,
              max_n=angle(n0,N).max(),max_t=angle(t0,T).max())

def prepare(original,folder,profile):
    folder.mkdir(parents=True,exist_ok=False)
    inputs=manifest()
    assert json.loads((original/'input.json').read_text())==inputs
    (folder/'input.json').write_text(json.dumps(inputs,indent=2))
    stats=[]
    for name in keys:
        with (folder/(name+'.patch')).open('xb') as dst:
            dst.write(struct.pack('<i',291207))
            for lod in range(3):
                file=original/(name+'_'+str(lod))
                if not file.with_suffix('.source').exists():
                    dst.write(struct.pack('<i',0));continue
                q,groups=source(file)
                updates=[]
                for idx,slot in groups.items():
                    part=q[q['part']==idx]
                    if not len(part):continue
                    patch,log=section(part,limits(slot,profile))
                    if len(patch):updates.append(patch)
                    stats.append(dict(asset=name,lod=lod,part=slot,triangles=len(part)//3,edges=0,wedges=0,joined=0,max_n=0,max_t=0)|log)
                data=np.concatenate(updates) if updates else np.empty(0,dtype=patchtype)
                assert len(data)==len(np.unique(data['vi']))
                dst.write(struct.pack('<i',len(data)))
                data.tofile(dst)
                print(name,lod,len(data),'modified wedges')
    save(folder/'plan.csv',stats)

if __name__=='__main__':
    prepare(work/sys.argv[1],work/sys.argv[2],sys.argv[3] if len(sys.argv)>3 else 'normal')
