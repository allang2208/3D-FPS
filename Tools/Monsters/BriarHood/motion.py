"""60 Hz character-space solve. Rest transforms are identity. Chest and gaze from SOMA;
boot roll, tool, carries, apron, chains, elbows, knees and digits are authored for this silhouette."""
from contact import *
from scipy.interpolate import CubicHermiteSpline, CubicSpline
from math import sin,cos,pi
from scipy.signal import resample
import json,sys

CLIPS={'Idle':(288,0,'idle'),'Walk':(84,140,'walk'),'Run':(48,264,'chase')}
I=np.eye(3);zero=np.zeros(3)
def frame(vec,up):
    a=unit(vec);c=unit(np.cross(a,up))
    return np.column_stack((a,np.cross(c,a),c))
def arc(a,b,k):
    return R.from_rotvec(R.from_matrix(b@a.T).as_rotvec()*k).as_matrix()@a
def solve2(p,q,l1,l2,pole):
    d=np.linalg.norm(q-p);ax=unit(q-p)
    t=(l1*l1-l2*l2+d*d)/(2*d)
    return p+t*ax+unit(pole-ax*(ax@pole))*np.sqrt(max(.0001,l1*l1-t*t))
def spring(values,hz):
    # Periodic steady state from four warm-up periods. 8 substeps per display sample.
    x=np.array(values[0],float);v=x*0
    out=[];dt=1/480.
    for i in range(len(values)*5):
        a=values[(i-1)%len(values)];b=values[i%len(values)]
        for j in range(8):
            target=a+(b-a)*((j+1)/8.)
            v+=dt*((target-x)*hz*hz-2*1.075*hz*v)
            x+=v*dt
        if i>=4*len(values):out.append(x.copy())
    return np.asarray(out)

def donor(base,clip):
    count,stride,name=CLIPS[clip]
    dat=np.load(base/('cw_mb_'+name+'.npz'))
    p=dat['poses']
    r=R.from_rotvec(p[:,0])
    parts=[r.as_euler('YXZ',degrees=True)]
    for j in (3,6,9,12,15):
        r=r*R.from_rotvec(p[:,j])
        if j in (9,15):parts.append(r.as_euler('YXZ',degrees=True))
    data=np.column_stack(parts+[dat['trans'][:,:2]*100])
    # Periodic Fourier reconstruction, suppressing frequencies beyond the sixth harmonic.
    start,n=(0,116) if not stride else (61,64)
    raw=data[start:start+n].copy()
    raw-=np.linspace(0,1,n)[:,None]*(raw[-1]-raw[0])
    raw-=raw.mean(0)
    spec=np.fft.rfft(raw,axis=0)
    spec[7:]=0
    return np.fft.irfft(spec,n=count,axis=0)*count/n

def settings(clip,t,source):
    idle=clip=='Idle';fast=clip=='Run'
    u=2*pi*t
    a,b,c,d,e,f,g,h,i,dx,dy=source
    if idle:
        breath=cos(2*u-.38)
        pulse=smooth(.37,.495,t)*(1-smooth(.535,.77,t))
        glance=smooth(.63,.75,t)*(1-smooth(.82,.985,t))
        center=V(dx*.66,-11.0+.5*breath+.38*dy,-4.5+sin(u+.4))
        hips=V(a*.48,2+b*.35,c*.54)
        chest=V(1+d*.73,5+e*.55-.7*breath,f*.68-.9)
        gaze=V(g*1.16-5*glance,1+h*.85+4*pulse,i+3*glance)
        # Hold the inspection pose, take up the slack, snap through, settle then reopen.
        closure=-1.55+1.25*sin(u-.4)+pulse*(12.75+1.55-.4)
        if t>=.495 and t<.535:closure=12.82
        elif .37<t<.495 or .535<=t<.77:closure=mix(-1.55+1.25*sin(u-.4),12.82,pulse)
        handle=V(1.6+1.5*sin(u),-37.5+1.3*breath+6*pulse,51.7+1.25*sin(2*u-.4)+2.3*pulse)
        carry=V(5+d*.67,46+3*sin(2*u+.35)-8*pulse,-12+3*sin(u-.6)+7*pulse)
    else:
        pitch=17 if fast else 7.6
        center=V((.42 if fast else .63)*dx+(.7 if fast else 1.35)*-sin(u),
            (-18.5 if fast else -12.7)+(-4.4 if fast else -1.55)*cos(2*u-(1.85 if fast else .52))+.24*dy,-5.5)
        hips=V(a*.68,3+.42*b,c*.52)
        chest=V(d*(.8 if fast else .71),pitch+.58*e,f*.69)
        gaze=V(g*.69,(-2 if fast else .5)+.72*h,i*.62)
        closure=(1.15 if fast else -2.35)+(1.38 if fast else .74)*sin(2*u-.7)+.47*cos(u)
        handle=V(2.4*sin(u-.4),(-34 if fast else -39)+(2.6 if fast else 1.3)*cos(2*u-1.9), (53 if fast else 50)+1.6*sin(2*u+.2))
        carry=V(d*.7+(-5 if fast else 3),(57 if fast else 48)+(4.2 if fast else 2.4)*cos(2*u-.95),(-20 if fast else -11)+(6 if fast else 3.8)*sin(u-.8))
    return np.vstack((center,hips,chest,gaze,handle,carry,[closure,0,0]))

def orient(e):
    return Y(e[0])@X(e[1])@Z(e[2])

def boot(clip,t,s,sole,ankle):
    rest_yaw=16*s
    if clip=='Idle':
        dest=V(s*21,0,-6+7*s)
        rot=Y(-s*3);lift=0
    else:
        run=clip=='Run'
        t=(t+(.5 if s>0 else 0))%1.
        stride=CLIPS[clip][1]
        stance=.364 if run else .604
        first=32 if run else 33
        last=first-stride*stance
        yaw=-(10 if run else 6)*s
        # Ankle displacement around each pivot in the shoe's actual sole plane.
        heel=V(-s*1.5,-16.3,-7)
        toe=V(s*4.6,-16.5,21)
        def roll(a):
            return (Y(yaw)@(I-X(a))@(heel if a<0 else toe))[2]
        land=-10 if run else -13
        take=49 if run else 35
        if t<=stance:
            p=t/stance
            angle=land*(1-smooth(0,.21,p))+take*smooth(.58,1,p)
            z=first-stride*t+roll(angle)
            lift=0;sw=0
        else:
            p=(t-stance)/(1-stance)
            vel=-stride*(1-stance)
            z=CubicHermiteSpline([0,.19,.61,.86,1],[last+roll(take),last+roll(take)-(11 if run else 4),
                (-2 if run else 1),first+roll(land)+(7 if run else 3),first+roll(land)],
                [vel,0,177 if run else 127,0,vel])(p)
            angle=CubicHermiteSpline([0,.22,.54,.86,1],[take,64 if run else 42,32 if run else 14,land-3,land],
                [0,0,-176 if run else -133,0,0])(p)
            lift=(23 if run else 9)*sin(pi*p)**2*(1.15+.23*cos(pi*p))
            sw=sin(pi*p)**2
        dest=V((13 if run else 17)*s+s*sw*3,0,z)
        rot=Y(yaw+s*sw*3)@X(float(angle))
    dest[1]=-100.-((sole-ankle)@rot[1]).min()+lift
    return dest,rot

def animate(bones,fit,clip,source):
    count,stride,_=CLIPS[clip]
    params=np.array([settings(clip,j/count,s) for j,s in enumerate(donor(source,clip))])
    lag=spring(params,22.)
    params[:,4:6]=.55*params[:,4:6]+.45*lag[:,4:6]
    # Let the cutting edge settle behind the shoulder impulse.
    params[:,5,1]+=.36*(lag[:,0,1]-params[:,0,1])
    head={n:item[1] for n,item in bones.items()}
    soles=[];digits=[];centers=fit['centers']
    body=fit['body']
    for si,(s,k) in enumerate(SIDES):
        soles.append(body[(body[:,1]<-87)&(body[:,0]*s>0)])
        digits.append(finger_pose(bones,s,k,fit['digits'][si]))
    tracks=[]
    for j,(center,hips,chest,gaze,handle,carry,openstate) in enumerate(params):
        t=j/count
        mats={}
        def place(n,r=None,q=None):
            p,origin,_=bones[n]
            if q is None:q=at(p,origin)
            if r is None:r=mats[p][0]
            mats[n]=(r,q-r@origin)
        def at(n,q):return mats[n][0]@q+mats[n][1]
        def loc(n):return at(n,head[n])
        place('root',I,head['root'])
        for si,(s,k) in enumerate(SIDES):
            target,rf=boot(clip,t,s,soles[si],head['foot'+k])
            base=orient(hips)@(head['thigh'+k]-head['pelvis'])+center
            dist=sum(np.linalg.norm(bones[n+k][2]-head[n+k]) for n in ['thigh','calf'])-.32
            delta=target-base
            center[1]=min(center[1],center[1]+delta[1]+np.sqrt(max(1,dist**2-delta[0]**2-delta[2]**2)))
        place('pelvis',orient(hips),center)
        for i,m in enumerate([.34,.74,1.]):
            place('spine_0'+str(i+1),orient(mix(hips,chest,m)))
        place('neck_01',orient(mix(chest,gaze,.54)))
        place('head',orient(gaze))
        place('cowl',orient(gaze)@X(.8*(lag[j,3,1]-gaze[1]))@Z(1.3*(lag[j,3,0]-gaze[0])))
        place('belt_satchel',orient(hips)@X(.65*(lag[j,0,1]-center[1]))@Z(.45*(lag[j,0,0]-center[0])))
        # The shears drive both sockets. Never interpolate the left and right wrists independently.
        tool=orient(carry)
        ctr=loc('spine_03')+handle
        close=openstate[0]
        halfway=sum(tool@Z(-s*close)@(grip(s)-REST) for s,k in SIDES)*.5
        hinge=ctr-halfway
        place('shears',tool,hinge)
        for si,(s,k) in enumerate(SIDES):
            lever=tool@Z(-s*close)
            place('lever'+k,lever)
            place('socket'+k)
            # Rotate the measured glove bore into the socket. The near knuckles remain outside.
            hand_r=lever@frame(shaft(s),V(1,0,0))@frame(glove_axis(s,k),V(1,0,0)).T
            wrist=loc('socket'+k)+hand_r@(head['hand'+k]-centers[si])
            clav=orient(chest)@Y(-s*(6+.14*close))@Z(s*(-1.25+.5*(lag[j,0,1]-center[1])))
            place('clavicle'+k,clav)
            shoulder=at('clavicle'+k,head['upperarm'+k])
            place('bough'+k,clav@Z(s*(lag[j,0,1]-center[1])*.72))
            ua=head['lowerarm'+k]-head['upperarm'+k];fa=head['hand'+k]-head['lowerarm'+k]
            elbow=solve2(shoulder,wrist,np.linalg.norm(ua),np.linalg.norm(fa),V(.79*s,-1.1,-.54))
            ru=shortest(ua,elbow-shoulder)
            rf=shortest(fa,wrist-elbow)
            # Apply only the axial part of wrist roll along the forearm.
            relative=R.from_matrix(hand_r@rf.T).as_rotvec()
            axis=unit(wrist-elbow)
            twist=R.from_rotvec(axis*(axis@relative)*.77).as_matrix()
            place('upperarm'+k,ru,shoulder)
            place('lowerarm'+k,rf,elbow)
            place('lowerarm_twist'+k,twist@rf)
            place('hand'+k,hand_r,wrist)
            for n,(dr,dt) in digits[si].items():mats[n]=(hand_r@dr,mats['hand'+k][1]+hand_r@dt)
            start=at('pelvis',head['thigh'+k])
            target,foot=boot(clip,t,s,soles[si],head['foot'+k])
            thigh=head['calf'+k]-head['thigh'+k];shin=head['foot'+k]-head['calf'+k]
            pole=V(s*(.155 if stride else .285),0,1)
            knee=solve2(start,target,np.linalg.norm(thigh),np.linalg.norm(shin),pole)
            rth=shortest(thigh,knee-start);rsh=shortest(shin,target-knee)
            place('thigh'+k,rth,start);place('calf'+k,rsh,knee);place('foot'+k,foot,target);place('ball'+k,foot)
            thigh_angle=R.from_matrix(rth).as_euler('xyz',degrees=True)[0]
            swing=sin(4*pi*t-.65)*(.45 if not stride else 2.8)
            place('apron'+k,Y(hips[0]*.72)@X(min(thigh_angle*.82,2)+swing*.24-2))
            place('hem'+k,mats['apron'+k][0]@X(swing*.87-2.4))
            place('coat'+k,Y(hips[0])@X(max(0,thigh_angle*.68)+swing*.65+(5 if stride else 1)))
        for n,(s,pos) in ANCHORS.items():
            place(n)
        tracks.append(mats)
    for n,(s,pos) in ANCHORS.items():
        anchor=np.array([m[n][0]@head[n]+m[n][1] for m in tracks])
        delayed=spring(anchor,18 if n!='ring_chain' else 22)
        for j,m in enumerate(tracks):
            rest=V(1,-.3,0) if n=='ring_chain' else V(0,-1,0)
            old=m[n][0]
            target=V(.32 if n=='ring_chain' else .12,-1,-.26 if n=='blade_chain' else -.09)+.019*(delayed[j]-anchor[j])
            # Clearance for the small links below the bolt and the end ring.
            if n=='blade_chain':target[0]=max(.06,target[0])
            if n=='tether':target[0]=max(.12,target[0])
            r=shortest(old@rest,target)@old
            m[n]=(r,anchor[j]-r@head[n])
    return np.stack([np.stack([np.column_stack(m[n]) for n in bones]) for m in tracks+[tracks[0]]])

def compile_take(cache,base,dest):
    bones=skeleton()
    data=dict(np.load(cache))
    actions={name:animate(bones,data,name,base) for name in CLIPS}
    np.savez(dest,**data,**actions,keys=list(bones),parent=[p for p,a,b in bones.values()],
        heads=[a for p,a,b in bones.values()],tails=[b for p,a,b in bones.values()])
if __name__=='__main__':
    compile_take(*[Path(x) for x in sys.argv[1:4]])
