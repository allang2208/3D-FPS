"""V9 recovery flourish. Swing on the original 0.80 s clock and isolate spin from the arm layer."""
from motion import *
base5=project/'SourceAssets/DualPistolQuickCombat20260920/SpinRecoveryV5'
timing=json.loads((base5/'M1911-authoring.json').read_text(encoding='utf8'))
def soft(a,b,t):
    x=np.clip((t-a)/(b-a),0.,1.);return x*x*x*(10.+x*(-15.+6*x))
def phase(gun,frames):
    # Same release>follow>settle as V5. Begin the heavier recovery a fraction earlier.
    u=np.clip((frames/60-(.413 if gun=='N' else .404))/(.672-(.413 if gun=='N' else .404)),0,1)
    return .64*soft(0,1,u)+.36*smooth(0,1,u)
def finger_chain(w,k,side):
    return [w.id(k+'_%02d_'%i+side) for i in (1,2,3)]
def desired_hook(w,side,start):
    s=sign(side)
    digit=finger_chain(w,'index',side)
    a=start[digit];mcp=a[0,:3,3];links=norm(np.diff(a[:,:3,3],axis=0))
    # Keep the distal pad centred within the actual guard, using the per-model resting joint geometry.
    point=np.array([-.16*s,-3.32,-1.41]) if w.key=='N' else np.array([-.37*s,-3.10,-.55])
    dip=np.array([-1.45*s,-2.78,-1.48]) if w.key=='N' else np.array([-1.85*s,-2.04,-.56])
    v=unit(dip-mcp);distance=min(norm(dip-mcp),links.sum()-.04)
    dip=mcp+v*distance
    guide=np.array([-s,0.,-.04]);guide=unit(guide-v*guide.dot(v))
    along=(links[0]**2-links[1]**2+distance**2)/(2*distance)
    pip=mcp+v*along+guide*np.sqrt(max(0.,links[0]**2-along**2))
    points=np.vstack([mcp,pip,dip,point])
    # Rotate the actual skin axes rather than replacing the nail roll with a world basis.
    old=np.vstack([np.diff(a[:,:3,3],axis=0),[s*1.6,.34,-.41] if w.key=='N' else [s*.32,-2.06,.55]])
    goal=mat((aim(old,np.diff(points,axis=0))@a)[:,:3,:3],points[:3])
    return goal,point
def spread(w,side,neutral,finger):
    # Keep the volar arc from the V9 palm. Open along coherent rays: middle first, ring and little finger progressively curled.
    J=finger_chain(w,finger,side);s=sign(side);a=neutral[J]
    dirs={'middle':[[-.095,-1.,-.22],[.39,-1.,-.23],[.83,-.58,-.13]],
          'ring':[[-.16,-1.,-.15],[.57,-1.,-.18],[.9,-.40,-.1]],
          'pinky':[[-.21,-1.,-.13],[.68,-1.,-.15],[.97,-.24,-.04]],
          'thumb':[[.91,-.35,.53],[.54,-.89,.16],[.03,-.96,-.13]]}
    target=unit(np.asarray(dirs[finger])*[s,1,1])
    distal={'middle':[.82,1.8,.3],'ring':[.9,1.6,-.3],'pinky':[1.2,1.28,-.25],'thumb':[.19,-1.55,-.2]}[finger]
    orig=np.vstack([np.diff(a[:,:3,3],axis=0),np.array(distal)*[s,1,1]])
    # Move the terminal hinge in the same plane as the preceding two segments.
    offset=I;out=[]
    for j in range(3):
        offset=aim(offset[:3,:3]@orig[j],target[j])@offset
        out.append(offset[:3,:3]@a[j,:3,:3])
    return mat(np.array(out),a[:,:3,3])
def close_chain(w,side,p,R,frames,dry):
    s=sign(side);before=inv(R[:,None])@p
    neutral=before[0].copy()
    digit=finger_chain(w,'index',side)
    aligned,point=desired_hook(w,side,neutral)
    # Start loosening after contact; thumb catches the back first, then long fingers and pinky.
    for finger,delay,catch,stop in [('index',18,41.2,47.5),('middle',21.8,39.45,43.2),('ring',22.3,39.9,43.6),('pinky',22.75,40.3,44.25),('thumb',21.8,38.25,41.5)]:
        ids=finger_chain(w,finger,side)
        u=soft(delay,24.65 if finger=='index' else 26.55,frames)*(1-soft(catch,stop,frames))
        if finger!='index':opened=spread(w,side,neutral,finger)
        for i,j in enumerate(ids):
            parent=w.parents[j];old=inv(neutral[parent])@neutral[j]
            if finger=='index':target=inv(neutral[parent] if not i else aligned[i-1])@aligned[i]
            else:
                target=inv(neutral[parent] if not i else opened[i-1])@opened[i]
            target[:3,3]=old[:3,3]
            before[:,j]=before[:,parent]@mix(old,target,u)
            p[:,j]=R@before[:,j]
    return point
def spin_layer(w,side,p,event,start,stop,dry):
    frames=np.arange(start,stop)-event
    seg=p[start:stop].copy()
    R=seg[:,w.wp].copy();s=sign(side)
    point=close_chain(w,side,seg,R,frames,dry)
    # Derived from projected V9 sweep, not the source pistol's accessory offsets.
    cant,tip=((9,10) if not dry else (8,10)) if w.key=='N' else ((18,14) if not dry else (20,15))
    axis=unit(np.array([1.,s*np.tan(np.radians(cant)),s*np.tan(np.radians(tip))]))
    u=phase(w.key,frames)
    turn=mat(Rot.from_rotvec(-2*np.pi*u[:,None]*axis).as_matrix())
    active=(u>0)&(u<1)
    spin=R@mat(p=point)@turn@mat(p=-point)@inv(R)
    # All loaded components, including the magazine, follow one rigid rotation about the curled index pad.
    seg[np.ix_(active,w.gun)]=spin[active,None]@seg[np.ix_(active,w.gun)]
    p[start:stop]=seg
    return dict(strike=event,side=side,model=w.key,dry=bool(dry),center=point.tolist(),axis=axis.tolist(),degrees=360,contact=timing['contact'],duration=timing['duration'],sample=frames.tolist(),turn=(360*u).round(4).tolist())
def apply_spin(w,side,p,c,flag):
    result=[]
    for event,_,k in events(c,side,['strike']):
        start=event+16;stop=min(event+49,len(p))
        result.append(spin_layer(w,side,p,event,start,stop,flag[event]>.5))
    return result
