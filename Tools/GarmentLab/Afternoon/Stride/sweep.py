"""Compare complete, identical source-time pose series on the two exported garments.
All layers are skinned from export weights. BVH overlaps count intersecting triangle pairs."""
import os,sys,json,time,hashlib
from pathlib import Path
from collections import defaultdict
import numpy as np
from mathutils.bvhtree import BVHTree
argv=sys.argv[sys.argv.index('--')+1:]
edition,job,series=argv[:3];stride=int(argv[3])
root=Path(os.environ['DN_WORK']);base=root.parent/edition if 'branch' not in argv else root/'Trial'/edition
a=root/'Author';dest=Path(os.environ['AF_REVIEW'])/job;dest.mkdir(exist_ok=True,parents=True)
lod=next((int(item[3:]) for item in argv[4:] if item.startswith('lod')),0)
dfile=base/'Game'/('WhiteDragon_LOD%d.json'%lod if lod else 'WhiteDragon.json')
source=hashlib.sha256(dfile.read_bytes()).hexdigest()
d=json.loads(dfile.read_bytes())
verts=np.asarray(d['positions'],dtype='f');tri=np.asarray(d['triangles'],dtype='i')
groups=defaultdict(list);cursor=0
extras='full' in argv
def group(k):
    name=k.removesuffix('_fold')
    if name in ('Tunic','Coat','Tide_reverse'):return name
    if name.startswith('Leg_'):return 'Leg'
    if name in ('Saddlebag_hide','Bag_flap_hide','Pouch_ear_hide'):return 'Bag'
    if extras:
        if name in ('Articulated_hands','Dorsal_lame'):return 'Hand'
        if name in ('Sleeve_l','Sleeve_r','Turn_l','Turn_r'):return 'Sleeve'
        if name in ('Strap_front','Strap_back'):return 'Strap'
        if name.startswith(('Scale_skirt','Scale_haunch')):return 'Hip'
        if name.startswith(('Boot_l','Boot_r','Welt_l','Welt_r','Boot_turn_','Boot_flange_','Sole_tread')):return 'Boot'
        if name in ('Tide_boat','Tide_highlight','Tide_piped_facing','Tide_tack','Tide_filament','Tide_saddle_dart','Tide_saddle_edge'):return 'Trim'
for k,n in d['sections']:
    tag=group(k)
    if tag:groups[tag].append(tri[cursor:cursor+n])
    cursor+=n
def build(keys,q):
    idx,t=np.unique(np.vstack(groups[keys]),return_inverse=True)
    bind=[d['weights'][v]for v in idx]
    bones=np.unique([k for row in bind for k,w in row]);mapping={k:j for j,k in enumerate(bones)}
    w=np.zeros((len(idx),len(bones)),dtype='f')
    for i,row in enumerate(bind):
        for k,value in row:w[i,mapping[k]]+=value
    hv=np.column_stack((q[idx],np.ones(len(idx),dtype='f')))
    mat=(w[:,:,None]*hv[:,None,:]).reshape(len(idx),-1)
    return idx,t.reshape(-1,3),bones,mat
parts={k:build(k,verts)for k in groups}
del d,tri
pairs=[('Tunic','Coat'),('Tunic','Leg'),('Coat','Leg'),('Tide_reverse','Tunic'),('Tide_reverse','Leg'),
       ('Coat','Bag'),('Tide_reverse','Bag'),('Tunic','Bag')]
if extras:pairs += [('Coat','Hip'),('Tunic','Hip'),('Strap','Hip'),('Leg','Boot'),('Coat','Boot'),('Tide_reverse','Boot'),('Trim','Leg'),('Trim','Bag'),('Hand','Bag'),('Sleeve','Bag'),('Coat','Strap'),('Sleeve','Strap')]
if 'body' in argv:
    form=np.load(a/'form.npz')
    F=np.vstack([form['t'][s[1]//3:s[1]//3+s[2]] for s in form['sec']if s[0] in (12,15,16)])
    idx,t=np.unique(F,return_inverse=True);src=form['w']
    bi=np.flatnonzero(np.isin(src['v'],idx));bones=np.unique(src['b'][bi])
    w=np.zeros((len(idx),len(bones)),dtype='f')
    np.add.at(w,(np.searchsorted(idx,src['v'][bi]),np.searchsorted(bones,src['b'][bi])),src['w'][bi])
    hv=np.column_stack([form['v'][idx],np.ones(len(idx),dtype='f')])
    parts['Lower']=idx,t.reshape(-1,3),bones,(w[:,:,None]*hv[:,None,:]).reshape(len(idx),-1)
    pairs += [('Lower','Coat'),('Lower','Tunic'),('Lower','Tide_reverse'),('Lower','Leg')]
def one(T):
    trees={}
    for name,(idx,t,bones,q) in parts.items():
        v=q@T[bones].transpose(0,2,1).reshape(-1,3)
        trees[name]=BVHTree.FromPolygons(v.tolist(),faces[name],all_triangles=True)
    out=[]
    for num,(f,s) in enumerate(pairs):
        if f not in trees or s not in trees:
            out.append(-1)
            continue
        contacts=trees[f].overlap(trees[s]);out.append(len(contacts))
        if not contacts:continue
        hits=np.asarray(contacts,dtype='i')
        for j,nm in enumerate((f,s)):
            if nm not in ('Tunic','Coat','Tide_reverse','Leg','Boot','Hand','Bag'):continue
            idx,t,_,_=parts[nm]
            vs=idx[t[hits[:,j]]].ravel()
            hist[num,j,np.unique(vs)]+=1
    return out
hist=np.zeros((len(pairs),2,len(verts)),dtype='i')
faces={k:v[1].tolist() for k,v in parts.items()}
keys=[f+'-'+s for f,s in pairs];report={'sha256':source,'edition':edition,'lod':lod,'pairs':keys,'clips':{}}
start=time.monotonic()
with np.load(a/'Tracks'/(series+'.npz')) as curves:
    for k in curves.files:
        if 'only' in argv and k not in argv[argv.index('only')+1:]:continue
        T=curves[k]
        ids=np.unique(np.r_[np.arange(0,len(T),stride),len(T)-1])
        counts=np.asarray([one(T[i])for i in ids])
        report['clips'][k]={'ids':ids.tolist(),'contacts':counts.tolist()}
        print(k,len(ids),counts.sum(axis=0).tolist(),round(time.monotonic()-start,2),flush=True)
        (dest/'contacts.json').write_text(json.dumps(report,separators=(',',':')))
np.savez_compressed(dest/'contact_points.npz',hist=hist,rest=verts)
