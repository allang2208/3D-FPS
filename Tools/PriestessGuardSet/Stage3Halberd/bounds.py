"""Compute authored bounds of the complete motion library. UE reference cm, no runtime work.
For each bone, use the hull of all rest vertices influenced by it. Convex skin blends
stay within the componentwise extrema of these transformed hulls."""
from halberd import *
from scipy.spatial.transform import Rotation
from scipy.spatial import ConvexHull, QhullError
guard=read(OUT/'Authored/Guard.json.gz')
bones=guard['bones']
p=np.asarray(guard['positions'])
slots=[[] for _ in bones]
for i,row in enumerate(guard['weights']):
    for b,w in row:
        if w>0:slots[b].append(i)
base=np.array([b['position'] for b in bones])
rot=np.array([b['axes'] for b in bones]).transpose(0,2,1)
owner=[];hullpoints=[]
for i,verts in enumerate(slots):
    if not verts:continue
    v=(p[verts]-base[i])@rot[i]
    if len(v)>8:
        try:v=v[ConvexHull(v).vertices]
        except QhullError:pass
    owner.extend([i]*len(v));hullpoints.append(v)
owner=np.array(owner)
hull=np.vstack(hullpoints)
extents={}
for clip in FRAMES:
    data=read(ANIM/(clip+'.json.gz'))
    m=data['frames']+1
    positions=np.zeros((m,len(bones),3))
    orientation=np.zeros((m,len(bones),3,3))
    for i,b in enumerate(bones):
        j=b['parent']
        if j<0:
            positions[:,i]=base[i];orientation[:,i]=rot[i]
            continue
        if b['name'] in data['tracks']:
            x=np.array(data['tracks'][b['name']])
            trans=x[:,:3]; turns=Rotation.from_quat(x[:,3:7]).as_matrix()
        else:
            trans=np.broadcast_to(rot[j].T@(base[i]-base[j]),(m,3))
            turns=rot[j].T@rot[i]
        orientation[:,i]=orientation[:,j]@turns
        positions[:,i]=positions[:,j]+np.einsum('bij,bj->bi',orientation[:,j],trans)
    lo=np.full(3,np.inf);hi=-lo
    for frame in range(m):
        coords=np.einsum('bij,bj->bi',orientation[frame,owner],hull)+positions[frame,owner]
        lo=np.minimum(lo,coords.min(0));hi=np.maximum(hi,coords.max(0))
    extents[clip]=[lo.tolist(),hi.tolist()]
low,high=np.array(list(extents.values())).transpose(1,0,2)
ext=dict(per_clip=extents,positive=np.ceil(np.maximum(0.,high.max(0)-p.max(0))+3.).tolist(),
         negative=np.ceil(np.maximum(0.,p.min(0)-low.min(0))+3.).tolist())
if 'Death' in FRAMES:ext['ragdoll_handoff_frame']=86
store(OUT/'Authored/culling.json',ext)
print('Guard bounds extension',ext['positive'],ext['negative'],flush=True)
