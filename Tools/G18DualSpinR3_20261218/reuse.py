"""Reuse the R3 pistol whip and catch in the active hand of a G18 pair."""
from pathlib import Path
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
tool=Path(__file__).resolve().parent;output=tool.parents[1]/'Work'/tool.name
sys.path.insert(0,str(tool.parent/'G18X13_Hands_R2_20261218'))
# Import the original R2 arm solver without shadowing this file.
from data import *
import runpy
arm_solver=runpy.run_path(str(tool.parent/'G18X13_Hands_R2_20261218/fit.py'))
pose_arm=arm_solver['pole_reach']
donor=job.parent/'PistolFamily_20261217'/'M1911'
rig=np.load(donor/'rig.npz')
nn=rig['names'].tolist();par=np.array([nn.index(k) if k else -1 for k in rig['parents']]);nr=rig['rest'].astype('d')
def readR3(side,key):
    d=np.load(donor/side/(key+'.npz'))
    a=d['channels'].astype(float)
    p=mat(mats(a[:,:,[4,5,6,3]]),a[:,:,:3]*100)
    for i,j in enumerate(par):
        p[:,i]=p[:,j]@inv(nr[j])@nr[i]@p[:,i] if j>=0 else nr[i]@p[:,i]
    return p
def save(side,key,p,src):
    dst=output/side;dst.mkdir(exist_ok=True)
    l=inv(bind)@rel(p)
    q=quat(rot(l));q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(2)<0,-1.,1.),axis=0)[:,:,None]
    ch=np.concatenate([pos(l)*.01,q[:,:,[3,0,1,2]]],2)
    ids=arms[side]+gun+[I('ik_hand_'+side),I('ik_hand_gun')]
    src['channels'][:,ids]=ch[:,ids];np.savez(dst/(key+'.npz'),**src)
def interpolate(a,b,t):
    return mat(turn(rot(a),rot(b),t),pos(a)+(pos(b)-pos(a))*np.asarray(t)[...,None])
import hashlib
previous=job.parent/'PistolPairAudit_20261218'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(side,key):
    source=previous/side/(key+'.npz')
    dry=key.endswith('_empty')
    p,_=load_pose(source);src=dict(np.load(source))
    idle,_=load_pose(job/side/('idle_empty.npz' if dry else 'idle.npz'))
    held=inv(idle[0,wp])@idle[0]
    r=readR3(side,key)
    n=nn.index('WPN_root');h=I('hand_'+side);rh=nn.index(ns[h])
    start=inv(r[0,n])@r[0,rh]
    # Factor the gun's native spin away from the wrist, including the R3
    # canted axes used with optics and long muzzle attachments.
    driver=r[:,rh]@inv(start)
    orbit=inv(driver)@r[:,n]
    t=np.arange(len(p))/float(src['fps'])
    # The approved 1911 pivot is on the X=0 plane. Solve R*q+t=q there.
    active=(t>=.435)&(t<=.675)
    l=(np.eye(3)-rot(orbit[active]))[:,:,1:].reshape(-1,2)
    pin_r3=np.r_[0.,np.linalg.lstsq(l,pos(orbit[active]).ravel(),rcond=None)[0]]
    pin=pos(held[I('index_03_'+side)]).copy();pin[0]=0.
    def ease(x):
        x=x.clip(0,1)
        return x**3*(10+x*(-15+6*x))
    gain=ease((t-.32)/.105)*ease((.8-t)/.094)
    # At full weight WPN_root is the original R3 motion registered to the
    # G18 guard. There is no additive roll on top of the old action.
    incoming=p[:,h]@inv(held[h])
    carrier=interpolate(incoming,driver@mat(p=pin_r3-pin),gain)
    swing=mat(p=pin)@mat(rot(orbit))@mat(p=-pin)
    w=carrier@swing
    hand=carrier@held[h]
    alt=p.copy()
    for i in arms[side]:
        name=ns[i]
        if name.startswith(digits) or i==h:continue
        alt[:,i]=interpolate(p[:,i],r[:,nn.index(name)],gain)
    pose_arm(alt,side,pos(hand))
    alt[:,h]=hand;alt[:,I('ik_hand_'+side)]=hand
    alt[:,I('ik_hand_gun')]=w
    alt[:,gun]=w[:,None]@held[gun]
    for j in arms[side]:
        name=ns[j]
        if not name.startswith(digits):continue
        parent=J[j];di=nn.index(name)
        if name.startswith('index'):
            # Pivot stays in the original trigger guard through release and catch.
            alt[:,j]=carrier@held[j]
            continue
        donor_local=inv(r[:,par[di]])@r[:,di]
        base=inv(held[parent])@held[j]
        target=rot(base)@rot(donor_local[0]).T@rot(donor_local)
        q=turn(rot(inv(p[:,parent])@p[:,j]),target,gain)
        alt[:,j]=alt[:,parent]@mat(q,pos(bind[j]))
    alt[gain==0.]=p[gain==0.]
    save(side,key,alt,src)
    return dict(side=side,key=key,source=str(source),r3=str(donor/side/(key+'.npz')),
        sha256=sha(source),donor_sha256=sha(donor/side/(key+'.npz')),target_contact_cm=pin.tolist(),
        source_contact_cm=pin_r3.tolist(),frames=len(p),fps=int(src['fps']))
if __name__=='__main__':
    rows=[]
    for side in 'rl':
        for suffix in ('','_fitted','_long'):
            for e in ('','_empty'):
                rows.append(run(side,'quickcombat'+('_left' if side=='l' else '')+suffix+e))
    (output/'motion.json').write_text(json.dumps(rows,indent=2))
    print('G18 dual R3 finish',len(rows))
