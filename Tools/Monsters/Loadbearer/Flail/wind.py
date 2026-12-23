"""Skeleton only. The continuous stone, chain masses and contact times belong to UE."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'StoneDrag'))
from rig import *

def drive(key):
    short=key=='StoneCheck'
    old=parts(np.load(b/('seed_'+key+'.npz'))['poses'])
    body=old.copy()
    # Wind up from the feet. The hips turn before the rib cage, then the
    # shoulder overtakes. Keep the existing footprint and solve both knees.
    preload=pulse(16,33,38,55)
    hips=pulse(35,53,61,81)
    ribs=pulse(43,60,69,91)
    across=pulse(51,67,74,91)
    low=pulse(22,42,52,68) if short else 0.*preload
    breathe=pulse(77,92,95,112)
    waist=loc(old,'pelvis')+np.c_[-5*preload+4*hips,6*preload-6*hips,-5*preload-7*low+4*hips-3*breathe]
    body['pelvis']=put('pelvis',euler(np.c_[3*preload+3*hips,-4*preload,-9*preload+9*hips])@q(old,'pelvis'),waist)
    for side in ['l','r']:leg(body,old,side,pulse(16,30,78,108))
    for k,ax in [
        ('spine',[5*low-5*preload+4*ribs,-6*preload+3*hips,-14*preload+10*hips]),
        ('chest',[10*low-11*preload+8*ribs,-10*preload-7*low+4*ribs,-20*preload+13*ribs]),
        ('clavicle_r',[6*low-12*preload+7*across,-9*low+5*preload,-17*preload+13*across]),
        ('upperarm_l',[5*ribs-8*preload,8*preload,-13*ribs+9*preload]),
        ('neck',[5*preload,-3*preload,8*preload-5*ribs])]:
        if k in names:place(body,k,euler(np.column_stack(ax))@q(old,k))
    for k in names:
        if parent[k] and body[k] is old[k] and body[parent[k]] is not old[parent[k]]:follow(body,k,old)
    S=loc(body,'upperarm_r');C=q(body,'clavicle_r')
    ref=q(R0,'upperarm_r')[0]
    U=q(old,'upperarm_r');D=q(old,'lowerarm_r');H0=q(old,'hand_r')
    vector=lambda R:np.degrees(Rot.from_matrix(R).as_rotvec())
    flex0=angle(U@F,D@G)
    base=U@turn((flex0-bend)[:,None]*hinge)
    roll=vector(tr(base)@D)@unit(G)
    X=np.c_[vector(U@ref.T),flex0,roll,vector(tr(D)@H0)]
    # Common take-up. Long throw winds high and tight behind the shoulder,
    # short throw loads wide, elbow bent and below the shoulder.
    stroke=[(22,-264,3,98,62)]
    if short:
        stroke+=[(31,-291,33,115,49),(40,-282,68,164,54),(47,-239,57,208,64),
            (53,-221,-11,221,63),(59,-187,-110,183,54),(65,-123,-198,119,48),
            (70,-84,-232,93,42),(77,-91,-211,107,56),(86,-163,-145,143,73)]
    else:
        stroke+=[(32,-248,88,193,74),(40,-200,99,295,82),(48,-141,52,386,74),
            (55,-111,-46,403,63),(60,-88,-144,353,48),(65,-66,-234,250,29),
            (70,-59,-267,136,25),(75,-81,-249,107,40),(86,-174,-154,143,67)]
    curve0=line(stroke)
    active=pulse(23,34,80,98)
    wrist=blend(loc(old,'hand_r'),curve0[:,:3],active)
    flex=flex0+(curve0[:,3]-flex0)*active
    face=loc(body,'head')
    pos=lambda v:np.maximum(0.,v)
    def errors(x):
        U=turn(x[:,:3])@ref
        D=U@turn((x[:,3]-bend)[:,None]*hinge)@turn(x[:,4,None]*unit(G))
        H=D@turn(x[:,5:])
        J=S+U@F;W=J+D@G;T=W+H@gripOffset;B=T+40.*H@basis[:,2]
        twist=angle(aim(C@F,U@F)@C@hinge,U@hinge)
        return np.column_stack([(W-wrist)/[10.,11.,9.],(x[:,3]-flex)*.09,
            pos(21.-x[:,3]),pos(x[:,3]-110.),pos(twist-34.)*1.3,twist/52.,
            pos(abs(x[:,4])-56.),(x[:,4]-X[:,4])/26.,x[:,5:]/[16.,15.,16.],
            pos(norm(x[:,5:])-14.)*1.5,pos(angle(D@G,H@palm)-22.),
            pos(72.-norm(face-W)),pos(65.-norm(face-J)),pos(62.-norm(face-T)),
            pos(57.-norm(loc(body,'calf_l')-T)),pos(51.-norm(loc(body,'calf_r')-T)),
            pos(49.-np.minimum(T[:,2],B[:,2])),(x-X)*(1.-active[:,None])*.24])
    seed=X.copy()
    seed[:,:3]=vector(aim(loc(old,'hand_r')-loc(old,'upperarm_r'),wrist-S)@U@ref.T)
    seed[:,3]=flex
    size=seed.size;cols=np.repeat((f>23)&(f<98),8)
    seed[~cols.reshape(N,8)]=X[~cols.reshape(N,8)]
    ops=[diags(c,np.arange(len(c))*8,shape=(size-8*(len(c)-1),size))
        for c in ([-1.,1.],[1.,-2.,1.],[-1.,3.,-3.,1.])]
    J=vstack([kron(eye(N),np.ones((errors(seed).shape[1],8))),*(abs(o) for o in ops)],format='csr')[:,cols]
    def loss(z):
        s=seed.ravel().copy();s[cols]=z
        return np.r_[(errors(s.reshape(N,8))*active[:,None]).ravel(),.14*(ops[0]@s),1.25*(ops[1]@s),1.58*(ops[2]@s)]
    opt=least_squares(loss,seed.ravel()[cols],jac_sparsity=J,max_nfev=75,diff_step=1.e-5,ftol=3.e-6)
    seed.ravel()[cols]=opt.x
    apply(body,seed)
    poses=collect(body)
    poses[:23]=np.load(b/'seed_StoneCast.npz')['poses'][:23]
    poses[115:]=collect(old)[115:]
    P,R=grip(parts(poses))
    np.savez_compressed(b/(key+'.npz'),poses=poses,shift=shift,gripP=P+shift,gripR=R)
    print(key,chain_end(parts(poses))[22:90:6].round().astype(int))
    return dict(name=key,fps=60,frames=N,seconds=(N-1)/60.,step_cm=84,lock=22,physical_release=True,
        motion='low diagonal' if short else 'overarm',peak_cm=float(P[:,2].max()))
if __name__=='__main__':
    receipt={name:drive(name) for name in ('StoneCast','StoneCheck')}
    (root/'Receipts/motion.json').write_text(json.dumps(receipt,indent=2))
