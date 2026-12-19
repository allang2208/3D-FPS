"""Game assembly for accepted V5/R3 + V9 dual layers. Units: cm, Blender -Y is sight forward."""
from pathlib import Path
import sys,os,json
tool=Path(__file__).resolve().parent
sys.path.insert(0,str(tool.parent/'DualPistolWhip_20261217'))
from whip import *
import solve,motion
from solve import action_path,path,wrist_limit,solve_track,timing
from pack import channel,relative
tool=Path(__file__).resolve().parent
work=project/'Work'/tool.name;export=work/'Export';export.mkdir(exist_ok=True,parents=True)
bases={'N':'M1911','P':'PitViper2011','D':'DesertEagle'}
# The project reload executor already maps trigger clock to authored time. Store the linear source once.
motion.reload_len=solve.reload_len=lambda k,dry:135 if dry else 105
motion.source=solve.source=lambda x,length,empty:np.clip(x,0,length)
def dump(dest,role,p,w,rate=60,scales=None):
    dest.mkdir(exist_ok=True,parents=True)
    local=inv(relative(w.rest,w.parents))@relative(p,w.parents)
    data=channel(local);data[:,:,:3]*=.01
    if scales is None:scales=np.ones(data.shape[:2],'f')
    np.savez(dest/(role+'.npz'),channels=data,scales=scales,weights=np.empty((len(p),0)),fps=rate)
def config(w,dest):
    dest.mkdir(exist_ok=True,parents=True)
    np.savez(dest/'rig.npz',names=w.names,rest=w.rest,parents=[w.names[j] if j>=0 else '' for j in w.parents])
def base_mesh(w,dest):
    m=dict(np.load(w.folder/'Mesh.npz'));m['raw']=w.bind
    for k,idx in w.rigid_patch.items():
        m['weight'][idx]=0;m['weight'][idx,w.id(k)]=1
    if w.key=='N':
        other_idx=cKDTree(w.raw).query(w.raw*[-1,1,1])[1]
        mirrored=w.raw+(w.v[:w.n]-w.raw)[other_idx]*[-1,1,1]
        np.save(dest/'mirror.npy',mirrored)
    np.savez(dest/'Mesh.npz',**m)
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
def single():
    n=weapon('N');v=Viper('Single')
    for mode in ['Single','Left']:
        config(v,work/'PitViper2011')
        for src in sorted((n.folder/'Single').glob('*.npz')):
            k=src.stem
            if mode=='Left' and (k.startswith('aim') or k.startswith('inspect')):continue
            p=n.clip(k);sc=np.load(src)['scales']
            if mode=='Left':
                p=mirror(n,p)
                dump(work/'M1911'/mode,k,p,n,60 if not k.startswith('idle') else 30,sc)
            val,scale=viper_track(n,v,p,sc,k,mode)
            dump(work/'PitViper2011'/mode,k,val,v,60 if not k.startswith('idle') else 30,scale)
def timeline(w,side,role):
    # Independent left / right bases are sampled from R1. The game owns the movement and recoil clocks.
    dry=role.endswith('_empty') or role=='fire_last'
    t0=20
    sizes={'idle':60,'sprint':60,'fire':len(w.clip('fire'))-1,'fire_last':len(w.clip('fire_last'))-1,
           'equip':39,'reload':105,'reload_empty':135,'inspect':144,'yield':144,'holster':39}
    stem=role if role=='reload_empty' else role.removesuffix('_empty')
    count=sizes[stem];t=np.arange(count+1,dtype=float)
    key={'fire_last':'last','equip':'draw_empty' if dry else 'equip'}.get(stem,stem)
    events=[]
    if dry and key not in ('last','draw_empty'):events=[(-70,side,'draw_empty')]
    if key=='sprint':
        events.append((-26,'b','sprint',116))
    elif key=='yield':events.append((0,other(side),'inspect'))
    elif key!='idle':events.append((0,side,key))
    c=dict(guns=w.key*2,events=events)
    g,act=action_path(w,side,c,t)
    if stem=='idle':g[-1]=g[0]
    if stem=='sprint':
        # A genuine closed cycle. The runtime sprint clock chooses the stride speed.
        g=path(side,'sprint',(t+(30 if side=='l' else 0))%60,w)
        s=sign(side);g[:,0,3]-=s*2.;g[:,1,3]+=7.;g[:,2,3]-=3.
        g=g@rot(-17.,s*3.,-s*3.5)
    g=wrist_limit(w,side,g)
    if stem=='sprint':g[-1]=g[0]
    h=solve_track(w,side,g,c,t);p=h['bones'].astype('d')
    scale=np.ones((len(t),len(w.names)),'f')
    if w.key=='N':scale[h['empty'],w.id('WPN_Bullet')]=.0001
    if stem.startswith('reload'):
        # Keep the authored throw on the single magazine bone. The spent shell transitions off camera before the incoming prop.
        detached,visible,_=h['drops'][0]
        j=w.id('WPN_SOCKET_Magazine')
        take_old=visible&(t<=38)
        for n in ('WPN_SOCKET_Magazine','WPN_Bullet','WPN_Follower'):
            if n!='WPN_SOCKET_Magazine' and w.key!='N':continue
            i=w.id(n);p[take_old,i]=detached[take_old]@inv(w.rest[j])@w.rest[i]
        if w.key=='N':scale[t>=40,w.id('WPN_Bullet')]=1
    return p,scale
def quick(w,side,lead,dry,profile,neutral):
    # V5 attack drives the held group. R2 avoidance is separable and can be paired with any supported pistol.
    if side==lead:
        p,g,detail=make_strike(w,side,v5(side,lead,dry),dry)
        if profile:
            # Component clearances for mounted sights and long suppressors, around the R2 contact.
            k=timing['profiles']['wide' if profile=='_fitted' else 'long']
            theta=np.radians(k['axis_cant_deg'])
            a=np.array([np.cos(theta),sign(side)*np.sin(theta),sign(side)*.1])
            axis=unit(a)
            q=np.array(detail['center'])
            spin=mat(Rot.from_rotvec(-2*np.pi*soft(START,END,TIME)[:,None]*axis).as_matrix())
            p[:,w.gun]=(g@mat(p=q)@spin@mat(p=-q))[:,None]@idle_local(w,dry)
            y=window(TIME,.32,.445,.66,.765)
            extension=pos(sign(side)*(k['outward']-.028)*100*y,(k['forward']-.018)*100*y,0.)
            ids=list(w.sides[side])+w.gun.tolist()
            p[:,ids]=extension[:,None]@p[:,ids]
    else:
        _,g,_=make_strike(w,lead,v5(lead,lead,dry),dry)
        p=guard_pose(w,side,v5(side,lead,dry),g,dry)
    ids=list(w.sides[side])+w.gun.tolist()
    # Align the handoff at both ends to this side's idle, with no change to the timed hit or roll.
    blend=1-window(CLOCK,0,4,41,48)
    h=w.id('hand_'+side)
    shift=neutral[h]@inv(p[0,h])
    p[:,ids]=mix(I,shift,blend)[:,None]@p[:,ids]
    p[:,ids]=mix(p[:,ids],neutral[ids],(1-window(CLOCK,0,3,44,48))[:,None])
    scale=np.ones(p.shape[:2],'f')
    if dry and w.key=='N':scale[:,w.id('WPN_Bullet')]=.0001
    return p,scale
def dual():
    for tag in 'ND':
        w=weapon(tag);base=work/bases[tag];config(w,base);base_mesh(w,base)
        for side in 'rl':
            v=Viper(side)
            park={}
            def write(role,p,sc,hz):
                ids=list(w.sides[side])+w.gun.tolist()
                x=p.copy();x[:,ids]=D@p[:,ids]
                dump(base/side,role,x,w,hz,sc)
                if tag=='N':
                    y,scale=viper_track(w,v,x,sc,role,side)
                    dump(work/'PitViper2011'/side,role,y,v,hz,scale)
            for role in ['idle','idle_empty','sprint','sprint_empty','fire','fire_last','equip','equip_empty','reload','reload_empty','inspect','inspect_empty','yield','yield_empty','holster','holster_empty']:
                p,sc=timeline(w,side,role)
                if role.startswith('idle'):park[role.endswith('_empty')]=p[0]
                write(role,p,sc,60)
            for lead in 'rl':
                for profile in (['','_fitted','_long'] if lead==side and tag=='N' else ['']):
                    for dry in (False,True):
                        role='quickcombat'+('_left' if lead=='l' else '')+profile+('_empty' if dry else '')
                        p,sc=quick(w,side,lead,dry,profile,park[dry])
                        write(role,p,sc,120)
            print('Baked',tag,side,flush=True)
if __name__=='__main__':
    single();dual()
