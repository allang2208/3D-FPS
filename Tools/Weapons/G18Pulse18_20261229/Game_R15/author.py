"""Author short, independent curves under the equipped pistol. No arm translations or scales are stored."""
from pose import *
from retract import adjust
# yaw/roll bias, pull in, cant lift, free wrist out, regrip clearance, presentation offset
style={'pulse':(0,0,0,0,0,0,0),'g18':(-2,-1,.6,.35,.4,.4,.05),
       'n9':(3,-2,1.35,.6,.9,.78,-.18),'viper':(-1,2,1.28,.76,1.1,.7,.12),
       'de':(4,3,3.85,1.08,1.48,1.12,-.46),'dw':(5,1.5,3.6,.1,1.7,1.5,-.25),
       'rsh':(8,5,6.1,1.1,2.2,2.1,-1.3)}
fingers=['index_metacarpal','index_01','index_02','index_03','middle_metacarpal','middle_01','middle_02','middle_03',
         'ring_metacarpal','ring_01','ring_02','ring_03','pinky_metacarpal','pinky_01','pinky_02','pinky_03','thumb_01','thumb_02','thumb_03']
def pose_info(take,d):
    s=take.side
    align,hold=d.grip(take,55)
    _,loose=d.grip(take,88)
    orig=take.pose[0]
    org=np.linalg.inv(clean(take.gun[0]))@clean(take.b('hand_'+s)[0])
    local=invposes(orig[take.parents])@orig
    init={take.bones[j]:rot(local[j]) for j in take.fingers(s)}
    return align,org,init,hold,loose
@functools.lru_cache
def donor(left):return R9(left)
def movements(a):
    left=a.side=='r'
    d=donor(left)
    sign=-1. if left else 1.
    key=a.name.split('_')[0];yaw,roll,pull,lift,wide,back,turn=style[key]
    A,org,init,hold,loose=pose_info(a,d)
    basis=np.linalg.inv(clean(a.gun[0]))@clean(a.port[0])
    # Express the arc in an upright barrel frame even on the rolled RSh saddle.
    y=rot(basis)[:,1]
    x=unit(np.cross(y,[0,0,1.]))
    B=RT(at(basis),np.stack([x,y,np.cross(x,y)],axis=1))
    S=np.linalg.norm(a.port[0,:3,1])
    pinches=json.loads((art/'pinches.json').read_text())
    fit=np.array(pinches[key+('_L1' if left else '_R0')])
    handref=translate(fit[:3])@d.hold@A
    if key=='rsh':
        handref=RT(q=euler(0,0,39 if not left else 0))@handref
    for finger in ['index','thumb']:
        for segment in ('01','02','03'):
            bone=finger+'_'+segment+'_'+a.side
            amt=fit[(3 if finger=='index' else 5)+int(segment!='01')]
            rel=R.from_matrix(loose[bone]@hold[bone].T).as_rotvec()
            # Stop the index unrolling at its own knuckle, not at an offset finger socket.
            hold[bone]=R.from_rotvec(rel*amt).as_matrix()@hold[bone]
    for i in range(119):
        t=i/100
        primary=curve(.012,.335,t)*(1-curve(.81,1.17,t))
        peel=curve(.005,.122,t)*(1-curve(.169,.344,t))
        ready=curve(.165,.472,t)*(1-curve(.846,1.121,t))
        relax=curve(.763,.883,t)*(1-curve(.951,1.156,t))
        weight=curve(.012,.208,t)*(1-curve(.912,1.167,t))
        path=d.path[i].copy()
        path[:3,3]+=[sign*turn*ready,-pull*ready,lift*primary]
        path[:3,:3]=rot(path)@euler(0,sign*roll*primary,-sign*yaw*ready)
        if key=='rsh':
            path[:3,:3]=rot(path)@euler(0,(-58 if not left else 2)*ready,0)
            path[:3,3]+=[-3.1*sign*ready,2.9*ready,1.1*ready]
        dart=B@d.dart[i]
        extra=curve(.311,.529,t)*(1-curve(.641,.754,t))
        dart[:3,3]+=rot(B)@np.array([0,1.1*extra,0])
        if key=='rsh':
            # The side saddle sits beside a long suppressor. Offer the capsule
            # from outside, then guide it into the open ring with its nose leading.
            approach=curve(.219,.462,t)
            shift=((3.05 if not left else 4.88)+1.64*curve(.315,.46,t)*(1.-curve(.485,.577,t)))*approach*(1-curve(.688,.724,t))+.19*curve(.688,.724,t)*(1-curve(.721,.744,t))
            dart[:3,3]-=rot(B)[:,0]*shift
            if t>.64:
                y=3.04-1.31*curve(.64,.69,t)-2.98*curve(.718,.759,t)
                # Pivot on the port, allowing the trailing cap to clear the side of the suppressor.
                angle=6.*curve(.697,.723,t)*(1-curve(.725,.741,t))
                shift=shift*(1-curve(.718,.724,t))+max(0.,y)*math.tan(math.radians(angle))*curve(.718,.724,t)
                dart[:3,:3]=rot(B)@euler(0,0,angle)@rot(d.dart[64])
                dart[:3,3]=at(B)+rot(B)@np.array([-shift,y,0.])
        # Clear the longer handguard on return from the pickup arc. Translate the
        # capsule and grasp together, never the fingers independently.
        if key=='rsh' and at(org)[1]>0:
            span=curve(.256,.348,t)*(1.-curve(.386,.486,t))
            dart[:3,3]+=np.array([0.,1.75,-2.65])*span
        if key=='rsh' and at(org)[1]>0 and not left:
            wide_arc=curve(.279,.343,t)*(1-curve(.39,.475,t))
            dart[:3,3]+=np.array([0.,1.8,-1.7])*wide_arc
        if key=='dw':
            avoid=curve(.475,.574,t)*(1.-curve(.601,.643,t))
            dart[2,3]-=.78*avoid
        raw=org.copy()
        raw[:3,3]+=at(d.hand[i])-at(d.hand[0])
        raw[:3,:3]=rot(d.hand[i])@rot(d.hand[0]).T@rot(org)
        raw[:3,3]+=[sign*(wide*peel+.6*peel),(3.3 if key in ("g18","pulse") else 3.5)*curve(.001,.084,t)*(1-curve(.10,.24,t)),-.48*peel]
        if key=='rsh' and at(org)[1]>0:
            pull_off=curve(0.,.073,t)*(1-curve(.081,.193,t))
            raw[:3,3]+=[1.8*sign*pull_off,-.46*pull_off,-5.53*pull_off]
        if key in ('pulse','g18'):raw[:3,3]+=[0.,0.,-1.85*curve(.0,.067,t)*(1-curve(.095,.181,t))]
        holdphase=curve(.075,.24,t)
        if t>=.64:
            front=B@translate([0.,1.1,0.])@d.dart[64]@handref
            # Break the pinch at the guide, keeping the index away from the rotating latch.
            if key=='rsh':front[:3,3]-=rot(B)[:,0]*(3.05 if not left else 4.88)
            leave=curve(.659,.84,t)
            wrist=front.copy()
            wrist[:3,3]+=rot(B)@np.array([sign*(1.7*leave-(.09 if key in ("rsh","dw") else .025)*curve(.64,.702,t)),1.35*leave-.08*curve(.64,.694,t),-4.5*leave])
            if key=='rsh':wrist[:3,3]+=rot(B)@np.array([-1.4*curve(.66,.75,t),3.4*curve(.64,.699,t),0.])
            if key=='n9':wrist[2,3]-=.26*curve(.642,.682,t)*(1.-curve(.732,.83,t))
            if key=='viper' and left:wrist[:3,3]+=[0.,0.,-.65*curve(.64,.709,t)]
            wrist[:3,:3]=rot(B)@euler(6*leave,-3*sign*leave,-4*sign*leave)@rot(B).T@rot(front)
            wrist=mix(wrist,org,curve(.77,1.166,t))
            arc=curve(.798,.966,t)*(1.-curve(.966,1.168,t))
            wrist[:3,3]+=np.array([sign*(5.7+back),1.32,-3.2])*arc
            if key=='rsh':
                wrist[:3,3]+=[0,2*arc,-5.4*arc]
                if at(org)[1]>0:
                    reach=curve(.865,1.04,t)*(1-curve(1.058,1.168,t))
                    wrist[:3,3]+=np.array([sign*2.,3.1,-3.9])*reach
        else:
            wrist=mix(raw,dart@handref,holdphase)
        if key=='de':wrist[:3,3]+=adjust('de',t)
        if getattr(a,'prism',False) and not left:wrist[:3,3]+=adjust('fore',t)
        if i==0 or i==118:wrist=org.copy();path=np.eye(4)
        dart[:3,:3]*=min(.49,S*(.51 if key=='rsh' else .526))
        digitpose={}
        for n in init:
            digit=n.split('_')[0]
            lead={'thumb':.014,'index':0.,'middle':.018,'ring':.029,'pinky':.041}[digit]
            release={'thumb':.648,'index':.634,'middle':.705,'ring':.719,'pinky':.737}[digit]
            strength=curve(.05+lead,.226+lead,t)*(1-curve(.905+lead,1.146+lead,t))
            opened=curve(release,release+.101,t)
            gr=mix(RT(q=hold[n]),RT(q=loose[n]),opened)
            power=strength
            digitpose[n]=rot(mix(RT(q=init[n]),gr,power))
        lid=RT([-.86*sign,.145,0],euler(0,0,sign*d.lid[i])@euler(0,180*left,0))
        yield path,wrist,digitpose,dart,lid,(primary,weight),ready
def bake(a):
    frames=list(movements(a))
    t=np.arange(len(frames))*.01
    def track(name,values,scale=0):
        keys=[[*at(v),*serial(rot(v))] for v in values]
        row=control(t,keys,dict(bone=name),.0015)
        if scale:
            points=np.array(row['values']).reshape(-1,10)
            points[:,7:]=round(float(scale),7)
            row['values']=points.ravel().tolist()
        return row
    root=np.linalg.inv(clean(a.gun[0]))@a.port[0]
    dart=[np.linalg.inv(root)@f[3] for f in frames]
    tracks=[track('WPN_root',[f[0] for f in frames]),track('hand_'+a.side,[f[1] for f in frames]),
            track('Marker',dart,np.linalg.norm(dart[0][:3,0]))]
    for n in fingers:
        key=n+'_'+a.side
        if key not in frames[0][2]:continue
        tracks.append(track(key,[RT(q=f[2][key]) for f in frames]))
    return dict(base='/Game/Weapons/G18/Pulse18_20261229/SinglePort/A_P18_PortFeed_'+('Left' if a.side=='r' else 'Single'),duration=1.18,tracks=tracks)
if __name__=='__main__':
    out=art/'Motion';out.mkdir(exist_ok=True)
    manifest=[]
    for k,label in zip(names+['fore','prism'],['Pulse','G18','N9','Viper','DE50','DW715','RSh12','RSh12Grip','RSh12Prism']):
        if len(sys.argv)>1 and k not in sys.argv[1:]:continue
        clips=[]
        for tag in ('R0','L1'):
            if k=='de' and tag=='L1':continue
            if k in ('fore','prism') and tag=='R0':a=Take('rsh_S0')
            elif k in ('fore','prism') and tag=='L1' and (review/'GripLeft/rsh_L1.bin').exists():a=Take('rsh_L1','GripLeft')
            else:a=Take(('rsh' if k=='fore' else k)+'_'+tag)
            a.prism=k=="prism"
            clips.append(bake(a))
        filename='DA_MarkerFeed_'+label+'.json'
        (out/filename).write_text(json.dumps(dict(family='MarkerFeed_'+label,clips=clips),separators=(',',':')))
        manifest.append(filename)
    (art/'batch.json').write_text(json.dumps(manifest,indent=2))
    print('Authored',manifest)
