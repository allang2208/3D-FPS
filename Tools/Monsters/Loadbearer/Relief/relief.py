"""Unloaded two-foot stance, recoil absorption and neighbouring transitions at 60 Hz.
Run with the V21 root. V20 inputs are preserved as separate files.
"""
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
old=np.load(b/'V20_Change.npz')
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
R0=parts(old['poses'])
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
def encode_dir(d,side='r'):
    v=unit(arm_parts(side)[0])
    def bend_angle(t):return (mv(turn(np.c_[t.reshape(-1,2),np.zeros(len(d))]),v)-unit(d)).ravel()
    guess=np.degrees(Rot.from_matrix(aim(v,d)).as_rotvec())[:,:2]
    return least_squares(bend_angle,guess.ravel(),jac_sparsity=kron(eye(len(d)),np.ones((3,2))),max_nfev=14).x.reshape(-1,2)
def source_arm(m,side='r'):
    f,g,p,N,base=arm_parts(side)
    U,V,W=[q(m,k+'_'+side) for k in ('upperarm','lowerarm','hand')]
    u=U@f;v=V@g
    tilt=encode_dir(u,side)
    twist=dot(np.degrees(Rot.from_matrix(U@tr(aim(f,u))).as_rotvec()),unit(u))
    flex=angle(u,v)
    lower=U@turn((flex-base)[:,None]*N)
    roll=np.degrees(Rot.from_matrix(tr(lower)@V).as_rotvec())@unit(g)
    deviation=np.degrees(Rot.from_matrix(tr(V)@W).as_rotvec())
    return np.c_[tilt,twist,flex,roll,deviation]
def secondary(m,src):
    for k in ('stele','crown','apron_01','apron_02'):follow(m,k,src)
    for side in ('r','l'):
        for k in H['keys'].tolist():
            k=k[:-1]+side
            local(m,k,rel(src,k))
        follow(m,'grip_'+side,src)
    for i in range(1,6):follow(m,'chain_0'+str(i),src)
def forearm_target(n,side):
    if side=='r':
        # Outboard elbow, forward knuckles, thumb obliquely up. Leave gravity
        # slack below the grip instead of trying to point the handle at the floor.
        return np.tile(np.r_[encode_dir(np.array([[-.45,-.075,-.89]]))[0],35.,62.,38.,12.,-4.,-2.],(n,1))
    return np.tile(np.r_[encode_dir(np.array([[.50,-.04,-.86]]),'l')[0],-26.,51.,-21.,10.,2.,1.],(n,1))
def cycle(walk=False):
    src=parts(np.load(b/('V20_Stride.npy' if walk else 'V20_Hold.npy')))
    n=len(src['root']);f=np.arange(n);t=2*np.pi*f/(n-1)
    def wave(phase=0.):return .5-.5*np.cos(t+phase)-(.5-.5*np.cos(phase))
    inhale=wave(-.29);sigh=wave(-.57);load=wave(-.83)
    roll=np.sin(t)**3
    # Keep both foot contacts and the original stride. Inhale from the lower
    # ribs, then the sternum, clavicles and head, with small independent lags.
    if walk:
        step=np.sin(t);bob=np.sin(2*t)
        pos=loc(src,'pelvis')+np.c_[step*1.3,-4.+.7*bob,6.+bob*.45]
    else:
        step=t*0;bob=t*0
        pos=np.c_[-12.+1.9*roll,61.+1.6*wave(),142.2+1.8*wave()]
    m={'root':src['root'].copy()}
    base=euler(np.c_[-4.-1.4*inhale+step*1.1,-1.7-.8*roll,1.2+1.2*roll+3.*step])
    m['pelvis']=put('pelvis',base,pos)
    for side in 'rl':leg(m,src,side,np.ones(n))
    # Absolute spine angles are deliberately staged. The right shoulder remains
    # a little lower than the left, and the eyes track a player below head level.
    for k,r in [
        ('spine',np.c_[-13.-1.45*inhale+2.5*step,-2.2-.8*roll,-2.5+1.45*roll+1.5*step]),
        ('chest',np.c_[-22.-2.9*sigh+(7. if walk else 0)+.9*bob,-3.4-1.15*roll-.6*step,-7.+1.8*roll-6.*step]),
        ('neck',np.c_[-14.5-1.8*load+1.*step,-2.1-.5*roll,-4.+1.7*roll-3.*step]),
        ('head',np.c_[-6.5+.95*load+1.45*bob,-.5+.7*roll,-.5+1.9*roll+1.*step]),
        ('clavicle_r',np.c_[-12.-1.8*sigh,-9.-.6*roll,-6.+.8*load-4.*step]),
        ('clavicle_l',np.c_[-15.-2.*sigh,4.+1.2*load,3.+1.6*roll+3.*step])]:
        place(m,k,euler(r))
    xr=forearm_target(n,'r')
    xr+=np.c_[.9*roll+3.*step,.9*load,.9*roll,1.1*load-2.5*step,1.8*load,.65*sigh,.25*roll,.25*roll]
    xl=forearm_target(n,'l')
    xl+=np.c_[1.8*load-6.*step,1.5*roll,-1.8*sigh,2.2*load+4.7*step,-1.6*roll,.9*roll,.4*load,.4*sigh]
    pose_arm(m,xr,'r');pose_arm(m,xl,'l')
    secondary(m,src)
    # Free-hand fingers rest in a loose curve. The power-grip joints stay unchanged.
    for i,key in enumerate(H['keys'].tolist()):
        joint=H['left_digits'][i]
        if i%3:joint=np.linalg.inv(H['left_digits'][i-1])@joint
        w=.28+.035*wave(-.64-.04*i)+.025*(i//3)
        local(m,key,turn(w[:,None]*np.degrees(Rot.from_matrix(joint[:3,:3]).as_rotvec())))
    for k in names:m[k][-1]=m[k][0]
    return m,xr
hold,xRest=cycle()
stride,_=cycle(True)
rest={k:v[0] for k,v in hold.items()}
def stream(s):
    p,d=grip(s)
    for i in [0,-1]:
        print(i,'hip chest head S E W pin axis and span',*np.r_[*(loc(s,k)[i] for k in ['pelvis','chest','head','upperarm_r','lowerarm_r','hand_r']),p[i],d[i,:,2]*100,norm(p[i]+40*d[i,:,2]-endEye)].round().astype(int))
endEye=old['stoneP'][-1]+old['stoneR'][-1]@mount['eye']

def match_body(src,f,pelvis,torso,collar,flank):
    """Blend pelvis translation and absolute rib inclinations. Re-solve the
    knees against the source sole poses rather than retiming the feet."""
    m={'root':src['root'].copy()}
    p=blend(loc(src,'pelvis'),loc(rest,'pelvis'),pelvis)
    def align(k,w):
        return mix(q(src,k),q(rest,k),w)
    m['pelvis']=put('pelvis',align('pelvis',pelvis),p)
    for s in 'rl':leg(m,src,s,pelvis)
    for k,v in [('spine',torso),('chest',torso),('neck',collar),('head',collar),
                ('clavicle_l',torso),('clavicle_r',torso)]:
        place(m,k,align(k,v))
    for k in ['upperarm_l','lowerarm_l','hand_l']:
        local(m,k,mix(rel(src,k),rel(rest,k),flank))
    for k in ['upperarm_r','lowerarm_r','hand_r']:local(m,k,rel(src,k))
    secondary(m,src)
    for k in H['keys'].tolist():local(m,k,mix(rel(src,k),rel(rest,k),flank))
    return m
def transition():
    f=np.arange(len(R0['root']))
    # Downbeat of the pull, feet absorbing load, then belt, ribs and gaze settle
    # at slightly different times. Do not ease the swivel of the weapon itself.
    hip=ramp(f,260,296)+.065*ramp(f,279,294)*(1.-ramp(f,294,305))
    chest=ramp(f,261,301)+.084*ramp(f,278,295)*(1.-ramp(f,295,305))
    neck=ramp(f,267,305)
    m=match_body(R0,f,hip,chest,neck,ramp(f,254,299))
    # The loaded clavicle descends into the catch and recovers after the ribs.
    load=ramp(f,245,265)*(1.-ramp(f,272,304))
    place(m,'clavicle_r',euler(np.c_[load*2.,-load*6.,load*-3.])@q(m,'clavicle_r'))
    return m
def optimize(m):
    count=len(m['root'])
    first=205;last=302
    clip=slice(first-3,last+4)
    f=np.arange(count)[clip];n=len(f)
    prev=source_arm({k:v[clip] for k,v in R0.items()})
    shoulder=loc(m,'clavicle_r')[clip]+q(m,'clavicle_r')[clip]@(a['upperarm_r']-a['clavicle_r'])
    oldPin,oldR=grip(R0)
    eyelet=old['stoneP'][clip]+old['stoneR'][clip]@np.array(mount['eye'])
    chain=np.array(mount['pitch_cm']).sum()
    after=ramp(f,252,298)
    ramp_in=ramp(f,205,224)
    late=ramp(f,259,293)
    # Elbow path follows the lateral side of the rib cage as the load falls.
    elbow=curve(f,[(177,-115,-45,102),(192,-165,18,116),(205,-168,19,122),
        (214,-177,11,109),(227,-173,-28,166),(235,-153,-17,192),
        (243,-138,-18,244),(255,-141,-36,213),(261,-150,-43,166),
        (269,-149,-19,122),(277,-137,-8,109),(291,-119,-2,151),(302,*loc(rest,'lowerarm_r'))])
    wrist=curve(f,[(177,-70,-141,101),(191,-193,-58,141),(205,-184,-47,199),
        (215,-183,-80,204),(230,-159,-130,227),(235,-143,-122,234),(241,-203,-85,302),
        (250,-223,-77,287),(258,-231,-101,234),(266,-207,-114,181),
        (276,-179,-117,127),(284,-152,-109,108),(293,-139,-103,125),
        (302,*loc(rest,'hand_r'))])
    d=unit(curve(f,[(178,0,-1,.45),(190,0,-.56,.87),(205,-.15,.39,.93),(225,.05,.19,.98),
        (235,.15,.13,.98),(245,-.2,.06,.98),(256,-.49,-.05,.85),(263,-.55,-.18,.8),
        (275,-.48,-.48,.75),(288,-.14,-.62,.77),(302,*grip(rest)[1][:,2])]))
    desired=np.tile(xRest[0],(n,1))
    desired[:,:2]=encode_dir(elbow-shoulder)
    desired[:,2]=curve(f,[(177,8),(195,42),(205,48),(231,42),(246,48),(264,41),(282,36),(302,35)])[:,0]
    desired[:,3]=curve(f,[(177,95),(195,99),(205,104),(222,81),(235,85),(243,43),
        (251,32),(264,53),(277,68),(291,63),(302,62)])[:,0]
    desired[:,4]=curve(f,[(177,73),(195,44),(205,51),(224,46),(240,44),(259,46),(278,36),(302,38)])[:,0]
    desired=blend(desired,xRest[0],ramp(f,282,302))
    seeds=blend(prev,desired,ramp(f,244,285))
    seeds[f<=first]=prev[f<=first];seeds[f>=last]=xRest[0]
    grab=ramp(f,190,203)*(1-ramp(f,208,220))
    attached=ramp(f,200,205)
    tense=ramp(f,222,232)*(1-ramp(f,235,242))
    tug=ramp(f,213,224)*(1-ramp(f,255,269))
    pos=lambda x:np.maximum(x,0.)
    # Both torques have their own limits. An anatomical forearm roll cannot be
    # traded against a nearly opposite wrist roll just to point the grip downward.
    def penalty(x):
        u,v,h=forward(x)
        E=shoulder+u@F;W=E+v@G
        pin=W+h@gripOffset;shaft=h@basis[:,2]
        dist=norm(pin+40.*shaft-eyelet)
        bendPalm=angle(v@G,h@palm)
        return np.column_stack([
          (x-desired)/[24.,22.,12.,23.,14.,12.,12.,12.],
          (E-elbow)/[15.,21.,21.],(W-wrist)/[11.,13.,10.],
          (pin-oldPin[clip])*(grab[:,None]/7.+tug[:,None]/4.),
          (shaft-d)*(1.8+grab*3.)[:,None],
          pos(x[:,3]-115.)/1.4,pos(21.-x[:,3])/1.5,
          pos(abs(x[:,2])-55.-38.*(1.-ramp_in))*.62,pos(abs(x[:,4])-54.-33.*(1.-ramp_in))*.72,
          pos(norm(x[:,5:])-19.-11.*(1.-ramp_in))*.78,pos(bendPalm-16.)*.92,
          pos(E[:,0]-shoulder[:,0]+19.)*.83*ramp_in,
          pos(W[:,0]-shoulder[:,0]+13.)*.6*ramp_in,
          pos(dist-(chain-1.25))*2.6*attached,
          (dist-(chain-.8))*tense/1.25,
          pos(68.-norm(pin-loc(m,'head')[clip])),
          (x-xRest[0])*ramp(f,280,302)[:,None]**3*.35])
    size=seeds.size;cols=np.repeat((f>first)&(f<last),8)
    D=[diags(coef,np.arange(len(coef))*8,shape=(size-8*(len(coef)-1),size))
       for coef in ([-1.,1.],[1.,-2.,1.],[-1.,3.,-3.,1.])]
    J=vstack([kron(eye(n),np.ones((penalty(seeds).shape[1],8))),*(abs(t) for t in D)],format='csr')[:,cols]
    def objective(z):
        s=seeds.ravel().copy();s[cols]=z
        return np.r_[penalty(s.reshape(n,8)).ravel(),.14*(D[0]@s),.96*(D[1]@s),1.15*(D[2]@s)]
    result=least_squares(objective,seeds.ravel()[cols],jac_sparsity=J,max_nfev=54,diff_step=1.e-5,ftol=1.e-6)
    X=seeds.copy();X.ravel()[cols]=result.x
    X[f<=first]=prev[f<=first]
    arm={k:v[clip] for k,v in m.items()}
    pose_arm(arm,X,'r')
    for k in ['upperarm_r','lowerarm_r','hand_r']:
        m[k][clip]=arm[k]
        m[k][last:]=rest[k]
    secondary(m,R0)
    for k in H['keys'].tolist():local(m,k,mix(rel(R0,k),rel(rest,k),ramp(np.arange(count),254,299)))
    for k in names:
        m[k][:first+1]=R0[k][:first+1]
        m[k][-1]=rest[k]
    return f,X
def sling():
    src=parts(np.load(b/'V20_Sling.npy'));f=np.arange(len(src['root']))
    down=1-ramp(f,0,35);up=ramp(f,75,110)
    w=down+up
    m=match_body(src,f,w,1-ramp(f,0,29)+ramp(f,78,110),
                 1-ramp(f,0,28)+ramp(f,80,110),1-ramp(f,0,27)+ramp(f,74,110))
    # Fade out the old inside-elbow windup and recovery without touching the
    # authored strike interval, attack clock, or any stone collision samples.
    x0=source_arm(src)
    for lo,hi,direction in [(0,32,1),(75,110,-1)]:
        Fm=f[lo:hi+1]
        a0=1-ramp(Fm,lo,hi) if direction==1 else ramp(Fm,lo,hi)
        x=blend(x0[lo:hi+1],xRest[0],a0)
        weight=a0*(1.-a0)
        x[:,2]=np.minimum(x[:,2],np.maximum(55.,x0[lo:hi+1,2]-weight*95.))
        x[:,4]=np.minimum(x[:,4],np.maximum(52.,x0[lo:hi+1,4]-weight*115.))
        x[:,1]+=weight*24.
        piece={k:v[lo:hi+1] for k,v in m.items()}
        pose_arm(piece,x,'r')
        for k in ['upperarm_r','lowerarm_r','hand_r']:m[k][lo:hi+1]=piece[k]
    for k in ('grip_r',*[j[:-1]+'r' for j in H['keys'].tolist()]):follow(m,k,src)
    for k in names:
        m[k][35:76]=src[k][35:76]
        m[k][0]=rest[k];m[k][-1]=rest[k]
    return m
def build():
    m=transition()
    f,x=optimize(m)
    anchors=old['stoneP']+old['stoneR']@np.array(mount['eye'])
    d=length_err(m,anchors)
    p,r=grip(m)
    keeper=tr(old['stoneR'][205])@(p[205]-old['stoneP'][205])
    print('keeper',keeper,'peak span',d[205:].max(),np.argmax(d[205:])+205)
    for i in [205,216,225,235,242,250,256,260,265,270,275,280,285,290,295,300,306]:
        print(i,*np.r_[loc(m,'lowerarm_r')[i],loc(m,'hand_r')[i],loc(m,'head')[i],d[i],x[i-f[0],2:5] if i<=f[-1] else xRest[0,2:5]].round().astype(int))
    return m,f,x,sling()

def chain_preview(poses,gripP,gripR,stoneP,stoneR,start=205):
    # Use the same eye and pin dimensions as the runtime solver. Keep the V20
    # approach and the simulated stone trajectory. Only the hanging links adapt.
    links=np.tile(np.eye(4),(len(poses),8,1,1))
    links[:start+1]=old['links'][:start+1]
    A=stoneP+stoneR@np.array(mount['eye'])
    B=gripP+40*gripR[:,:,2]
    lengths=mount['pitch_cm']
    def at(i):return np.vstack([A[i],links[i,:,:3,3],B[i]])
    p=at(start);vel=(p-at(start-1))*60.
    ref=links[start,0,:3,0]
    wr=loc(parts(poses),'hand_r')
    h=1./120.
    def push(P,a,b,r):
        D=b-a;point=a+D*np.clip(dot(P-a,D)/(dot(D,D)+1.e-9),0.,1.)
        return P+unit(P-point)*max(0.,r-norm(P-point))
    for i in range(start+1,len(poses)):
        for sub in range(2):
            prev=p.copy();w=.5*(sub+1)
            p[0]=A[i-1]*(1-w)+A[i]*w;p[9]=B[i-1]*(1-w)+B[i]*w
            p[1:9]+=vel[1:9]*(h*np.exp(-5.4*h))+[0.,0.,-980*h*h]
            scale=max(1.,norm(p[9]-p[0])/sum(lengths))
            for j in range(12):
                for k in (range(9) if not j%2 else range(8,-1,-1)):
                    d=p[k+1]-p[k];move=d*(1.-lengths[k]*scale/max(1.e-7,np.sqrt(d@d)))
                    alpha=0. if k==0 else 1. if k==8 else .5
                    p[k]+=alpha*move;p[k+1]-=(1-alpha)*move
                if i>=235 and j in (4,8,11):
                    for k in range(5,9):
                        p[k]=push(p[k],wr[i],gripP[i],25.)
                        p[k]=push(p[k],gripP[i]-33.*gripR[i,:,2],gripP[i],17.)
                p[1:9,2]=np.maximum(8.,p[1:9,2])
            vel=(p-prev)/h;vel*=np.minimum(1.,1180./np.maximum(norm(vel),1.))[:,None]
        for j in range(8):
            z=unit(p[j+2]-p[j]);y=unit(np.cross(z,ref));x=np.cross(y,z)
            links[i,j,:3,:3]=np.column_stack([x,y,z] if not j%2 else [y,-x,z])
            links[i,j,:3,3]=p[j+1]
            ref=x
        ref=links[i,0,:3,0]
    return links
def bake():
    cast,f,x,slam=build()
    n=len(cast['root'])
    # Let the original free chain settle in the same uninterrupted take.
    # Crossfade only its local swing into a periodic solution for the loop.
    allframes=np.concatenate([collect(cast),collect(hold)[1:],collect(hold)[1:]])
    guide=allframes[205:].copy()
    swing(guide,bind)
    arm=parts(allframes);g=parts(guide)
    for j in range(1,6):
        k='chain_0'+str(j)
        t=np.arange(len(allframes))
        blend_in=ramp(t,205,220)
        r=np.concatenate([rel(arm,k)[:205],rel(g,k)])
        R=mix(rel(arm,k),r,blend_in)
        R[n-1:n+24]=mix(R[n-1:n+24],R[n+251:n+276],1.-ramp(np.arange(25),0,24))
        R[n-26:n-1]=mix(R[n-26:n-1],R[n+226:n+251],ramp(np.arange(25),0,24))
        local(arm,k,R)
    allframes=collect(arm)[:n+len(hold['root'])-1]
    allframes[-1]=allframes[n-1]
    clips={'Cast':allframes[:n],'Hold':allframes[n-1:],'Stride':collect(stride),'Sling':collect(slam)}
    for key,seq in clips.items():np.save(b/(key+'.npy'),seq)
    def pad(key):return np.concatenate([old[key],np.repeat(old[key][-1:],len(allframes)-n,axis=0)])
    p,d=grip(parts(allframes))
    p[:206]=old['gripP'][:206];d[:206]=old['gripR'][:206]
    stones=pad('stoneP');axes=pad('stoneR')
    links=chain_preview(allframes,p,d,stones,axes)
    all_data=dict(poses=allframes,gripP=p,gripR=d,stoneP=stones,stoneR=axes,links=links,
                  axeP=pad('axeP'),axeR=pad('axeR'))
    np.savez_compressed(b/'Recovery.npz',**all_data)
    np.savez_compressed(b/'Change.npz',**{k:v[:n] for k,v in all_data.items()})
    np.savez(b/'right_fk.npz',frames=f,angles=x,hold=xRest)
    source=parts(np.load(b/'V20_Hold.npy'))
    report={}
    for key,m in [('before',source),('hold',hold),('stride',stride)]:
        gripP,gripR=grip(m)
        wrist=loc(m,'hand_r')
        elbow=loc(m,'lowerarm_r')
        upper=loc(m,'upperarm_r')
        span=length_err(m,endEye)
        report[key]=dict(head_height_cm=float(loc(m,'head')[0,2]),wrist_height_cm=float(wrist[0,2]),
            elbow_outward_cm=float(upper[0,0]-elbow[0,0]),elbow_flex_deg=float(angle(elbow-upper,wrist-elbow)[0]),
            finger_to_forearm_deg=float(angle(wrist-elbow,q(m,'hand_r')@palm)[0]),
            min_span_cm=float(span.min()),max_span_cm=float(span.max()))
    report['chain_length_cm']=sum(mount['pitch_cm'])
    report['handoff_frame']=306
    report['landing_eye_cm']=endEye.tolist()
    report['post_pull_peak_roll_deg']=float(np.max(abs(x[f>=263,4])))
    report['hold_roll_deg']=float(xRest[0,4])
    (root/'Receipts/pose.json').write_text(json.dumps(report,indent=2))
    (root/'Receipts/motion.json').write_text(json.dumps({k:dict(frames=len(v),seconds=(len(v)-1)/60.) for k,v in clips.items()},indent=2))
    print(json.dumps(report))
if __name__=='__main__':bake()
