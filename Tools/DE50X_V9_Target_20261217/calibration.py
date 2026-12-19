"""Rebind the project's V9 surface to its own R5.2 static contact pose.
No animation input or output. Keep full-length parent chains and twists.
"""
import os,sys,json
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='2'
import numpy as np
from scipy.spatial.transform import Rotation
here=Path(__file__).resolve().parent
root=here.parents[1]
stage=root/'Work'/here.name
output=stage/'Output'
output.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(here.parent/'DE50XViewStudy_R4_20261216'))
import v9
bind=np.load(root/'Work/DE50XViewStudy_R4_20261216/bind.npz',allow_pickle=True)
r52=root/'Work/DE50XHero_R52_20261217'
art=Path(os.environ.get('FPS_DE50X_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
# Only the project-authored first pose. No other animation frames are loaded.
with (art/'IdleReload_R5_2'/'V9_R52.pc2').open('rb') as f:
    f.seek(32)
    target=np.fromfile(f,'<f4',len(bind['positions'])*3).reshape(-1,3).astype('d')
source=v9.source['bones']
byid={j['index']:n for n,j in source.items()}
deform={n for row in bind['weights'] for n,a in row.items() if a>0}
names=sorted(deform|{'upperarm_l','upperarm_r'},key=lambda k:source[k]['index'])
K=len(names)
parent=[byid[source[n]['parent']] if byid.get(source[n]['parent']) in names else 'root' for n in names]
pindex=np.array([names.index(n) if n in names else -1 for n in parent])
F=np.diag([1.,-1.,1.])
P=bind['positions'].astype('d')@F
T=np.array([source[n]['t'] for n in names])@F
R=F@Rotation.from_quat([source[n]['q'] for n in names]).as_matrix()@F
W=np.zeros((len(P),K),'d')
for i,row in enumerate(bind['weights'].tolist()):
    for n,v in row.items():
        if n in names:W[i,names.index(n)]=v
W/=np.maximum(1.e-12,W.sum(1,keepdims=True))
# Express the FK positions as a linear combination of the absolute joint
# rotations. A single rotation can be optimized on SO(3) without changing
# the distance to the child. Only the clavicle roots have free translation.
downstream=W.copy()
C=np.zeros((len(P),K*3+2),'d')
for j in reversed(range(K)):
    C[:,3*j:3*j+3]+=W[:,j,None]*(P-T[j])
    k=pindex[j]
    if k>=0:
        C[:,k*3:k*3+3]+=downstream[:,j,None]*(T[j]-T[k])
        downstream[:,k]+=downstream[:,j]
    else:C[:,3*K+int(names[j].endswith('_r'))]=downstream[:,j]
def proper(m):
    u,_,v=np.linalg.svd(m)
    if np.linalg.det(u@v)<0:u[:,-1]*=-1
    return u@v
def fit(goal):
    B=np.zeros((3*K+2,3),'d')
    for j,n in enumerate(names):
        w=W[:,j]**2
        if n.startswith('upperarm_') and not 'twist' in n:
            sel=[i for i,k in enumerate(names) if 'upperarm_twist' in k and k[-1]==n[-1]]
            w=W[:,sel].sum(1)**2
        w/=w.sum()
        x=w@P;y=w@goal
        Q=proper(((P-x)*w[:,None]).T@(goal-y))
        B[3*j:3*j+3]=Q
        if pindex[j]<0:B[3*K+int(n.endswith('_r'))]=y+(T[j]-x)@Q
    # A mild prior suppresses orientation instability on the narrow fingertips.
    mu=np.repeat(np.maximum(W.sum(0)*.009,2.5),3)
    mu=np.r_[mu,0.,0.]
    H=C.T@C+np.diag(mu);rhs=C.T@goal+mu[:,None]*B
    for sweep in range(150):
        for j in (range(K) if sweep%2 else reversed(range(K))):
            idx=slice(3*j,3*j+3)
            B[idx]=proper(rhs[idx]-H[idx]@B+H[idx,idx]@B[idx])
        B[-2:]=np.linalg.solve(H[-2:,-2:],rhs[-2:]-H[-2:,:-2]@B[:-2])
    R0=B[:-2].reshape(K,3,3).transpose(0,2,1)
    pivots=np.zeros((K,3))
    for j,n in enumerate(names):
        k=pindex[j]
        pivots[j]=B[3*K+int(n.endswith('_r'))] if k<0 else pivots[k]+R0[k]@(T[j]-T[k])
    # Armature Y follows the anatomical chain. Preserve a local roll reference.
    transforms=np.tile(np.eye(4),(K,1,1))
    transforms[:,:3,3]=pivots
    for j,n in enumerate(names):
        s=n[-1];k=None
        if n.startswith('clavicle'):k='upperarm_'+s
        elif n.startswith('upperarm'):k='lowerarm_'+s
        elif n.startswith('lowerarm'):k='hand_'+s
        elif n.startswith('hand_'):k='middle_01_'+s
        elif 'metacarpal' in n:k=n.replace('metacarpal','01')
        elif '_01_' in n:k=n.replace('_01_','_02_')
        elif '_02_' in n:k=n.replace('_02_','_03_')
        b=R0[j]@R[j]
        y=(pivots[names.index(k)]-pivots[j]) if k else b[:,0]*(-1 if s=='r' else 1)
        y/=np.linalg.norm(y)
        pole=b[:,2] if abs(y@b[:,2])<.96 else b[:,1]
        x=np.cross(y,pole);x/=np.linalg.norm(x)
        transforms[j,:3,:3]=np.column_stack([x,y,np.cross(x,y)])
    return transforms,R0
support,dr=fit(target)
# Static pad contact comes from R5.2's own studio setup, before animation.
with np.load(r52/'pads.npz') as pads:
    pickup,unused=fit(pads['p'][1].astype('d'))
    pad=pads['m'][1,4].astype('d')
shape_data=bind['keys'].item()
jac=(W@dr.reshape(K,9)).reshape(-1,3,3)
shapes=np.stack([np.einsum('nij,nj->ni',jac,v@F) for v in shape_data.values()]).astype('f')
def relative(a,b):return np.linalg.inv(a)@b
def hand(T,side):return T[names.index('hand_'+side)]
def vectors(t):
    return {n:t[j].tolist() for j,n in enumerate(names)}
geom=output/'Target.json'
data={'version':'V9 Target A','kind':'target only','units':'scene centimeters','frame_count':0,'pose_basis':'project R5.2 support',
      'bones':names,'parents':parent,'weighted':sorted(deform),'shape_keys':list(shape_data),
      'reference_bones':vectors(support),'carry_surface':{'hand_to_actor':relative(hand(pickup,'l'),pad).tolist(),
      'actor_to_hand':relative(pad,hand(pickup,'l')).tolist()},
      'v9_bind_origins':T.tolist(),'v9_bind_orientation':R.tolist(),'rigid_corrections':dr.tolist()}
geom.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
np.savez_compressed(stage/'surface.npz',P=target.astype('f'),weights=W.astype('f'),adjust=shapes)
print('V9 target',len(target),'vertices',len(names),'chains',len(deform),'weighted',len(shapes),'correctives')
