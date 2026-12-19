from takes import *
from scipy.ndimage import gaussian_filter1d
clock=CubicHermiteSpline([0,.19,.29,.36,.52,.72],[0,.11,.33,.41,.46,.72],[1,.45,2,.45,.5,1.])
def ramp(t):return np.where(t<.72,clock(np.clip(t,0,.72)),t)
def source(t,length,empty):return ramp(np.clip(t/length,0,1)*(2.25 if empty else 1.75))*60
def sign(side):return 1 if side=='r' else -1
def other(side):return 'l' if side=='r' else 'r'
def indexside(side):return 0 if side=='r' else 1
def weight(g):return 1. if g=='N' else 1.24
def damp(t,tau,freq):
    a=np.maximum(t,0);return np.exp(-a/tau)*np.sin(freq*a)
def pulse(t,f):return np.exp(-.5*(t/f)**2)
def lift(t,a,b,c,d):return window(t,a,b,c,d)
def path(hand,key,t,w):
    v=donor(hand,key)[:,w.wp]
    return D@at(v,t)@D
def pivot(loc,r):return pos(*loc)@r@pos(*(-np.array(loc)))
def base_pose(w,side,t):
    s=sign(side);h=w.key=='D';z=-10.42 if h else -9.35
    osc=2*np.pi*t/243.+(0. if side=='r' else .67)
    return pos(s*((12.95 if h else 12.2)+.115*np.cos(osc*.93)),40.8-.9*h+.12*np.cos(osc),z+.18*np.sin(osc))@rot(1.15+.225*np.sin(osc*.94),s*(-10.3+1.05*np.sin(osc*.61)),s*2.6+.22*np.cos(osc))
def fire_response(w,side,x):
    s=sign(side);h=w.key=='D'
    v=D@w.clip('fire')[:,w.wp]@D
    r=inv(v[0])@v
    rvec=Rot.from_matrix(r[:,:3,:3]).as_rotvec()
    rvec=gaussian_filter1d(rvec,.62,axis=0)
    z=np.clip(x,0,len(v)-1);decay=smooth(-.4,.65,x)*(1-smooth(.52*len(v),len(v)-1,x))
    sample=lambda ch:np.interp(z,np.arange(len(v)),ch)*decay
    yaw=sample(rvec[:,2])*57.3;tilt=sample(rvec[:,1])*57.3;pitch=sample(rvec[:,0])*57.3
    # Native slide and hammer clocks are independent. Recoil acts about a palm pivot.
    load=damp(x,8.5 if h else 5.,.273 if h else .385)
    impulse=damp(x,4.4 if h else 3.,.41 if h else .56)
    bounce=damp(x,12 if h else 8,.51)
    up=(pitch*.49+load*12.0 if h else pitch*.75+load*15.2)
    return pos(s*(.47*load+.19*bounce),-(4.65 if h else 3.)*impulse,.54*load)@pivot([0,-5.2,-4.2],rot(up,s*(tilt*.31-4.4*load),s*(yaw*.26-1.55*load)))
def reload_path(w,side,base,t,empty):
    s=sign(side);h=w.key=='D'
    dur=reload_len(w.key,empty);span=135 if empty else 105
    f=source(t,dur,empty);p=path(side,'reload_empty' if empty else 'reload',f,w)
    # Preserve the original flick and lower the magazine well below the frame only at the exchange.
    k=(p[:,2,3]+13.4);low=smooth(4,31,-k)
    up=window(f,4,17,27,42)
    z=k*np.where(k>0,1.31,.295)
    # The hand finds the replacement just below the lower image boundary, rising on the seat impulse.
    z+=window(f,42,61,69,span-2)*4.8+window(f,59,75,94,110)*4.2
    tr=base[:,:3,3].copy()
    tr[:,0]+=s*((p[:,0,3]*s-17)*.59-2.15*up-1.1*low)
    tr[:,1]+=(p[:,1,3]-43.4)*.58
    tr[:,2]+=z+(.4 if h else .12)*up
    # Return is governed by the same contact markers as the project dual source.
    seat=window(f,56,63,64,73)
    release=window(f,91,96,97,105) if empty else 0.
    tr[:,2]+=1.18*seat+.6*release
    tr[:,1]-=.5*seat+.9*release
    a=mix(I,inv(path(side,'idle',np.zeros(len(f)),w))@p,.59)
    a[:,:3,3]=0
    roll=window(f,5,18,27,43)*45+low*3.-18.*window(f,49,65,span-27,span-5)
    goal=mat(p=tr)@mat(base[:,:3,:3])@rot(-2*seat+3.3*release,s*roll,s*(up*5.+low*7.))@a
    return mix(base,goal,window(f,0,6,span-10,span))
def action_path(w,side,c,t):
    s=sign(side);h=w.key=='D'
    base=base_pose(w,side,t);m=base.copy();activity=np.zeros(len(t))
    for f,hand,k,*duration in c['events']:
        x=t-f
        if hand not in ('b',side):
            if k=='strike':
                amt=window(x,-6,6,17,40)
                reserve=window(x,16,27,37,49)
                m=m@pos(s*(6.8*amt+2.3*reserve),-7.4*amt-1.5*reserve,-12.6*amt-3.5*reserve)@rot(-22*amt-4*reserve,s*18*amt,-s*11*amt)
            if k=='inspect':
                amt=window(x,-4,31,102,147)
                m=m@pos(s*3.6*amt,-2*amt,-3.4*amt)@rot(-3.1*amt,s*5*amt,-s*6*amt)
            if k in ['reload','reload_empty']:
                amt=window(x,-5,20,45,85)
                m=m@pos(s*.85*amt,0,-.32*amt)@rot(0,s*2*amt,-s*.7*amt)
            continue
        if k in ('equip','holster','draw_empty'):
            v=np.clip((x if k!='holster' else 39-x),0,39)
            a=path(side,'equip',v,w);b=path(side,'idle',v*0,w)
            goal=base@inv(b)@a
            low=1-smooth(2,25,v)
            goal[:,2,3]-=12*low
            goal[:,0,3]+=s*(1.9*low-1.6*pulse(v-28,6))
            goal=goal@rot(-16*low,s*(-11*low+9*pulse(v-27,5)),s*3*low)
            m=mix(m,goal,1-smooth(31,39,v))
            m=m@rot(3.7*damp(v-30,5,.4),s*2.5*damp(v-31,5,.37),0)
        if k=='walk':
            a=window(x,0,18,duration[0]-18,duration[0]);q=x/60*2*np.pi*1.7
            m=m@pos(.65*a*np.sin(q),.46*s*a*np.sin(q),a*(.31*np.cos(q*2)+s*.4*np.cos(q)))@rot(s*a*np.sin(q)*1.1,a*np.sin(q)*1.6,a*np.cos(q))
        if k=='sprint':
            u=window(x,0,18,duration[0]-20,duration[0])
            a=path(side,'sprint',(x+(0 if s==1 else 30))*1.12%60,w)
            a[:,0,3]-=s*2.0;a[:,1,3]+=7.;a[:,2,3]-=3.
            a=a@rot(-17,3.*s,-3.5*s)
            m=mix(m,a,u)
        if k in ('reload','reload_empty'):
            active=(x>=0)&(x<=reload_len(w.key,k.endswith('empty')))
            if active.any():m[active]=reload_path(w,side,m[active],x[active],k=='reload_empty')
            activity[active]=.8
        if k in ('fire','last'):
            active=(x>=0)&(x<48)
            m[active]=m[active]@fire_response(w,side,x[active])
            activity=np.maximum(activity,window(x,-1,1,13,29)*.62)
        if k=='inspect':
            u=window(x,0,39,96,139)
            nod=window(x,43,66,74,103)
            m=m@pos(-s*8*u, -5.5*u+1.7*nod,5.35*u)@rot(17*u-9.*nod,-s*(48*u-27*nod),s*(26*u+14*nod))
            activity=np.maximum(activity,u)
        if k=='strike':
            # Strike path until follow-through. Pose the unspun wrist platform for the separate relative turn.
            a=path(side,'quickcombat' if s==1 else 'quickcombat_left',np.clip(x,0,48),w)
            f=window(x,0,7,16,26);ret=window(x,15,24,36,47)
            a[:,0,3]=a[:,0,3]*.54+s*1.2
            a[:,1,3]=np.minimum(a[:,1,3],48.)
            a[:,2,3]=a[:,2,3]*.49+.2
            a=a@rot(7*f,s*6*f,-s*25*f)
            m=mix(m,a,f)
            cycle=window(x,17,28,36,48)
            gather=window(x,16,21,22,30)
            m=m@pos(s*(.8*gather-1.4*cycle),-3.8*gather+2.8*cycle,1.8*gather+6.7*cycle)@rot(17*gather+8*cycle,-s*11*gather+s*3*cycle,s*(8*gather+32*cycle))
            m=m@rot(-1.7*damp(x-40,3.5,.65),s*3.1*damp(x-39,3.2,.59),0)
            activity=np.maximum(activity,f)
    return m,activity
def avoid(r,l,ar,al):
    # Separate swept hand, guard and muzzle capsules before solving elbows. Active side keeps priority.
    q=np.array([[0,-10,-6.],[0,-6,-3],[0,0,1.5],[0,7,2.7],[0,15,3.]])
    radii=np.array([5.1,5.4,5.8,4.,3.8])
    def cloud(x):return xform(q,x)
    for _ in range(3):
        p=cloud(r)[:,:,None]-cloud(l)[:,None]
        d=np.sqrt(np.maximum(0,(radii[:,None]+radii[None]+2.)**2-p[...,1]**2-p[...,2]**2))
        fix=np.maximum(0,np.where(d>.001,d-p[...,0],0)).max((1,2))
        carry=np.maximum.reduce([np.roll(fix,j)*np.exp(-.5*(j/4.3)**2) for j in range(-9,10)])
        u=.5-.45*np.tanh((ar-al)*3.)
        r[:,0,3]+=u*carry;l[:,0,3]-=(1-u)*carry
    return r,l
