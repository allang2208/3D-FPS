"""PistolFamily single melee. Use X13 R2 arm tracks and the actual N9 / Viper grasp.
The DE50 keeps its own accepted 120 Hz take. All transforms are expressed in cm.
"""
from pathlib import Path
import numpy as np,json,shutil
from scipy.spatial.transform import Rotation as R
from functools import lru_cache
tool=Path(__file__).resolve().parent
root=tool.parents[1]
work=root/'Work'
job=work/tool.name
x13=work/'G18X13_Hands_R2_20261218'
family=work/'PistolFamily_20261217'
n9=work/'Nightjar_Game_20261217'
de=work/'DesertEagle_Game_20261217'
de_source=work/'DE50X_Melee_20261218'
inv=np.linalg.inv
def ease(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)
def matrices(c):
    x=np.broadcast_to(np.eye(4),(*c.shape[:-1],4,4)).copy()
    x[...,:3,:3]=R.from_quat(c[...,[4,5,6,3]].reshape(-1,4)).as_matrix().reshape(*c.shape[:-1],3,3)
    x[...,:3,3]=c[...,:3]*100.
    return x
def channels(x):
    q=R.from_matrix(x[...,:3,:3].reshape(-1,3,3)).as_quat().reshape(*x.shape[:-2],4)
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(-1)<0,-1,1),axis=0)[...,None]
    return np.concatenate((x[...,:3,3]*.01,q[...,[3,0,1,2]]),axis=-1).astype('f')
def blend(a,b,alpha):
    out=a.copy()
    t=np.broadcast_to(alpha,a.shape[:-2])
    delta=b[...,:3,:3]@a[...,:3,:3].swapaxes(-1,-2)
    r=R.from_matrix(delta.reshape(-1,3,3)).as_rotvec()*t.reshape(-1,1)
    out[...,:3,:3]=R.from_rotvec(r).as_matrix().reshape(delta.shape)@a[...,:3,:3]
    out[...,:3,3]+=(b[...,:3,3]-a[...,:3,3])*t[...,None]
    return out

class Rig:
    def __init__(self,base,tag):
        self.tag=tag
        self.base=base
        r=np.load(base/'rig.npz')
        self.names=r['names'].tolist()
        self.i=self.names.index
        self.parents=np.array([self.i(p) if p else -1 for p in r['parents']])
        self.rest=r['rest'].astype(float)
        self.bind=inv(self.rest[self.parents])@self.rest
        self.bind[self.parents<0]=self.rest[self.parents<0]
        self.wp=self.i('WPN_root')
        dest=job/tag;dest.mkdir(parents=True,exist_ok=True)
        shutil.copy2(base/'rig.npz',dest/'rig.npz')
    def world(self,local):
        @lru_cache(None)
        def pose(i):
            j=self.parents[i]
            return pose(j)@local[:,i] if j>=0 else local[:,i]
        return np.stack([pose(j) for j in range(len(self.names))],1)
    def output(self,key,side,local,sc,hz):
        folder=job/self.tag/side
        folder.mkdir(parents=True,exist_ok=True)
        ch=channels(inv(self.bind)@local)
        np.savez(folder/(key+'.npz'),channels=ch,scales=sc.astype('f'),fps=hz,weights=np.zeros((len(ch),0),'f'))
    def park(self,local,global_pose,sc,items):
        # Reserve parts have their own geometry. During a strike they must not sweep
        # through the view with the rotated WPN_root or leak out of a reload transition.
        for name in items:
            i=self.i(name)
            par=self.parents[i]
            fixed=global_pose[0,i].copy()
            fixed[:3,3]=[0,0,-185]
            local[:,i]=inv(global_pose[:,par])@fixed
            sc[:,i]=.0001

def fix_desert():
    r=Rig(de,'DesertEagle')
    spare=r.i('DE_MagazineB')
    rows={}
    def visible(pts):
        x,y,z=pts.T
        return int(((y<-2)&(abs(x)<-y)&(abs(z)<-y*.60)).sum())
    for path in sorted((de_source/'Single').glob('melee_*.npz')):
        src=np.load(path)
        ch=src['channels'].copy()
        sc=np.ones(ch.shape[:2],'f')
        local=r.bind@matrices(ch)
        before=r.world(local)
        r.park(local,before,sc,['DE_MagazineB'])
        # Only replace the reserve bone. Preserve every existing gun and hand key bit for bit.
        ch[:,spare]=channels(inv(r.bind[spare])@local[:,spare])
        after=r.world(r.bind@matrices(ch))
        folder=job/r.tag/'Single';folder.mkdir(exist_ok=True,parents=True)
        np.savez(folder/path.name,channels=ch,scales=sc,fps=src['fps'],weights=src['weights'])
        rows[path.stem]=dict(count=len(ch),before_view_frames=visible(before[:,spare,:3,3]),
            after_view_frames=visible(after[:,spare,:3,3]),max_z=float(after[:,spare,2,3].max()),
            max_drift_cm=float(np.linalg.norm(after[:,spare,:3,3]-[0,0,-185],axis=-1).max()),
            body_difference_cm=float(np.max(abs(after[:,:spare,:3,3]-before[:,:spare,:3,3]))))
    (job/'DE50_reserve.json').write_text(json.dumps(rows,indent=2))
    print('DE50 reserve view frames',sum(x['before_view_frames'] for x in rows.values()),'to',sum(x['after_view_frames'] for x in rows.values()))

def donor(side,take):
    def read(role):
        z=np.load(x13/side/(f'melee_{role}_{take:02}.npz'))
        return matrices(z['channels'][:,:85])
    miss=read('miss');hit=read('hit')
    # Same pre-contact curve and the actual G18 rebound. Decay the small pose
    # offset at frame 16 instead of crossfading two fast, diverging swings.
    f=16
    anchor=miss[f]@inv(hit[f])
    correction=blend(np.broadcast_to(np.eye(4),hit.shape).copy(),anchor,1-ease((np.arange(len(hit))-f)[:,None]/5))
    hit=correction@hit
    hit[:f+1]=miss[:f+1]
    return miss,hit

def adapt(tag,side):
    src=n9 if tag=='M1911' and side=='Single' else family/tag
    r=Rig(src,tag)
    ref=np.load(work/'G18X13_20261218/rig.npz')
    if list(ref['names'][:85])!=r.names[:85] or not np.allclose(ref['rest'][:85],r.rest[:85],atol=1e-4):
        raise ValueError('Incompatible V9 armature')
    hand='l' if side=='Left' else 'r'
    wrist=r.i('hand_'+hand)
    arms=[j for j,name in enumerate(r.names[:85]) if name.startswith(('clavicle_','upperarm_','lowerarm_','hand_')) or
          (name.endswith('_'+('r' if hand=='l' else 'l')) and name.startswith(('thumb_','index_','middle_','ring_','pinky_')))]
    for empty in (False,True):
        dry='_empty' if empty else ''
        idle=np.load(src/side/('idle'+dry+'.npz'))
        rest_local=r.bind@matrices(idle['channels'][:1])
        home=r.world(rest_local)[0]
        seat=inv(home[wrist])@home[r.wp]
        for take in (1,2,3):
            for role,tracks in zip(('miss','hit'),donor(side,take)):
                size=len(tracks)
                t=np.arange(size)/60.
                amount=ease(t/.125)*ease((1.3-t)/.205)
                local=np.repeat(rest_local,size,axis=0)
                sc=np.repeat(idle['scales'][:1],size,axis=0)
                # V9 arms are identical up to the hand IK bones. Use native limb lengths,
                # preserve target grasp, and anchor gun, sights, slide and loaded magazine together.
                local[:,arms]=blend(local[:,arms],r.bind[arms]@tracks[:,arms],amount[:,None])
                world=r.world(local)
                world[:,r.wp]=world[:,wrist]@seat
                local[:,r.wp]=inv(world[:,r.parents[r.wp]])@world[:,r.wp]
                for name,target in [('ik_hand_gun',r.wp),('ik_hand_l',r.i('hand_l')),('ik_hand_r',r.i('hand_r'))]:
                    j=r.i(name)
                    world[:,j]=world[:,target]@inv(home[target])@home[j]
                    local[:,j]=inv(world[:,r.parents[j]])@world[:,j]
                if tag=='M1911':
                    r.park(local,world,sc,['N9_MagazineB','N9_RoundB','N9_FollowerB'])
                r.output(f'melee_{role}_{take:02}'+dry,side,local,sc,60)
    print('Adapted',tag,side)
if __name__=='__main__':
    fix_desert()
    for tag in ('M1911','PitViper2011'):
        for side in ('Single','Left'):adapt(tag,side)
