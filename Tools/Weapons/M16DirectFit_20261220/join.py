"""Derive the required joint and available station depth on the actual hand meshes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import *
def hand(k,skin):
    w=root/'Work/ResonancePose_20261220/Game_R2'
    h=np.load(w/f'm16a2_0_{skin}_hand.npz')
    frames=np.load(art/'ResonancePose_20261220/Game_R2/Source/Contacts'/f'm16a2_{k}.npz')['frames']
    P=np.c_[h['v'],np.ones(len(h['v']))];A=(np.einsum('nij,kj->kni',h['B'],P)*h['W'][:,:,None]).reshape(len(P),-1)
    for q in frames:yield A@q[:,:3].transpose(0,2,1).reshape(-1,3),h['f']
def read_np(name):
    p=np.load(tmp/(name+'.npz'));return p['v'],p['f']
def estimate():
    for k in range(3):
        hull=body(k) if k!=2 else read_np('astral')
        if k==0:hull=cat(hull,read_np('rail'))
        obj=tree(*hull)
        for g in tags+grips:
            key=f'{k}_{g}'
            mod=np.load(tmp/(key+'_model.npz'))
            v,f=mod['v'],mod['f']
            housing=int(mod['housing'])
            a=tree(v,f[:housing]);b=tree(v,f[housing:])
            joint=a.overlap(b);cross=a.overlap(obj);other=b.overlap(obj)
            if g=='angled':
                print(k,'palm',[(sum(len(tree(*h).overlap(j)) for h in hand(k,s))) for j in (a,b,obj) for s in ('gloves','skin')],flush=True)
            print(key,len(joint),len(cross),len(other),flush=True)
            if cross:
                p=v[f[list(set(i for i,j in cross))]].reshape(-1,3)
                print('  bounds',p.min(0).round(2),p.max(0).round(2))
            if not joint:print('  separation',min(a.find_nearest(p)[3] for p in v[np.unique(f[housing:])].tolist()))
estimate()
