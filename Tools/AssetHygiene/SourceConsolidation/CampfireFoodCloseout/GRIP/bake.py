"""Compile current UE consumable profiles to portable grip and food channels."""
from pathlib import Path
from scipy.spatial.transform import Rotation as Q
import numpy as np
import json

load=lambda rel:json.loads(Path(rel).read_bytes())
motion=load('Content/ColdSteelData/potion_use_motion.json')
recipes=load('Content/ColdSteelData/campfire-recipes.json')['recipes']
root=Path('Frames')
root.mkdir()
def ease(t):
    t=np.clip(t,0.,1.)
    return t*t*t*(t*(t*6-15)+10)
def smooth(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)
def rot(e):
    return Q.from_euler('ZYX',[e[1],-e[0],-e[2]],degrees=True)
def evaluate(times,points,rotations,grid,monotone):
    # FPotionUseMotion::GripAt uses zero tangents at stationary neighbors.
    slopes=np.zeros_like(points)
    for j in range(1,len(points)-1):
        a,b=points[j]-points[j-1],points[j+1]-points[j]
        if np.max(abs(a))<=.01 or np.max(abs(b))<=.01:continue
        prev,nxt=times[j]-times[j-1],times[j+1]-times[j]
        if monotone:
            left,right=a/prev,b/nxt
            mean=(left*nxt+right*prev)/(prev+nxt)
            slopes[j]=np.where(left*right>0,np.sign(left)*np.minimum(np.minimum(2*abs(left),2*abs(right)),abs(mean)),0)
        else:slopes[j]=(a+b)/(prev+nxt)
    k=np.clip(np.searchsorted(times,grid,side='left')-1,0,len(points)-2)
    step=times[k+1]-times[k]
    t=np.clip((grid-times[k])/step,0.,1.)
    u=t[:,None];h=step[:,None]
    position=points[k]*(2*u**3-3*u**2+1)+slopes[k]*h*(u**3-2*u**2+u)+points[k+1]*(3*u**2-2*u**3)+slopes[k+1]*h*(u**3-u**2)
    swing=(rotations[k+1]*rotations[k].inv()).as_rotvec()
    return position,Q.from_rotvec(ease(t)[:,None]*swing)*rotations[k]

def compile_food(r):
    ident=r['output']['item']
    profile=r['presentation']['motionProfile']
    m=motion[profile]
    if not (r['enabled'] and profile==ident and not m['opens_container']):raise ValueError(profile)
    keys=m['keys']
    t=m['times']
    grip=np.array(m['grip_in_object'])
    tip=np.array(m['bite_in_object'])
    off=rot(m['object_rotation'])
    delta=off.apply(tip-grip)
    times=np.array([k['time']for k in keys])
    pts=np.array([k['grip']for k in keys],dtype='float64')
    rs=Q.concatenate([rot(x['rotation']) for x in keys])
    if times[0]!=0 or times[-1]!=t['duration'] or not np.all(np.diff(times)>0):raise ValueError(times)
    grid=np.unique(np.round(np.r_[np.arange(int(round(t['duration']*60))+1)/60,times,list(t.values())],9))
    contact=int(np.argmin(abs(grid-t['contact'])))
    release=int(np.argmin(abs(grid-t['release'])))
    raw,r0=evaluate(times,pts,rs,grid,False)
    bites=raw+r0.apply(delta)
    # Only the first-person prepared copy corrects post-bite forward travel.
    returns=bool(bites[release,0]>bites[contact,0]+1.)
    p=pts+rs.apply(delta)
    if returns:
        after=times>t['contact']
        p[after,0]=bites[contact,0]
        p[after,2]=np.minimum(p[after,2],bites[contact,2])
        rr=rs.as_quat()
        rr[after]=r0[contact].as_quat()
        rs=Q.from_quat(rr)
    bite,q=evaluate(times,p,rs,grid,True)
    hold=bite-q.apply(delta)
    food=q*off
    pos=hold-food.apply(grip)
    closure=ease((grid-t['grab']*.42)/(t['grab']*.58))*(1-ease((grid-t['release'])/.08))
    layer=ease(grid/t['grab'])*(1-ease((grid-t['recover'])/(t['duration']-t['recover'])))
    rel=bites-bites[contact]
    body=np.stack([-rel[:,1],rel[:,0],rel[:,2]],axis=1)
    blend=smooth((grid-t['grab'])/(t['drink_start']-t['grab']))*(1.-smooth((grid-t['drink_end'])/(t['release']-t['drink_end'])))
    support=m.get('two_handed',False)
    if support:
        # Only a single-hand consumable has CookedFoodTrajectory in the body component.
        # The native two-hand track uses the clip marker window, never the food translation.
        phase=grid/t['duration']
        enter=t['contact']/t['duration']
        leave=t['drink_end']/t['duration']
        blend=smooth((phase-enter+.06)/.06)*(1.-smooth((phase-leave)/.08))
        body=np.zeros_like(body)
    values=dict(seconds=grid,food_cm=pos,food_xyzw=food.as_quat(),bite_cm=bite,
                grip_cm=hold,closure=closure,arm_layer=layer,body_bite_offset_cm=body,
                body_bite_blend=blend,native_clip_seconds=grid/t['duration']*(6.0 if support else 2.4))
    info={}
    for side,sign in [('left',1),('right',-1)]:
        if side=='right' and not support:continue
        suffix='right_'if side=='right' else ''
        contact_food=np.array(m[suffix+'grip_in_object'])
        palm=q*Q.from_euler('x',-90.*sign,degrees=True)*rot(m.get(suffix+'palm_rotation',[0,0,0]))
        local=np.array(m[suffix+'grip_in_palm'])
        target=pos+food.apply(contact_food)
        palm_at=target-palm.apply(local)
        values[side+'_palm_cm']=palm_at
        values[side+'_palm_xyzw']=palm.as_quat()
        digits=m[suffix+'digits']
        info[side]=dict(point=contact_food.tolist(),palmOffset=local.tolist(),fingerMode={})
        for name,digit in digits.items():
            if digit.get('key_rotations'):raise ValueError('New keyed finger revision')
            if digit.get('local_rotations'):
                v=Q.from_quat(digit['local_rotations']).as_rotvec()
                values[side+'_'+name+'_local_xyzw']=Q.from_rotvec((closure[:,None,None]*v).reshape(-1,3)).as_quat().reshape(len(grid),3,4)
                info[side]['fingerMode'][name]='native local delta'
            else:
                base=np.array([8.,12.,16.])
                flex=base+closure[:,None]*(np.array(digit['flex'])-base)
                spread=np.broadcast_to(np.array(digit['spread'])*sign,flex.shape)
                values[side+'_'+name+'_spread_flex_deg']=np.stack([spread,flex],axis=-1)
                info[side]['fingerMode'][name]='preserve roll' if digit.get('preserve_native_roll') else 'palm basis'
    with (root/(ident+'.npz')).open('xb') as f:np.savez_compressed(f,**values)
    return dict(item=ident,profile=profile,cooked=r['presentation']['cookedMesh'],postBiteCorrection=returns,
        bodyContact='native_dual_arm' if support else 'relative_bite',
        sampleCount=len(grid),contact=contact,release=release,mounts=info,
        native='Consume.EatLargeLamb' if support else 'Consume.EatBread')
with (root/'index.json').open('x',encoding='utf-8') as f:
    json.dump([compile_food(r)for r in recipes],f,ensure_ascii=False,indent=2)
