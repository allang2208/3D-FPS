"""Repair the R5 rear seam using the independently surfaced Viper seat. No global vertex weld."""
import json
from pathlib import Path
import numpy as np,sys,collections
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
base=Path(sys.argv[1])
a=np.load(base/'r5.npz');b=np.load(base/'seat.npz')
x,y=a['v'],b['v']
u,v=a['t'],b['t']
def edges(t):
    e=collections.defaultdict(list)
    for i,f in enumerate(t.tolist()):
        for x,y in zip(f,f[1:]+f[:1]):e[min(x,y),max(x,y)].append(i)
    return e
def split(e,n):
    adj=[(a,b) for ff in e.values() for a,b in zip(ff,ff[1:])]
    m=coo_matrix((np.ones(len(adj)),np.array(adj).T),shape=(n,n))
    return connected_components(m,directed=False)[1]
e=edges(u);d=edges(v)
bad=[f for k,l in e.items() if len(l)>2 for f in l]

# Pair the two sides of each common edge. Connected patches can only end on
# matching factory/R5 contours. All positions are in the original art frame.
if sum(len(fs)>2 for fs in e.values())!=23:raise RuntimeError('Changed R5 revision')
def select(eps=1e-5):
    distance,forward=cKDTree(y).query(x);_,rev=cKDTree(x).query(y)
    common={}
    for k,ff in e.items():
        if len(ff)!=2 or any(distance[i]>eps or rev[forward[i]]!=i for i in k):continue
        key=tuple(sorted(int(forward[i]) for i in k))
        if len(d.get(key,[]))==2:common[k]=key
    cut=set(common.values());graph={};n=len(u)
    for k,ff in e.items():
        if k not in common:graph[0,k]=ff
    for k,ff in d.items():
        if k not in cut:graph[1,k]=[i+n for i in ff]
    def sides(mesh,t,k,ff):
        a,b=mesh[list(k)];axis=(b-a)/np.linalg.norm(b-a)
        tp=mesh[t[ff]].mean(1)-a
        normal=np.cross(axis,tp)
        return normal/np.maximum(np.linalg.norm(normal,axis=1)[:,None],1e-13)
    for k,j in common.items():
        left=e[k];right=d[j]
        s1=sides(x,u,k,left);s2=sides(y,v,tuple(forward[list(k)]),right)
        if ((s1[0]-s1[1])@(s2[0]-s2[1]))<0:right=right[::-1]
        for h in (0,1):graph[2,k,h]=[left[h],right[h]+n]
    label=split(graph,n+len(v))
    return label[:n],label[n:],common,forward,rev
aa,bb,common,fwd,rev=select()

def assemble():
    outer=[k for k,ff in e.items() if np.any(takeold[ff]) and not np.all(takeold[ff])]
    boundary={i for k in outer for i in k}
    preserve=sorted(set(u[takeold].flat))
    vm=np.full(len(x),-1);vm[preserve]=np.arange(len(preserve))
    nv=np.full(len(y),-1);nv[fwd[list(boundary)]]=vm[list(boundary)]
    newids=np.array(sorted(set(v[takenew].flat)-set(fwd[list(boundary)])))
    nv[newids]=len(preserve)+np.arange(len(newids))
    V=np.vstack([x[preserve],y[newids]])
    T=np.vstack([vm[u[takeold]],nv[v[takenew]]])
    return V,T,outer,boundary,len(preserve)
dirty=set(aa[bad].tolist())
takeold=~np.isin(aa,list(dirty));takenew=np.isin(bb,list(dirty))
V,T,outer,boundary,nkeep=assemble()
def collapseflat(V,T):
    parent=np.arange(len(V))
    for k,ff in edges(T).items():
        i,j=k
        if np.array_equal(V[i],V[j]):
            p1,p2=parent[i],parent[j]
            parent[parent==p1]=p2
    mapped=parent[T]
    good=(mapped[:,0]!=mapped[:,1])&(mapped[:,0]!=mapped[:,2])&(mapped[:,1]!=mapped[:,2])
    used,inv=np.unique(mapped[good],return_inverse=True)
    return V[used],inv.reshape(-1,3),good
VC,TC,good=collapseflat(V,T)

# Identify the separate rear sight by the authored spatial envelope, not a face order.
ds=split(d,len(v))
def rear(i):
    coords=y[v[ds==i]]
    return coords[:,:,1].min()>19 and coords[:,:,2].min()>31 and coords[:,:,2].max()>40
sight,=[i for i in np.unique(ds) if rear(i)]

newsource=ds[takenew]
labels=split(edges(TC),len(TC))
sightcomp=int(labels[sum(takeold):][newsource[good[sum(takeold):]]==sight][0])
# expand within the rear sight only, cannot join it to the carrier
preold=np.flatnonzero(takeold)
takeold[preold[labels[:len(preold)]==sightcomp]]=False
takenew[ds==sight]=True

V,T,outer,boundary,nkeep=assemble()
assert all(k in common for k in outer)
nold=int(takeold.sum())
assert x[u[~takeold]][:,:,1].min()>18 and x[u[~takeold]][:,:,2].min()>24
assert y[v[takenew]][:,:,1].min()>18 and y[v[takenew]][:,:,2].min()>24
# Remove pinched zero-width bevels and opposing pairs inside the new patch only.
original_tri=T[:nold].copy()
pos,idx=np.unique(V[nkeep:],axis=0,return_inverse=True)
T[T>=nkeep]=idx.flatten()[T[T>=nkeep]-nkeep]+nkeep
V=np.vstack([V[:nkeep],pos])
ok=(T[:,0]!=T[:,1])&(T[:,0]!=T[:,2])&(T[:,1]!=T[:,2])
_,index,count=np.unique(np.sort(T[ok],axis=1),axis=0,return_inverse=True,return_counts=True)
ok[ok]=count[index.flatten()]==1
T=T[ok]

assert np.array_equal(T[:nold],original_tri)
Vids,remap=np.unique(T,return_inverse=True)
V=V[Vids];T=remap.reshape(-1,3)
def parity(T):
    ed=edges(T); graph=[[] for f in T]
    def ori(i,k):return (np.where(T[i]==k[0])[0][0]+1)%3==np.where(T[i]==k[1])[0][0]
    for k,ff in ed.items():
        if len(ff)==2:
            i,j=ff;flip=ori(i,k)==ori(j,k)
            graph[i].append((j,flip)); graph[j].append((i,flip))
    seen={};bad=0
    for start in range(len(T)-1,-1,-1):
        if start in seen:continue
        seen[start]=False;stack=[start];group=[]
        while stack:
            i=stack.pop();group.append(i)
            for j,b in graph[i]:
                flip=seen[i]^b
                if j in seen and seen[j]!=flip:bad+=1
                if j not in seen:seen[j]=flip;stack.append(j)
    assert not bad
    return np.array([seen[i] for i in range(len(T))])
flipped=parity(T)
from scipy.sparse.csgraph import maximum_flow,breadth_first_order
def localfix(V,T,flipped,n):
    total=len(T)
    # Align the existing rear fans meeting the new seat. Do not modify faces beyond the rear patch.
    coords=V[T]
    floor=(coords[:,:,1].min(1)>17)&(coords[:,:,2].min(1)>23.8)
    allowed=floor&flipped&(np.arange(total)<n)
    ed=edges(T); edges0=[]; weights=[]
    for k,ff in ed.items():
        if len(ff)!=2:continue
        i,j=ff
        strength=100000 if i<n<=j and allowed[i] else min(90,9+int(np.linalg.norm(V[k[0]]-V[k[1]])*18))
        edges0.extend([(i,j),(j,i)]);weights.extend([strength]*2)
    for i in range(total):
        if allowed[i]:
            edges0.append((i,total+1));weights.append(3)
        elif flipped[i]:
            edges0.append((i,total+1));weights.append(1000000)
        else:
            edges0.append((total,i));weights.append(1000000)
    C=coo_matrix((weights,np.array(edges0).T),shape=(total+2,total+2)).tocsr()
    flow=maximum_flow(C,total,total+1)
    residual=C-flow.flow
    residual.eliminate_zeros()
    included=breadth_first_order(residual,total,return_predecessors=False)
    mask=np.zeros(total+2,bool);mask[included]=True
    return mask[:total]&allowed

# Small connected patches can have reversed normals at the interface. Change
# winding only on the retained rear faces that agree with the corrected donor.
fix=localfix(V,T,flipped,nold)
if np.any(fix[nold:]):raise RuntimeError('Donor winding changed')
reference_faces=np.flatnonzero(takeold)[fix[:nold]]
_,nearest=cKDTree(y[v].mean(1)).query(x[u[reference_faces]].mean(1))
if np.any((a['n'][reference_faces].mean(1)*b['n'][nearest].mean(1)).sum(1)>-.68):
    raise RuntimeError('Ambiguous orientation')
T[fix]=T[fix,::-1]
N=np.concatenate((a['n'][takeold],b['n'][takenew]))[ok]
N[fix]=-N[fix,::-1]
# Assign only new facets from the original R5 finish rules. Old facets retain their exact atlas slots.
def finish(t):
    p=V[t];x,y,z=p.mean(0)
    normal=np.cross(p[1]-p[0],p[2]-p[0]);nx,ny,nz=normal/np.linalg.norm(normal)
    slot=1 if abs(x)>9 and abs(ny)>.48 and z>10 else 0
    if y>8 and 15<z<32 and 9.18<abs(x)<11.5 and abs(nz)<.24:slot=3 if abs(ny)<.32 else 5
    if abs(nz)>.88 and z>31:slot=8
    if z>35.8 and y>6:slot=3
    if abs(nx)>.39 and .43<abs(nz)<.94 and z>30.5:slot=8
    return slot
M=np.concatenate((a['mat'][takeold],np.array([finish(t) for t in T[nold:]],dtype='i')))
assert len(N)==len(T)==len(M)
# A few points on the original seat bevel coincide once the skin is written to float32.
# Restrict the collapse to donor-only edges; no existing vertex or seam may move.
if '--finish' in sys.argv:
    base=base/'Finish'
    base.mkdir(exist_ok=True)
    protected=set(T[:nold].flat)
    linked=edges(T)
    root=np.arange(len(V))
    for i,j in sorted(cKDTree(V).query_pairs(.00025)):
        if i in protected or j in protected or (i,j) not in linked:continue
        root[root==root[j]]=root[i]
    collapsed=root[T]
    keep=(collapsed!=np.roll(collapsed,-1,axis=1)).all(1)
    if not keep[:nold].all():raise ValueError('Unexpected collapse outside seat')
    T=collapsed[keep];N=N[keep];M=M[keep]
    vertices,Tinv=np.unique(T,return_inverse=True)
    V=V[vertices];T=Tinv.reshape(-1,3)
    if np.min(np.linalg.norm(V[T]-np.roll(V[T],-1,axis=1),axis=2))<.00025:raise ValueError('Unresolved pinched seat edge')
def stats(pos,tri):
    ep=edges(tri)
    p,idx=np.unique(pos,axis=0,return_inverse=True)
    eq=edges(idx.flatten()[tri])
    return dict(triangles=len(tri),index_nonmanifold=sum(len(f)>2 for f in ep.values()),
                position_nonmanifold=sum(len(f)>2 for f in eq.values()),open_edges=sum(len(f)==1 for f in ep.values()))
old=stats(x,u);new=stats(V,T)
if new['index_nonmanifold'] or new['position_nonmanifold'] or new['open_edges']>old['open_edges']:raise RuntimeError(new)
joins=0
for (i,j),ff in edges(T).items():
    if len(ff)!=2 or not ff[0]<nold<=ff[1]:continue
    dirs=[(np.where(T[k]==i)[0][0]+1)%3==np.where(T[k]==j)[0][0] for k in ff]
    if dirs[0]==dirs[1]:raise RuntimeError('Seat edge has inconsistent winding')
    joins+=1
assert joins==len(outer)
info=dict(source='ViperSlideRear_20261218/Wrapped.blend',before=old,after=new,
          preserved_triangles=nold,aligned_rear_faces=int(fix.sum()),stitched_edges=joins,
          modified_original_bounds=[x[u[~takeold]].min((0,1)).tolist(),x[u[~takeold]].max((0,1)).tolist()],
          seam_displacement=0,original_affected_edges=[k for k,f in e.items() if len(f)>2])
np.savez_compressed(base/'repair.npz',v=V,t=T,n=N,mat=M)
(base/'repair.json').write_text(json.dumps(info,indent=2))
print('VB05',old,new,'seam',joins,'aligned',fix.sum())
