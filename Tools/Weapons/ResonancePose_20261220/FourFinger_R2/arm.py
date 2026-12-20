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
def planeRotation(A,B,C,D):
    def tri(a,b):
        return np.column_stack([a,np.cross(b,a),b])
    return tri(C,D)@tri(A,B).T
def dirangle(a,b):
    return float(np.degrees(np.arccos(np.clip(np.dot(unit(a),unit(b)),-1.,1.))))
def angleaxis(a,b,around):
    return float(np.arctan2(around@np.cross(a,b),a@b))
def fit_chain(n,P):
    rig=np.load(before/f'{n}_arm_skin.npz')
    B=rig['rest'];Q=rig['target']
    x=B[:,:3,3];S0=x[1];E0=x[4];H0=x[7]
    L=np.linalg.norm(H0-E0);U=np.linalg.norm(E0-S0)
    f0=unit(H0-E0);a0=unit(E0-S0)
    plane0=unit(np.cross(a0,f0))
    W=P[0,:3,3];prior=Q[:,:3,3]
    shift=P[0,:3,:3]@B[7,:3,:3].T
    axis=shift@f0
    # Aim the forearm between the neutral wrist and the base of the middle finger.
    knuckle=unit(P[ix['middle_01_l'],:3,3]-W)
    priorFore=unit(prior[7]-prior[4])
    guide=unit(.46*knuckle+.54*priorFore)
    vec=Rotation.from_matrix(swivel(axis,guide)).as_rotvec()
    strength=.58 if n=='ash12_0' else .54
    fore=Rotation.from_rotvec(vec*min(strength,np.deg2rad(7.5)/max(.00001,np.linalg.norm(vec)))) .as_matrix()@axis
    # Move the shoulder as a unit, then keep an exact two-link chain and the original elbow plane.
    E=W-L*fore
    upper=unit(.6*unit(E-prior[1])+.4*unit(prior[4]-prior[1]))
    S=E-U*upper
    normal=unit(np.cross(upper,fore))
    swing=swivel(axis,fore)@shift
    turn=angleaxis(normal,swing@plane0,fore)
    # Keep axial twist out of the wrist by distributing it along the upper arm and both forearm helpers.
    u=planeRotation(a0,plane0,upper,normal)
    f=planeRotation(f0,plane0,fore,normal)
    F=Q.copy();F[7:]=P
    for i,share in zip([0,1,2,3],[.32,.32,.32,.32]):
        r=Rotation.from_rotvec(upper*turn*share).as_matrix()@u
        F[i]=put(r,B[i],S0,S)
    for i,share in zip([4,5,6],[.32,.65,.98]):
        r=Rotation.from_rotvec(fore*turn*share).as_matrix()@f
        F[i]=put(r,B[i],E0,E)
    def angles(T):
        q=T[7,:3,:3]@B[7,:3,:3].T
        e=unit(T[7,:3,3]-T[4,:3,3])
        rot1=swivel(q@f0,e)@q
        rot2=T[6,:3,:3]@B[6,:3,:3].T
        return dict(bend_deg=dirangle(q@f0,e),wrist_roll_deg=float(np.degrees(angleaxis(rot2@plane0,rot1@plane0,e))),
            axis_to_knuckle_deg=dirangle(T[7+ix['middle_01_l'],:3,3]-T[7,:3,3],e),
            upper_length_mm=float(np.linalg.norm(T[4,:3,3]-T[1,:3,3])),fore_length_mm=float(np.linalg.norm(T[7,:3,3]-T[4,:3,3])),
            elbow_deflection_deg=dirangle(T[4,:3,3]-T[1,:3,3],e))
    detail=dict(three_reference=angles(Q),candidate=angles(F),shoulder_shift_mm=(S-prior[1]).tolist(),elbow_shift_mm=(E-prior[4]).tolist(),turn_deg=float(np.degrees(turn)))
    print(n,'bend,roll,knuckle,upper,lower,elbow',np.round(list(detail['candidate'].values()),2),'shoulder',np.round(S-prior[1],2),'turn',round(np.degrees(turn),2))
    return F,detail
for n in NAMES:
    for v in ['three','four']:
        if v=='four':P=np.load(w/f'{n}_R2.npz')['T']
        else:P=np.load(before/f'{n}_R1.npz')['T']
        F,detail=fit_chain(n,P)
        for kind in ['skin','gloves']:
            rig=np.load(before/f'{n}_arm_{kind}.npz');rest=rig['rest'];weight=rig['weight'];ids=rig['f'];verts=rig['v']
            Y=(weight@((F@np.linalg.inv(rest)).reshape(len(bones),16))).reshape(-1,4,4)
            skinned=np.einsum('nij,nj->ni',Y[:,:3,:3],verts)+Y[:,:3,3]
            name=n if v=='four' else n+'_three'
            np.savez_compressed(w/f'{name}_arm_{kind}.npz',v=verts,f=ids,weight=weight,names=bones,parent=rig['parent'],rest=rest,target=F,posed=skinned)
        detail.update(space='UE WPN_root mm no scale',target={b:F[i].tolist() for i,b in enumerate(bones)},basis='Rest neutral forearm / early three-digit reference')
        (source/(name+'_arm.json')).write_text(json.dumps(detail,indent=2),encoding='utf8')
