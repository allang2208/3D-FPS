from core import *
from scipy.spatial.transform import Rotation
def swivel(a,b):
    a=unit(a);b=unit(b);v=np.cross(a,b);q=np.r_[v,1.+a@b];return rot(q)
def put(R,base,pivot,dest):
    out=base.copy();out[:3,:3]=R@base[:3,:3]
    out[:3,3]=R@(base[:3,3]-pivot)+dest
    return out
arm=['clavicle_l','upperarm_l','upperarm_twist_01_l','upperarm_twist_02_l','lowerarm_l','lowerarm_twist_02_l','lowerarm_twist_01_l']
bones=arm+names
for n in NAMES:
    old=pose(work/n/'first.pose')
    base={k:X(old[k]) for k in bones}
    p=np.load(w/f'{n}_R1.npz')
    H=p['T'][0,:3,3]
    A,E,W=[base[k][:3,3] for k in ('upperarm_l','lowerarm_l','hand_l')]
    U,L=np.linalg.norm(E-A),np.linalg.norm(W-E)
    ax=unit(H-A);l=np.linalg.norm(H-A);x=(U*U-L*L+l*l)/(2*l)
    newE=A+x*ax+unit(E-A-ax*((E-A)@ax))*np.sqrt(U*U-x*x)
    pole=swivel(E-A,newE-A)
    lower=swivel(W-E,H-newE)
    final={k:p['T'][j] for j,k in enumerate(names)}
    for k in arm[:4]:final[k]=put(pole,base[k],A,A)
    for k,r in zip(arm[4:],[0.,.5,1.]):
        d=p['T'][0,:3,:3]@(lower@base['hand_l'][:3,:3]).T
        spin=Rotation.from_matrix(d).as_rotvec()@unit(H-newE)
        R=Rotation.from_rotvec(spin*r*unit(H-newE)).as_matrix()@lower
        final[k]=put(R,base[k],E,newE)
    record={}
    for kind in ['skin','gloves']:
        mesh=json.load(gzip.open(qfile(n,kind),'rt'))
        parents={k.lower():str(v).lower() for k,v in mesh['parents'].items()}
        rest=np.array([X(np.array(mesh['rest'][b]),10.) for b in bones])
        target=np.array([final[b] for b in bones])
        verts=np.array(mesh['positions'])*10;faces=np.asarray(mesh['triangles'])
        weight=np.zeros((len(verts),len(bones)))
        for j,r in enumerate(mesh['weights']):
            for k,a in r.items():
                if k.lower() in bones:weight[j,bones.index(k.lower())]=a
        use=weight.sum(1)>.48
        f=faces[use[faces].all(1)]
        idx,idf=np.unique(f.ravel(),return_inverse=True)
        f=idf.reshape(-1,3)
        v=verts[idx];weight=weight[idx];weight/=weight.sum(1,keepdims=True)
        Y=(weight@((target@np.linalg.inv(rest)).reshape(len(bones),16))).reshape(-1,4,4)
        skinned=np.einsum('nij,nj->ni',Y[:,:3,:3],v)+Y[:,:3,3]
        pr=np.array([bones.index(parents[k]) if parents[k] in bones else -1 for k in bones])
        np.savez_compressed(w/f'{n}_arm_{kind}.npz',v=v,f=f,weight=weight,names=bones,parent=pr,rest=rest,target=target,posed=skinned)
        if kind=='skin':
            N=unit(rest[7,:3,3]-rest[4,:3,3]);B=target[7,:3,:3]@rest[7,:3,:3].T@N
            record=dict(pose_space='WPN_root mm no scale. Independent contact study, early natural elbow plane.',upper_mm=U,fore_mm=L,forearm_angle_deg=float(np.degrees(np.arccos(B@unit(H-newE)))),target={b:final[b].tolist() for b in bones})
    print(n,'angle',record['forearm_angle_deg'],'length changes',np.linalg.norm(newE-A)-U,np.linalg.norm(H-newE)-L)
    (source/(n+'_arm.json')).write_text(json.dumps(record,indent=2),encoding='utf8')
