"""Transport the approved relative pistol turn from R3 onto the X13 V9 hands."""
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
def run(side,path):
    key=path.stem;dry=key.endswith('_empty');src=dict(np.load(path));p,_=load_pose(path)
    idle,_=load_pose(path.parent/('idle_empty.npz' if dry else 'idle.npz'))
    base=idle[0];h=I('hand_'+side);sleeve=arms[side]
    held=inv(base[wp])@base;time=np.arange(len(p))/float(src['fps'])
    early=key.startswith('equip');late=key.startswith('holster');spin=key.startswith('quickcombat')
    attack=spin and (('_left' in key)==(side=='l'))
    if early or late:
        # Keep the authored draw and holster, solve V9 to the same seated grip at every sample.
        locked=p[:,wp]@held[h]
        pose_arm(p,side,pos(locked))
        p[:,h]=locked
        for i in sleeve:
            if ns[i].startswith(digits):p[:,i]=p[:,wp]@held[i]
    else:
        # Fade from/to the installed G18 idle. Hit, recoil check and release keep the R3 timing.
        lead=.084 if spin else .19;tail=.106 if spin else .21
        amount=smooth(0.,lead,time)*smooth(0.,tail,time[-1]-time)
        anchor=inv(base[wp])@base[h]
        g=p[:,h]@inv(anchor)
        g=interpolate(np.broadcast_to(base[wp],g.shape),g,amount)
        grip_h=g@anchor
        for i in sleeve:
            if i!=h and not ns[i].startswith(digits):
                p[:,i]=interpolate(np.broadcast_to(base[i],p[:,i].shape),p[:,i],amount)
        pose_arm(p,side,pos(grip_h))
        p[:,h]=grip_h
        for i in sleeve:
            if ns[i].startswith(digits):p[:,i]=g@held[i]
        if attack:
            donor_pose=readR3(side,key)
            wrist=nn.index('hand_'+side);gunid=nn.index('WPN_root')
            reg=inv(donor_pose[:,wrist])@donor_pose[:,gunid]
            delta=inv(reg[0])@reg
            window=smooth(.348,.45,time)*smooth(.765,.654,time)
            # Register on the actual G18 index curl inside the trigger guard.
            pin=pos(held[I('index_03_'+side)]).copy()
            pin[0]=0.
            turn_gun=mat(p=pin)@mat(rot(delta))@mat(p=-pin)
            g=g@turn_gun
            for j in sleeve:
                n=ns[j]
                if not n.startswith(digits) or n.startswith('index'):continue
                di=nn.index(n);pr=J[j]
                a=inv(donor_pose[:,par[di]])@donor_pose[:,di]
                start=rot(inv(base[pr])@base[j])
                q=start@rot(a[0]).T@rot(a)
                q=turn(np.broadcast_to(start,q.shape),q,window*.87)
                p[:,j]=p[:,pr]@mat(q,pos(bind[j]))
        p[:,I('ik_hand_gun')]=g
        p[:,gun]=g[:,None]@held[gun]
    p[:,I('ik_hand_'+side)]=p[:,h]
    save(side,key,p,src)
    diff=inv(p[:,h])@p[:,wp]
    angle=R.from_matrix(rot(diff[1:])@rot(diff[:-1]).swapaxes(1,2)).magnitude().sum()
    if attack and not 5.95<angle<6.8:raise ValueError((key,angle))
    return dict(side=side,role=key,frames=len(p),hz=int(src['fps']),attack=attack,relative_turn_deg=round(float(np.degrees(angle)),3),
        start_cm=round(float(norm(pos(p[0,wp])-pos(base[wp]))),4),end_cm=round(float(norm(pos(p[-1,wp])-pos(base[wp]))),4))
if __name__=='__main__':
    rows=[]
    for side in 'rl':
        for f in sorted((job/side).glob('*.npz')):
            if f.stem.startswith(('equip','holster','yield','quickcombat')):rows.append(run(side,f))
    (output/'fit.json').write_text(json.dumps(rows,indent=2));print('Adapted G18',len(rows))
