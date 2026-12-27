"""Cylinder ray tests on the LOD0 mesh read back from the game. Lengths in cm."""
from common import *
import math
import numpy as np
from numba import njit
from scipy.spatial.transform import Rotation
root=Path(os.environ['PG_REVIEW'])
work=PROJECT/'Work'/KEY/'PlayerR1_Review'
@njit
def skin(x,weights,delta):
    p=np.zeros_like(x)
    for vi,b,w in weights:
        i,j=int(vi),int(b)
        for axis in range(3):
            p[i,axis]+=w*(delta[j,axis,3]+x[i,0]*delta[j,axis,0]+x[i,1]*delta[j,axis,1]+x[i,2]*delta[j,axis,2])
    return p
@njit
def cover(vertices,triangles,ring,rays):
    out=np.zeros((len(ring),len(rays)))
    for tri in triangles:
        p,q,r=vertices[tri[0]],vertices[tri[1]],vertices[tri[2]]
        if p[2]>q[2]:p,q=q,p
        if q[2]>r[2]:q,r=r,q
        if p[2]>q[2]:p,q=q,p
        if p[2]>=ring[-1] or r[2]<=ring[0]:continue
        for i,z in enumerate(ring):
            if z<p[2]:continue
            if z>=r[2]:break
            a,b=(p,q) if z<q[2] else (q,r)
            t0=(z-p[2])/(r[2]-p[2])
            t1=(z-a[2])/(b[2]-a[2])
            x=p[0]+(r[0]-p[0])*t0
            y=p[1]+(r[1]-p[1])*t0
            tx=a[0]+(b[0]-a[0])*t1-x
            ty=a[1]+(b[1]-a[1])*t1-y
            for j,ray in enumerate(rays):
                dx,dy=ray
                den=dx*ty-dy*tx
                if abs(den)<1.e-10:continue
                u=(x*dy-y*dx)/den
                if u<-.00001 or u>1.00001:continue
                d=(x*ty-y*tx)/den
                if .01<d<36 and (not out[i,j] or d<out[i,j]):out[i,j]=d
    return out
def mat(data):
    t=np.asarray(data)
    m=np.tile(np.eye(4),(len(data),1,1))
    m[:,:3,:3]=Rotation.from_quat(t[:,3:7]).as_matrix()*t[:,None,7:10]
    m[:,:3,3]=t[:,:3]
    return m
def unit(x):return x/np.linalg.norm(x)
ang=np.arange(72)*np.pi/36.
rays=np.stack([np.cos(ang),np.sin(ang)],axis=1)
def sample(parts,pose,idx,side):
    w=pose[idx['hand_'+side],:3,3]
    e=pose[idx['lowerarm_'+side],:3,3]
    z=unit(e-w)
    x=unit(np.cross(z,np.eye(3)[np.argmin(abs(z))]))
    frame=np.stack([x,np.cross(z,x),z],axis=1)
    length=np.linalg.norm(e-w)
    rings=np.r_[np.linspace(.005,.40,41),np.linspace(.425,.92,21)]*length
    distances=[cover((v-w)@frame,tri[side],rings,rays) for v,tri in parts]
    masks=[(d>0)&(d<12) for d in distances]
    open_rays=~((distances[0]>0)|(distances[1]>0))
    a,g=masks
    miss=~(a|g)
    overlap=np.sum(a[:41]&g[:41],axis=0)*(rings[1]-rings[0])
    return dict(length=round(float(length),3),wrist_missing=int(miss[:41].sum()),arm_missing=int(miss[41:].sum()),rays=int(miss.size),
                open_rays=int(open_rays.sum()),max_ring_gap=int(miss.sum(1).max()),miss_z=[[round(float(rings[j]/length),3),int(cnt)] for j,cnt in enumerate(miss.sum(1)) if cnt],min_overlap_cm=round(float(overlap.min()),3),median_overlap_cm=round(float(np.median(overlap)),3))
def sweep(weapon,legacy=False):
    rig='M4' if weapon=='Super90' and not legacy else weapon
    sides=[rig[-1]] if rig.endswith(('_l','_r')) else ['l','r']
    parts=[]
    for part in ('cuirass','gauntlets'):
        p=work/(rig+'_'+part)
        b=read(p.with_suffix('.json'))['bones']
        bind=mat([q['tf'] for q in b])
        idx={q['name']:i for i,q in enumerate(b)}
        v=np.fromfile(p.with_suffix('.v'),np.float32).reshape(-1,3).astype(float)
        t=np.fromfile(p.with_suffix('.t'),np.int32).reshape(-1,3)
        def forearm_distance(s):
            a=bind[idx['hand_'+s],:3,3]
            b=bind[idx['lowerarm_'+s],:3,3]
            d=b-a
            m=v[t].mean(1)-a
            k=np.clip((m@d)/(d@d),-.3,1.1)
            return np.linalg.norm(m-k[:,None]*d,axis=1)
        dist=np.stack([forearm_distance(s) for s in sides])
        tri={s:t[dist.argmin(0)==j] for j,s in enumerate(sides)}
        w=np.fromfile(p.with_suffix('.w'),np.float32).reshape(-1,3) if p.with_suffix('.w').exists() else None
        parts.append((v,tri,w))
    ref=[(v,t) for v,t,_ in parts]
    result={'reference':{s:sample(ref,bind,idx,s) for s in sides}}
    poses=work/(weapon+'_anim.json')
    if legacy:return result
    if rig!=weapon:
        result['reference']=sweep(weapon,True)['reference']
    if rig=='M4' and rig==weapon:
        import sys
        sys.path.insert(0,str(PROJECT/'Tools/SteelChainmailSet'))
        from sc_audit_gauntlets import parse_unarmed_idle0,UNARMED_H
        local=parse_unarmed_idle0(UNARMED_H)
        native=[]
        for j,bone in enumerate(b):
            name=bone['name']
            k=bone['parent']
            parent=bind[k] if k>=0 else np.eye(4)
            q=np.linalg.inv(parent)@bind[j]
            if name in local:
                r,v=local[name]
                q[:3,:3]=r*np.linalg.norm(q[:3,:3],axis=0)
                q[:3,3]=v/max(np.linalg.norm(parent[:3,0]),1.e-7)
            native.append(native[k]@q if k>=0 else q)
        pose=np.array(native)
        delta=pose@np.linalg.inv(bind)
        posed=[(skin(v,w,delta),tri) for v,tri,w in parts]
        result['UnarmedIdle0']=[dict(time=0.,**{s:sample(posed,pose,idx,s) for s in sides})]

    if not poses.exists():return result
    inv=np.linalg.inv(bind)
    for name,clip in read(poses).items():
        assert clip["profile"]==rig
        frames=[]
        indexes=[idx[n] for n in clip['names']]
        for tick,tf in clip['frames']:
            pose=bind.copy()
            pose[indexes]=mat(tf)
            delta=pose@inv
            posed=[(skin(v,w,delta),tri) for v,tri,w in parts]
            frames.append(dict(time=round(tick,4),**{s:sample(posed,pose,idx,s) for s in sides}))
        result[name.split('/')[-1]]=frames
    return result
out={}
for rig in read(root/'arms_assets.json'):
    out[rig]=sweep(rig)
    flat=list(out[rig]['reference'].values())+[r[s] for k,clip in out[rig].items() if k!='reference' for r in clip for s in ('l','r')]
    print(rig,len(flat),'sides, misses (wrist/arm)',sum(q['wrist_missing'] for q in flat),sum(q['arm_missing'] for q in flat),'min overlap',min(q['min_overlap_cm'] for q in flat),flush=True)
write(root/'coverage.json',out)
