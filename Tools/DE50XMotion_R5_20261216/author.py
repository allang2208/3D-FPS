"""DE50X V2.2 / V9. Original first-person animation palette.
Consumes the analytical inventory, never original mod samples. Coordinates are shot space.
"""
from fit import out,work,np,json,Rotation,Path
from scipy.interpolate import PchipInterpolator as Pchip
from scipy.spatial.transform import Slerp
from math import pi
rate=60
study=json.loads((out/'Study/study.json').read_text(encoding='utf8'))
d=np.load(work/'poses.npz')
skin=np.load(work/'skin.npz')
names=d['names'].tolist()
I=np.eye(3)
aux=['Display','Crown','Accent','Old','New','Camera','upperarm_l','upperarm_r']
morph=['Delta_%02d'%i for i in range(16)]
bones=names+aux+morph
parents=skin['parents'].tolist()+['root','Display','Display','Display','Display','root','clavicle_l','clavicle_r']+['root']*len(morph)
pivot=np.array([1.,30.,-14.5])
base=np.array([-.11,42.70,-11.68])
centers=np.vstack([skin['centers'],pivot,[0,43,-6.55],[0,32,-6.2],d["carry"][76],d["carry"][76]+[-9.,0.,0.],[-10.45,-6.8,-.2],
                   *[.4*skin['centers'][names.index('clavicle_'+s)]+.6*skin['centers'][names.index('upperarm_twist_01_'+s)] for s in ('l','r')],np.zeros((16,3))])
parent_id=np.array([bones.index(k) if k in bones else -1 for k in parents])
original=d['motion'];c0=d['coeff']
home=d['carry'][76];home_turn=d['turn'][76]
cam0=centers[bones.index('Camera')]
def basis(direction):
    y=np.array(direction);y=y/np.linalg.norm(y);x=np.cross(y,[0,0,1]);x/=np.linalg.norm(x)
    return np.stack([x,np.cross(x,y),-y],axis=1)
cam_rest=basis([.065,1,-.173])
def rpy(a):return Rotation.from_euler('xyz',a,degrees=True).as_matrix()
def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1)[...,None],1e-10)
def smooth(a,b,x):
    u=np.clip((x-a)/(b-a),0,1);return u*u*(3-2*u)
def window(t,a,b,c,z):return smooth(a,b,t)*smooth(z,c,t)
def damp(t,on,omega,decay):
    z=np.maximum(0.,t-on);return np.exp(-decay*z)*np.sin(z*omega)
def stepcurve(t,*rows):
    a=np.asarray(rows);return Pchip(a[:,0],a[:,1:],axis=0)(np.clip(t,a[0,0],a[-1,0]))
def sample(arr,x):
    x=np.clip(x,0,len(arr)-1)
    i=np.floor(x).astype('i');u=(x-i).reshape((len(i),)+(1,)*(arr.ndim-1))
    return arr[i]*(1-u)+arr[np.minimum(i+1,len(arr)-1)]*u
def orthogonal(m):
    x=unit(m[...,0]);z=unit(np.cross(x,m[...,1]));y=np.cross(z,x)
    return np.stack([x,y,z],axis=-1)
def sampleR(arr,x):return orthogonal(sample(arr,x))
def mixR(a,b,t):
    v=Rotation.from_matrix(b@a.transpose(0,2,1)).as_rotvec()
    return Rotation.from_rotvec(v*t[:,None]).as_matrix()@a
def mv(r,p):return np.einsum('...ij,...j->...i',r,p)
def axis(x,y,z):
    x,y,z=np.broadcast_arrays(x,y,z)
    return np.stack([x,y,z],axis=-1)
def euler(x,y,z):
    return rpy(axis(x,y,z))
def normtime(t,pts):return stepcurve(t,*pts)[:,0]
gait_times={'walk':1.12,'jog':.858,'sprint':.720,'super_sprint':.655}
gait_tilt={'walk':(0,0,0,0,0,0),'jog':(-1.35,-.64,-1.65,-6.2,5.3,6.1),
 'sprint':(-3.8,-2,-3.1,-10.,11.,22.),'super_sprint':(2.2,-.4,-4.7,37.,-8.,-14.)}
def gait_of(k):
    return next((g for g in ('super_sprint','sprint','jog','walk') if g in k),'walk')
def duration(s,e,quick):
    k=s['name'];r=s['records'][e]
    action=next((a for a in study['actions'] if a['key'] in s['aliases'] and a['length'] and (not quick or 'Quick' in a['key'])),None)
    if quick:return action['length']*.75
    if k.startswith('reload') or k.startswith('inspect'):return action['length']
    if k=='idle':return 3.6
    if k=='a_idle_active':return 25.6667
    if k in ['ads_in','ads_out']:return .3
    if k.startswith('fire'):return (.49 if 'last' in k else .625)+(.067 if e else 0.)
    if k.startswith('melee'):return .78 if '_hit' in k else .86
    if k.endswith('_offset'):return .4
    if k.endswith('_loop'):return 3.30 if k=='freefall_loop' else gait_times[gait_of(k)]*2
    if k in ['holster','draw','draw_first']:return action['length']
    return max(.18,r['span'] or .18)

def kind_of(k):
    if k.startswith('reload'):return 'exchange'
    if k.startswith('inspect'):return 'inspection'
    if k.startswith('fire'):return 'reaction'
    if k.startswith('melee'):return 'gesture'
    if k in ('draw','draw_first','holster'):return 'entry'
    if k.startswith('ads'):return 'focus'
    if k=='idle' or k=='a_idle_active':return 'rest'
    if k.endswith('_offset'):return 'pose'
    if k.startswith('a_'):return 'delta'
    if k.endswith('_loop'):return 'cycle'
    return 'transition'

class Shot:
    def __init__(self,seq,endpoint,quick=False):
        k=seq['name'];self.seq=seq;self.k=k;self.e=endpoint;self.rec=seq['records'][endpoint];self.kind=kind_of(k)
        self.quick=quick;self.empty='empty' in k or 'last' in k;self.fast='fast' in k or quick
        self.var=2 if 'xmaglrg' in k else int('xmag' in k)
        tag=('_p%d'%endpoint) if len(seq['records'])>1 else ''
        self.id='AW5_'+k+tag+('_quick' if quick else '')
        self.duration=duration(seq,endpoint,quick)
        self.frames=max(2,round(self.duration*rate)+1)
        self.t=t=np.linspace(0,1,self.frames);self.seconds=t*(self.frames-1)/rate
        self.zero=z=t*0.;self.one=z+1
        self.unit=np.tile(I,(self.frames,1,1))
        self.r=self.unit.copy();self.xyz=np.zeros((self.frames,3))
        self.clock=z+76;self.weight=z.copy()
        self.add=np.zeros((self.frames,6));self.camera=np.zeros((self.frames,3))
        self.oldR=self.unit.copy()@home_turn;self.old=self.xyz.copy()+home
        self.newR=self.oldR.copy();self.new=self.old.copy()
        self.vis=np.column_stack((self.one,z));self.trim=z.copy();self.accent=z.copy()
        self.offsetL=np.zeros((self.frames,6));self.focus=z.copy()
        self.events=[]
        self.neutral=seq['additive'] and self.rec['empty']
        self.loop=self.kind in ('cycle','rest')
        self.ads=bool('aim_offset' in seq['parameters'] and endpoint==1)
        # Only broad intensity statistics and coverage influence these art controls.
        self.energy=float(np.clip(np.log1p(self.rec['cam_turn'] or 0)/3.25,.56,1.32))
        self.swing=float(np.clip(((self.rec['wrist_median'] or 29)-29)/19,-.45,1.1))
    def cue(self,at,label):
        self.events.append({'key':label,'frame':round(at*(self.frames-1))+1})
    def use_r4(self,clock,envelope):
        self.clock=clock
        self.weight=envelope
        self.envelope=envelope
        r=sampleR(d['rot'],clock)
        p=mv(r,pivot)+sample(d['off'],clock)-pivot
        self.r=mixR(self.unit,r,envelope);self.xyz=p*envelope[:,None]
        self.camera+=sample(d['cam'],clock)*envelope[:,None]
    def gesture(self,weights,six):
        self.add+=np.asarray(weights)[:,None]*np.array(six)
    def aim(self,u):
        # A smooth first-person screen shift. The V9 mesh remains at its accepted scale.
        self.focus=u
        self.gesture(u,[-7.35,1.02,1.47,-1.9,-1.45,-3.7])
        self.camera[:,1]+=.28*u
    def rest(self):
        t=self.t;w=2*pi*t
        a=.51 if self.k=='idle' else 1.
        breath=(np.sin(w*(1 if self.k=='idle' else 7))+.14*np.sin(w*(2 if self.k=='idle' else 13)))
        shift=np.sin(w*(1 if self.k=='idle' else 3))*(.6-.4*np.cos(2*w))
        self.gesture(a*breath,[.018,.11,.205,.21,.16,-.07])
        self.gesture(a*shift,[.25,.13,.015,-.22,.51,.27])
        if self.k=='a_idle_active':
            for peak,dur,sign in [(.19,.053,1),(.52,.076,-1),(.841,.044,1)]:
                q=window(t,peak-dur,peak-.25*dur,peak,peak+dur)
                self.gesture(q,[-.46*sign,-.27,-.35,1.55*sign,-2.45,1.85*sign])
                self.offsetL+=q[:,None]*[.08,-.11,.07,.48,-.25,1.2]
        self.camera[:,0]=a*.123*shift
        self.camera[:,1]=a*.157*breath
    def entry(self):
        t=self.t;first=self.k=='draw_first';outgoing=self.k=='holster'
        u=1-t if outgoing else t
        if first:
            clock=normtime(t,[(0,0),(.15,9),(.4,18),(.55,29),(.73,38),(.94,55),(1,76)])
            self.use_r4(clock,1-smooth(.77,1,t))
            self.gesture(window(t,.16,.37,.43,.69),[-.84,-.54,.61,2.14,-3.55,5.9])
            self.trim=window(t,.25,.353,.412,.482)
            self.accent=window(t,.23,.37,.51,.66)
            self.cue(.43,'first_accent')
        else:
            broad=1-smooth(0,.84,u)
            self.gesture(broad,[7.1 if outgoing else 6.2,-7,-24,-44,21,(-31 if outgoing else -21)])
            self.gesture(np.sin(pi*u)**2,[1.5 if outgoing else -.48,-2.03,-.67,2,5.2,7.1])
            kick=damp(u,.62,29,8)*smooth(1,.91,u)*(1.28 if self.quick else 1)
            self.gesture(kick,[-.8,.85,.86,2.3,-2.9,2.5])
            self.camera[:,2]=(-1.4 if outgoing else 1.5)*np.sin(pi*t)**2
            if self.quick:self.gesture(window(u,.06,.34,.48,.8),[.52,.4,.37,2,-3.2,-3.35])
        self.cue(.12 if outgoing else .82,'blend_out' if outgoing else 'blend_in')
    def exchange(self):
        t=self.t;fast=self.fast;v=self.var;empty=self.empty;focus=self.e
        a=.175-.037*fast+.019*focus+.011*v
        b=.322-.052*fast+.010*v
        c=.452-.062*fast-.028*empty+.016*v
        end=.586-.072*fast-.037*empty+.017*v
        clock=390+normtime(t,[(0,0),(a*.51,10),(a,24),(b,41),(c,56),(end,70),
                                (end+.07,77),(.866+.013*v,96),(.96,116),(1,126)])
        en=window(t,0,.114,.84,1)
        self.use_r4(clock,en)
        lean=window(t,.04,.32,end,.94)
        self.gesture(lean,[.28*v-1.35*focus,.4*fast-.22*v,.45-1.15*focus,-.75*v-2*focus,-2.7*v+2.6*fast,-3.35*empty+1.2*v])
        self.gesture(window(t,a-.093,a-.018,a+.019,a+.105),[.91,.27,-.45,1.55,-2.38,3.35])
        self.gesture(damp(t,end,38,12)*smooth(1,.925,t),[-.58,.47,.73,2.85,-1.76,1.91])
        # Separate actors for the two silhouettes. The departing prop becomes free of the presentation root.
        z=np.maximum(0,clock-414)
        scale=1+v*.083
        rdrop=np.clip((clock-414)/16,0,1)
        self.oldR=home_turn@euler(30*rdrop**2,-34*rdrop**2,(32+7*v)*rdrop**2)
        self.old=home+mv(home_turn,axis(-.51*rdrop**2,-.04*rdrop,-(7.25*rdrop+18*rdrop**2)*scale))
        new_time=np.maximum(431.,np.minimum(460.,clock))
        self.newR=sampleR(d['turn'],new_time)
        self.new=sample(d['carry'],new_time)
        # V9 fingers, incoming trim, and camera are synchronized to this performance clock.
        hold=window(t,b,c,end-.045,end+.05)
        tilt=hold*(.075*v+.07*self.swing)
        self.offsetL[:,0]-=tilt
        self.new[:,0]-=tilt*smooth(end,end-.064,t)
        # Switch only while occluded. The resting silhouette is restored for the next independent clip.
        swap=t>=.896
        self.old[swap]=home;self.oldR[swap]=home_turn
        self.vis[:,0]=((clock<430.)|swap).astype(float)
        self.vis[:,1]=((clock>=431.)&(~swap)).astype(float)
        self.free=(clock>417)&(clock<430)
        self.release=417
        self.release_time=clock
        if focus:self.aim(1-.67*lean)
        if empty:
            at=end+.115
            self.trim=1-smooth(at-.038,at+.017,t)
            self.accent=window(t,end-.033,at-.041,at,at+.061)
            self.gesture(window(t,at-.057,at,at+.01,at+.094),[-.39,.27,.52,3.6,1.64,-1.2])
            self.cue(at,'upper_return')
        self.camera*=self.energy*(.77 if focus else 1.)
        self.camera[:,1]+=.85*damp(t,end,43,13)*smooth(1,.9,t)
        for at,name in [(a,'release'),(b,'incoming'),(c,'contact_begin'),(end,'seat'),(.884,'grip_return')]:self.cue(at,name)
    def inspection(self):
        t=self.t;v=self.var;empty=self.empty
        # A reveal, a moving pause, the handoff back to the pose, and the return arc.
        split=.502+.012*v if empty else .414+.009*v
        a=smooth(0,1,np.clip(t/split,0,1))
        b=smooth(0,1,np.clip((t-split)/(1-split),0,1))
        cast=normtime(a,[(0,490),(.115,479),(.29,458),(.49,448-v),(.56,449-v),(.74,459),(.916,480),(1,490)])
        scan=normtime(b,[(0,96),(.12,136),(.32,180),(.5,230),(.65,270),(.88,335),(1,389)])
        envelope=np.where(t<split,window(a,0,.16,.87,1),window(b,0,.12,.83,1))
        self.use_r4(np.where(t<split,cast,scan),envelope)
        # Keep a continuous visual line over the splice, with subtle finger flex and a drifting camera.
        self.gesture(window(t,.035,.25,split+.055,.90),[-1.83+.44*v,1.25,-.48,1.1*empty,-2.3*v,3.3])
        self.gesture(window(a,.09,.43,.59,.94),[-1.6,-.5,.74,-1.35,-8.2-v,5.3])
        self.gesture(window(b,.17,.42,.44,.7),[.26*v,-.65,.64,2.8,-1.79,-2.8])
        self.gesture(damp(t,.81,42,14)*smooth(1,.94,t),[.24,.31,-.35,-.9,1.27,.72])
        held=t<split
        p=sample(d['carry'],cast)
        m=sampleR(d['turn'],cast)
        self.old[held]=p[held];self.oldR[held]=m[held]
        self.camera*=np.clip(self.energy,.7,1.19)
        self.camera[:,2]+=1.5*window(a,.14,.45,.55,.92)
        if empty:
            self.trim=1-.21*window(b,.21,.43,.57,.8)
            self.accent=window(a,.35,.48,.67,.91)
        else:
            self.trim=.66*window(b,.53,.611,.661,.73)
            self.accent=window(b,.47,.59,.64,.74)
        self.cue(.31*split,'handoff')
        self.cue(.49*split,'hold')
        self.cue(.70*split,'return')
        self.cue(split+.36*(1-split),'show_finish')
    def reaction(self):
        t=self.t;sec=self.seconds;focus=self.e;last='last' in self.k;variant='gripvert' in self.k
        strength=(.74 if focus else 1.)*(.88 if variant else 1.)
        if focus:self.aim(self.one)
        kick=window(sec,.0,.048,.052,.18)*strength
        self.gesture(kick,[.27 if not variant else -.17,-1.25,.82,5.3 if not last else 6.2,-1.78,.26])
        tail=damp(sec,.057,35,9.3)*smooth(.94,.71,t)*strength
        self.gesture(tail,[.14,.47,.25,-1.96,.92,-.78])
        self.camera+=axis(.44*tail,.9*kick-.45*tail,.28*kick+.1*tail)
        self.trim=smooth(0,.051,sec) if last else window(sec,0,.042,.047,.105)
        self.accent=window(sec,.01,.07,.083,.144)
        if variant:
            self.gesture(np.sin(pi*t)**2,[.31,-.11,-.32,-.9,1.31,.57])
            self.offsetL+=self.one[:,None]*[-.14,.13,-.18,1.0,-1.2,-1.]
        self.cue(.05,'impulse');self.cue(.65,'settle')
    def melee(self):
        t=self.t;hit='_hit' in self.k;idx=int(self.k[-1])-1
        family=[(10,-3.4,4,3,-14,-28),(-10,-3.,2.7,12,18,36),(2.5,-6.3,-4,-18,13,6)]
        shape=np.array(family[idx],float)
        # Overshoot is shortened for the blocked gesture.
        prep=window(t,0,.21,.225,.445)
        swing=window(t,.19,.465,.48,.92 if not hit else .756)
        end=window(t,.47,.575,.615,.996)
        self.gesture(prep,shape*.53)
        across=shape*[-.73,-1.45,-.68,-.65,-.62,-.78]
        self.gesture(swing,across)
        self.gesture(end,shape*(.24 if hit else -.29))
        if hit:
            self.gesture(damp(t,.477,46,9)*smooth(1,.82,t),[.83,-1.32,.65,-2.4,2.9,-3.41])
        self.camera+=axis(.16*across[0]*swing,-.73*prep+1.37*swing,.088*shape[5]*(prep-swing))
        self.offsetL[:,2]=-.35*prep-.42*swing
        self.cue(.47,'blocked' if hit else 'sweep');self.cue(.88,'return')
    def offset(self):
        k=self.k;t=self.t;u=self.one
        if k=='aim_offset':self.aim(u)
        elif k=='empty_offset':self.trim=u;self.accent=.38*u
        elif k.startswith('grip'):
            sign=1 if 'cowboy' in k else -1
            self.offsetL+=u[:,None]*[.38*sign,.19,-.357*sign,1.7*sign,-2.55,2.5*sign]
            self.gesture(u,[.11*sign,0.,0.,-.55,-.8*sign,1.25*sign])
        else:self.gesture(u,gait_tilt[gait_of(k)])
    def focus_change(self):
        t=self.t;reverse=self.k.endswith('out');u=1-t if reverse else t
        self.aim(smooth(0.,1.,u))
        self.gesture(np.sin(pi*t)**2,[-.37,-.23,-.42 if reverse else .24,.76,-1.95 if reverse else 2.23,.35])
        self.camera[:,2]+=.46*np.sin(pi*t)**2*(-1 if reverse else 1)
        self.cue(.5,'focus_mid')
    def movement(self):
        t=self.t;k=self.k;g=gait_of(k)
        if k in ('a_jumpdelta','jump','a_landdelta','jump_land'):
            up='jump' in k and 'land' not in k
            z=window(t,0,.27,.34,.95)
            self.gesture(z,[.15,-.67,1.25 if up else -1.86,4.31 if up else -6.45,-1.58,1.22])
            echo=damp(t,.32,19,5.5)*smooth(1,.76,t)
            self.gesture(echo,[-.19,.41,-.58 if up else .62,1.37,-.34,.52])
            self.camera[:,1]+=z*(.65 if up else -1.15)
            if not k.startswith('a_'):
                self.gesture(np.sin(pi*t)**2,[0,.1,-.17,.17,.35,.02])
                self.cue(.285,'lift' if up else 'land')
            return
        if k=='freefall_loop':
            wave=2*pi*t;self.gesture(1.-np.cos(wave),[.45,.27,.82,3,-4.1,1.52])
            self.gesture(np.sin(2*wave),[-.73,.32,.31,-.71,1.66,2.12])
            self.camera[:,2]=.86*np.sin(wave)
            return
        if k.endswith('_loop'):
            i=list(gait_tilt).index(g);w=t*4*pi;power=[.62,1.14,1.52,1.85][i]
            if g=='super_sprint' and self.e==0:
                power*=.58
                self.gesture(np.sin(2*w),[-.26,.18,.06,-.75,-.12,.52])
            self.gesture(power*np.sin(w),[.53,.125,.025,.74,1.84,.96])
            self.gesture(power*(np.cos(w)-1),[.08,.1,.016,.24,.32,.46])
            self.gesture(power*np.sin(2*w),[-.035,-.19,.42,1.13,.21,.095])
            self.gesture(power*np.sin(4*w),[.01,.03,.072,.16,-.013,-.042])
            self.camera+=power*axis(.175*np.sin(w),.225*np.sin(2*w),.32*np.sin(w))
            for at in (0.,.25,.5,.75):self.cue(at,'step')
            return
        entering=k.endswith('_in') or k.startswith('a_walk_to_')
        u=smooth(0,1,t if entering else 1-t)
        self.gesture(u,gait_tilt[g])
        self.gesture(np.sin(pi*t)**2,[.4,-.45,-.57,1.75,-2.2,1.25])
        self.camera[:,2]=(1. if entering else -1.)*.46*np.sin(pi*t)**2
        if not k.startswith('a_'):
            self.gesture(np.sin(2*pi*t)*np.sin(pi*t),[.16,.08,.25,.46,-.44,.17])
            self.cue(.64,'gait_blend')
    def solve(self):
        if self.neutral:pass
        elif self.kind=='entry':self.entry()
        elif self.kind=='rest':self.rest()
        elif self.kind=='exchange':self.exchange()
        elif self.kind=='inspection':self.inspection()
        elif self.kind=='reaction':self.reaction()
        elif self.kind=='gesture':self.melee()
        elif self.kind=='pose':self.offset()
        elif self.kind=='focus':self.focus_change()
        else:self.movement()
        return self.matrices()
    def matrices(self):
        N=self.frames;r,c=self.r,self.xyz
        a=self.add
        r=euler(a[:,3],a[:,4],a[:,5])@r
        v=c+a[:,:3]+pivot-mv(r,pivot)
        # World transforms are encoded as rotations and image-space origin offsets.
        idx={n:j for j,n in enumerate(bones)}
        RR=np.zeros((N,len(bones),3,3))+I
        TT=np.zeros((N,len(bones),3))
        SS=np.ones_like(TT)
        fitted=sample(original,self.clock)
        M=orthogonal(fitted[:,:,:,:3])
        # Rotation-aware transfer from the V9 support poses. Prop/hands stay in the same frame.
        co=sample(c0,self.clock)
        # Blend the hand silhouette and surface correction as well as the root on
        # entering/exiting a clock segment, e.g. the splice between the two reveals.
        if hasattr(self,'envelope'):
            alpha=self.envelope
            M=orthogonal(I+(M-I)*alpha[:,None,None,None])
            fitted[:,:,:,3]=fitted[:,:,:,3]*alpha[:,None,None]
            co=c0[76]+(co-c0[76])*alpha[:,None]
        twist=euler(self.offsetL[:,3],self.offsetL[:,4],self.offsetL[:,5])
        pivotL=np.array([-5.8,31.,-15.7])
        addL=pivotL+self.offsetL[:,:3]-mv(twist,pivotL)
        for j,n in enumerate(names):
            Q=M[:,j];t=fitted[:,j,:,3]
            if n.endswith('_l'):
                fac=.23 if 'lowerarm' in n else (0 if 'upperarm' in n or 'clavicle' in n else 1.)
                if fac:
                    Y=mixR(self.unit,twist,self.one*fac)
                    Q=Y@Q
                    t=mv(Y,t)+fac*addL
            RR[:,j]=r@Q
            TT[:,j]=v+mv(r,t)
        # The R4 surface contains two twist groups per segment, but the proximal
        # upper-arm pivots have no direct weights. Add their transforms separately.
        refR=sampleR(d['rot'],self.clock)
        refT=sample(d['off'],self.clock)
        if hasattr(self,'envelope'):
            refR=mixR(self.unit,refR,self.envelope)
            refT=refT*self.envelope[:,None]
        def align(a,b):
            u=unit(a);v=unit(b);w=np.cross(u,v)
            q=np.concatenate((w,1+np.sum(u*v,axis=-1,keepdims=True)),axis=1)
            q[np.linalg.norm(q,axis=1)<1e-6]=[0,0,0,1]
            return Rotation.from_quat(q).as_matrix()
        for side in ('_l','_r'):
            cl,el,ha=[idx[q+side] for q in ['clavicle','lowerarm','hand']]
            up=idx['upperarm'+side]
            shoulder=centers[up]
            wrist=.68*centers[ha]+.32*centers[idx['lowerarm_twist_01'+side]]
            def refpoint(j,pt):
                return refT+mv(refR,mv(M[:,j],pt)+fitted[:,j,:,3])
            s=refpoint(cl,shoulder);e=refpoint(el,centers[el]);h=refpoint(ha,wrist)
            target=mv(RR[:,ha],wrist)+TT[:,ha]
            ulen=np.linalg.norm(e-s,axis=1);flen=np.linalg.norm(h-e,axis=1)
            direction=unit(target-s)
            dist=np.maximum(.5,np.linalg.norm(target-s,axis=1))
            # Reach moves the shoulder slightly, preventing a pole inversion at full extension.
            advance=np.maximum(0.,dist-ulen-flen+.025)
            S=s+direction*advance[:,None]
            dist-=advance
            pole=unit((e-s)-direction*np.sum(direction*(e-s),axis=1)[:,None])
            along=(ulen*ulen-flen*flen+dist*dist)/(2*dist)
            height=np.sqrt(np.maximum(0,ulen*ulen-along**2))
            E=S+along[:,None]*direction+height[:,None]*pole
            arot=align(e-s,E-S);brot=align(h-e,target-E)
            # Keep palm and finger contact in the prop's frame. Reorient proximal segments
            # around their own landmarks rather than swinging the shoulder with the camera.
            for stem in ('clavicle','upperarm_twist_01','upperarm_twist_02','lowerarm','lowerarm_twist_01','lowerarm_twist_02'):
                j=idx[stem+side]
                turn,src,dst=(brot,h,target) if stem.startswith('lower') else (arot,s,S)
                if j==cl:turn=self.unit
                RR[:,j]=turn@refR@M[:,j]
                TT[:,j]=dst+mv(turn,refT+mv(refR,fitted[:,j,:,3])-src)
            RR[:,up]=arot@refR@M[:,cl]
            TT[:,up]=S-mv(RR[:,up],shoulder)
        RR[:,idx['Display']]=r;TT[:,idx['Display']]=v
        # Subtle independent exterior animation for the top finish and the raised inset.
        for n,local_r,local_t in [
            ('Crown',euler(-self.trim*.55,.15*self.trim,self.zero),axis(self.zero,-1.39*self.trim,.031*self.trim)),
            ('Accent',euler(6.4*self.accent,self.zero,self.zero),axis(self.zero,.034*self.accent,-.067*self.accent))]:
            j=idx[n];center=centers[j]
            RR[:,j]=r@local_r
            TT[:,j]=v+mv(r,local_t+center-mv(local_r,center))
        # The old and new display objects have independent parents throughout the exchange.
        for side,(Q,Pc,n) in enumerate([(self.oldR,self.old,'Old'),(self.newR,self.new,'New')]):
            j=idx[n];RR[:,j]=r@Q;TT[:,j]=v+mv(r,Pc)
            if not side and hasattr(self,'free') and self.free.any():
                first=np.flatnonzero(self.free)[0]
                last=max(0,first-1)
                Q0=RR[last,j];p0=TT[last,j]
                u=(self.release_time[self.free]-self.release_time[last])/13
                spin=euler(38*u,-56*u,(67+13*self.var)*u+19*u*u)
                RR[self.free,j]=Q0@spin
                velocity=(TT[last,j]-TT[max(0,last-1),j])*13/max(1.e-4,self.release_time[last]-self.release_time[max(0,last-1)])
                # ballistic departure continues in scene space, independently of camera tilt
                TT[self.free,j]=p0+velocity*u[:,None]+axis(-6.5*u,1.13*u,-24.0*u*u)
            SS[:,j]=np.maximum(self.vis[:,side,None],1.e-5)
            SS[:,j,2]*=1+.078*self.var
            TT[:,j]+=RR[:,j,:,2]*(.22*self.var)
            RR[:,j]=RR[:,j]@home_turn.T
            TT[:,j]-=mv(RR[:,j],centers[j])
        A=self.camera[:,0];B=self.camera[:,1];D=self.camera[:,2]
        ys=unit(axis(.065+A*.014,self.one,-.173+B*.015))
        xs=unit(np.cross(ys,[0,0,1]));zs=np.cross(xs,ys)
        cam=np.stack([xs,zs,-ys],2)@euler(self.zero,self.zero,D)
        RR[:,idx['Camera']]=cam@cam_rest.T
        TT[:,idx['Camera']]=cam0-mv(RR[:,idx['Camera']],cam0)
        TT[:,len(names)+len(aux):]=co.reshape(N,-1,3)
        # Simple bone bases at rest. Collapse to armature-local F-curves.
        abspos=TT+mv(RR,centers)
        loc=abspos-centers;ori=RR.copy()
        which=np.where(parent_id>=0)[0];par=parent_id[which]
        inv=RR[:,par].transpose(0,1,3,2)
        ori[:,which]=inv@RR[:,which]
        loc[:,which]=mv(inv,abspos[:,which]-abspos[:,par])-(centers[which]-centers[par])
        qr=Rotation.from_matrix(ori.reshape(-1,3,3)).as_quat().reshape(N,-1,4)[:,:,[3,0,1,2]]
        sign=np.sign((qr[1:]*qr[:-1]).sum(-1))
        qr[1:]*=np.cumprod(np.where(sign<0,-1,1),axis=0)[...,None]
        data=np.concatenate([loc,qr,SS],axis=2)
        # Explicit reference channels have a single key and a specified playback span.
        if self.loop:data[-1]=data[0]
        return data.astype('f')
def compress(y,events):
    # Adaptive, shared key times per channel vector. Keep every transition and contact key.
    N=len(y); anchors=sorted(set([0,N-1]+[min(N-1,max(0,e['frame']-1)) for e in events]))
    result=[];indices=[];values=[]
    for bone in range(len(bones)):
        for start,count,tol in [(0,3,.0035),(3,4,.00042),(7,3,.00001)]:
            v=y[:,bone,start:start+count].astype('d')
            if start==7 and np.all(v==1.):continue
            if bone>=len(names)+len(aux):
                if start!=0:continue
                tol=.001
            if np.ptp(v,axis=0).max()<1e-6:keep=[0]
            else:
                keep=set(anchors)
                pending=list(zip(anchors[:-1],anchors[1:]))
                while pending:
                    i,j=pending.pop()
                    if i+1>=j:continue
                    fraction=np.arange(1,j-i)[:,None]/(j-i)
                    guess=v[i]+fraction*(v[j]-v[i])
                    if start==3:guess=unit(guess)
                    error=np.max(abs(v[i+1:j]-guess),axis=1)
                    m=error.argmax()
                    if error[m]>tol:
                        k=i+1+int(m);keep.add(k);pending.extend([(i,k),(k,j)])
                keep=sorted(keep)
            for channel in range(count):
                seq=v[keep,channel]
                if np.max(np.abs(seq))<1.e-7:seq=np.zeros_like(seq)
                result.append((bone,start+channel,len(indices),len(keep)))
                values.extend(seq.tolist());indices.extend(np.array(keep)+1)
    return np.asarray(result,'i'),np.asarray(indices,'i'),np.asarray(values,'f')
def layer_delta(y,base):
    delta=y.astype('d')
    delta[:,:,:3]-=base[None,:,:3]
    delta[:,:,7:]/=np.maximum(base[None,:,7:],1e-8)
    q=Rotation.from_quat(y[:,:,[4,5,6,3]].reshape(-1,4)).as_matrix().reshape(len(y),len(bones),3,3)
    neutral=Rotation.from_quat(base[:,[4,5,6,3]]).as_matrix()
    z=Rotation.from_matrix((neutral.transpose(0,2,1)@q).reshape(-1,3,3)).as_quat().reshape(len(y),-1,4)[:,:,[3,0,1,2]]
    z[0]*=np.where(z[0,:,0:1]<0,-1,1)
    signs=np.sum(z[1:]*z[:-1],axis=2)
    z[1:]*=np.cumprod(np.where(signs<0,-1,1),axis=0)[...,None]
    delta[:,:,3:7]=z
    # COMBINE uses the identity quaternion and scale of one as its reference.
    return delta.astype('f')

def make():
    (out/'Output').mkdir(parents=True,exist_ok=True)
    base=Shot(next(s for s in study['sequences'] if s['name']=='aim_offset'),0).solve()[0]
    items=[];cursor=1
    for j,seq in enumerate(study['sequences']):
        for variant,quick in [(i,False) for i in range(len(seq['records']))]+([(0,True)] if seq['name'] in ('draw','holster') else []):
            s=Shot(seq,variant,quick)
            y=s.solve()
            tracks,times,values=compress(y,s.events)
            np.savez_compressed(work/(s.id+'.npz'),tracks=tracks,times=times,values=values)
            q=s.rec
            item=dict(id=s.id,sequence=seq['name'],index=j,endpoint=variant,quick=quick,mode=s.kind,
                      samples=s.frames,start=cursor,end=cursor+s.frames-1,fps=rate,seconds=round((s.frames-1)/rate,6),
                      source_record=q['record'],stats={'wrist':q['wrist_median'],'camera':q['cam_turn']},
                      events=s.events,loop=s.loop,layer=seq['additive'],neutral=s.neutral,
                      parameters=seq['parameters'],overlays=[x['sequence'] for x in seq['layers']],
                      controls=len(values),unreduced=int(y.size))
            if item['layer'] and not item['neutral']:
                layer_id=s.id.replace('AW5_','AL5_',1)
                item['delta_action']=layer_id
                tr,tx,ty=compress(layer_delta(y,base),s.events)
                np.savez_compressed(work/(layer_id+'.npz'),tracks=tr,times=tx,values=ty)
            items.append(item);cursor+=s.frames
            print('%03d'%len(items),s.id,s.frames,len(values),flush=True)
    routes={}
    for row in study['actions']:
        targets=[]
        for raw in row['targets']:
            choices=[s for s in items if s['sequence']==raw and s['quick']==row['key'].endswith('_Quick')]
            if row['key']=='Fire_Ads':choices=[s for s in choices if s['endpoint']==1]
            targets.extend(k['id'] for k in choices)
        routes[row['key']]=dict(actions=targets,nominal=row['length'],source_rate=row['rate'])
    manifest=dict(version='R5',fps=rate,reference=study['model_sha256'],library='DE50X_R5_Library.blend',
                  channels=bones,parents=parents,roots=['root'],centers=centers.tolist(),camera_rest=cam_rest.tolist(),actor_rest=home_turn.tolist(),
                  entries=items,aliases=routes,total_samples=cursor-1,source_sequences=len(study['sequences']),
                  keys=sum(k['controls'] for k in items),raw_keys=sum(k['unreduced'] for k in items))
    (out/'Output'/'Library.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    print('AUTHOR_COMPLETE',len(items),cursor-1,manifest['keys'],manifest['raw_keys'])
if __name__=='__main__':make()
