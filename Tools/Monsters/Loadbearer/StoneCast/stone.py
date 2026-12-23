"""Two-phase chained stone attack. FK is in cm at 60 Hz, character facing -Y."""
from pathlib import Path
import sys,json,numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.optimize import least_squares
from scipy.sparse import diags,eye,kron,vstack
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
root=Path(sys.argv[1]);b=root/'Master'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Unbound'))
from bonds import swing
bind=json.loads((b/'bind.json').read_text());names=list(bind)
a={s:np.array(v[1],float) for s,v in bind.items()}
parent={s:v[0] for s,v in bind.items()}
old=np.load(b/'RestSource.npz')
H=np.load(b/'hands.npz')
mount=json.loads((b/'mount.json').read_text())
basis=np.load(b/'layout.npz')['handBasis']
def parts(x):return dict(zip(names,x.swapaxes(0,1)))
def collect(m):return np.stack([m[k] for k in names],1)
def q(m,k):return m[k][...,:3,:3]
def loc(m,k):return q(m,k)@a[k]+m[k][...,:3,3]
def tr(r):return r.swapaxes(-2,-1)
def mv(r,v):return np.einsum('...ij,...j->...i',r,v)
def norm(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(1.e-9,norm(x)[...,None])
def dot(x,y):return (x*y).sum(-1)
def angle(x,y):return np.degrees(np.arccos(dot(unit(x),unit(y)).clip(-1.,1.)))
def turn(d):return Rot.from_rotvec(np.deg2rad(d)).as_matrix()
def euler(d):return Rot.from_euler('xyz',d,degrees=True).as_matrix()
def aim(x,y):
    u,v=unit(x),unit(y)
    return turn(unit(np.cross(u,v))*angle(x,y)[...,None])
def mix(U,V,x):return turn(np.degrees(Rot.from_matrix(V@tr(U)).as_rotvec())*x[:,None])@U
def blend(u,v,x):return u+(v-u)*x[:,None]
def ramp(f,i,j):
    z=np.clip((f-i)/(j-i),0.,1.)
    return z*z*z*(10-15*z+6*z*z)
def curve(f,rows):
    d=np.array(rows,float)
    return PchipInterpolator(d[:,0],d[:,1:],axis=0)(np.clip(f,d[0,0],d[-1,0]))
def put(k,r,p):
    M=np.tile(np.eye(4),(len(r),1,1));M[:,:3,:3]=r;M[:,:3,3]=p-r@a[k]
    return M
def place(m,k,r):
    p=parent[k];m[k]=put(k,r,loc(m,p)+q(m,p)@(a[k]-a[p]))
def local(m,k,r):place(m,k,q(m,parent[k])@r)
def rel(m,k):return tr(q(m,parent[k]))@q(m,k)
def follow(m,k,src):m[k]=m[parent[k]]@np.linalg.inv(src[parent[k]])@src[k]
def triad(x,side):
    e=unit(x);n=unit(np.cross(x,side))
    return np.stack([e,np.cross(n,e),n],-1)

from scipy.spatial.transform import RotationSpline
N=157;f=np.arange(N);lock=22;plant=72
stride=84.;nominal=450.;span=105.
def line(rows):return curve(f,rows)
def ease(i,j):return ramp(f,i,j)
def pulse(i,j,k,l):return ease(i,j)*(1.-ease(k,l))
def track(rows):return line(rows)[:,0]
step=stride*ease(lock,53)
shift=np.c_[f*0.,-step,f*0.]
idle=np.load(b/('V24_Hold.npy' if (b/'V24_Hold.npy').exists() else 'Hold.npy'))[0]
R0=parts(np.tile(idle,(N,1,1,1)))
m={k:v.copy() for k,v in R0.items()}
hand_keys=H['keys'].tolist()
gripOffset=H['right_center']-a['hand_r']
def grip(m):
    W=q(m,'hand_r')
    return loc(m,'hand_r')+W@gripOffset,W@basis
def chain_end(m):
    G,D=grip(m)
    return G+40*D[:,:,2]
def length_err(m,anchors):return norm(chain_end(m)-anchors)
def leg(m,src,side,w):
    hi,lo,ank,toe=[tag+'_'+side for tag in ('thigh','calf','foot','ball')]
    hip=loc(m,'pelvis')+q(m,'pelvis')@(a[hi]-a['pelvis'])
    off=loc(src,ank)-hip;d=unit(off)
    U,V=a[lo]-a[hi],a[ank]-a[lo]
    L=np.clip(norm(off),abs(norm(U)-norm(V))+.2,norm(U)+norm(V)-.2)
    along=(L**2+dot(U,U)-dot(V,V))/(2*L)
    guide=np.broadcast_to([-.33 if side=='r' else .49,-1.,0.],off.shape)
    pole=unit(guide-d*dot(guide,d)[:,None])
    knee=hip+d*along[:,None]+pole*np.sqrt(np.maximum(0,dot(U,U)-along**2))[:,None]
    u,v=knee-hip,hip+d*L[:,None]-knee
    top=triad(u,v)@triad(U,V).T
    low=triad(v,-u)@triad(V,-U).T
    place(m,hi,mix(q(src,hi),top,w))
    place(m,lo,mix(q(src,lo),low,w))
    place(m,ank,q(src,ank));follow(m,toe,src)
def arm_parts(side):
    joints=[s+'_'+side for s in ('upperarm','lowerarm','hand','middle_01')]
    f,g,p=np.diff([a[k] for k in joints],axis=0)
    return f,g,p,unit(np.cross(f,g)),angle(f,g)
F,G,palm,hinge,bend=arm_parts('r')
# Encode only two independent upper-arm tilt angles, a twist about the humerus,
# the elbow hinge, forearm pronation and wrist deviation in hand space.
def forward(x,side='r'):
    f,g,p,N,base=arm_parts(side)
    v=unit(f)
    u=mv(turn(np.c_[x[:,:2],np.zeros(len(x))]),v)
    A=turn(u*x[:,2,None])@aim(v,u)
    B=A@turn((x[:,3]-base)[:,None]*N)@turn(x[:,4,None]*unit(g))
    C=B@turn(x[:,5:8])
    return A,B,C
def pose_arm(m,x,side):
    for k,r in zip(('upperarm','lowerarm','hand'),forward(x,side)):place(m,k+'_'+side,r)

def trunk():
    # The movement capsule advances once. Both feet are authored in floor space,
    # then the same moving frame is subtracted for the in-place UE clip.
    sweep=pulse(0,14,135,156)
    W=line([(0,-12,61,142),(14,-22,65,119),(24,-36,64,108),(33,-39,58,105),
        (41,-23,47,113),(47,0,42,126),(54,12,38,132),(61,18,26,123),
        (67,20,15,108),(73,15,11,99),(79,13,12,102),(90,7,26,113),
        (103,-18,42,125),(116,-31,54,119),(130,-20,63,130),(146,-9,63,144),(156,-12,61,142)])
    W=blend(loc(R0,'pelvis'),W,sweep)
    rot=line([(0,-4,-2,1),(16,4,-3,-11),(28,6,-5,-24),(39,1,-4,-30),
        (45,-3,-3,-18),(51,-5,0,5),(59,1,1,23),(69,10,4,28),(81,11,3,26),
        (93,5,1,16),(108,-3,-4,-9),(120,0,-4,-16),(137,-4,-3,4),(156,-4,-2,1)])
    R=mix(q(R0,'pelvis'),euler(rot),sweep)
    shoes=R0.copy()
    adjust=np.zeros(N)
    for s in ('l','r'):
        foot,ball,thigh,calf=[k+'_'+s for k in ['foot','ball','thigh','calf']]
        if s=='l':
            # Reach forward, brace for the downstroke, gather only on the return.
            off=line([(0,0,0,0,0,0),(18,0,0,0,0,0),(23,5,-5,7,12,-4),
                (30,19,-71,30,16,-11),(36,24,-147,22,4,-15),
                (40,24,-178,7,-5,-18),(43,23,-190,0,-3,-17),(46,23,-190,0,0,-17),
                (104,23,-190,0,0,-17),(110,25,-178,9,12,-14),(119,18,-115,19,11,-6),
                (126,2,-86,2,3,0),(129,0,-84,0,0,0)])
        else:
            off=line([(0,0,0,0,0,0),(36,0,0,0,0,0),(44,0,-3,0,11,5),
                (57,3,-9,0,25,12),(71,4,-11,0,29,13),(78,1,-14,3,30,12),
                (85,-7,-39,18,22,7),(93,-6,-76,8,3,1),(97,0,-84,0,0,0)])
        sole=np.load(b/'unbound.npz')
        r=euler(np.c_[off[:,3],f*0.,off[:,4]])@q(R0,foot)
        dst=loc(R0,foot)+off[:,:3]-shift
        pts=sole['V'][sole['W'][:,[names.index(foot),names.index(ball)]].sum(1)>.66]-a[foot]
        dst[:,2]+=(q(R0,foot)[:,2,:]@pts.T).min(1)-(r[:,2,:]@pts.T).min(1)
        h=W+R@(a[thigh]-a['pelvis'])
        maxL=norm(a[thigh]-a[calf])+norm(a[calf]-a[foot])-2.
        available=np.sqrt(np.maximum(0,maxL**2-norm((dst-h)[:,:2])**2))
        adjust=np.maximum(adjust,h[:,2]-dst[:,2]-available)
        shoes[foot]=put(foot,r,dst);follow(shoes,ball,R0)
    W[:,2]-=np.maximum(adjust,gaussian_filter1d(adjust,1.5))
    m['pelvis']=put('pelvis',R,W)
    for s in 'rl':leg(m,shoes,s,pulse(0,15,133,156))
    def tilt(k,rows):
        place(m,k,mix(q(R0,k),euler(line(rows)),sweep))
    tilt('spine',[(0,-13,-2,0),(17,0,-8,-20),(29,6,-13,-29),(43,-12,-9,-40),
        (51,-19,-5,-14),(58,-10,3,15),(66,6,7,33),(75,16,6,32),(89,10,1,22),
        (103,-5,-6,1),(117,-3,-6,-18),(132,-14,-3,2),(156,-13,-2,-2)])
    tilt('chest',[(0,-22,-3,-7),(15,-7,-12,-18),(24,4,-15,-35),(34,-9,-12,-46),
        (44,-27,-7,-54),(50,-32,-6,-38),(55,-26,0,-12),(61,-12,4,18),
        (67,5,8,37),(73,18,7,42),(78,20,5,36),(90,8,0,27),(102,-9,-7,4),
        (116,-8,-10,-25),(129,-22,-6,-11),(143,-23,-4,-4),(156,-22,-3,-7)])
    tilt('neck',[(0,-15,-2,-4),(22,-10,-9,-12),(46,-13,-3,-21),(59,-10,2,6),
        (76,4,4,19),(91,-2,0,13),(112,-12,-3,-8),(135,-16,-1,-3)])
    tilt('head',[(0,-7,0,-1),(25,-6,-6,-4),(45,-7,-4,0),(58,-4,-1,3),
        (72,7,3,5),(83,12,3,9),(106,-4,-1,-3),(121,-7,-4,0),(137,-7,0,-1)])
    tilt('clavicle_r',[(0,-12,-9,-6),(17,0,-12,-25),(27,-5,-6,-39),(40,-19,10,-52),
        (47,-28,21,-50),(55,-27,26,-14),(60,-16,24,16),(66,5,13,42),
        (74,13,0,53),(85,12,-4,40),(100,-7,-6,10),(116,-6,-12,-21),
        (130,-19,-6,-17),(146,-11,-8,-5)])
    tilt('clavicle_l',[(0,-15,4,3),(21,-6,-8,-10),(40,-14,-28,-41),(50,-22,-31,-46),
        (62,-3,0,20),(77,13,3,46),(97,1,1,12),(118,-8,-2,-14),(138,-14,4,3)])
    for k in ('stele','crown','apron_01','apron_02'):follow(m,k,R0)
    # The free arm counters the windup, tucks to let the stone pass and opens on recovery.
    left=line([(0,0,0,0),(19,84,-82,-59),(37,72,-137,6),(46,42,-155,17),
        (56,54,-124,6),(67,62,-61,-54),(79,91,-28,-55),(92,103,-62,-49),
        (110,66,-117,-18),(126,54,-107,-43),(139,52,-81,-65)])
    left=blend(loc(R0,'hand_l')-loc(R0,'upperarm_l'),left,pulse(0,17,129,156))
    u,v,_,_,_=arm_parts('l')
    d=unit(left);L=norm(left).clip(80,norm(u)+norm(v)-2)
    pole=np.tile([1.,.65,-.56],(N,1));t=unit(pole-d*dot(pole,d)[:,None])
    proj=(dot(u,u)+L*L-dot(v,v))/(2*L)
    U=d*proj[:,None]+t*np.sqrt(np.maximum(0,dot(u,u)-proj**2))[:,None];V=d*L[:,None]-U
    A=triad(U,V)@triad(u,v).T
    B=triad(V,-U)@triad(v,-u).T
    C=triad(V,np.tile([-.5,0.,1.],(N,1)))@triad(a['middle_01_l']-a['hand_l'],H['left'][:,1]).T
    B=mix(B,aim(C@v,V)@C,np.full(N,.80))
    for k,r in zip(['upperarm_l','lowerarm_l','hand_l'],[A,B,C]):
        local(m,k,mix(rel(R0,k),tr(q(m,parent[k]))@r,pulse(0,21,127,156)))
    for j,k in enumerate(hand_keys):
        finger=H['left_digits'][j]
        if j%3:finger=np.linalg.inv(H['left_digits'][j-1])@finger
        close=.27+.21*pulse(4,16,24,40)-.09*pulse(25,37,50,57)+.32*pulse(50,66,80,100)
        local(m,k,mix(rel(R0,k),turn(close[:,None]*np.degrees(Rot.from_matrix(finger[:3,:3]).as_rotvec())),sweep))
    for k in ['grip_l']+[f'chain_0{i}' for i in range(1,6)]:follow(m,k,R0)
trunk()
S=loc(m,'clavicle_r')+q(m,'clavicle_r')@(a['upperarm_r']-a['clavicle_r'])

def solve_arm(short=False):
    start=np.load(b/'right_fk.npz')['hold'][0]
    ref=q(R0,'upperarm_r')[0]
    K=np.r_[0.,0.,0.,start[3:]]
    # The hand leads the sling. Brake before the tip hits. Counter-rotate the
    # shoulder only after the stone has rebounded, pulling back along the floor.
    w= pulse(2,16,130,154)
    wish=line([(0,-136,-108,117),(12,-151,-119,100),(20,-195,-98,135),
        (29,-242,-45,208),(37,-231,12,282),(46,-174,19,348),
        (51,-127,-43,373),(55,-101,-106,337),(60,-88,-195,263),
        (65,-58,-243,158),(69,-32,-225,105),(72,-20,-209,98),(79,-24,-197,94),
        (88,-54,-212,108),(96,-75,-213,116),(107,-141,-142,137),
        (119,-203,-50,144),(129,-179,-74,130),(144,-136,-108,117)])
    ring=line([(0,-124,-171,128),(14,-165,-164,113),(23,-236,-112,148),
        (32,-280,-14,225),(38,-252,60,297),(47,-172,69,386),
        (53,-130,-20,405),(59,-92,-172,326),(63,-75,-245,269),
        (68,-36,-278,191),(72,-29,-280,142),(79,-29,-282,138),
        (89,-36,-272,130),(99,-109,-248,140),(110,-198,-147,140),
        (119,-247,-85,131),(134,-158,-151,132),(156,-124,-171,128)])
    elbow=line([(0,-118,-6,158),(13,-154,21,120),(23,-195,55,123),
        (32,-213,66,176),(41,-199,39,239),(48,-149,-8,276),
        (54,-103,-70,290),(60,-72,-124,248),(67,-30,-149,188),
        (72,-10,-155,151),(83,-22,-163,134),(96,-85,-130,161),
        (113,-177,2,162),(125,-163,25,145),(147,-118,-6,158)])
    flex=track([(0,62),(14,74),(25,78),(33,85),(43,91),(55,76),
         (62,37),(65,24),(69,36),(76,57),(88,58),(99,67),(118,84),(139,59),(156,62)])
    ext=unit(line([(0,0,-.68,.75),(15,-.22,-.69,.72),(26,-.66,-.22,.61),
        (37,-.53,.55,.6),(47,-.19,.89,.37),(53,-.19,.64,.79),
        (61,-.04,-.11,.99),(68,0,-.69,.72),(76,0,-.77,.64),(90,-.06,-.74,.67),
        (106,-.37,-.33,.9),(119,-.68,.1,.65),(136,-.22,-.60,.8),(156,0,-.67,.74)]))
    if short:
        # The close throw checks the fist higher. The stroke stays identical
        # through the aim lock and the support foot's approach.
        back=pulse(41,64,90,118)[:,None]
        wrist2=line([(41,-194,-10,290),(54,-117,-80,350),(60,-111,-151,293),
            (66,-106,-177,252),(72,-87,-177,225),(79,-76,-170,213),
            (90,-90,-163,190),(104,-134,-138,142),(118,-188,-68,149)])
        ring2=line([(41,-218,38,328),(54,-125,-70,405),(61,-106,-169,332),
            (66,-93,-196,298),(72,-68,-207,254),(78,-65,-208,241),
            (88,-89,-204,219),(101,-154,-173,174),(118,-216,-90,132)])
        elbow2=line([(41,-204,39,239),(54,-120,-80,301),(61,-67,-117,250),
            (69,-36,-124,186),(78,-44,-131,159),(92,-73,-99,140),(111,-174,-8,148)])
        wish=wish*(1.-back)+wrist2*back
        ring=ring*(1.-back)+ring2*back
        elbow=elbow*(1.-back)+elbow2*back
        flex+=back[:,0]*(track([(47,88),(61,77),(72,97),(89,98),(110,80)])-flex)
    def fk(x):
        U=turn(x[:,:3])@ref
        V=U@turn((x[:,3]-bend)[:,None]*hinge)@turn(x[:,4,None]*unit(G))
        T=V@turn(x[:,5:])
        E=S+U@F;W=E+V@G
        p=W+T@gripOffset
        return U,V,T,E,W,p,T@basis[:,2]
    def gap(p,a,b):
        d=b-a
        t=(dot(p-a,d)/np.maximum(.1,dot(d,d))).clip(0,1)
        return norm(p-a-t[:,None]*d)
    pos=lambda x:np.maximum(0.,x)
    face=loc(m,'head')+q(m,'head')@[-1.,-18.,-4.]
    rear=loc(m,'chest')
    left=loc(m,'hand_l')
    snap=pulse(57,65,69,76)
    aim_eye=pulse(61,69,83,96)
    def terms(x):
        U,V,T,E,W,p,d=fk(x)
        C=p+40*d
        prox=angle((aim(q(m,'clavicle_r')@F,E-S)@q(m,'clavicle_r'))@hinge,U@hinge)
        elbow_bias=(.05+.05*pulse(54,66,90,104) if short else np.full(N,.05))
        return np.column_stack([(W-wish)/[17.,16.,16.],(E-elbow)*elbow_bias[:,None],
            pos(E[:,2]-S[:,2]-56.)*pulse(62,70,89,102)*.32,
            (p-[ -48.,-186.,235.])*pulse(57,67,83,99)[:,None]*(.24 if short else 0.),
            (C-ring)*(.031+.121*aim_eye[:,None]),(d-ext)*4.,
            (x[:,3]-flex)*(.09+.078*snap),
            pos(x[:,3]-114.),pos(22.-x[:,3]),pos(prox-62.)*.66,prox/76.,
            pos(abs(x[:,4])-72.)*.86,x[:,4]/75.,x[:,5:]/[22.,20.,19.],
            pos(norm(x[:,5:])-23.),pos(angle(W-E,T@palm)-20.)*.98,
            pos(60.-gap(face,E,W)),pos(55.-gap(face,p-31*d,C)),pos(62.-norm(E-face)),
            pos(55.-norm(E-rear)),pos(58.-norm(p-left)),
            pos(23.-(p[:,2]-np.abs(d[:,2])*37.)),pos(52.-norm(W-loc(m,'calf_l'))),
            pos(48.-norm(p-loc(m,'calf_r')))])*w[:,None]
    seed=np.tile(K,(N,1))
    source=aim(unit(ref@F),unit(elbow-S))
    seed[:,:3]=np.degrees(Rot.from_matrix(source).as_rotvec())*w[:,None]
    seed[:,3]+=(flex-K[3])*w
    size=seed.size;use=slice(3*8,(N-3)*8)
    if short:
        seed=np.load(b/'arm.npy')
        seed[:,3]+=pulse(46,66,91,113)*(flex-seed[:,3])
        use=slice(41*8,118*8)
    A=[diags(c,np.arange(len(c))*8,shape=(size-8*(len(c)-1),size)) for c in ([-1.,1.],[1.,-2.,1.],[-1.,3.,-3.,1.])]
    J=vstack([kron(eye(N),np.ones((terms(seed).shape[1],8))),*(abs(o) for o in A)],format='csr')[:,use]
    def loss(x):
        raw=seed.ravel().copy();raw[use]=x
        return np.r_[terms(raw.reshape(N,8)).ravel(),.116*(A[0]@raw),.6*(A[1]@raw),.76*(A[2]@raw)]
    opt=least_squares(loss,seed.ravel()[use],jac_sparsity=J,diff_step=1.e-5,ftol=1e-5,max_nfev=60)
    seed.ravel()[use]=opt.x
    return seed
def set_arm(x):
    U=turn(x[:,:3])@q(R0,'upperarm_r')[0]
    V=U@turn((x[:,3]-bend)[:,None]*hinge)@turn(x[:,4,None]*unit(G))
    T=V@turn(x[:,5:])
    for k,r in zip(('upperarm_r','lowerarm_r','hand_r'),(U,V,T)):place(m,k,r)
    for k in [s[:-1]+'r' for s in hand_keys]+['grip_r']:follow(m,k,R0)
    for k in names:
        m[k][0]=R0[k][0];m[k][-1]=R0[k][0]
    p,r=grip(m);end=chain_end(m)
    return p,r,end
if __name__=='__main__':
    if '--short' in sys.argv:
        x=solve_arm(True);np.save(b/'close.npy',x)
    else:
        x=solve_arm();np.save(b/'arm.npy',x)
    p,r,end=set_arm(x)
    for j in [0,12,18,24,30,36,41,46,51,56,59,61,63,65,67,69,72,76,82,88,94,100,110,119,130,145,156]:
        print(j,*np.r_[loc(m,'lowerarm_r')[j],loc(m,'hand_r')[j],end[j],x[j,3:5],norm(x[j,5:])].round().astype(int))
