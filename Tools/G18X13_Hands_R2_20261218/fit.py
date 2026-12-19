"""X13 local finger solver. Source X maps to opposing V9 X axes. Units are cm."""
from data import *
def soft_rot(v,sigma=1.35):
    if len(v)<3:return v
    q=R.from_matrix(v).as_quat()
    q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(-1)<0,-1.,1.))[:,None]
    return R.from_quat(blur(q,sigma,axis=0,mode='nearest')).as_matrix()
def rz(v):return R.from_rotvec(np.asarray(v)[...,None]*[0.,0.,1.],degrees=True).as_matrix()
def rx(v):return R.from_rotvec(np.asarray(v)[...,None]*[1.,0.,0.],degrees=True).as_matrix()
def orient(r,v,t):return between(mv(r,v),t)@r
def chain(p,j,q):
    r=p[:,J[j]]
    p[:,j]=r@mat(q,pos(bind[j]))
def pole_reach(p,s,wrist,hand_axis=None):
    ids=[I(q+'_'+s) for q in ('clavicle','upperarm','lowerarm','hand')]
    cl,up,lo,h=ids
    start=pos(p[:,up]);elbow=pos(p[:,lo])
    a=norm(pos(bind[lo]));d=norm(pos(bind[h]));ray=unit(wrist-start)
    span=np.clip(norm(wrist-start),abs(a-d)+.1,a+d-.12)
    start=wrist-ray*span[:,None]
    pole=elbow-start
    pole=unit(pole-ray*(pole*ray).sum(1)[:,None])
    along=(a*a-d*d+span*span)/(2*span)
    mid=start+along[:,None]*ray+np.sqrt(np.maximum(0.,a*a-along*along))[:,None]*pole
    if hand_axis is not None:
        # Keep the same hand path and absorb excess wrist deviation at the elbow.
        fore=unit(wrist-mid)
        deviation=np.degrees(np.arccos((fore*hand_axis).sum(1).clip(-1,1)))
        gain=blur(smooth(17,48,deviation)*.50,2.6,axis=0)
        better=unit(fore+(hand_axis-fore)*gain[:,None])
        adjusted=wrist-better*d
        start=adjusted+unit(start-adjusted)*a
        mid=adjusted
    p[:,cl,:3,3]=start-mv(rot(p[:,cl]),pos(bind[up]))
    for name,i,j,x,y in [('upperarm',up,lo,start,mid),('lowerarm',lo,h,mid,wrist)]:
        r=rot(p[:,i]);u=orient(r,pos(bind[j]),y-x)
        shift=u@r.swapaxes(1,2)
        p[:,i]=mat(u,x)
        for k in ('01','02'):
            t=I(name+'_twist_'+k+'_'+s)
            frac=norm(pos(rest[t])-pos(rest[i]))/norm(pos(bind[j]))
            p[:,t]=mat(shift@rot(p[:,t]),x+frac*(y-x))
def pose_fit(p,b,s):
    def idx(n):return I(n+'_'+s)
    def bone(i):return b[:,idsrc[lookup(ns[i])]]
    sig=1 if s=='l' else -1
    ax=np.diag([sig,sig,1])
    h=idx('hand')
    def src(q):return bone(idx(q))
    # Estimate V9 palm orientation with the five metacarpal bases and wrist.
    gh=[idx(k+'_01') for k in ['index','middle','ring','pinky','thumb']]+[h]
    a=pos(inv(orig[h])@orig[gh])
    target=np.stack([pos(bone(i)) for i in gh],axis=1)
    weights=np.array([1.1,1.1,1.,.98,.4,1.7]);weights/=weights.sum()
    ca=weights@a;cb=weights@target
    u,_,vt=np.linalg.svd(((target-cb[:,None])*weights[None,:,None]).transpose(0,2,1)@(a-ca))
    u[:,:,2]*=np.sign(np.linalg.det(u@vt))[:,None]
    wr=u@vt
    wp0=cb-mv(wr,ca)
    hand=mat(wr,wp0)
    localw=inv(p[:,wp])@hand
    if s=='r':
        localw[:,:3,3]+=np.array([.03,-.98,.07])
        # Keep the palm seated through the release-press cycle.
        localw[:,:3,3]=pos(localw)*.68+np.array([-1.42,9.87,-6.39])*.32
    else:
        localw[:,:3,3]+=np.array([.08,0,.02])
    # Filter only wrist-to-source residuals. Native acceleration and gun timing are untouched.
    sh=bone(h)
    wristfix=inv(sh)@p[:,wp]@localw
    hand=sh@mat(soft_rot(rot(wristfix)),blur(pos(wristfix),1.2,axis=0))
    if s=='l':
        # Space for the bare V9 support fingers as the two palms meet.
        diff=norm(pos(inv(p[:,wp])@sh)-pos(inv(G0)@src0[idsrc[lookup(ns[h])]]))
        gripweight=blur(1-smooth(.65,4.9,diff),1.8,axis=0)
        hand[:,:3,3]+=mv(rot(p[:,wp]),np.array([.22,-.49,-.11]))*gripweight[:,None]
    pole_reach(p,s,pos(hand),rot(hand)[:,:,0]*sig)
    # V9 wrist correction: transport the hand's axial twist to the two twist bones.
    fore=rot(p[:,idx('lowerarm')])
    neutral_axis=rot(hand)@rot(bind[h]).T
    parallel=between(neutral_axis[:,:,0],fore[:,:,0])@neutral_axis
    twist=fore.swapaxes(1,2)@parallel
    angle=np.unwrap(np.arctan2(twist[:,2,1],twist[:,1,1]))
    for k,share in [('01',1.),('02',.5)]:
        j=idx('lowerarm_twist_'+k)
        p[:,j,:3,:3]=fore@rx(np.degrees(angle)*share)@rot(bind[j])
    p[:,h]=hand
    p[:,idx('ik_hand')]=hand
    for d in ['index','middle','ring','pinky','thumb']:
        ids=[idx(d+'_0'+str(i))for i in (1,2,3)]
        a1,a2,a3=ids;pa=J[a1]
        if d!='thumb':
            chain(p,pa,rot(old[pa]))
        srcq=[rot(bone(i))@ax for i in ids]
        ref1=rot(p[:,pa])
        if d=='thumb':
            # Thumb opposition is owned by the base. Keep its two smaller joints aligned.
            base=srcq[0]@rx(-50 if s=='l' else -36)
            q0=rot(bind[a1]);err=R.from_matrix(q0.T@ref1.swapaxes(1,2)@base).as_rotvec(degrees=True)
            err=blur(err,1.,axis=0)
            q=q0@R.from_rotvec(err.clip([-44,-54,-60],[42,48,61]),degrees=True).as_matrix()
            chain(p,a1,q)
            for i,j in enumerate([a2,a3],1):
                parent=rot(p[:,J[j]]);q0=rot(bind[j])
                q=orient(parent@q0,np.array([sig,0.,0.]),srcq[i][:,:,0]*sig)
                delta=R.from_matrix(q0.T@parent.swapaxes(1,2)@q).as_rotvec(degrees=True)
                lim=np.array([5,28,38]) if i==1 else np.array([3,18,50])
                delta=blur(delta,1.15,axis=0).clip(-lim,lim)
                delta[:,2]=np.maximum(-22,delta[:,2])
                chain(p,j,q0@R.from_rotvec(delta,degrees=True).as_matrix())
            if s=='r':
                # Bring the ball of the thumb onto the receiver while keeping the source lift.
                gi=inv(p[:,wp])
                middle=pos(gi@p[:,a2]);rootpt=pos(gi@p[:,a1]);delta=middle-rootpt
                pad=pos(gi@p[:,a3])+rot(gi@p[:,a3])[:,:,0]*-1.58
                padshift=np.clip(2.49-pad[:,0],-.20,1.18)
                align=delta+np.array([.04,-.38,-.07])
                align[:,0]+=padshift*.46
                angle=between(delta,align)
                step=rot(p[:,wp])@angle@rot(gi)
                shift=mat(step,pos(p[:,a1])-mv(step,pos(p[:,a1])))
                p[:,ids]=shift[:,None]@p[:,ids]
                prox=pos(gi@p[:,a2]);tip0=pos(gi@p[:,a3])-rot(gi@p[:,a3])[:,:,0]*1.58
                obj=tip0.copy();obj[:,0]=np.maximum(2.34,obj[:,0])
                step=rot(p[:,wp])@between(tip0-prox,obj-prox)@rot(gi)
                shift=mat(step,pos(p[:,a2])-mv(step,pos(p[:,a2])))
                p[:,[a2,a3]]=shift[:,None]@p[:,[a2,a3]]
            continue
        # Transfer the proximal swing and bend plane, never the source's axial roll at PIP/DIP.
        q0=rot(bind[a1]);loc=ref1.swapaxes(1,2)@srcq[0]
        drift=R.from_matrix(q0.T@loc).as_rotvec(degrees=True)
        drift=blur(drift,1.13,axis=0).clip([-26,-31,-48],[26,31,69])
        r0=q0@R.from_rotvec(drift,degrees=True).as_matrix()
        angles=[]
        for i in [1,2]:
            r=srcq[i-1].swapaxes(1,2)@srcq[i]
            angles.append(blur(np.degrees(np.arctan2(r[:,1,0],r[:,0,0])),1.18))
        pip,dip=angles
        bend=pip.clip(1.,99.)
        tip=dip.clip(0.,73.)
        tip=(.76*tip+.24*(.6*bend)).clip(0,70.)
        if s=='r' and d in ['middle','ring','pinky']:
            # Contact-constrained two-link solve in the G18 frame. Preserve the source
            # release by following a fraction of the departing joint, not its impossible reach.
            gi=inv(p[:,wp]);parent=gi@p[:,pa]
            kn=pos(parent)+mv(rot(parent),pos(bind[a1]))
            native1=pos(gi@bone(a2))
            native2=pos(gi@bone(a3))
            goal=np.array({'middle':[2.08,-.26,-4.20], 'ring':[2.14,.53,-6.13],'pinky':[2.13,1.38,-7.90]}[d])
            weight=smooth(.5,3.,-native1[:,0])
            target=goal+(native2-goal)*(.06+.09*weight)[:,None]
            a=norm(pos(bind[a2]));l=norm(pos(bind[a3]))
            vec=target-kn;length=norm(vec).clip(abs(a-l)+.06,a+l-.1)
            direction=unit(vec);pole=np.repeat([[0.,-1.,-.06]],len(p),axis=0)
            pole=unit(pole-direction*(direction*pole).sum(1)[:,None])
            along=(a*a-l*l+length*length)/(2*length)
            via=kn+direction*along[:,None]+pole*np.sqrt(np.maximum(0,a*a-along**2))[:,None]
            axis=unit(via-kn);after=unit(target-via)
            z=unit(np.cross(axis,after))
            r=np.stack([-axis,np.cross(z,-axis),z],axis=-1)
            r0=soft_rot(rot(parent).swapaxes(1,2)@r,1.55)
            bend=blur(np.degrees(np.arccos((axis*after).sum(1).clip(-1,1))),1.4)
            tip=blur((np.degrees(np.arctan2(after[:,0],after[:,1]))-9.+.19*(tip-36)).clip(16.,65.),1.25)
        if s=='r' and d=='index':
            # The anatomical right side of the receiver is negative X in this frame.
            pa0=inv(p[:,wp])@p[:,pa]
            kn=pos(pa0)+mv(rot(pa0),pos(bind[a1]))
            second=kn+mv(rot(pa0)@r0,pos(bind[a2]))
            dip_ref=pos(inv(p[:,wp])@bone(a3))
            release=smooth(1.18,2.22,-dip_ref[:,0])
            contact=second.copy()
            contact[:,0]=second[:,0]*(1-release)+(-3.04+.05*dip_ref[:,0])*release
            r0=rot(pa0).swapaxes(1,2)@orient(rot(pa0)@r0,pos(bind[a2]),contact-kn)
            bend=bend*(1-release)+release*(14.+.02*bend)
            tip=tip*(1-release)+release*(4.+.05*tip)
        chain(p,a1,r0)
        chain(p,a2,rz(bend))
        if s=='l':
            tip=np.minimum(tip,.70*bend+9.)
        chain(p,a3,rz(tip))
def pressure(p,sc,key):
    # Use the G18 contact volume on each moving prop. Only guide the digits already
    # opposed to a magazine. Do not pull free fingertips toward the prop on release.
    if not ('reload' in key or 'inspect' in key) or 'drum' in key:return
    props=np.stack([p[:,mag],p[:,-1]],axis=1)
    palm=pos(p[:,I('hand_l')])
    active=sc[:,[mag,-1]]>.5
    gi=grip[mag]@inv(props)
    def gap(pt):
        x=pos(gi)+mv(rot(gi),pt[:,None,:])
        z=x[:,:,2]
        # Front/rear taper follows the projected G18 magazine in the seated frame.
        y=x[:,:,1]+.321*z-1.15
        ux=np.clip(x[:,:,0],-.94,.94)
        uy=np.clip(y,-1.56,1.56)
        uz=np.clip(z,-11.45,1.85)
        inner=np.stack([ux,uy-.321*uz+1.15,uz],axis=2)
        r=mv(rot(gi).swapaxes(2,3),x-inner)
        dist=norm(r);d=np.where(active,dist,200.)
        i=np.argmin(d,axis=1);idx=np.arange(len(p))
        return d[idx,i],r[idx,i],i
    for name in ['thumb','index','middle','ring','pinky']:
        a,m,h=[I(name+'_0'+str(i)+'_l')for i in [1,2,3]]
        pad=pos(p[:,h])+p[:,h,:3,0]*(1.3 if name=='thumb' else .99)
        center=pos(p[:,m])*.35+pos(p[:,h])*.65
        d0,v0,i0=gap(pad);d1,v1,i1=gap(center)
        k=d1<d0
        pt=np.where(k[:,None],center,pad)
        contact=np.minimum(d0,d1)
        shift=np.where(k[:,None],v1,v0)
        rad={'thumb':.94,'index':.78,'middle':.77,'ring':.72,'pinky':.66}[name]
        amount=(rad-contact).clip(-1.18,.49)*(1-smooth(1.78,3.3,contact))
        amount*=(1-smooth(11.,15.,norm(pt-palm)))
        if name in ['middle','ring','pinky']:amount*=.75
        delta=blur(unit(shift)*amount[:,None],1.42,axis=0)
        axis=pt-pos(p[:,a])
        A=between(axis,axis+delta);world=mat(A,pos(p[:,a])-mv(A,pos(p[:,a])))
        p[:,[a,m,h]]=world[:,None]@p[:,[a,m,h]]
def solve_key(key):
    p,sc=load_pose(work/'Single'/(key+'.npz'))
    x=native_track(key,len(p));b,g=project(x)
    for s in 'rl':pose_fit(p,b,s)
    pressure(p,sc,key)
    # Damp fast finger-release keys in parent space, never damp the pistol/props.
    source=rel(p)
    for s in 'rl':
        for j in arms[s]:
            if ns[j].startswith(digits):
                r=rot(source[:,j]);k=soft_rot(r,1.28 if s=='l' else .84)
                if len(k)>5:
                    k[0]=r[0];k[-1]=r[-1]
                chain(p,j,k)
    return p,sc
def output(folder,key):
    p,sc=solve_key(key)
    (job/folder).mkdir(exist_ok=True)
    np.savez(job/folder/(key+'.npz'),p=p,sc=sc)
    d=joint_stats(p)
    print(key,'step',[(n,round(float(z.max()),1),int(z.argmax()))for n,z in sorted([(n,v[1])for n,v in d.items()],key=lambda x:-x[1].max())[:4]],flush=True)
if __name__=='__main__':
    for k in sys.argv[2:]:output(sys.argv[1],k)
