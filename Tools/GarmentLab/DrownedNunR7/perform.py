"""Drive R6's actual hold, then let the rigid cup separate from both hands on death."""
from responses import *
names=list(sk)
sides={1:'_l',-1:'_r'}
def position(n,R,delta):
    if n=='root':return np.zeros(3)
    if n=='pelvis':return head(n)+delta
    p=sk[n]['parent']
    return position(p,R,delta)+R[p]@(head(n)-head(p))
def torso_frame(label,t):
    shift,pel,torso,neck,skull,slide,angle,loss,sway=states(label,t)
    hip=offset+shift;R={'root':I}
    for n,r in [('pelvis',pel),('spine_01',blend(pel,torso,.44)),('spine_02',blend(pel,torso,.75)),
        ('spine_03',torso),('neck_01',neck),('head',skull)]:
        R[n]=r@base_rot[n]
    # Follow the chest partly, never inherit its whole recoil or roll the liquid with it.
    delta=position('spine_03',R,hip)-idle['transforms'][0,names.index('spine_03')]@np.r_[head('spine_03'),1.]
    cup=held[:,3]+delta+slide
    cr=angle@held[:,:3]
    for s,side in sides.items():
        R['clavicle'+side]=torso@base_rot['clavicle'+side]@xyz(0,sway*1.4,s*loss*9.)
    for j in range(3):
        for side in sides.values():
            v=cup+cr@grips[side]['position']-position('upperarm'+side,R,hip)
            cup-=unit(v)*max(0.,np.linalg.norm(v)-norm('upperarm'+side)-norm('lowerarm'+side)+7.)
    return R,hip,np.column_stack([cr,cup]),loss,sway
def legs(label,t,R,hip,loss,sway):
    for s,side in sides.items():
        ankle,tf=ankle_pose(label,t,s,sway)
        thigh,calf,foot=['thigh'+side,'calf'+side,'foot'+side]
        start=position(thigh,R,hip)
        delta=ankle-start;dist=np.linalg.norm(delta)
        ankle=start+unit(delta)*min(norm(thigh)+norm(calf)-.5,dist)
        fall=ease(43,100,t) if label=='Death' else 0.
        pole=np.array([.11*s,-1.,.05])*(1-fall)+np.array([.04*s,-1.,.10*s])*fall
        knee=ik(start,ankle,pole,norm(thigh),norm(calf))
        if knee[2]<77:
            for j in range(5):
                pole[2]+=.55*(77-knee[2])/max(68.,dist*.28)
                knee=ik(start,ankle,pole,norm(thigh),norm(calf))
        R[thigh]=fk_frame(thigh,knee-start,[.1*s,-1.,0.])
        R[calf]=fk_frame(calf,ankle-knee,[.1*s,-1.,0.])
        R['knee_flex'+side]=blend(R[thigh],R[calf],.5);R[foot]=tf
        R['ball'+side]=tf
        R['skirt_01'+side]=blend(R[thigh],R[calf],.72)
        R['skirt_02'+side]=blend(R['skirt_01'+side],xyz(0,-82*fall,0),.50)
def arms(t,R,hip,grasp,loss,sway,dying):
    for s,side in sides.items():
        ua,la,ha=[n+side for n in ['upperarm','lowerarm','hand']]
        shoulder=position(ua,R,hip);gr=grips[side]
        wrist=grasp[:,3]+grasp[:,:3]@gr['position']
        hand=grasp[:,:3]@gr['rotation']
        pole=np.array([s*.60+.11*sway,.14,-.94])
        linger=0.
        if dying:
            free=ease(38,56,t);land=ease(63,88,t)
            if s>0:
                # Supporting arm withdraws as the base slips off the palm.
                q=curve(t,(38,200,-408,812),(49,277,-400,535),(61,230,-272,242),
                    (72,47,-230,148),(86,-392,-275,132),(96,-421,-302,124),(110,-444,-319,115),(139,-461,-323,105))
                tilt=xyz(9,31,-10)
                end=xyz(0,-65,-34)
                dest=np.array([.44,-.96,-.57])
            else:
                # The right hand opens over the rim and reaches beyond the falling shoulder.
                q=curve(t,(38,-63,-415,1048),(49,-156,-559,837),(63,-333,-446,473),(76,-534,-394,197),
                    (85,-702,-391,56),(91,-752,-428,68),(101,-795,-461,47),(123,-829,-463,40))
                tilt=xyz(-21,-12,19)
                end=xyz(36,83,3)@xyz(0,0,-44)
                dest=np.array([.78,-.45,.34])
            wrist=wrist*(1.-free)+q*free
            lazy=blend(tilt@hand,end,land)
            hand=blend(hand,lazy,free)
            pole=pole*(1-land)+dest*land
            linger=ease(35 if s<0 else 37,47 if s<0 else 49,t)
        target=wrist-shoulder
        wrist=shoulder+unit(target)*min(norm(ua)+norm(la)-4.,np.linalg.norm(target))
        elbow=ik(shoulder,wrist,pole,norm(ua),norm(la))
        if elbow[2]<60.:
            for j in range(6):
                pole[2]+=(61.-elbow[2])*.006
                elbow=ik(shoulder,wrist,pole,norm(ua),norm(la))
        U=elbow-shoulder;L=wrist-elbow
        R[ua]=fk_frame(ua,U,L);R[ha]=hand
        plane=fk_frame(la,L,-U);goal=turn(hand@axis(la),L)@hand
        R[la]=blend(plane,goal,.40)
        R['elbow_flex'+side]=blend(R[ua],R[la],.5)
        R['lowerarm_twist_01'+side]=blend(plane,goal,.64)
        R['lowerarm_twist_02'+side]=blend(plane,goal,.91)
        for n,m in gr['digits'].items():
            local=np.array(gr['rotation']).T@m
            seg=int(n.split('_')[1])
            stretch=xyz(-6.+ease(61,94,t)*6.2,0.,s*(8. if 'thumb' in n else 2.))
            R[n]=hand@blend(local,bonespace(n)@stretch@bonespace(n).T,linger)
def secondary(label,seq,travel):
    # Integrate the trailing chains in stage space, moving pins with the body. Foot motion and
    # the preview's ground sweep are inputs to the inertial solve, but do not enter the FBX root.
    chainset=[
     (['veil_01','veil_02','veil_03'],'veil',15.,.78,74.),
     (['mantle_01','mantle_02'],'mantle',19.,.90,64.),
     (['train_01','train_02','train_03'],'train',12.5,.83,26.),
     (['sleeve_01_l','sleeve_02_l','sleeve_03_l'],'sleeve',17.5,.71,61.),
     (['sleeve_01_r','sleeve_02_r','sleeve_03_r'],'sleeve',17.5,.71,61.),
     (['skirt_01_l','skirt_02_l'],'skirt',21.,.91,61.),(['skirt_01_r','skirt_02_r'],'skirt',21.,.91,61.),
     (['bail','reliquary'],'pendant',29.,.72,36.),(['cord_01'],'pendant',23.,.77,31.),(['cord_02'],'pendant',24.,.75,31.)]
    cyclic=label=='Stun';samples=len(seq);pre=1 if cyclic else 0
    for chain,cat,omega,damping,floor in chainset:
        # Undeformed segment vectors and pose-space tethers.
        dirs=np.array([np.array(sk[n]['tail'])-head(n) for n in chain]);length=np.linalg.norm(dirs,axis=1)
        targets=[];pins=[]
        for i,(R,hip,loss,sway) in enumerate(seq):
            pins.append(position(chain[0],R,hip)+travel[i])
            fall=ease(49,94,i) if label=='Death' else 0.
            M=[]
            for j,n in enumerate(chain):
                if cat=='skirt':q=R[n]
                elif cat=='sleeve':
                    side=1 if n.endswith('_l') else -1
                    q=blend(base_rot[n],xyz(21 if side>0 else -10,-76 if side>0 else -102,side*11),fall)
                elif cat=='train':
                    q=blend(base_rot[n],xyz(4,-82 if j<2 else 0,6 if j!=2 else -9),fall)
                elif cat=='pendant':
                    parent='spine_03' if n in ('bail','reliquary') else 'spine_02'
                    q=R[parent]@base_rot[parent].T@base_rot[n]
                else:
                    q=blend(base_rot[n],R['spine_03']@base_rot['spine_03'].T@base_rot[n],.5+.5*fall)
                M.append(q)
            targets.append(np.array(M))
        pins=np.array(pins);targets=np.array(targets)
        goal=np.einsum('tnij,nj->tni',targets,dirs)
        pos=pins[0]+np.cumsum(goal[0],axis=0);vel=np.zeros_like(pos)
        def advance(i,prior):
            nonlocal pos,vel
            # XPBD-style length projection and a frictional water/ground plane at 480 Hz.
            for step in range(1,9):
                k=step*.125
                pin=pins[prior]*(1.-k)+pins[i]*k
                desired=goal[prior]*(1-k)+goal[i]*k
                old=pos.copy()
                parent=pin.copy()
                for j in range(len(chain)):
                    H=omega*(1.-.108*j)
                    drive=(parent+desired[j]-pos[j])*H*H-vel[j]*(2.*damping*H)
                    drive[2]-=9810.*(.5 if cat!='pendant' else .28)
                    vel[j]+=drive/480.
                    q=pos[j]+vel[j]/480.-parent
                    # Constrain departure from the attachment direction to avoid flips on sudden impacts.
                    den=max(1.e-7,np.linalg.norm(q));q*=length[j]/den
                    dot=np.dot(q,desired[j])/length[j]**2
                    bound=.94 if cat in ('skirt','pendant') else .66 if cat=='train' else .38
                    if dot<bound:
                        tangent=q-dot*desired[j]
                        q=bound*desired[j]+unit(tangent)*(length[j]*np.sqrt(1-bound**2))
                    contact_z=floor
                    if cat=='train' and j==1:contact_z=104.
                    if cat=='train' and j==2:contact_z=91.
                    minZ=min(length[j]-.1,contact_z-parent[2])
                    if q[2]<minZ and cat!='pendant':
                        q[:2]=unit(q[:2])*math.sqrt(max(0.,length[j]**2-minZ**2))
                        q[2]=minZ
                    pos[j]=parent+q;parent=pos[j]
                vel=(pos-old)*480.
                vel[pos[:,2]<=floor+.2,:2]*=.65
        if cyclic:
            for i in range(1,samples):advance(i,i-1)
        for i,(R,hip,loss,sway) in enumerate(seq):
            if i:advance(i,i-1)
            parent=pins[i]
            if not cyclic and label!='Death':
                mix=ease(0,4,i)*(1.-ease(samples-19,samples-1,i))
            else:mix=1. if cyclic else ease(0,10,i)
            for j,n in enumerate(chain):
                r=turn(goal[i,j],pos[j]-parent)@targets[i,j]
                if cat=='train' and j==2:
                    a=math.degrees(math.atan2(pos[j][0]-parent[0],pos[j][1]-parent[1]))
                    sway=np.clip(-a-20.,-17.,17.)
                    r=xyz(1.8,0.,sway)
                R[n]=blend(targets[i,j],r,mix);parent=pos[j]
        if cyclic:
            for n in chain:seq[-1][0][n]=seq[0][0][n].copy()

def produce(label,config):
    count=config['length']
    seq=[];cups=[];travel=[];events=[]
    for f in range(count+1):
        R,hip,g,loss,sway=torso_frame(label,f)
        legs(label,f,R,hip,loss,sway)
        arms(f,R,hip,g,loss,sway,label=='Death')
        seq.append((R,hip,loss,sway));cups.append(g)
        travel.append([0.,planar(f) if label=='Push' else 0.,0.])
    cups=np.array(cups);travel=np.array(travel)
    if label=='Death':
        start=config['release']
        cups[start:],events=fall_sim(start,cups[start],count+1)
        (A/'Impacts.json').write_text(json.dumps(events,indent=2))
        print('Vessel contacts',events[:3],'rest',cups[-1,:,3].round(),flush=True)
    secondary(label,seq,travel)
    allkeys=[];offsets=[]
    spaces={n:bonespace(n) for n in names}
    for R,hip,loss,sway in seq:
        keys=[]
        for n in names:
            par=sk[n]['parent'];parent=R.get(par,I)
            if n not in R:R[n]=parent
            b=spaces[n];keys.append(b.T@parent.T@R[n]@b)
        allkeys.append(keys);offsets.append(hip)
    np.savez_compressed(A/(label+'.npz'),body=allkeys,offset=offsets,names=names,cup=cups,travel=travel)
    print(label,'keys',count+1,flush=True)
if __name__=='__main__':
    profile=build_profile()
    for label in (sys.argv[1:] or profile['motion_table']):produce(label,profile['motion_table'][label])
