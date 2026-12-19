from spin import *
def arms(w,side,grip):
    """Fixed-length IK with a continuous elbow plane and forearm twist distributed from wrist to elbow."""
    count=len(grip);p=np.tile(w.rest,(count,1,1,1));ids=w.fingers[side];s=sign(side)
    p[:,ids]=grip[:,None]@D@w.contact(side,ids,w.grip)
    n=lambda k:w.id(k+'_'+side)
    h=n('hand');a=n('upperarm');b=n('lowerarm')
    source=D@donor(side,'idle')[0];end=p[:,h,:3,3]
    A=norm(w.rest[b,:3,3]-w.rest[a,:3,3]);B=norm(w.rest[h,:3,3]-w.rest[b,:3,3])
    start=np.broadcast_to(np.array([s*19.8,-12.55,-10.7]),end.shape).copy()
    line=unit(end-start)
    start+=line*np.maximum(0,norm(end-start)-A-B+1.4)[:,None]
    span=norm(end-start)
    mid=(A*A-B*B+span*span)/(2*span)
    # When the gun returns below the waist, allow the elbow to travel outboard behind the wrist.
    pole=np.tile([s*.34,-.35,-1.],(count,1))
    pole[:,0]+=s*.28*smooth(-16,-38,end[:,2])
    preferred=unit((p[:,h]@inv(source[h])@source[b])[:,:3,3]-end)
    pole=unit(pole)*.58+preferred*.92
    perp=unit(pole-line*(pole*line).sum(1)[:,None])
    elbow=start+line*mid[:,None]+perp*np.sqrt(np.maximum(.01,A*A-mid*mid))[:,None]
    def carry(j,y,z):
        offset=aim(source[y,:3,3]-source[j,:3,3],z)
        return offset[:,:3,:3]@source[j,:3,:3]
    upper=carry(a,b,elbow-start)
    lower=carry(b,h,end-elbow)
    arm_axis=unit(end-elbow)
    desired=p[:,h,:3,:3]@source[h,:3,:3].T@source[b,:3,:3]
    delta=desired@lower.transpose(0,2,1)
    twist=np.sum(Rot.from_matrix(delta).as_rotvec()*arm_axis,1)
    twist=np.clip(gaussian_filter1d(twist,1.2),-1.35,1.35)
    roll=lambda u:Rot.from_rotvec((twist*u)[:,None]*arm_axis).as_matrix()
    p[:,a]=mat(upper,start);p[:,b]=mat(roll(.22)@lower,elbow)
    for joint in w.sides[side]:
        if 'twist' in w.names[joint]:
            upperbone=w.names[joint].startswith('upper')
            parent=a if upperbone else b
            p[:,joint]=p[:,parent]@inv(source[parent])@source[joint]
            if not upperbone:
                fraction=norm(source[joint,:3,3]-source[b,:3,3])/B
                p[:,joint,:3,:3]=roll(.76*fraction)@p[:,joint,:3,:3]
    return p
def cyclic(i):return np.maximum(0,np.minimum(1,i))
def solve_track(w,side,g,c,t):
    r=g@D
    p=arms(w,side,g)
    s=sign(side);j=w.id
    moving=[i for i in w.gun if w.names[i] in ['WPN_Slide','WPN_SlideRelease','WPN_Barrel','WPN_Hammer','WPN_Trigger','WPN_Safety','WPN_RearSight','WPN_FrontSight','WPN_SOCKET_Muzzle','WPN_SOCKET_Eject','WPN_bolt','WPN_MagRelease']]
    idx=[j('index_0'+str(i)+'_'+side) for i in (1,2,3)]
    mech=np.tile(w.grip[moving],(len(t),1,1,1))
    base=w.grip[moving];lock=w.local('idle_empty')[0,moving]
    flag=np.zeros(len(t));empty=np.zeros(len(t),bool)
    mag=j('WPN_SOCKET_Magazine');change=np.tile(I,(len(t),1,1));audio=[]
    firetimes=[];shells=[];drops=[];entries=[];tags=[]
    for f,h,k,*dur in events(c,side,('equip','draw_empty','holster','last','fire','reload','reload_empty','strike','inspect')):
        x=t-f
        if k in ('equip','draw_empty','holster'):
            if k=='draw_empty':mech[:]=lock;empty[:]=True;flag[:]=1
            if k=='holster':audio.append((f+8,'MagOut',.32))
            elif w.key=='N':
                audio.extend([(f,'EquipEmpty0' if k=='draw_empty' else 'Equip0',.97),(f+19,'Equip1',.65)])
            else:audio.extend([(f,'Equip0',.78),(f+11,'Equip1',.8),(f+20,'Equip2',.8)])
        if k in ('last','fire'):
            last=k=='last';label='fire_last' if last else 'fire'
            shot=w.local(label);n=len(shot)
            if last:mech[x>=0]=lock;flag[x>=0]=1;empty[x>=0]=True
            active=(x>=0)&(x<n)
            frames=x[active].astype(int)
            mech[active]=mix(shot[frames][:,moving],lock if last else base,smooth(n-4,n-1,frames)[:,None])
            # Recover the index flexion relative to the palm. Ignore the two-hand wrist placement.
            selected=(x>=-3)&(x<n)
            u=x[selected]
            finger=w.contact(side,idx,shot)
            wrist=w.contact(side,[j('hand_'+side)],shot)
            offsets=inv(wrist)@finger
            target=p[selected,j('hand_'+side),None]@offsets[np.clip(u.astype(int),0,n-1)]
            gain=.82*window(u,-3,1,n*.42,n-1)
            p[np.ix_(selected,idx)]=mix(p[np.ix_(selected,idx)],target,gain[:,None])
            firetimes.append(int(f));shells.append(f+(2 if w.key=='N' else 3))
            audio.append((f-1,'FireLast' if last else 'Fire',1.))
        if k in ('reload','reload_empty'):
            dry=k=='reload_empty';length=reload_len(w.key,dry)
            q=source(x,length,dry)
            crossing=lambda v:float(np.interp(v,q,t))
            out,seat,ready=crossing(19.002),crossing(63),crossing(96 if dry else 64)
            tags.append([k,f,out,seat,ready,f+length])
            for frame,alias in ((out,'MagOut'),(seat,'MagInsert'),(crossing(64),'MagSeat')):
                audio.append((frame,alias,.84))
            if dry:
                audio.extend([(crossing(90),'ChargePull',.79),(ready,'ChargeRelease',1.)])
                mech[x>=0]=mix(lock,base,smooth(94.2,97.8,q[x>=0])[:,None])
                flag[x>=0]=1-smooth(94.2,97.8,q[x>=0])
            empty[t>=seat]=False
            # The two magazines are separate props. Follow the authored opening and the well axis, then detach.
            v=donor(side,k);local=inv(v[:,w.wp])@v[:,mag]
            local=local@inv(local[0])
            load=at(local,q)
            active=(x>=0)&(x<=length)
            lift=window(q,38,48,55,63)
            load[:,0,3]*=.5
            load[:,1,3]*=1 if w.key=='N' else 1.05
            load[:,2,3]*=1 if w.key=='N' else 1.1
            # Hide the incoming shell below the image until it is captured by the grip channel.
            for i in range(3):load[:,i,3]*=1-smooth(55,63,q)
            entry=pos(0,4.8,-19.5)
            load=mix(entry,load,smooth(40,51,q))
            load=mix(load,I,smooth(56,63,q))
            load=mix(I,load,smooth(18.6,19.1,q))
            change[active]=load[active]
            release_time=out
            tr=at(r,np.array([release_time]))[0]@w.rest[mag]
            origin=tr[:3,3].copy()
            d=np.maximum(0,(t-release_time)/60.)
            # Source port deflection and downward exit, then unconstrained gravity about the center of the detached prop.
            exitv=tr[:3,:3]@np.array([0,36.,-165.])
            velocity=exitv+np.array([-s*14,27,-16])
            free=origin+velocity*d[:,None]+np.stack([0*d,0*d,-490.5*d*d],1)
            theta=np.maximum(0,d-.064)
            released=mat(tr[:3,:3],free)@rot(theta*245,theta*340*s,theta*95)
            drops.append((released,(t>=release_time)&(d<.47),bool(dry)))
            change[(t>=release_time)&(q<40)]=pos(0,4.8,-50)
            change[(q>=40)&(q<48)]=mix(pos(0,4.8,-50),load[(q>=40)&(q<48)],smooth(40,48,q[(q>=40)&(q<48)]))
            change[(x>=0)&(t<release_time)]=I
        if k=='strike':audio.append((f+41,'MagSeat',.23))
        if k=='inspect':audio.extend([(f+18,'Inspect0',.62),(f+74,'Inspect1',.61)])
    p[:,w.gun]=r[:,None]@w.rest[w.gun];p[:,moving]=r[:,None]@mech
    p[:,mag]=r@change@w.rest[mag]
    for bone in ('WPN_Bullet','WPN_Follower'):
        p[:,j(bone)]=r@change@w.rest[j(bone)]
    # Keep auxiliary geometry controlled independently rather than blending a hidden prop through the hand.
    for name in ('N9_GripSafety',):
        if name in w.names:p[:,j(name)]=r@w.rest[j(name)]
    spins=apply_spin(w,side,p,c,flag)
    return dict(spins=spins,bones=p.astype('f'),empty=empty,lock=flag.astype('f'),fire=firetimes,eject=shells,drops=drops,audio=audio,tags=tags)
def wrist_limit(w,side,g):
    # Move gun and all phalanges as one group around the wrist, never push individual joints into the grip.
    for it in range(2):
        b=arms(w,side,g);j=lambda name:w.id(name+'_'+side)
        h=b[:,j('hand'),:3,3]
        palm=unit(b[:,j('middle_01'),:3,3]-h);fore=unit(h-b[:,j('lowerarm'),:3,3])
        angle=np.degrees(np.arccos(np.clip((palm*fore).sum(1),-1,1)))
        factor=np.maximum(0,angle-35)/np.maximum(angle,1)
        correct=mix(I,aim(palm,fore),gaussian_filter1d(factor,1.05))
        g=mat(p=h)@correct@mat(p=-h)@g
    return g
def scene(c):
    t=np.arange(c['end'],dtype='d')
    a,b=[weapon(g) for g in c['guns']]
    r,ar=action_path(a,'r',c,t);l,al=action_path(b,'l',c,t)
    r=wrist_limit(a,'r',r);l=wrist_limit(b,'l',l)
    r,l=avoid(r,l,ar,al)
    data=[solve_track(a,'r',r,c,t),solve_track(b,'l',l,c,t)]
    shake=np.zeros((len(t),3))
    for i,h in enumerate(data):
        for f in h['fire']:
            x=t-f;s=1 if not i else -1;y=1 if c['guns'][i]=='N' else 1.7
            shake+=y*np.stack([damp(x,6.4,.39)*1.65,s*damp(x,5.,.55)*.54,s*damp(x,5.4,.28)*.7],1)
        for k,f,out,seat,ready,end in h['tags']:
            shake[:,0]+=.8*damp(t-out,6,.21)+.46*damp(t-seat,5,.40)
            shake[:,1]+=(-1 if i else 1)*window(t,f,out,out+8,out+28)*1.0
    for f,side,k,*d in c['events']:
        x=t-f
        if k=='strike':
            shake[:,2]+=sign(side)*(window(x,0,10,13,28)*5.-damp(x-14,7,.28)*3)
            shake[:,0]+=-2.9*damp(x-9,5,.42)
        if k=='sprint':
            u=window(x,0,20,d[0]-18,d[0]);shake[:,1]+=1.05*u*np.sin(x*.118)
            shake[:,0]+=.6*u*np.sin(x*.236)
    camera=rot(*shake.T)@mat(cam0)
    return data,camera
def bake():
    ledger=[]
    for c in scenes:
        frames,cam=scene(c);info=dict(c);info['tracks']=[]
        file=studio/c['name'];file.mkdir(exist_ok=True)
        np.save(file/'Camera.npy',cam)
        for side,h in zip('rl',frames):
            np.save(file/(side+'.npy'),h['bones'])
            a=dict(empty=h['empty'],lock=h['lock'])
            for j,(p,visible,dry) in enumerate(h['drops']):
                a['drop'+str(j)]=p.astype('f');a['active'+str(j)]=visible;a['dry'+str(j)]=dry
            np.savez(file/(side+'_props.npz'),**a)
            info['tracks'].append({k:v for k,v in h.items() if k not in ('bones','lock','empty','drops')})
        ledger.append(info);print(c['name'],flush=True)
    (studio/'Timeline.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':bake()
