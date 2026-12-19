"""Author the R3 overlay directly on both 120 Hz V5 compact action rigs.
Keep the baked arm drive; replace only the grip registration, flare plane and catch.
"""
from rig import *
from solve import sign,soft,window,close_chain,arms,avoid,events,other
from scipy.signal import lfilter
from scipy.ndimage import gaussian_filter1d
from functools import lru_cache
HZ=120
TIME=np.arange(97)/HZ
CLOCK=np.arange(97)*.5
START=.435
END=.675
CONTACT=.18
review_takes=[('NR_DE','ND',False,'r'),('DR_NL','DN',False,'l'),('NR_DE_Locked','ND',True,'r'),('DR_NL_Locked','DN',True,'l')]
beats=(36,162)
duration=294
@lru_cache(None)
def v5(side,lead,dry):
    label='quickcombat'+('_left' if lead=='l' else '')+('_empty' if dry else '')
    return D@np.load(job/(side+'_v5.npz'))[label]
def view(leader,t):
    # QuickCombatPresentation::GetCameraMotion + QuickCombatImpactShake.h, before player scale.
    hand=sign(leader)
    u=smooth(0,CONTACT,t);v=smooth(CONTACT,.32,t);w=1-smooth(.32,.72*.80,t)
    a=u*(1-v);b=v*w
    L=a[:,None]*[1.2,-.5*hand,-.35]+b[:,None]*[.2,.35*hand,-.2]
    R=a[:,None]*[-.55,-1.1*hand,-.85*hand]+b[:,None]*[-.2,.55*hand,.4*hand]
    age=np.maximum(0,t-CONTACT)
    env=(t>=CONTACT)*(1-smooth(.18,.38,age))
    kick=np.exp(-9*age)*np.cos(44*age)*env
    rattle=np.exp(-16*age)*np.sin(90*age)*env
    L+=kick[:,None]*[-20,3,-4]+rattle[:,None]*[0,1.2,.8]
    R+=kick[:,None]*[-26,9,8]+rattle[:,None]*[3,-2,2]
    return L,R
def camera(length,pairs):
    L=np.zeros((length,3));R=np.zeros((length,3))
    for f,lead in pairs:
        a,b=view(lead,(np.arange(length)-f)/HZ);L+=a;R+=b
    L*=.45;R*=.45
    # Character's exponential translation return, sampled at the same rate for both panes.
    rate=np.exp(-18./HZ);L=lfilter([1-rate],[1,-rate],L,axis=0)
    pitch,yaw,roll=R.T
    return mat(Rot.from_euler('yxz',np.stack([roll,pitch,-yaw],1),degrees=True).as_matrix(),L[:,[1,0,2]])
def platform(w,side,source):
    """Keep V5 shoulder, elbow, wrist & grip-relative velocity; register the new grip in the first frame."""
    h=w.id('hand_'+side);pivot=source[0,w.wp]
    reg=w.contact(side,[h],w.grip)[0]
    base=inv(source[0,h])@pivot
    base[:3,3]-=base[:3,:3]@reg[:3,3]+base[:3,3]
    return source[:,h]@base
def idle_local(w,dry):
    a=w.local('idle_empty')[0] if dry else w.grip
    return a[w.gun]
def impulse(w,side,g):
    # Brief angular check around the wrist after the catch, with a smaller opposite return.
    # No translation is added to the striking wrist. The impulse has zero weight before capture.
    age=np.maximum(0,TIME-END)
    hand=w.contact(side,[w.id('hand_'+side)],w.grip)[0]
    centre=hand[:3,3]
    heavy=w.key=='D'
    pulse=np.exp(-(28 if heavy else 32)*age)*np.sin((58 if heavy else 70)*age)*(1-soft(.070,.119,age))
    strength=6.7 if heavy else 4.25
    settle=rot(-strength*pulse,sign(side)*strength*.52*pulse,-sign(side)*strength*.22*pulse)
    return g@mat(p=centre)@settle@mat(p=-centre)
def make_strike(w,side,raw,dry):
    g=impulse(w,side,platform(w,side,raw))
    b=np.tile(w.rest,(97,1,1,1))
    links=[i for i in w.sides[side] if i not in w.fingers[side]]
    b[:,links]=raw[:,links]
    digits=w.fingers[side]
    b[:,digits]=g[:,None]@w.contact(side,digits,w.grip)
    # Preserve the registered hand and transport a share of its local roll to each forearm helper.
    hand=w.id('hand_'+side);elbow=w.id('lowerarm_'+side)
    delta=b[:,hand,:3,:3]@raw[:,hand,:3,:3].transpose(0,2,1)
    along=unit(raw[:,hand,:3,3]-raw[:,elbow,:3,3])
    tw=(Rot.from_matrix(delta).as_rotvec()*along).sum(1)
    for n in links:
        if not w.names[n].startswith('lowerarm_twist'):continue
        station=norm(w.rest[n,:3,3]-w.rest[elbow,:3,3])/norm(w.rest[hand,:3,3]-w.rest[elbow,:3,3])
        b[:,n,:3,:3]=Rot.from_rotvec((tw*station)[:,None]*along).as_matrix()@b[:,n,:3,:3]
    center=close_chain(w,side,b,g,CLOCK,dry)
    yaw,tip=((9,10) if not dry else (8,10)) if w.key=='N' else ((18,14) if not dry else (20,15))
    axis=unit(np.array([1.,sign(side)*np.tan(np.radians(yaw)),sign(side)*np.tan(np.radians(tip))]))
    # Original V5 quintic easing on the full .435 .. .675 window. Keep R2's gun-specific contact plane.
    fraction=soft(START,END,TIME)
    orient=mat(Rot.from_rotvec(-2*np.pi*fraction[:,None]*axis).as_matrix())
    driven=g@mat(p=center)@orient@mat(p=-center)
    b[:,w.gun]=driven[:,None]@idle_local(w,dry)
    return b,g,dict(center=center.tolist(),axis=axis.tolist(),turn=(fraction*360).round(5).tolist())
def guard_pose(w,side,raw,active,dry):
    # R2 off-arm withdrawal and clearance envelope take priority on the non-striking side.
    s=sign(side);ref=platform(w,side,raw)[0]@D
    a=window(CLOCK,-2,6,17,40)*soft(0,4,CLOCK)
    reserve=window(CLOCK,16,27,37,48)
    goal=ref@pos(s*(6.8*a+2.3*reserve),-7.4*a-1.5*reserve,-12.6*a-3.5*reserve)@rot(-22*a-4*reserve,s*18*a,-s*11*a)
    act=active@D
    if side=='l':
        adj,goal=avoid(act.copy(),goal,np.ones(97),np.zeros(97))
    else:
        goal,adj=avoid(goal,act.copy(),np.zeros(97),np.ones(97))
    goal[:,:3,3]-=adj[:,:3,3]-act[:,:3,3]
    b=arms(w,side,goal)
    b[:,w.gun]=goal[:,None]@D@idle_local(w,dry)
    # Return to the authored neutral elbow pose after the guard action, no second wrist settle.
    lead_neutral=make_strike(w,side,v5(side,side,dry),dry)[0][0]
    helpers=[i for i in w.sides[side] if i not in w.fingers[side]]
    u=window(CLOCK,0,5,40,48)
    b[:,helpers]=mix(lead_neutral[helpers],b[:,helpers],u[:,None])
    return b
def action(guns,lead,dry):
    off=other(lead);models={s:weapon(k) for s,k in zip('rl',guns)}
    raw={s:v5(s,lead,dry) for s in 'rl'}
    armed,plane,details=make_strike(models[lead],lead,raw[lead],dry)
    guard=guard_pose(models[off],off,raw[off],plane,dry)
    return raw,{lead:armed,off:guard},details
def bake():
    info=[];clips=studio/'QuickCombat';clips.mkdir(exist_ok=True)
    for key,guns,dry,first in review_takes:
        start=list(zip(beats,[first,other(first)]));move=camera(duration,start)
        take=dict(name=key,guns=guns,empty=dry,end=duration,rate=HZ,events=[],tracks=[dict(eject=[],fire=[],tags=[],spins=[])for _ in 'rl'])
        panes=[dict(),dict()]
        for beat,lead in start:
            src,dst,spin=action(guns,lead,dry)
            take['events'].append([beat,lead,'strike'])
            role='rl'.index(lead);model=weapon(guns[role])
            spin.update(strike=beat,side=lead,model=model.key,dry=dry,duration=.8,contact=CONTACT)
            take['tracks'][role]['spins'].append(spin)
            stem=('N9' if model.key=='N' else 'DE50')+'_'+lead+('_empty' if dry else '')+'_quickcombat'
            np.savez_compressed(clips/(stem+'.npz'),r=dst['r'].astype('f'),l=dst['l'].astype('f'),right=weapon(guns[0]).names,left=weapon(guns[1]).names,view=move[beat:beat+97],contact=CONTACT,rate=HZ)
            for layer,arr in zip(panes,[src,dst]):
                for s in 'rl':
                    if s not in layer:layer[s]=np.repeat(arr[s][:1],duration,axis=0)
                    layer[s][beat:beat+97]=arr[s]
                    layer[s][beat+97:]=arr[s][-1]
        for view,layer in zip(['V5_',''],panes):
            folder=studio/(view+key);folder.mkdir(exist_ok=True)
            # UE viewmodels attach to the FPS camera. Let feedback move the environment once, never twice.
            np.save(folder/'Camera.npy',move@mat(cam0))
            for side,poses in layer.items():
                np.save(folder/(side+'.npy'),(move[:,None]@poses).astype('f'))
                np.savez(folder/(side+'_props.npz'),empty=np.full(duration,dry),lock=np.full(duration,float(dry)))
        take['labels']=[[0,'待机','READY']]+[[f,('右' if s=='r' else '左')+'手横挥 · 转枪','WHIP'] for f,s in start]
        info.append(take)
    (studio/'Timeline.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
    print('Baked',len(info),'pairs at',HZ,'Hz.')
if __name__=='__main__':bake()
