import os,json,sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

project=Path(__file__).resolve().parents[4]
work=Path(os.getenv("MOTH_REVIEW_WORK",project/'Work/CrimsonAntlerMothPreviewR4'))
src=Path(os.getenv('FPSGAME_MOTH_SRC','F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth'))
batch=Path(os.getenv('FPSGAME_MOTH_FLIGHT_BATCH','F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227'))/'Preview'
out=Path(os.getenv('MOTH_REVIEW_OUT','F:/FPSGAMEData/ArtReviews/Monsters/CrimsonAntlerMoth_FlightR4_20261227'))
data=json.loads((work/'ue.json').read_bytes())
bones=data['bones']
geom=dict(np.load(work/'mesh.npz'))
def toframe(row):
    row=np.asarray(row)
    m=np.zeros(row.shape[:-1]+(4,4))
    m[...,:3,:3]=Rotation.from_quat(row[...,3:7].reshape(-1,4)).as_matrix().reshape(row.shape[:-1]+(3,3))*row[...,None,7:10]
    m[...,:3,3]=row[...,:3]
    m[...,3,3]=1.
    return m
mirror=np.diag([1.,-1.,1.,1.])
rest=toframe(data['rest'])
ue={k:(mirror@toframe(d)@np.linalg.inv(rest)@mirror).astype('f4') for k,d in data['clips'].items()}
origin=(mirror@rest)[...,:3,3]
r5=(batch.parent/'Before/ue-r4.json').exists()
if 'Attack_Dive' in ue:
    # R6 uses the shipped compressed poses directly, with no R4 comparison layer.
    old=author=None
elif r5:
    baseline=json.loads((batch.parent/'Before/ue-r4.json').read_bytes())
    assert baseline['bones']==bones and np.allclose(baseline['rest'],data['rest'])
    old={k:(mirror@toframe(d)@np.linalg.inv(rest)@mirror).astype('f4') for k,d in baseline['clips'].items()}
    author=dict(np.load(work/'v5.npz'))
else:
    old=dict(np.load(work/'v3.npz'))
    author=dict(np.load(work/'r4.npz'))
def pos(m,n):
    i=bones.index(n)
    return m[...,i,:3,:3]@origin[i]+m[...,i,:3,3]
def skin(m,ids=None):
    # Four influences; operate on unique rest vertices for ground clearance.
    a=geom['xyz'] if ids is None else geom['xyz'][ids]
    j=geom['j'] if ids is None else geom['j'][ids]
    w=geom['w'] if ids is None else geom['w'][ids]
    dest=np.zeros_like(a)
    for i in range(4):
        t=m[j[:,i],:3,:]
        dest+=(np.einsum('njk,nk->nj',t[:,:,:3],a)+t[:,:,3])*w[:,i,None]
    return dest
def parent(n):
    if n=='root':return None
    if n=='thorax':return 'root'
    if n=='head':return 'thorax'
    if n.endswith('_01'):return 'head' if n.startswith('antenna') else 'thorax'
    return n[:-2]+str(int(n[-2:])-1).zfill(2)
def blend(a,b,u):
    # Mesh-space rotations, reference bone lengths, local root translation.
    if u<=0:return a
    if u>=1:return b
    u=u*u*(3-2*u)
    r=Rotation.from_matrix(a[:,:3,:3])
    s=Rotation.from_matrix(b[:,:3,:3])
    cur=(r*Rotation.from_rotvec((r.inv()*s).as_rotvec()*u)).as_matrix()
    ans=a.copy()
    ans[:,:3,:3]=cur
    ans[0,:3,3]=(1-u)*a[0,:3,3]+u*b[0,:3,3]
    for j,n in enumerate(bones[1:],1):
        k=bones.index(parent(n))
        ans[j,:3,3]=ans[k,:3,3]+(cur[k]-cur[j])@origin[j]
    return ans
def edit(moves,mode):
    # Hold the actor transform fixed at the capsule base on level ground.
    # Animation times from CrimsonAntlerMoth.cpp, no launch or additional force.
    parts=[('Idle',30,.0,26)]
    if mode=='fall':
        parts.extend([('Knockdown',72,.09,0),('DownedLoop',108,.065,0),('KnockdownRecover',84,.065,0),('Idle',42,.14,1)])
    elif mode=='death':
        parts.extend([('Death',169,.105,0)])
    elif mode=='finish':
        parts.extend([('Knockdown',72,.09,0),('DownedLoop',50,.065,0),('Death',105,.19,.94*60)])
    poses=[];labels=[]
    for tag,count,fade,offset in parts:
        prev=poses[-1] if poses else None
        rows=moves[tag]
        for f in range(count):
            if tag in ('DownedLoop','Idle'):
                t=(f+offset)%(len(rows)-1)
            else:t=min(f+offset,len(rows)-1)
            x=int(t)
            pose=rows[x] if x==len(rows)-1 or t==x else blend(rows[x],rows[x+1],t-x)
            poses.append(blend(prev,pose,f/60/fade) if fade and f/60<fade else pose)
            labels.append((tag,f))
    return np.array(poses),labels
