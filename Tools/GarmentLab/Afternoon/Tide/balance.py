"""Select a conservative lower-tail attachment on the actual moving trouser and boot surfaces."""
import numpy as np,json,os
from mathutils.bvhtree import BVHTree
from pathlib import Path
a=Path(os.environ['DN_WORK'])/'Author'
review=Path(os.environ['AF_REVIEW'])
d=np.load(a/'tailored.npz')
actions=np.load(review/'Coverage/poses.npz')
rig=json.loads((a/'rig.json').read_bytes());bones=[q['name'] for q in rig['bones']]
def ease(t):
    t=np.clip(t,0.,1.);return t*t*(3-2*t)
def grid(p,closed=False):
    r,c=p.shape[:2]
    ij=np.arange(r*c).reshape(r,c)
    if closed:ij=np.column_stack([ij,ij[:,0]])
    b=ij[:-1,:-1];q=ij[:-1,1:]
    return np.stack([np.stack([b,q,q+c],2),np.stack([b,q+c,b+c],2)],2).reshape(-1,3)
def skin(p,w,T):
    v=np.column_stack([p.reshape(-1,3),np.ones(p.size//3)])
    q=w.reshape(-1,6,2)
    transforms=np.einsum('ij,ijkm->ikm',q[:,:,1],T[q[:,:,0].astype(int)])
    return np.einsum('ijk,ik->ij',transforms,v)
def tree(p,f):return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
def select_lower():
    native=np.load(a/'form.npz')
    body,t,w=native['v'],native['t'],native['w']
    faces=np.vstack([t[r[1]//3:r[1]//3+r[2]] for r in native['sec'] if r[0] in (12,15,16)])
    faces=faces[(body[faces,2].min(1)<73)]
    ids,f=np.unique(faces,return_inverse=True);f=f.reshape(-1,3)
    bind=np.zeros((len(body),len(bones)),dtype='f');bind[w['v'],w['b']]=w['w']
    included=np.flatnonzero(np.any(bind[ids]>0,axis=0))
    dense=bind[ids][:,included];base=np.c_[body[ids],np.ones(len(ids))]
    lower={}
    for name,T in actions.items():
        leg=skin(d['Leg_l'],d['Leg_l_w'],T);other=skin(d['Leg_r'],d['Leg_r_w'],T)
        F=grid(d['Leg_l'],True)
        nativeP=np.einsum('ij,jkl,il->ik',dense,T[included],base)
        lower[name]=tree(np.vstack([leg,other,nativeP]),np.vstack([F,F+len(leg),f+len(leg)*2]))
    return lower
colliders=select_lower()
p=d['Coat'][51:].copy();ref=d['Coat_w'][51:]
h,s=np.meshgrid(np.linspace(0,1,len(p)),np.linspace(0,1,p.shape[1]),indexing='ij')
tris=grid(p[16:])
tests=[]
for length,relief in [(t,y) for t in (.42,.58) for y in (0.,.72,1.48,2.11)]:
    trial=p.copy()
    trial[:,:,1]-=relief*ease((h-.39)/.45)*ease((.362-abs(s-.5))/.19)
    for amount in (0.,.032,.069,.12,.21):
        if not amount and length==.58:continue
        strength=amount*ease((h-length)/.35)*ease((.437-abs(s-.5))/.16)
        w=ref.copy();ids=w[:,:, :,0];weights=w[:,:,:,1]
        for side in 'lr':
            dst=bones.index('thigh_'+side);src=bones.index('calf_'+side)
            portion=(weights*(ids==dst)).sum(axis=2)*strength*(ids==src).any(axis=2)
            weights+=((ids==src).astype(float)-(ids==dst).astype(float))*portion[:,:,None]
        per={}
        for name,T in actions.items():
            v=skin(trial[16:],w[16:],T)
            per[name]=len(tree(v,tris).overlap(colliders[name]))
        score=sum(per.values())+sum(c for k,c in per.items() if 'Death' not in k)*3
        tests.append(dict(length=length,amount=amount,relief=relief,contacts=per,score=score))
best=min(tests,key=lambda t:(t['score']+t['relief']*2,t['amount']))
(a/'bias.json').write_text(json.dumps(best,indent=2))
(review/'hem-binding.json').write_text(json.dumps(tests,indent=2))
print('Picked',best,flush=True)
