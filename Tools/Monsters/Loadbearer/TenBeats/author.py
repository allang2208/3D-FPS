"""Resonance. In-place skeleton, centimetres, -Y forward. No kinematic rock tracks."""
from pathlib import Path
import numpy as np,sys,json
from scipy.spatial.transform import Rotation as R
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares
from scipy.sparse import eye,kron,diags,vstack
root=Path(sys.argv[1]);b=root/'Master'
B=json.loads((b/'bind.json').read_text())
a={k:np.array(v[1],float) for k,v in B.items()}
names=list(B);parents={k:v[0] for k,v in B.items()}
basis=np.load(b/'layout.npz')['handBasis']
gripOffset=np.load(b/'hands.npz')['right_center']-a['hand_r']
rest=np.load(b/'rest.npy')
def frames(n):
    global N,f
    N=n;f=np.arange(n,dtype=float)
frames(253)
def split(data):return dict(zip(names,data.swapaxes(0,1)))
idle=split(np.load(b/'Hold.npy'));dual=split(np.load(b/'Hold.npz')['poses'])
def q(m,k):return m[k][:,:3,:3]
def loc(m,k):return q(m,k)@a[k]+m[k][:,:3,3]
def length(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(length(x)[...,None],1.e-8)
def dot(x,y):return (x*y).sum(-1)
def tr(x):return x.swapaxes(-1,-2)
def turn(x):return R.from_rotvec(np.radians(x)).as_matrix()
def deg(x):return np.degrees(R.from_matrix(x).as_rotvec())
def rot(x):return R.from_euler('xyz',x,degrees=True).as_matrix()
def guide(u,v):
    u,v=unit(u),unit(v)
    c=np.cross(u,v)
    return R.from_rotvec(unit(c)*np.arctan2(length(c),dot(u,v))[...,None]).as_matrix()
def smooth(t):
    t=np.clip(t,0.,1.)
    return t*t*t*(10.+t*(-15.+6.*t))
def envelope(i,j):return smooth((f-i)/(j-i))
def pulse(i,j,k,l):return envelope(i,j)*(1.-envelope(k,l))
def line(keys):
    z=np.array(keys,float)
    return PchipInterpolator(z[:,0],z[:,1:],axis=0)(np.clip(f,z[0,0],z[-1,0]))
def mix(A,B,t):return turn(deg(B@tr(A))*t[:,None])@A
def put(m,k,r,pos=None):
    p=parents[k]
    if pos is None:pos=loc(m,p)+q(m,p)@(a[k]-a[p])
    M=np.tile(np.eye(4),(N,1,1))
    M[:,:3,:3]=r;M[:,:3,3]=pos-r@a[k]
    m[k]=M
def carry(m,src,k):
    if k in m:return
    p=parents[k];carry(m,src,p)
    m[k]=m[p]@np.linalg.inv(src[p])@src[k]

def rz(a):
    return R.from_euler('z',a[:,None],degrees=True).as_matrix()
def rx(a):
    return R.from_euler('x',a[:,None],degrees=True).as_matrix()
def mv(r,v):return (r@v[...,None])[...,0]
def stack(m):return np.stack([m[k] for k in names],axis=1)
def cycle(source,n):
    # Resample rotations on the sphere, not as raw 4x4 matrix entries.
    V=np.linspace(0,len(source)-1,n);i=np.minimum(np.floor(V).astype(int),len(source)-2)
    m={}
    for k,j in zip(names,range(len(names))):
        d=source[:,j];x=d[:,:3,:3];p=x@a[k]+d[:,:3,3]
        put(m,k,mix(x[i],x[i+1],V-i),p[i]+(p[i+1]-p[i])*(V-i)[:,None])
    return m
def solve_legs(body,feet,base):
    # One shared pelvic drop preserves both ankle contacts. Smooth the
    # extension limit to keep the hip from popping over a straight knee.
    center=loc(body,'pelvis');pelvis=q(body,'pelvis')
    z=center[:,2].copy()
    for side in 'lr':
        thigh,shin,foot=[k+'_'+side for k in ('thigh','calf','foot')]
        anchor=feet[side][0];delta=pelvis@(a[thigh]-a['pelvis'])
        span=length(a[shin]-a[thigh])+length(a[foot]-a[shin])-1.35
        reach=np.sqrt(np.maximum(0.,span**2-length((center+delta-anchor)[:,:2])**2))
        limit=anchor[:,2]+reach-delta[:,2]
        z=.5*(z+limit-np.sqrt((z-limit)**2+2.6**2))
    center[:,2]=z
    put(body,'pelvis',pelvis,center)
    for side in 'lr':
        top,leg,foot,toe=[k+'_'+side for k in ('thigh','calf','foot','ball')]
        ankle,shoe,digit,splay=feet[side]
        hip=center+pelvis@(a[top]-a['pelvis'])
        u=a[leg]-a[top];v=a[foot]-a[leg]
        d=unit(ankle-hip);span=length(ankle-hip)
        along=(span**2+dot(u,u)-dot(v,v))/(2*span)
        side_sign=1 if side=='l' else -1
        guide_knee=np.c_[side_sign*(.24+.07*splay),np.full(N,-1.),np.zeros(N)]
        pole=unit(guide_knee-d*dot(guide_knee,d)[:,None])
        first=d*along[:,None]+pole*np.sqrt(np.maximum(0.,dot(u,u)-along**2))[:,None]
        second=ankle-hip-first
        # Let the pole set the bend. Distribute axial rotation to avoid
        # overtwisting the inside of the thigh under the cloth.
        def align(k,bind,new,other,destination,part):
            reference=q(base,k)[0]
            swing=guide(reference@bind,new)@reference
            ir=unit(np.cross(new,destination))
            fixed=guide(swing@unit(np.cross(bind,other)),ir)@swing
            return mix(swing,fixed,np.full(N,part))
        put(body,top,align(top,u,first,v,second,.27))
        put(body,leg,align(leg,v,second,u,first,.34))
        put(body,foot,shoe)
        put(body,toe,digit)
def sole(side,ankle,roll,curl,yaw,lift,skin):
    foot,toe='foot_'+side,'ball_'+side
    flat=rz(yaw)
    spread=a[toe]-a[foot]
    axis=rz(yaw+np.degrees(np.arctan2(spread[0],-spread[1])))
    shoe=axis@rx(roll)@tr(axis)@flat
    digit=axis@rx(roll-curl)@tr(axis)@flat
    pivot=np.where((roll>0.)[:,None],flat@spread,axis@np.array([0.,17.,-a[foot][2]]))
    A=ankle+pivot-mv(shoe@tr(flat),pivot)
    B=A+shoe@spread
    V,W=skin
    r=W[:,names.index(foot)];s=W[:,names.index(toe)]
    idx=(r+s>.82)&(V[:,2]<11.)
    alpha=s[idx]/(s[idx]+r[idx])
    h=(shoe[:,2]@(V[idx]-a[foot]).T)+A[:,2,None]
    t=(digit[:,2]@(V[idx]-a[toe]).T)+B[:,2,None]
    A[:,2]+=lift-(h+(t-h)*alpha).min(1)+.14
    return A,shoe,digit,lift/19.
def surface(kind):
    data=np.load(b/(kind+'.npz'))
    return data['V'],data['W']
def walk(name):
    free=name!='Move'
    period=74 if free else 96
    frames(period+1)
    speed=156.8 if free else 100.8
    stride=speed*period/60.
    raw=np.load(b/'Burdened.npy') if not free else np.load(b/('Armed.npz' if name=='LeftStride' else 'March34.npz'))['poses']
    src=cycle(raw,N);m={'root':src['root']}
    skin=surface('unbound' if free else 'skin')
    theta=f*2.*np.pi/period
    weight=np.sin(theta+.07);load=np.cos(theta*2.-.68)
    hips=rot(np.c_[(-3.4 if free else 2.8)+1.65*np.cos(2*theta-.28),
        -.8+(3.6 if free else 3.)*weight,(1. if free else 3.)+(9.8 if free else 7.6)*np.cos(theta+.15)])
    center=np.c_[(-9. if free else -7.)-(12.3 if free else 13.4)*weight,
        (60. if free else 65.)+3.2*np.cos(theta*2.-1.02),
        (140.8 if free else 126.)-(4.4 if free else 5.1)*load+.7*np.cos(theta*4.-.1)]
    put(m,'pelvis',hips,center)
    feet={}
    for side in 'lr':
        sign=1. if side=='l' else -1.
        phase=(f/period+(0 if side=='l' else .5))%1.
        leave=.07 if free else .085
        land=.48
        u=np.clip((phase-leave)/(land-leave),0.,1.)
        travel=smooth(u)
        air=np.sin(np.pi*u)**2
        rocker=(phase+.122)%1.-.122
        roll=PchipInterpolator([-.122,-.085,0.,leave,.16,.25,.37,.441,land,.555,.72,.878],
            [0.,0.,9.,19.,20.,9.,-4.,-9.,-6.,0.,0.,0.])(rocker)
        yaw=(11. if sign>0 else -10.)-np.degrees(np.arctan2(*(a['ball_'+side]-a['foot_'+side])[:2]*[1.,-1.]))
        yaw=yaw+sign*3.1*air
        curl=np.maximum(roll,0.)*(1.-smooth((rocker-leave)/.17))
        lift=(19. if free else 15.5)*air*(1.-.19*np.cos(u*np.pi))
        centerline=56. if free else 60.
        at=np.c_[(-8.+sign*(39. if free else 42.))+sign*4.6*air,
            centerline+stride*(.5-(leave+land)*.5+phase-travel),f*0.+24.]
        feet[side]=sole(side,at,roll,curl,yaw,lift,skin)
    solve_legs(m,feet,idle)
    # The shoulder lags the weight transfer. Keep both hands, weapon
    # sockets and the back load coherent with the existing clips.
    yaw=-np.cos(theta-.11)*(2.3 if free else 4.7)
    tilt=np.sin(theta-.4)*1.9
    for k,d in [('spine',.54),('chest',1.),('neck',.56),('head',.22),
                ('clavicle_l',1.),('clavicle_r',.88)]:
        put(m,k,rot(np.c_[d*(1.2+.95*np.cos(2.*theta-.83)),tilt*d,yaw*d])@q(src,k))
    for k in names:carry(m,src,k)
    for k in names:m[k][-1]=m[k][0]
    return m
def track(pre,cycle_keys,post):
    # Absolute keys in the opening and the release, relative frame
    # offsets around the ten impacts in the middle.
    return line(pre+[(156+60*i+t,*values) for i in range(10) for t,*values in cycle_keys]+post)
def base_pose(src):
    return {k:np.repeat(y[:1],N,axis=0) for k,y in src.items()}
def support_legs(m,src):
    skin=surface('unbound')
    feet={}
    for side in 'lr':
        right=side=='r'
        enter=envelope(13,50) if right else envelope(51,78)
        exit=envelope(777,808) if right else envelope(797,829)
        moved=enter-exit
        h=(np.sin(np.pi*enter)**2+np.sin(np.pi*exit)**2)*17.
        anchor=loc(src,'foot_'+side)+moved[:,None]*([-22.,-51.,0.] if right else [7.,-28.,0.])
        roll=h*.38
        feet[side]=sole(side,anchor,roll,roll*.55,moved*(-15. if right else -9.),h,skin)
    solve_legs(m,feet,src)
def left_guard(m,src,ribs,extra):
    weight=pulse(13,56,762,827)
    for k,w in [('upperarm_l',.44),('lowerarm_l',.29),('hand_l',.26)]:
        d=ribs*[.18,.09,w]
        d[:,1]-=12.*weight
        d[:,0]-=8.*weight+extra
        put(m,k,rot(d)@q(src,k))
def channel_body(src):
    m={'root':src['root']}
    hip=track([(0,0,0,0),(18,-10,2,-15),(28,-21,-3,-23),
        (41,-2,5,-4),(58,-23,-13,-23),(71,-30,-22,-38),
        (88,-26,-22,-32),(109,-15,-9,-14),(118,-12,-7,-15)],
        [(-28,-8,-3,-13),(-17,5,5,-21),(-10,-1,-1,-14),(-3,-17,-15,-20),
         (2,-21,-20,-26),(9,-16,-15,-20),(20,-6,-3,-13)],
        [(735,-5,-4,-12),(758,4,5,-5),(789,-12,-1,-16),(835,0,0,0)])
    yaw=track([(0,0,0,0),(22,-1,-2,-21),(36,-7,-3,3),(55,4,-2,14),
        (70,11,-6,10),(108,3,-2,12),(120,1,-1,8)],
        [(-26,-1,0,0),(-17,-5,3,-15),(-12,-4,2,-12),(-4,4,-4,12),
         (1,7,-5,16),(11,4,-3,9),(20,0,0,2)],
        [(736,-2,0,0),(758,-4,2,-6),(799,1,0,-8),(838,0,0,0)])
    put(m,'pelvis',rot(yaw)@q(src,'pelvis'),loc(src,'pelvis')+hip)
    support_legs(m,src)
    ribs=track([(0,0,0,0),(24,4,-5,-29),(32,2,-5,-23),(44,-14,-2,5),(62,11,-5,20),
        (74,20,-8,18),(93,11,-3,23),(112,5,-1,16),(119,6,0,12)],
        [(-27,0,2,1),(-16,-9,5,-22),(-11,-9,5,-23),(-6,-4,3,-8),
         (-1,8,-4,17),(3,11,-5,23),(10,8,-2,17),(23,1,0,6)],
        [(739,-5,0,2),(761,-10,2,-4),(799,2,0,-14),(838,0,0,0)])
    impulse=track([(0,0,0,0),(23,1,0,-8),(43,-6,4,-3),(72,6,-4,6),(110,1,1,4)],
        [(-26,-3,0,-2),(-13,-6,4,-8),(-6,-5,3,-8),(1,6,-1,7),(6,5,-1,4),(21,0,0,0)],
        [(741,-3,2,-1),(774,1,1,-6),(835,0,0,0)])
    # A low-frequency weight change keeps the feet rooted without cloning the torso.
    breath=pulse(118,143,688,733)*np.sin((f-128.)*np.pi/94.)
    ribs+=breath[:,None]*[1.1,.95,1.7]
    for k,d in [('spine',.48*yaw+.52*ribs),('chest',ribs),('clavicle_r',ribs+impulse),
        ('clavicle_l',ribs*.59-impulse*.27)]:
        put(m,k,rot(d)@q(src,k))
    look=line([(0,0,0,0),(23,7,3,-18),(52,11,-4,8),(71,22,-7,17),
        (114,13,-4,12),(729,13,-4,12),(765,-3,0,-2),(838,0,0,0)])
    put(m,'neck',rot(look*.6+ribs*.28)@q(src,'neck'))
    put(m,'head',rot(look+ribs*.14)@q(src,'head'))
    left_guard(m,src,ribs,breath*1.5)
    return m
u=a['lowerarm_r']-a['upperarm_r']
v=a['hand_r']-a['lowerarm_r']
hinge=unit(np.cross(u,v))
bend=np.degrees(np.arccos(unit(u)@unit(v)))
ref=q(idle,'upperarm_r')[0]
palm=np.array([0.,-18.,-18.])
normal=unit(np.array([.17,.75,-.64]))
def fk(x,S):
    U=turn(x[:,:3])@ref
    D=U@turn((x[:,3]-bend)[:,None]*hinge)@turn(x[:,4,None]*unit(v))
    H=D@turn(x[:,5:])
    E=S+U@u;W=E+D@v;P=W+H@palm
    return U,D,H,E,W,P
def forearm(m):
    S=loc(m,'clavicle_r')+q(m,'clavicle_r')@(a['upperarm_r']-a['clavicle_r'])
    home=[0.,0.,0.,36.,-53.,2.,-6.,5.]
    knots=track([(0,*home),(23,-17,23,-26,56,-18,1,-2,2),(40,28,27,-10,92,-4,-3,-3,0),
        (58,-37,17,-14,61,17,1,-4,1),(71,-47,4,-1,43,33,0,-1,1),
        (94,-55,7,-8,99,44,2,-4,1),(114,-55,9,-6,98,47,0,-4,1)],
        [(-24,-39,20,-8,98,33,0,-4,0),(-12,-22,30,-14,84,14,0,-3,0),
         (-5,-40,20,-16,86,30,1,-3,0),(0,-50,6,-3,98,49,0,-2,0),
         (6,-51,10,-9,106,46,1,-1,-1),(19,-45,17,-13,95,37,0,-2,0)],
        [(737,-32,22,-8,90,27,0,-4,3),(765,-17,19,-23,72,11,1,-4,0),
         (795,-10,14,-27,66,-23,1,-4,2),(833,*home)])
    target=track([(0,-180,112,90),(16,-210,117,87),(25,-243,50,83),(34,-215,-12,126),
        (44,-178,8,212),(52,-191,-41,176),(63,-226,-78,103),
        (72,-233,-92,88),(111,-160,-144,133),(120,-167,-132,145)],
        [(-26,-186,-105,160),(-14,-243,-60,189),(-9,-251,-64,196),
         (-5,-222,-95,176),(-2,-179,-131,149),(0,-163,-142,136),
         (3,-163,-142,136),(9,-181,-122,145),(18,-194,-104,156)],
        [(735,-186,-88,170),(758,-186,-58,158),(778,-190,-16,111),
         (801,-193,62,93),(836,-180,112,90)])
    # The hand meets the outer shoulder of the stone and follows its
    # actual support edge around the fixed fulcrum. Same basis as RaiseStone.
    tilt=1.05*(1.-envelope(66,110))
    back=np.array([-.8660254038,.5,0.])
    wide=np.array([-.5,-.8660254038,0.])
    axis=np.array([0.,0.,1.])
    h=117.+21.*envelope(62,106)
    rail=np.array([-132.,-170.,1.1])+wide*(-3.)+back*40.
    grasp=rail+back*(h*np.sin(tilt)-1.*np.cos(tilt))[:,None]+axis*(h*np.cos(tilt)+1.*np.sin(tilt))[:,None]
    contact=pulse(55,68,113,128)
    target+=(grasp-target)*contact[:,None]
    impact=np.zeros(N)
    for i in range(10):
        t=156+i*60
        impact+=pulse(t-10,t,t+3,t+12)
    active=pulse(0,14,807,839)
    guard=1.-active
    force=1.+contact*5.+impact*17.
    wanted=unit(-back+np.c_[f*0.,f*0.,-.14+.47*contact*np.sin(tilt)])
    def err(x):
        U,D,H,E,W,P=fk(x,S)
        pos=lambda a:np.maximum(a,0.)
        cuff=W+np.array([-21.,0.,-40.])+11.*unit(E-W)
        free=pulse(43,64,757,788)
        elbow_clear=pos(E[:,0]-S[:,0]+26.)
        return np.column_stack([(P-target)*force[:,None]/8.,
           (H@normal-wanted)*(.35+contact*5.+impact*13.)[:,None],
           (x-knots)/[45.,42.,45.,38.,26.,8.,8.,8.],
           (x-home)*guard[:,None],pos(19.-x[:,3]),pos(x[:,3]-121.),
           pos(abs(x[:,4])-54.)*1.3,pos(length(x[:,5:])-9.)*2.2,
           pos(28.-dot(W+H@[15.,-5.,-15.]-[-132.,-170.,1.1],back))*(contact*envelope(82,100)+impact)*.55,
           elbow_clear*.53,pos(62.-length(E-loc(m,'head'))),pos(68.-length(P-loc(m,'head'))),
           pos(length(cuff-[-132.,-170.,15.])-213.)*free*.37,
           pos(44.-W[:,2])*.7,pos(41.-length(W-loc(m,'calf_r')))*.35])
    size=knots.size
    operators=[diags(c,np.arange(len(c))*8,shape=(size-8*(len(c)-1),size))
        for c in ([-1.,1.],[1.,-2.,1.],[-1.,3.,-3.,1.])]
    jac=vstack([kron(eye(N),np.ones((err(knots).shape[1],8))),*(abs(o) for o in operators)],format='csr')
    def loss(z):
        return np.r_[err(z.reshape(N,8)).ravel(),.11*(operators[0]@z),.78*(operators[1]@z),1.03*(operators[2]@z)]
    result=least_squares(loss,knots.ravel(),jac_sparsity=jac,max_nfev=48,ftol=1.6e-5,diff_step=1e-5)
    x=home+(result.x.reshape(N,8)-home)*active[:,None]
    U,D,H,E,W,P=fk(x,S)
    for k,r in zip(('upperarm_r','lowerarm_r','hand_r'),(U,D,H)):put(m,k,r)
    return x
def articulate(m,src,breaking=False):
    spread=[[-31.,-25.,-10.],[-6.,4.,0.],[7.,6.,0.],
        [-3.,-5.,3.],[5.,0.,0.],[4.,0.,0.],[-2.,0.,1.],[7.,0.,0.],[4.,0.,0.],
        [1.,4.,0.],[6.,0.,0.],[5.,0.,0.],[3.,10.,1.],[8.,0.,0.],[7.,0.,0.]]
    hook=[[-27.,-15.,-7.],[-8.,10.,4.],[6.,15.,0.],
        [25.,2.,0.],[25.,0.,0.],[20.,1.,0.],[19.,4.,0.],[30.,0.,1.],[28.,0.,0.],
        [23.,3.,0.],[33.,1.,0.],[25.,0.,1.],[17.,-2.,0.],[26.,2.,0.],[24.,0.,0.]]
    hit=np.zeros(N)
    if not breaking:
        for i in range(10):
            t=156+i*60
            hit+=pulse(t-14,t-2,t+3,t+15)
    for i,left in enumerate(np.load(b/'hands.npz')['keys'].tolist()):
        k=left[:-1]+'r';p=parents[k]
        old=tr(q(src,p))@q(src,k)
        j=i//3
        off=[0,1,2,4,5][j]
        palm_open=1.-envelope(6+off,25+off) if breaking else pulse(43+off,58+off,756+off,779+off)
        curl=np.zeros(N) if breaking else pulse(62-off,75-off,110+off,124+off)
        open_r=rot(np.array(spread[i])+hit[:,None]*([0.,0.,0.] if i<3 else [14. if i%3==0 else 3.,0.,0.]))
        stone=mix(open_r,np.broadcast_to(rot(hook[i]),open_r.shape),curl)
        put(m,k,q(m,p)@mix(old,stone,palm_open))
def smooth3(a,b):
    u=np.clip((f-a)/(b-a),0.,1.)
    return u*u*(3.-2.*u)
def stumble(src):
    # Backward root travel comes from the server, in sync with StepBack.
    # Place every print in world coordinates and remove that travel once.
    move=72.*smooth3(4,29)+82.*smooth3(21,53)+46.*smooth3(46,78)
    m={'root':src['root']}
    shift=line([(0,-17,-16,-25),(6,-9,-9,-24),(16,4,8,-10),(25,16,9,-23),
        (37,-8,-1,-13),(49,-18,5,-34),(61,2,8,-18),(75,14,3,-39),
        (88,-6,-4,-43),(107,-11,-4,-38),(130,-7,2,-29),(158,0,4,-6),(179,0,0,0)])
    tilt=line([(0,8,-4,13),(12,-10,4,-14),(26,-7,6,-22),(39,7,-2,5),(53,16,-8,18),
        (66,3,4,2),(83,14,6,-13),(118,11,5,-9),(155,1,-2,1),(180,0,0,0)])
    put(m,'pelvis',rot(tilt)@q(src,'pelvis'),loc(src,'pelvis')+shift)
    feet={};skin=surface('unbound')
    for side in 'lr':
        if side=='l':
            path=line([(0,43,72,0,0),(5,43,72,0,0),(17,52,135,24,-8),(28,46,188,0,-13),
                (43,46,188,0,-13),(59,55,247,26,-3),(73,42,301,0,6),(146,42,301,0,6),(159,36,300,3,0),(180,36,300,0,0)])
        else:
            path=line([(0,-73,-32,0,0),(7,-73,-32,0,0),(17,-70,14,13,-4),
                (31,-62,86,24,-9),(44,-61,153,0,-11),(61,-61,153,0,-11),
                (77,-66,211,14,6),(88,-63,231,0,7),(136,-63,231,0,7),(144,-56,223,6,3),(153,-51,219,0,0)])
        X,Y,Z,roll=path.T
        anchor=np.c_[X,Y-move,24.+f*0.]
        feet[side]=sole(side,anchor,roll,np.maximum(0.,roll)*.55,(-14 if side=='r' else -7)*pulse(0,15,130,172),Z,skin)
    solve_legs(m,feet,src)
    ribs=line([(0,10,-6,17),(5,3,-3,8),(15,-34,8,-28),(24,-37,12,-40),
        (38,-3,4,-5),(52,20,-12,19),(63,6,-2,12),(78,22,10,-12),(93,29,13,-22),
        (110,24,7,-15),(124,26,6,-10),(144,11,2,-9),(166,-5,-2,2),(180,0,0,0)])
    head=line([(0,12,-4,7),(9,-7,6,-12),(21,-43,11,-29),(34,-19,3,-18),(57,23,-10,12),
        (72,13,2,0),(92,37,9,-16),(113,28,6,-12),(128,19,-1,-9),(159,-8,0,2),(180,0,0,0)])
    for k,d in [('spine',tilt*.5+ribs*.5),('chest',ribs),('neck',head*.6+ribs*.32),
                ('head',head),('clavicle_l',ribs*.72),('clavicle_r',ribs*.8)]:
        put(m,k,rot(d)@q(src,k))
    # Left palm and haft remain one unit. The right forearm first flies
    # out, then catches the grip under the cuff before the knees buckle.
    counter=line([(0,-8,-11,-3),(14,18,-27,-16),(27,27,-32,-13),(43,6,-22,0),
        (73,-8,-16,9),(100,-6,-11,3),(143,-6,-10,4),(176,0,0,0)])
    counter[:,1]-=12.*pulse(60,87,116,152)
    for k,scale in [('upperarm_l',1.),('lowerarm_l',.8),('hand_l',.8)]:
        put(m,k,rot(counter*scale)@q(src,k))
    x=line([(0,-49,11,-8,104,51,3,-6,-1),(11,-70,24,8,64,30,1,-5,2),
        (21,-66,51,-5,42,8,-2,-3,4),(33,-32,53,-16,51,-15,0,-5,3),
        (56,-35,45,-22,79,-19,3,-5,2),(74,-8,34,-25,61,-20,3,-4,5),
        (91,-24,23,-37,84,-15,3,-3,5),(126,-17,24,-27,76,-31,0,-6,5),
        (150,-11,13,-17,53,-38,1,-6,5),(177,0,0,0,36,-53,2,-6,5)])
    S=loc(m,'clavicle_r')+q(m,'clavicle_r')@(a['upperarm_r']-a['clavicle_r'])
    U,D,H,E,W,P=fk(x,S)
    lift=rot(np.c_[0.*f,14.*pulse(58,86,117,154),0.*f])
    for k,r in zip(('upperarm_r','lowerarm_r','hand_r'),(U,D,H)):put(m,k,lift@r)
    articulate(m,src,True)
    return complete(m,src,False)
def complete(m,src,both):
    for k in names:carry(m,src,k)
    # Local-space easing preserves limb lengths on the last few frames.
    previous=m.copy()
    weight=envelope(N-15,N-1)
    if both:weight+=1.-envelope(0,9)
    for k in names[1:]:
        p=parents[k]
        before=np.linalg.inv(previous[p])@previous[k]
        after=np.linalg.inv(src[p])@src[k]
        local=mix(before[:,:3,:3],after[:,:3,:3],weight)
        start=before[:,:3,:3]@a[k]+before[:,:3,3]
        stop=after[:,:3,:3]@a[k]+after[:,:3,3]
        pos=start+(stop-start)*weight[:,None]
        put(m,k,q(m,p)@local,loc(m,p)+mv(q(m,p),pos-a[p]))
    return m
def write(name,m,manifest):
    side='r' if name=='Move' else 'l'
    np.savez_compressed(b/(name+'.npz'),poses=stack(m),axeP=loc(m,'grip_'+side),axeR=q(m,'grip_'+side)@rest)
    metadata=dict(frames=N,fps=60,seconds=(N-1)/60.)
    if name.endswith('Resonance'):metadata.update(contacts=list(range(156,756,60)),end=756)
    if name.endswith('StoneBreak'):metadata['travel_cm']=200.
    if name in ('Move','Stride','LeftStride'):
        speed=100.8 if name=='Move' else 156.8
        metadata.update(cm_s=speed,travel_cm=speed*(N-1)/60.)
    manifest[name]=metadata
    print(name,metadata,flush=True)
def main():
    manifest={}
    for name in ('Move','Stride','LeftStride'):write(name,walk(name),manifest)
    frames(841)
    params=None
    for name,source in [('Resonance',idle),('LeftResonance',dual)]:
        src=base_pose(source);m=channel_body(src)
        if params is None:params=forearm(m)
        else:
            S=loc(m,'clavicle_r')+q(m,'clavicle_r')@(a['upperarm_r']-a['clavicle_r'])
            U,D,H,E,W,P=fk(params,S)
            for k,r in zip(('upperarm_r','lowerarm_r','hand_r'),(U,D,H)):put(m,k,r)
        articulate(m,src)
        write(name,complete(m,src,True),manifest)
    frames(181)
    for name,source in [('StoneBreak',idle),('LeftStoneBreak',dual)]:
        write(name,stumble(base_pose(source)),manifest)
    (root/'Receipts/motion.json').write_text(json.dumps(manifest,indent=2))
if __name__=='__main__':main()
