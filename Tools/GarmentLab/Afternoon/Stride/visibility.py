"""Directional exposure scan of all lower-body triangles contacting either skirt panel.
Reject blocked paths on a subset of cloth, then test any survivors against the full assembled form.
Counts apply to the contact vertices, not the entire human surface, and not screen pixels."""
import sys,os,json,math,time,hashlib
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
argv=sys.argv[sys.argv.index('--')+1:]
edition=argv[0]
trial='yoke8' in argv
a=Path(os.environ['DN_WORK'])/'Author'
run=Path(os.environ['AF_REVIEW'])/edition
assets=Path(os.environ['AF_BASE'])
dfile=assets/'Garments'/edition/'Game/WhiteDragon.json'
raw=json.loads(dfile.read_bytes())
head=json.loads((assets/'Heads/R2/Game/WhiteDragonHead.json').read_bytes())
v=np.asarray(raw['positions']+head['positions'],dtype='f')
weights=raw['weights']+head['weights']
if trial:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from yoke import patch
    pts,corrected=patch(np.load(a/'form.npz'))
    start=0
    for label,m in raw['sections']:
        if label=='Riding_yoke':
            ids=np.unique(raw['triangles'][start:start+m])
            assert np.allclose(v[ids],pts,atol=1.e-5)
            for j,i in enumerate(ids):
                weights[i]=[[int(b),float(f)] for b,f in corrected[j] if f>.0001]
            break
        start+=m
assert raw['bones']==head['bones']
face=np.array(raw['triangles'],dtype='i')
all_faces=np.vstack([face,np.asarray(head['triangles'],'i')+len(raw['positions'])])
bind_count=np.array([len(k)for k in weights])
indices=np.repeat(np.arange(len(weights)),bind_count)
weight=np.array([v for q in weights for v in q],dtype='f')
pieces={'Tunic':[],'Coat':[],'Other':[]}
i=0
for label,n in raw['sections']:
    name=label.removesuffix('_fold')
    if name in ('Tunic','Coat'):pieces[name].append(face[i:i+n])
    elif label.startswith(('Leg_','Waist','Tide_reverse','Scale_haunch','Scale_skirt','Cuirass_indigo','Riding_yoke','Seat_gusset','Saddlebag_hide','Boot_','Welt_','Strap_')):
        pieces['Other'].append(face[i:i+n])
    i+=n
def pack(points,faces,ix,bi,val):
    ids,f=np.unique(faces,return_inverse=True)
    lut=np.full(len(points),-1,dtype=int);lut[ids]=np.arange(len(ids))
    which=lut[ix]>=0;bones=np.unique(bi[which]);w=np.zeros((len(ids),len(bones)),dtype='f')
    np.add.at(w,(lut[ix[which]],np.searchsorted(bones,bi[which])),val[which])
    p=(w[:,:,None]*np.c_[points[ids],np.ones(len(ids),'f')][:,None,:]).reshape(len(ids),-1)
    return p,f.reshape(-1,3).tolist(),bones,ids
def posed(part,T):
    P,F,j,_=part
    p=P@T[j].transpose(0,2,1).reshape(-1,3)
    return BVHTree.FromPolygons(p.tolist(),F,all_triangles=True),p
garment={k:pack(v,np.vstack(g),indices,weight[:,0].astype(int),weight[:,1])for k,g in pieces.items()}
form=np.load(a/'form.npz');b=form['w']
t=np.vstack([form['t'][r[1]//3:r[1]//3+r[2]] for r in form['sec'] if r[0] in (12,15,16)])
body=pack(form['v'],t,b['v'],b['b'],b['w'])
directions=[Vector((math.sin(j*.25*math.pi),math.cos(j*.25*math.pi),0.))for j in range(8)]
def exact_surface(T,points,ix,bones,val,faces):
    q=np.zeros_like(points)
    hv=np.c_[points,np.ones(len(points),dtype='f')]
    for k in range(0,len(ix),65000):
        sl=slice(k,k+65000)
        np.add.at(q,ix[sl],np.einsum('ijk,ik->ij',T[bones[sl]],hv[ix[sl]])*val[sl,None])
    return BVHTree.FromPolygons(q.tolist(),faces.tolist(),all_triangles=True)
def test(T):
    skin,x=posed(body,T)
    under,_=posed(garment['Tunic'],T)
    top,_=posed(garment['Coat'],T)
    tri=skin.overlap(under)+skin.overlap(top)
    if not tri:return 0,[]
    active={k for i,j in tri for k in body[1][i]}
    other=None;full=None;body_all=None;out=[]
    for i in active:
        q=Vector(x[i])
        for direction in directions:
            if skin.ray_cast(q+direction*.001,direction)[0] is not None:continue
            if under.ray_cast(q,direction)[0] is not None:continue
            if top.ray_cast(q,direction)[0] is not None:continue
            if other is None:other,_=posed(garment['Other'],T)
            if other.ray_cast(q,direction)[0] is not None:continue
            if body_all is None:body_all=exact_surface(T,form['v'],b['v'],b['b'],b['w'],form['t'])
            if body_all.ray_cast(q+direction*.001,direction)[0] is not None:continue
            if full is None:full=exact_surface(T,v,indices,weight[:,0].astype(int),weight[:,1],all_faces)
            if full.ray_cast(q,direction)[0] is None:
                out.append(int(body[-1][i]));break
    return len(active),out
record={'sha256':hashlib.sha256(dfile.read_bytes()).hexdigest(),'clips':{}}
times=json.loads((run/'contacts.json').read_bytes())
assert record['sha256']==times['sha256']
cols=[times['pairs'].index(n)for n in ('Lower-Coat','Lower-Tunic')]
start=time.monotonic()
with np.load(a/'Tracks/all.npz')as clips:
    for key,T in clips.items():
        hit=np.array(times['clips'][key]['contacts'])[:,cols].sum(1)
        assert len(hit)==len(T)
        data=[test(T[k]) if h else (0,[]) for k,h in enumerate(hit)]
        record['clips'][key]=dict(frames=len(T),suspects=[x for x,y in data],clear_rays={i:y for i,(x,y)in enumerate(data) if y})
        print(key,len(data),sum(x for x,y in data),sum(len(y)for x,y in data),round(time.monotonic()-start,2),flush=True)
        (run/('yoke8.json' if trial else 'visibility.json')).write_text(json.dumps(record))
