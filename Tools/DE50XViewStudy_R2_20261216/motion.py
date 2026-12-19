"""R2 original viewmodel performance. Only the V2 art master and the project's V9 library are used."""
from v9 import *
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.spatial.transform import RotationSpline
from math import sin,cos,pi
bind=np.load(out/'bind.npz',allow_pickle=True)
P=bind['positions'];F=bind['faces'];shapes=bind['keys'].item()
driver=Driver(source['bones'],list(shapes))
rig=Rig(P,F,bind['weights'].tolist(),bind['reg'],source['bones'],1.)
palette=np.array(list(shapes.values()))
reflect=np.diag([-1.,1.,1.])
def ease(a,b,t):
    x=np.clip((t-a)/(b-a),0,1)
    return x*x*(3-2*x)
def curve(rows):
    a=np.array(rows,dtype=float)
    return CubicSpline(a[:,0],a[:,1:],bc_type='clamped')
def euler(x,y,z):return R.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
def frames_of(label):return np.asarray(clips[label]['frames'],dtype=float)
idle=frames_of('idle')[0]
ri=names.index('hand_r')
basehand=reflect@idle[ri,:3]
def rotation_of(b):
    return reflect@R.from_quat(b[3:]).as_matrix()@reflect
armstart=rotation_of(idle[ri])
relaxed=frames_of('inspect')[16]
from_gesture=R.from_quat(idle[ri,3:])*R.from_quat(relaxed[ri,3:]).inv()
# Frame numbers are in the 60 fps authoring scene. The pose library supplies only the hand performance.
acts=[('equip_charge',0,96,[(0,.88),(6,1.5),(13,3.35),(20,4.85),(27,6.3),(35,7.85),(41,9.35),(56,12),(68,14),(96,14)]),
      ('inspect',96,390,[(0,0),(12,3.1),(25,7.7),(42,13.5),(73,18.6),(108,23.7),(121,26),(137,30.3),(154,34),(184,38),(211,44.5),(230,50),(246,57),(257,62.85),(274,68),(294,74)]),
      ('reload',390,552,[(0,0),(9,2.4),(19,4.8),(25,6.05),(34,7.85),(46,9.5),(58,11.6),(70,13.1),(78,14.8),(88,17),(100,20),(110,23.5),(118,25.45),(133,29.9),(144,34),(162,34)])]
# secondary animation composed on top of the project's source poses
gestures=[
curve([(0,6,-2,-1,-6,-8,-4),(14,3,0,2,-4,-6,-4),(22,.2,-1,.2,4,1,4),(30,0,-.8,-.25,-1,.45,1),(39,-.3,.17,.72,-.65,.7,.45),(51,0,0,.17,.55,.21,0),(72,0,0,0,0,0,0),(96,0,0,0,0,0,0)]),
curve([(0,0,0,0,0,0,0),(20,-1.4,1,1,0,4,5),(48,-1.2,1.2,1.6,-6,3,5),(92,-.6,-1.25,.5,-8,5,8),(121,-2.2,-1,2.1,-5,0,2),(149,-3.9,1,-1.0,-11,-1,-11),(177,-4.7,1.5,-1.6,-10,1,-10),(213,-4.1,1,-.4,-6,-5,-6),(235,-1,.1,1,1,-5,-1),(252,.9,0,4,1,-2,0),(267,.24,.24,-.37,-1,.82,-.48),(279,0,0,0,0,0,0),(294,0,0,0,0,0,0)]),
curve([(0,0,0,0,0,0,0),(10,-1.7,0,2,-.8,1,2),(23,-2.15,2,-2,-8,4,7),(38,-.9,.1,1.5,0,5,6),(62,-3.8,-.85,1.3,3,-2,3),(75,-3.9,.5,.09,1,-4,3),(86,-3.95,.25,-.78,2,-2,2),(101,1.2,0,3,1,-2,1),(109,.1,1,.8,1,-.6,.5),(120,.46,.16,-.6,-.13,1,0),(134,0,0,0,0,0,0),(162,0,0,0,0,0,0)])]
camera=[
curve([(0,0,0,0),(13,.4,-1.8,-1),(23,.42,.17,.47),(31,-.26,.38,.41),(54,0,0,0),(96,0,0,0)]),
curve([(0,0,0,0),(34,.7,1.4,2.8),(70,1.3,1,3.4),(122,.14,.9,2.7),(161,-.9,-.1,-1.25),(200,-.5,-.3,-1.5),(248,-.18,-2,-.33),(270,0,.2,.31),(294,0,0,0)]),
curve([(0,0,0,0),(14,1,-1,-.4),(23,.75,1.5,1.1),(43,.14,-.7,1.75),(65,-.45,.78,.86),(82,.23,.22,1.23),(102,-.5,-1.6,-.35),(112,.32,.7,.13),(129,0,0,0),(162,0,0,0)])]
def prepare(label,start,end,keys):
    kt,kv=np.array(keys).T
    times=PchipInterpolator(kt,kv)(np.arange(end-start))
    raw=frames_of(label)
    src=np.arange(len(raw))
    p=CubicSpline(src,raw[:,:,:3],axis=0)(times)
    rotations=np.stack([RotationSpline(src,R.from_quat(raw[:,j,3:]))(times).as_quat() for j in range(len(names))],axis=1)
    return np.concatenate((p,rotations),axis=2)
data=[prepare(*x) for x in acts]
sideR=np.asarray(rig.side)=='r'
fore=idle[ri]
digitNames=('middle_','ring_','pinky_','index_')
locked=[(j,n) for j,n in enumerate(names) if n.endswith('_r') and n.startswith(digitNames)]
def influences(*prefixes):
    return np.array([sum(v for k,v in w.items() if k.endswith('_r') and k.startswith(prefixes)) for w in rig.W])[:,None]
tips=influences('middle_03','ring_03','pinky_03')
last=influences('pinky_02','pinky_03')
ends=influences('ring_03','middle_03')
thumb=influences('thumb_02','thumb_03')
fold=influences('middle_02','ring_02','pinky_02')
finger=influences('index_01','index_02','index_03')
in2=influences('index_02')
in3=influences('index_03')
m1=influences('middle_01','middle_02','middle_03')
r1=influences('ring_01','ring_02','ring_03')
cushion=np.array([sum(v for k,v in w.items() if k in ('hand_r','hand_l') or 'metacarpal' in k) for w in rig.W])[:,None]
def compute(f):
    k=0 if f<96 else 1 if f<390 else 2
    time=f-acts[k][1];state=data[k][time]
    pose={n:(row[:3],row[3:]) for n,row in zip(names,state)}
    trans=state[ri]
    center=reflect@trans[:3]
    m=rotation_of(trans)@armstart.T
    hand=R.from_quat(trans[3:])*R.from_quat(fore[3:]).inv()
    for j,n in locked:
        if n.startswith('index_'):
            pose[n]=((hand*from_gesture).apply(relaxed[j,:3]-relaxed[ri,:3])+trans[:3],(hand*from_gesture*R.from_quat(relaxed[j,3:])).as_quat())
        else:pose[n]=(hand.apply(idle[j,:3]-fore[:3])+trans[:3],(hand*R.from_quat(idle[j,3:])).as_quat())
    ws=driver.weights(pose)
    delta=np.zeros_like(P)
    for name,weight in ws.items():
        if weight>1.e-4 and name in shapes:delta+=shapes[name]*weight
    rm,tv=rig.pose_matrices(pose)
    x,_=rig.lbs(P+delta,rm,tv)
    x=x@reflect
    # Correct the knuckle silhouette in character space; blend to the soft tissue around it.
    local=(x-center)@m+basehand
    tipmix=ease(1.7,-1.5,local[:,0:1])
    local+=tips*tipmix*np.array([-1.04,-2.28,.24])
    local+=fold*np.array([-.36,-.50,.24])
    local+=finger*np.array([1.11,-.02,.61])
    local+=in2*np.array([.12,-.02,.09])
    local+=in3*np.array([-.15,.1,.58])
    local+=r1*np.array([-.08,-.04,.37])
    local+=m1*np.array([.03,-.22,-.26])
    local+=last*np.array([-.64,-1.09,.97])
    local+=thumb*np.array([-.48,-.93,.27])
    # R2 uses the same V9 surface and the same animation clock. Translate the hands in
    # view space, blend the correction gradually over the forearms, then adjust the fingers.
    handBlend=ease(12,27,local[:,1:2])
    local[sideR]+=handBlend[sideR]*np.array([.16,-.4,.78])
    local+=thumb*np.array([-.44,-.23,.25])
    local+=tips*np.array([-.47,.35,.03])
    local+=fold*np.array([-.03,.34,.10])
    local+=finger*np.array([.23,.02,-.25])
    support=1.-ease(394,407,f)*ease(504,486,f)
    local[~sideR]+=handBlend[~sideR]*np.array([-.26,-.28,.91])*support
    if k==2:
        # Optical offset of the near palm for the last, fully occluded movement.
        local[~sideR]+=ease(69,83,time)*ease(101,93,time)*np.array([-.06,-1.6,-2.2])
        local[~sideR]+=ease(67,79,time)*ease(85,79,time)*np.array([.78,.57,2.88])
    for _ in range(6):
        local+=.45*np.clip(cushion,0,1)*(rig.Lop@local-local)
    # Soft transition across the back of the hand when the display pose turns over.
    palm=ease(21.,26.,local[:,1:2])*ease(32.,28.,local[:,1:2])*sideR[:,None]
    for _ in range(7):
        local+=.47*palm*(rig.Lop@local-local)
    x=(local-basehand)@m.T+center
    d=gestures[k](time)
    d[2]-=2.8*ease(401,411,f)*ease(426,415,f)
    d[2]-=1.20*ease(237,275,f)*ease(322,294,f)
    d[2]-=.66*ease(398,409,f)*ease(424,415,f)
    d[2]-=3.47*ease(465,482,f)*ease(499,487,f)
    d[0]-=1.08*ease(453,480,f)*ease(503,488,f)
    osc=f*pi/109.
    d[:3]+=[.20*sin(osc*1.25),.11*cos(osc),.23*sin(osc-.45)]
    d[3:]+=[.37*sin(osc),.41*cos(osc*1.21),.21*sin(osc+.36)]
    extra=euler(*d[3:])
    x=(x-center)@extra.T+center+d[:3]
    h=m
    mat=extra@h
    origin=center+d[:3]-mat@basehand
    ca=camera[k](time)
    return x,mat,origin,ca
def bake():
    poses=[];rst=[];orig=[];cam=[]
    for f in range(552):
        x,m,o,c=compute(f)
        poses.append(x.astype('f'));rst.append(m);orig.append(o);cam.append(c)
    np.savez(out/'motion.npz',pos=np.stack(poses),rot=np.array(rst),off=np.array(orig),cam=np.array(cam),faces=F,uv=bind['uv'],sideR=sideR)
    print('Authored',len(poses),'frames',sum(sideR),'of',len(sideR))
if __name__=='__main__':bake()
