"""Author native Jason/Kaitlin T8 contacts. Coordinates: body +Y is actor +X, body -X is actor +Y, centimetres."""
from contact import *
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import RotationSpline
job=Path(os.environ['RF_JOB']);out=Path(os.environ['RF_SRC'])
bed_grid=np.load(out/'bed_surface.npy');seat_grid=np.load(out/'seat_surface.npy')
directions=(('l',1.),('r',-1.))
U=np.array([0.,0.,1.]);X=np.array([1.,0.,0.]);Y=np.array([0.,1.,0.])
PEW=54.561
top=58.*1.14
slab=96.7*1.12-1.70
bench_org=np.array([25.4*1.14,47.*1.14])
bed_org=np.array([-56.*1.12,-9.*1.12])
def blend(a,b,w):return a+(b-a)*w
def sample(a,t):
    j=min(int(t),len(a)-2);w=min(1.,max(t-j,0))
    b=a[j];c=a[j+1]
    q=c[:,3:7].copy();q[(q*b[:,3:7]).sum(1)<0]*=-1
    f=blend(b,c,w)
    f[:,3:7]=blend(b[:,3:7],q,w)
    f[:,3:7]/=np.linalg.norm(f[:,3:7],axis=1)[:,None]
    return f
def chain(prefix,s):
    return tuple(n+'_'+s for n in (('thigh','calf','foot') if prefix=='leg' else ('upperarm','lowerarm','hand')))
def basis(t,n):
    a=unit(t);b=unit(n-a*(a@n));return np.column_stack([np.cross(a,b),a,b])
def make_path(kind,phase):
    if kind=='CanopySeat':
        x,y=([0.,.47,1.08,1.46,2.07,2.9,3.4],[0.,.40,.95,1.23,1.73,2.42,2.8]) if phase=='Enter' else ([0.,.51,1.02,1.94,2.63,3.5],[0.,.42,.85,1.72,2.38,3.1])
    else:
        x,y=([0.,.36,.85,1.34,1.97,2.76,3.35,4.03,4.55],[0.,.23,.49,.78,1.21,1.9,2.43,2.94,3.3]) if phase=='Enter' else ([0.,.55,1.23,1.93,2.65,3.28,3.83,4.35,4.70],[0.,.39,.9,1.48,2.10,2.52,2.86,3.19,3.4])
    return PchipInterpolator(x,y),x[-1]
def soften_quats(f):
    q=f[:,:,3:7].copy()
    signs=np.where((q[1:]*q[:-1]).sum(axis=-1)<0,-1.,1.)
    q[1:]*=np.cumprod(signs,axis=0)[:,:,None]
    return q
def shape_motion(seq,idx):
    # Smooth only the fitted curves (short 60 Hz low pass, exact authored endpoints).
    f=seq[:,idx].copy()
    q=soften_quats(f)
    f[:,:,3:7]=q
    smooth=gaussian_filter1d(f,1.08,axis=0,mode='nearest')
    smooth[:,:,3:7]/=np.linalg.norm(smooth[:,:,3:7],axis=-1)[:,:,None]
    seq[1:-1,idx]=smooth[1:-1]
def authored(kind,base,who):
    rig=Skeleton(job/who);ix=rig.idx
    native={k:rd(job/who/(base+k+'.json')) for k in ['Enter','Idle','Exit']}
    frames={k:np.asarray(v['frames']) for k,v in native.items()}
    raw=rig.fk(frames['Idle'][0]);stand=rig.fk(frames['Enter'][0])
    lap=np.array(rd(job/who/'BenchIdle.json')['frames'][0])
    lapW=rig.fk(lap)
    male=who=='default'
    rot=rig.rotate;ik=rig.solve
    def bone(f,name):return rig.bone(f,ix[name])
    def bend(f,name,axis,amount):rot(f,name,turn(axis,amount)@bone(f,name)[:3,:3])
    def digit(f,name,ref,v):
        i=ix[name]
        a=R.from_quat(f[i,3:7]);b=R.from_quat(ref[i,3:7]);f[i,3:7]=(R.from_rotvec((b*a.inv()).as_rotvec()*v)*a).as_quat()
    def palm_ref(s):
        p=lambda n:rig.ref[ix[n+'_'+s],:3,3]
        t=unit(p('middle_01')-p('hand'))
        n=unit(np.cross(p('index_01')-p('pinky_01'),t))
        trans=rig.ref[ix['hand_'+s],:3,:3].T
        if (lapW[ix['hand_'+s],:3,:3]@trans@n)[2]>0:n=-n
        return basis(trans@t,trans@n)
    palms={s:palm_ref(s) for s,sg in directions}
    def fingers(f,s,amount):
        # Retain the original local translations, metacarpals and thumb opposition.
        for j,d in enumerate(('thumb','index','middle','ring','pinky')):
            k=ease((amount-.024*j)/(.985-.024*j))
            for n in range(1,4):
                name=f'{d}_{n:02d}_{s}'
                if name in ix:digit(f,name,lap,k)
    def arm(f,s,goal,pole,r):
        ik(f,chain('arm',s),goal,pole,r)
    def seatlegs(f,old,w):
        for s,sg in directions:
            a,b,c=[ix[n] for n in chain('leg',s)]
            # The knee is brought out over the bullnose, the heel stays on the flags.
            goal=np.array([sg*(17.0 if sg>0 else 19.0),21.4 if sg>0 else 14.2,stand[c,2,3]-.28])
            foot=turn(U,-sg*(7 if sg>0 else 10))@stand[c,:3,:3]
            pos=blend(old[c,:3,3],goal,w)
            r=mixR(old[c,:3,:3],foot,w)
            pole=bone(f,'thigh_'+s)[:3,3]+np.array([sg*16.,90.,-14.])
            ik(f,chain('leg',s),pos,pole,r)
    def perch():
        f=frames['Idle'][0].copy()
        p0=raw[ix['pelvis'],:3,3]
        # Fit a perch to the actual rounded leading edge while preserving both native segment lengths.
        choices=[]
        for y in np.arange(-6.,4.01,.5):
            for z in np.arange(76.,81.51,.5):
                rig.setpoint(f,'pelvis',np.array([p0[0],y,z]))
                seatlegs(f,raw,1.)
                pose=rig.fk(f)
                def gap(key):
                    v=rig.verts(pose,key)
                    surf=ground(seat_grid,v,bench_org)
                    return np.percentile((v[:,2]-surf)[surf>60],1.) if np.any(surf>60) else 20.
                butt=gap('hips');leg=min(gap('thigh_l'),gap('thigh_r'))
                tip=max(abs(rig.verts(pose,'foot_'+s)[:,2].min()) for s,sg in directions)
                cost=abs(min(butt,leg)+.14)+max(0,-leg-1.)*4+max(0.,butt-.3)*1.7+.10*abs(y+2.)+tip*.45
                choices.append((cost,y,z))
        _,y,z=min(choices)
        print('native seat solve',who,'pelvis world X Z',round(y+bench_org[0],2),z,flush=True)
        return np.array([0.,y,z])
    if kind=='CanopySeat':
        pelvis=perch()
        dp=pelvis-raw[ix['pelvis'],:3,3]
    def sit(f,t,phase,cycle):
        old=rig.fk(f)
        # Keep the original short settling movement, but move the contact forward to the high seat edge.
        idle=phase=='Idle';enter=phase=='Enter'
        w=1. if idle else ease((t-.18)/1.38) if enter else 1-ease((t-1.43)/1.55)
        feet=1. if idle else ease((t-.40)/.90) if enter else 1-ease((t-1.73)/.94)
        relax=1. if idle else ease((t-.55)/1.84) if enter else 1-ease((t-.15)/1.67)
        if max(w,feet,relax)<1.e-8:return
        breath=math.sin(cycle)**2
        lean=(12.8+1.65*breath)*relax
        rig.setpoint(f,'pelvis',old[ix['pelvis'],:3,3]+dp*w+np.array([-.90,0.,0.])*relax)
        seatlegs(f,old,feet)
        for n,fac in [('spine_01',.30),('spine_02',.27),('spine_03',.23),('spine_04',.12),('spine_05',.08)]:
            bend(f,n,X,-lean*fac)
        bend(f,'spine_03',Y,3.2*relax)
        bend(f,'spine_04',U,-4.1*relax)
        bend(f,'neck_01',X,(5.2+.52*breath)*relax)
        bend(f,'head',U,(8.2+4.7*breath)*relax)
        bend(f,'head',X,(2.4-1.2*breath)*relax)
        # Left hand is in the relaxed pew R3 posture, fingertips bear against the stone beside the hip.
        shoulder=bone(f,'upperarm_l')[:3,3]
        wrist=bone(f,'hand_l')
        desired=basis(np.array([-.06,.42,-.91]),np.array([-1.,-.10,0.]))@palms['l'].T
        target_rot=mixR(wrist[:3,:3],desired,relax*.83)
        rot(f,'hand_l',target_rot)
        offsets=rig.verts(rig.fk(f),'hand_l')-wrist[:3,3]
        place=np.array([26.8,-7.2,top+.30-offsets[:,2].min()])
        hand=blend(old[ix['hand_l'],:3,3]+dp*w,place,relax)
        hand[2]+=max(0.,top+.24-(hand[2]+offsets[:,2].min()))*ease((14.-hand[1])/10.)
        pole=shoulder+np.array([13.,-18.,-25.])
        arm(f,'l',hand,pole,target_rot)
        # Right palm rests diagonally on the native sloped quadriceps. Keep the fingers softly curved.
        lift=1. if idle else ease((t-.64)/1.72) if enter else 1-ease((t-.27)/1.65)
        fingers(f,'r',lift)
        pose=rig.fk(f)
        hip,knee=pose[[ix['thigh_r'],ix['calf_r']],:3,3]
        direction=unit(knee-hip);normal=unit(U-direction*direction[2])
        forward=unit(direction+np.array([.24,.02,.02]))
        rest_turn=basis(forward,-normal)@palms['r'].T
        newRot=mixR(pose[ix['hand_r'],:3,:3],rest_turn,lift)
        rot(f,'hand_r',newRot)
        handverts=rig.verts(rig.fk(f),'hand_r')-pose[ix['hand_r'],:3,3]
        thigh=rig.verts(pose,'thigh_r')
        origin=hip+(knee-hip)*.26+np.array([-2.4,0,0])
        # Sample the top of the thigh under the metacarpals in a local tangent frame.
        q=origin+forward*4.
        hits=thigh[np.linalg.norm(np.cross(thigh-q,normal),axis=1)<3.8]
        height=max((hits-origin)@normal) if len(hits) else 9.1
        goal=origin+normal*(height+.18-np.percentile(handverts@normal,3))
        wrist=blend(old[ix['hand_r'],:3,3]+dp*w,goal,lift)
        wrist+=4*lift*(1-lift)*np.array([-6.4,5.6,9.3])
        shoulder=pose[ix['upperarm_r'],:3,3]
        pole=shoulder+np.array([-14.,-16.,-24.])
        arm(f,'r',wrist,pole,newRot)
    if kind=='CanopyBed':
        # The bed uses the Ward donor. The old mattress had a raised pillow; the new slab is bare.
        # Measure the lowest supported hip, shoulder blade and skull in the native mesh of this avatar.
        def clearance(w,k):
            v=rig.verts(w,k)
            z=np.maximum(ground(bed_grid,v,bed_org),ground(bed_grid,v,bed_org,-1))
            return np.percentile((v[:,2]-z)[(z>85)&(z<129.)],.75)
        h0=clearance(raw,'hips')
        dz=-h0-.24
        # Shift the two native sides to the middle and restore the skull and scapular lines.
        x0=raw[ix['pelvis'],0,3]
        lying=frames['Idle'][0].copy()
        def settle_spine(f,weight,drop,pitch):
            move=bone(f,'pelvis')[:3,3]
            rig.setpoint(f,'pelvis',move+np.array([(-x0-1.8)*weight,0.,drop]))
            bend(f,'spine_01',X,pitch*.56*weight)
            bend(f,'spine_02',X,pitch*.44*weight)
        pitch=0.
        for i in range(3):
            trial=lying.copy();settle_spine(trial,1.,dz,pitch)
            torso_gap=clearance(rig.fk(trial),'torso')
            pitch+=np.clip(torso_gap/0.74,-5.,5.)
        w=rig.fk(trial)
        skull_gap=clearance(w,'head')
        # Small neck extension lowers the occiput. Rotate the face back towards the sky.
        neck=np.clip((skull_gap-.25)*3.6,-10.,13.)
        print('Bed contact offsets',who,'rise, torso angle, neck',np.round([dz,pitch,neck],2),flush=True)
        # Heights of the left and right shoe contact patches sampled independently in both mirrored orientations.
        ankle={};support={}
        for s,sg in directions:
            j=ix['foot_'+s];hand=ix['hand_'+s]
            v=rig.verts(raw,'foot_'+s)
            v[:,0]+=-x0-1.8
            # The roll over the ankle steers the toes apart in a relaxed lying pose.
            surf=np.maximum(ground(bed_grid,v,bed_org),ground(bed_grid,v,bed_org,-1))
            ankle[s]=float(np.percentile(surf-v[:,2],99.1)+.20)
            v=rig.verts(raw,'hand_'+s)
            v[:,0]+=-x0-1.8
            surf=np.maximum(ground(bed_grid,v,bed_org),ground(bed_grid,v,bed_org,-1))
            support[s]=float(np.percentile(surf-v[:,2],99.25)+.18)
        # Avoid a knee flick as a fully straight leg reaches extension over the blanket.
        print('Heel and palm lifts',ankle,support,flush=True)
    def lie(f,t,phase,cycle):
        original=rig.fk(f)
        elapsed=t if phase=='Enter' else (3.30-min(3.30,t)) if phase=='Exit' else 3.3
        k=ease((elapsed-1.65)/.95)
        raised=ease((elapsed-.14)/.53)
        # Front low step is 20 cm, the bed deck a further 85 cm above it.
        hip_lift=slab-88.-(1.2 if male else 5.4)
        lift=raised*blend(hip_lift,dz,k)
        settle_spine(f,k,lift,pitch)
        if k>0:
            soft=k*math.sin(cycle)**2
            bend(f,'neck_01',X,neck*.56*k)
            bend(f,'neck_02',X,neck*.44*k)
            bend(f,'head',X,-(pitch+neck)*k*.60)
            bend(f,'head',Y,(6.2*k+1.7*soft))
        slid= -x0-1.8
        for s,sg in directions:
            B=ix['foot_'+s];F=ix['hand_'+s]
            oldFoot=original[B,:3,3];originalRot=original[B,:3,:3]
            oldHand=original[F,:3,3]
            if elapsed<.001:continue
            # The near shoe takes the lower step first; the second clears the lip as the hips turn.
            step=ease((elapsed-(.045 if s=='l' else .17))/.265)
            sweep=ease((elapsed-.48)/.52)
            toe_ease=ease((elapsed-1.84)/.98)
            if s=='r':toe_ease=ease((elapsed-1.4)/.94)
            liftShoe=blend(19.1*step,blend(17.9,ankle[s],toe_ease),sweep)
            target=oldFoot+np.array([slid*k,0.,liftShoe])
            target[0]-=(14. if s=='l' else 6.)*step*(1.-ease((elapsed-.45)/.38))
            target[2]+=math.sin(math.pi*step)*7.1
            # As the toes travel over the high edge, retain the donor knee direction, then bias the bend toward the ceiling.
            target[2]+=ease((elapsed-.74)/.35)*(1.-toe_ease)*3.6
            r0=turn(Y,sg*3.4*toe_ease)@originalRot
            c=original[ix['calf_'+s],:3,3]
            pole=c+np.array([slid*k,0.,lift])
            pole+=np.array([1.4*sg,0.,42.])*ease((elapsed-.99)/.69)
            ik(f,chain('leg',s),target,pole,r0)
            # Preserve the hand-supported transfer, including the shoulder/elbow timing of BedFamilyReuse.
            palm_in=ease((elapsed-.24)/.34)
            planted=ease((elapsed-.24)/.26)*(1.-ease((elapsed-1.75)/.38))
            d=blend(hip_lift,slab-88.,palm_in)
            delta=blend(d,support[s],k)
            wrist=oldHand+np.array([slid*k,0.,delta*raised])
            handrot=original[F,:3,:3]
            elbow=original[ix['lowerarm_'+s],:3,3]+np.array([slid*k,0.,lift])
            # Fingers on the folded cover must follow its height without clamping the airborne support swing.
            if planted>0.0:
                skin=rig.verts(original,'hand_'+s)+(wrist-oldHand)
                x=skin[:,0]
                surf=np.maximum(ground(bed_grid,skin,bed_org),ground(bed_grid,skin,bed_org,-1))
                ok=(surf>79)&(surf<128.)
                if np.any(ok):
                    gap=np.percentile((skin[:,2]-surf)[ok],1.)
                    wrist[2]+=planted*max(0.,min(8.,.35-gap))
            arm(f,s,wrist,elbow,handrot)
    def pivot(f,p,clock):
        # Rotate around the loaded ankle on alternating steps; head begins to turn first.
        a=1.-ease(clock)
        angle=(-171. if kind=='CanopySeat' else 180.)*a
        pos=rig.fk(f)
        pelvis=pos[ix['pelvis'],:3,3]
        stance=pos[ix['foot_l'],:3,3]-pos[ix['foot_r'],:3,3]
        direction=unit(stance[:2])
        weight=math.sin(clock*math.pi*2)*math.sin(clock*math.pi)
        side=np.array([*direction,0.])
        offset=turn(U,angle)@side*weight*2.1+U*(.9*math.sin(clock*math.pi*2)**2)
        rig.setpoint(f,'pelvis',pelvis+offset)
        rot(f,'pelvis',turn(U,angle)@pos[ix['pelvis'],:3,:3])
        drift=math.sin(clock*math.pi)**2
        bend(f,'spine_03',U,drift*(8 if angle<0 else -8))
        bend(f,'head',U,drift*(13 if angle<0 else -13))
        for s,sg in directions:
            foot=ix['foot_'+s]
            old=pos[foot,:3,3]
            # A planted heel pivots as the opposite leg unloads. Each foot catches up on its own step.
            earlier=(kind=='CanopySeat')==(sg>0)
            q=min(1.,max(0.,(clock-(.0 if earlier else .20))/.80))
            yaw=(-171. if kind=='CanopySeat' else 180.)*(1-ease(q))
            step=math.sin(math.pi*q)**2
            target=pelvis+turn(U,yaw)@(old-pelvis)+U*step*6.6
            pole=pelvis+turn(U,angle+(-90. if kind=='CanopyBed' else 0.))@np.array([sg*12.,90.,-10.])
            ik(f,chain('leg',s),target,pole,turn(U,yaw)@pos[foot,:3,:3])
    # Only native tracks; no change to proportions, skeletons, or authored motion outside these new clips.
    indices=[i for i,n in enumerate(rig.names) if n=='pelvis' or n.startswith(('spine_','neck_','head','thigh_','calf_','foot_','clavicle_','upperarm_','lowerarm_','hand_','thumb_','index_','middle_','ring_','pinky_'))]
    used=sorted(set(indices))
    # Bake the time remap onto every original keyed track; unkeyed auxiliary bones keep reference transforms.
    result={}
    target_fn=sit if kind=='CanopySeat' else lie
    def author(f,t,p,cycle=0.):target_fn(f,t,p,cycle);return f
    for phase in ('Enter','Idle','Exit'):
        original=frames[phase]
        if phase!='Idle':
            path,duration=make_path(kind,phase)
            n=round(duration*60)
            motion=[]
            for t in path(np.linspace(0.,duration,n+1)):
                motion.append(author(sample(original,float(t)*30),float(t),phase))
            # The first frame matches the player facing the furniture. Step out of the turn before sitting.
            pre=[]
            for j in range(46):
                f=original[0 if phase=='Enter' else -1].copy()
                pivot(f,phase,j/45.)
                pre.append(f)
            if phase=='Enter':motion=pre[:-1]+motion
            else:motion+=pre[-2::-1]
        else:
            motion=[author(sample(original,s*(len(original)-1)),0.,phase,math.pi*s) for s in np.linspace(0.,1.,241)]
        seq=np.array(motion)
        shape_motion(seq,used)
        result[phase]=seq
    result['Idle'][0]=result['Idle'][-1]=result['Enter'][-1]
    result['Exit'][0]=result['Enter'][-1]
    result['Exit'][-1]=result['Enter'][0]
    for phase,seq in result.items():
        seq[:,:,3:7]=soften_quats(seq)
        # Limit sub-centimetre noise and preserve all sampled moving bones.
        payload=dict(names=rig.names,asset=native[phase]['asset'],role='Rest.'+kind+'.'+phase,rate=60,frames=seq.round(7).tolist())
        (out/who/(kind+phase+'.json')).write_text(json.dumps(payload,separators=(',',':')))
        print('T8 authored',who,kind,phase,len(seq),flush=True)
if __name__=='__main__':
    for who in ['default','kaitlin']:
        (out/who).mkdir(exist_ok=True,parents=True)
        for kind,base in [('CanopySeat','ChapelPew'),('CanopyBed','Ward')]:
            authored(kind,base,who)
