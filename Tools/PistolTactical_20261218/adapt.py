"""Apply Game R3 left-handed registration and native Viper mechanics."""
from pathlib import Path
import sys,os,json
tool=Path(__file__).resolve().parent
sys.path.insert(0,str(tool.parent/'DualPistolWhip_20261217'))
from whip import *
import solve,motion
from solve import action_path,path,wrist_limit,solve_track,timing
from pack import channel,relative

job=project/'Work'/Path(__file__).resolve().parent.name
src=np.load(job/'take.npz')
class Viper:
    def __init__(self,side):
        d=np.load(root['D']/('single.npz' if side in ('Single','Left') else side+'.npz'))
        self.rest=d['rest'].copy();self.rest[:,:3,3]*=100
        self.names=d['names'].tolist();self.id=self.names.index
        self.parents=np.array([self.id(k) if k else -1 for k in d['parents']])
        self.wp=self.id('WPN_root')
        self.neutral=inv(self.rest[self.wp])@self.rest
        self.gun=[i for i,k in enumerate(self.names) if k.startswith('WPN_')]
        d=np.load(root['D']/'r.npz')
        self.dry=inv(d['idle_empty'][0,self.wp])@d['idle_empty'][0]
        self.dry[:,:3,3]*=100
        self.nominal=inv(d['idle'][0,self.wp])@d['idle'][0];self.nominal[:,:3,3]*=100

def viper_track(n,v,p,sc,role,side):
    # Register the two origins on the actual trigger. Preserve the Pit Viper's bind and every mounting surface.
    j=n.id;k=v.id;g=p[:,n.wp]
    result=p[:,:len(v.names)].copy()
    shift=n.rest[j('WPN_Trigger'),:3,3]-v.neutral[k('WPN_Trigger'),:3,3]
    vn=g@mat(p=shift);old=inv(g)[:,None]@p
    slide=old[:,j('WPN_Slide'),1,3]-n.rest[j('WPN_Slide'),1,3]
    progress=np.clip(slide/5.235,0,1)
    for i in v.gun:
        name=v.names[i];q=v.neutral[i];src=j(name)
        if name in ('WPN_Slide','WPN_bolt','WPN_RearSight','WPN_SOCKET_Eject'):
            delta=v.dry[k('WPN_Slide')]@inv(v.nominal[k('WPN_Slide')])
            if name!='WPN_bolt':delta=v.dry[i]@inv(v.nominal[i])
            val=mix(I,delta,progress)@q
        elif name in ('WPN_Barrel','WPN_FrontSight','WPN_SOCKET_Muzzle'):
            # Compensator and front sight ride the original barrel drive, not the N9 slide.
            val=mix(I,v.dry[i]@inv(v.nominal[i]),progress)@q
        elif name in ('WPN_SOCKET_Magazine','WPN_Bullet','WPN_Follower'):
            val=inv(mat(p=shift))@old[:,j('WPN_SOCKET_Magazine')]@inv(n.rest[j('WPN_SOCKET_Magazine')])@mat(p=shift)@q
        elif name in ('WPN_Hammer','WPN_Trigger','WPN_SlideRelease','WPN_MagRelease','WPN_Safety'):
            delta=old[:,src]@inv(n.rest[src])
            travel=old[:,src,:3,3]-n.rest[src,:3,3]
            val=mat(delta[:,:3,:3]@q[:3,:3],q[:3,3]+travel)
        else:val=q
        result[:,i]=vn@val
    # Surface offsets calibrated in the existing Pit Viper authoring rig. Transport the support palm with the magazine.
    dominant='l' if side in ('l','Left') else 'r'
    if not role.startswith('quickcombat') or side in ('Single','Left'):
        for hand in ([dominant] if side in 'rl' else 'rl'):
            palm=k('hand_'+hand)
            offset=np.array([.35,-.05,-.4] if hand=='r' else [-.4,-.15,0.])
            delta=mv(vn[:,:3,:3],offset)
            if hand!=dominant:
                # No weapon-space bias on the arm once its hand has released.
                delta*=src_support[:,None]
            if hand!=dominant and role.startswith(('reload','inspect')):
                moving=old[:,j('WPN_SOCKET_Magazine')]@inv(n.rest[j('WPN_SOCKET_Magazine')])
                contact=smooth(.4,3.,norm(moving[:,:3,3]))
                dist=norm(p[:,palm,:3,3]-p[:,j('WPN_SOCKET_Magazine'),:3,3])
                contact*=1-smooth(15.,23.,dist)
                follow=mv((vn@moving)[:,:3,:3],np.array([0.,.479,-.186]))
                delta=delta*(1-contact[:,None])+follow*contact[:,None]
            for i,name in enumerate(v.names[:v.wp]):
                if name.endswith('_'+hand) and name.split('_')[0] in ('hand','thumb','index','middle','ring','pinky'):
                    result[:,i,:3,3]+=delta
                elif name.startswith('lowerarm_twist') and name.endswith('_'+hand):
                    b=k('lowerarm_'+hand)
                    f=norm(v.rest[i,:3,3]-v.rest[b,:3,3])/norm(v.rest[palm,:3,3]-v.rest[b,:3,3])
                    result[:,i,:3,3]+=delta*f
    return result,sc[:,:len(v.names)]
def mirror(w,p):
    left=p.copy()
    # Mirror the hand motion across the camera, then apply to the opposite anatomical chain.
    for side in 'rl':
        ids=w.sides[side]
        opp=[w.id(w.names[j][:-1]+other(side)) for j in ids]
        left[:,ids]=M@p[:,opp]@inv(w.rest[opp])@M@w.rest[ids]
    root0=p[:,w.wp]
    for j in w.gun:
        name=w.names[j];local=inv(root0)@p[:,j]
        if name in ('WPN_SOCKET_Magazine','WPN_Bullet','WPN_Follower','N9_MagazineB','N9_FollowerB','N9_RoundB','N9_DisplayRound','DE_MagazineB'):
            local=M@local@inv(w.rest[j])@M@w.rest[j]
        left[:,j]=M@root0@M@local
    return left

n=weapon('N');v=Viper('Single')
src_support=src['grip'][:,0].copy()
for side in ('Single','Left'):
    for suffix in ('','_empty'):
        q=src['pose'+suffix];scale=src['scale'+suffix]
        if side=='Left':q=mirror(n,q)
        for tag,rig in [('M1911',n),('PitViper2011',v)]:
            p,sc=viper_track(n,v,q,scale,'super_sprint',side) if rig==v else (q,scale)
            local=inv(relative(rig.rest,rig.parents))@relative(p,rig.parents)
            data=channel(local);data[:,:,:3]*=.01
            path=job/tag/side;path.mkdir(exist_ok=True,parents=True)
            np.savez(path/('tactical_sprint'+suffix+'.npz'),channels=data,scales=sc,fps=60,weights=src['weights'],support=src_support)
            print(tag,side,suffix,len(p),flush=True)
