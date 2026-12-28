"""Convert the evaluated R6 motion to the specific bone ordering emitted by UE. No action resampling."""
from base import *
from scipy.spatial.transform import Rotation
import numpy as np
data=np.load(OLD/'poses.npz')
poses=data['m'].astype('d');cam=data['c'].astype('d')
tags=read(OLD/'Study/joints.json')
T=read(SOURCE/'matrix.json')
timeline=read(MOTION/'Timeline.json')
flip=np.diag([1.,-1.,1.,1.])
def affine(b,prefix):
    a=np.eye(4)
    a[:3,:3]=Rotation.from_quat(b[prefix+'_rot']).as_matrix()@np.diag(b[prefix+'_scl'])
    a[:3,3]=b[prefix+'_pos']
    return a
def trs(A):
    pos=A[:,:,:3,3].astype('<f4')
    scale=np.linalg.norm(A[:,:,:3,:3],axis=-2)
    rot=Rotation.from_matrix((A[:,:,:3,:3]/np.maximum(scale[:,:,None,:],1.e-9)).reshape(-1,3,3)).as_quat().reshape(*pos.shape[:2],4)
    rot[1:]*=np.cumprod(np.where(np.sum(rot[1:]*rot[:-1],axis=-1)<0,-1.,1.),axis=0)[:,:,None]
    return dict(pos=np.ascontiguousarray(pos),rot=rot.astype('<f4'),scl=scale.astype('<f4'),fps=np.array([60],'<i4'))
def make_tracks():
    probe=read(SOURCE/'skeleton.json')
    names=probe['all_bones'];ref=probe['bones']
    parents=[names.index(ref[b]['parent']) if ref[b]['parent'] in names else -1 for b in names]
    local=np.stack([affine(ref[b],'l') for b in names])
    base=np.stack([affine(ref[b],'g') for b in names])
    invT=np.linalg.inv(T['T'])
    for take in timeline:
        key=take['id']
        active=poses[take['start']:take['end']+1]
        L=np.broadcast_to(local,(len(active),*local.shape)).copy()
        G=np.zeros_like(L)
        for j,name in enumerate(names):
            p=parents[j]
            if name.startswith('AP_Round'):
                k=int(name[-1]);D=active[:,k-4]@np.linalg.inv(T['rounds'][k])
                # Hidden cartridges are parked below the rig instead of extending the skeletal bounds.
                hidden=np.linalg.norm(D[:,:3,0],axis=1)<.1
                D[hidden]=np.eye(4)
                D[hidden,:3,:3]*=.0001;D[hidden,:3,3]=[0,0,-.35]
            elif name in tags:
                D=active[:,tags[name]]
                if tags[name]>=54:D=D@invT
            else:
                G[:,j]=L[:,j] if p<0 else G[:,p]@L[:,j]
                continue
            world=flip@D@flip
            world[:,:3,3]*=100.
            G[:,j]=world@base[j]
            L[:,j]=np.linalg.inv(G[:,p])@G[:,j]
        np.savez(TRACKS/(key+'.npz'),**trs(L))
        # No lower reserve shell available: keep the second round out of the single insertion visual.
        if key in ['reload','reload_fast']:
            j=names.index('AP_Round1');L[:,j,:3,:3]*=.0001
            np.savez(TRACKS/(key+'_one.npz'),**trs(L))
    print('tracks prepared',len(names),flush=True)
def camera_cpp():
    source=PROJ/'Source/FPSGAME/Weapons'
    st=(source/'Super90MW22Camera.inl').read_text(encoding='utf-8-sig')
    head=st[st.index('#pragma'):st.index('    static constexpr FSample DrawFirst')].replace('Super90MW22Camera','OverUnder725Camera')
    foot=st[st.index('    template'):]
    foot=foot.replace('default: break;', 'case 13: Goal = Sample(MeleeMissB, Time); break;\n                case 14: Goal = Sample(MeleeHitB, Time); break;\n                default: break;')
    names=['DrawFirst','Draw','Holster','Reload','ReloadEmpty','SpeedloadTac','SpeedloadEmpty','Inspect','BoltCycle','InspectEmpty','MeleeMiss','MeleeHit','MeleeMissB','MeleeHitB']
    ids=['draw_first','draw','holster','reload','reload_empty','reload_fast','reload_empty_fast','inspect','idle','inspect','melee_miss_01','melee_hit_01','melee_miss_02','melee_hit_02']
    chunks=['// Generated from the approved AP Motion R4 camera by Game_R1/tracks.py.',head]
    reference=cam[next(t['start'] for t in timeline if t['id']=='idle'),:3,:3]
    for name,k in zip(names,ids):
        t=next(t for t in timeline if t['id']==k)
        r=cam[t['start']:t['end']+1,:3,:3]@reference.T
        q=Rotation.from_matrix(flip[:3,:3]@r@flip[:3,:3]).as_quat()
        q[q[:,3]<0]*=-1
        v=np.round(q[:,:3]*32767).astype(int);v[0]=v[-1]=0
        chunks.append('    static constexpr FSample '+name+'[] = {')
        for i in range(0,len(q),12):
            chunks.append('        '+','.join('{%d,%d,%d}'%tuple(a) for a in v[i:i+12])+',')
        chunks.append('    };')
    (source/'OverUnder725Camera.inl').write_text('\n'.join(chunks+[foot]),encoding='utf8')
if __name__=='__main__':
    camera_cpp()
    if (SOURCE/'skeleton.json').exists():make_tracks()
