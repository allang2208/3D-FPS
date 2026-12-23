"""V46 pursuit. In-place skeleton, centimetres, -Y forward. No kinematic rock tracks."""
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
    period=64 if free else 58
    frames(period+1)
    speed=219.52/1.25
    stride=speed*period/60.
    raw=np.load(b/'Burdened.npy') if not free else np.load(b/('Armed.npz' if name=='LeftStride' else 'March34.npz'))['poses']
    src=cycle(raw,N);m={'root':src['root']}
    skin=surface('unbound' if free else 'skin')
    theta=f*2.*np.pi/period
    weight=np.sin(theta+.07);load=np.cos(theta*2.-.68)
    hips=rot(np.c_[(-3.4 if free else 2.8)+1.65*np.cos(2*theta-.28),
        -.8+(3.6 if free else 3.)*weight,(1. if free else 3.)+(10.8 if free else 8.6)*np.cos(theta+.15)])
    center=np.c_[(-9. if free else -7.)-(10.9 if free else 12.1)*weight,
        (60. if free else 65.)+3.2*np.cos(theta*2.-1.02),
        (138.3 if free else 124.)-(5.0 if free else 5.6)*load+.7*np.cos(theta*4.-.1)]
    put(m,'pelvis',hips,center)
    feet={}
    for side in 'lr':
        sign=1. if side=='l' else -1.
        phase=(f/period+(0 if side=='l' else .5))%1.
        leave=.061 if free else .078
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
        lift=(21.5 if free else 17.5)*air*(1.-.19*np.cos(u*np.pi))
        centerline=56. if free else 60.
        at=np.c_[(-8.+sign*(39. if free else 42.))+sign*4.6*air,
            centerline+stride*(.5-(leave+land)*.5+phase-travel),f*0.+24.]
        feet[side]=sole(side,at,roll,curl,yaw,lift,skin)
    solve_legs(m,feet,idle)
    # The shoulder lags the weight transfer. Keep both hands, weapon
    # sockets and the back load coherent with the existing clips.
    yaw=-np.cos(theta-.11)*(4.6 if free else 5.4)
    tilt=np.sin(theta-.4)*1.9
    for k,d in [('spine',.54),('chest',1.),('neck',.56),('head',.22),
                ('clavicle_l',1.),('clavicle_r',.88)]:
        put(m,k,rot(np.c_[d*((5.2 if free else 3.3)+1.22*np.cos(2.*theta-.83)),tilt*d,yaw*d])@q(src,k))
    for k in names:carry(m,src,k)
    for k in names:m[k][-1]=m[k][0]
    return m

def leap():
    raw=np.load(b/'V18.npy')
    frames(len(raw))
    # Set both hands before compressing. Short hesitation at the bottom,
    # then drive through the toes. Preserve the frame-110..114 blade samples.
    time=line([(0,0),(18,23),(34,43),(42,53),(49,61),(54,65.3),
               (58,66.),(61,67.4),(64,71.),(66,74.),(70,78.),
               (82,86.),(93,93.),(102,102.),(109,109.),(114,114.),(204,204.)])[:,0]
    i=np.minimum(time.astype(int),N-2)
    u=time-i
    old={}
    for j,k in enumerate(names):
        R0=raw[:,j,:3,:3];P=R0@a[k]+raw[:,j,:3,3]
        put(old,k,mix(R0[i],R0[i+1],u),P[i]+(P[i+1]-P[i])*u[:,None])
    m={'root':old['root']}
    load=pulse(42,54,58,66)
    spring=pulse(59,67,68,77)
    # Move the torso as one load so the V18 hand and finger offsets on the
    # same haft survive. The mass of the stele follows the upper body.
    shift=load[:,None]*[0.,5.5,-10.5]+spring[:,None]*[0.,-6.5,2.2]
    put(m,'pelvis',q(old,'pelvis'),loc(old,'pelvis')+shift)
    for side in 'lr':
        lead=side=='r'
        thigh,calf,foot,ball=[k+'_'+side for k in ('thigh','calf','foot','ball')]
        hip=loc(m,'pelvis')+q(m,'pelvis')@(a[thigh]-a['pelvis'])
        d1=a[calf]-a[thigh];d2=a[foot]-a[calf]
        # The trailing shin lags on takeoff. Lower the boot rather than
        # rotating the pelvis. Recover the original landing stance by F109.
        extend=pulse(65,79 if lead else 75,93 if lead else 91,109)
        trail=pulse(65,76,81,101)
        ankle=loc(old,foot)+extend[:,None]*([2.,18.,-28.] if lead else [-2.,-15.,-19.])
        ankle+=trail[:,None]*([0.,10.,-2.] if lead else [0.,13.,-6.])
        direction=unit(ankle-hip)
        span=np.minimum(length(ankle-hip),length(d1)+length(d2)-1.6)
        ankle=hip+direction*span[:,None]
        reach=(span*span+dot(d1,d1)-dot(d2,d2))/(2.*span)
        knee=loc(old,calf)-hip
        knee+=load[:,None]*([-5.,-8.,0.] if lead else [5.,-8.,0.])
        pole=unit(knee-direction*dot(knee,direction)[:,None])
        femur=direction*reach[:,None]+pole*np.sqrt(np.maximum(0.,dot(d1,d1)-reach*reach))[:,None]
        shin=ankle-hip-femur
        for k,bone,target in [(thigh,d1,femur),(calf,d2,shin)]:
            prior=q(old,k)
            put(m,k,guide(prior@bone,target)@prior)
        toe=rx(extend*(9. if lead else 13.)+trail*5.)
        put(m,foot,toe@q(old,foot));put(m,ball,toe@q(old,ball))
    for k in names:carry(m,old,k)
    result=stack(m)
    # Exact join, including all held weapon / finger tracks.
    result[109:]=raw[109:]
    result[0]=raw[0]
    return split(result)

def write(name,m):
    side='r' if name in ('Move','Leap') else 'l'
    np.savez_compressed(b/(name+'.npz'),poses=stack(m),axeP=loc(m,'grip_'+side),axeR=q(m,'grip_'+side)@rest)
    info=dict(frames=N,fps=60,duration=(N-1)/60.,scale=1.25)
    if name=='Leap':info.update(crouch=54,drive=58,takeoff=66,contact=114,aim_lock=61)
    else:info.update(speed=219.52,world_stride=219.52*(N-1)/60.)
    print(name,info,flush=True)
    return info
manifest={name:write(name,walk(name)) for name in ('Move','Stride','LeftStride')}
manifest['Leap']=write('Leap',leap())
(root/'Receipts/motion.json').write_text(json.dumps(manifest,indent=2))
