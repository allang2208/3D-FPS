"""BriarHood R3. 60 Hz actions in Y-up centimetres. Read the completed R2 take once."""
import os,sys,json
os.environ['OPENBLAS_NUM_THREADS']='1'
from motion import *
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d

LENGTH={'Hit':42,'Stun':150,'Knockdown':78,'GetUp':132,'Death':126}
RELEASE=23
def table(v,points):
    a=np.array(points,float)
    return PchipInterpolator(a[:,0],a[:,1:],axis=0)(v)

# frame, pelvis x/y/z delta, hip pitch, sternum pitch, head pitch, yaw, roll,
# arm elevation, roll of shears, closing delta, cuff relief, gathering of arms
DOWN=[
 [0,0,0,0,0,0,0,0,0,0,0,0,0,0],
 [5,-1.5,-1,-4,-5,-16,-22,-8,4,-4,3,1,.4,.04],
 [11,-4,-6,-13,-12,-28,-35,-13,7,-24,8,4,.88,.04],
 [19,-6,-19,-28,-25,-37,-36,-9,8,-43,11,2,1,.08],
 [28,-6,-47,-46,-48,-51,-37,-4,6,-53,14,-2,1,.06],
 [33,-5,-68,-54,-66,-61,-46,1,3,-49,17,-4,1,.07],
 [36,-4,-65,-57,-81,-75,-55,2,2,-53,18,-5,1,.09],
 [41,-3,-67,-60,-94,-94,-83,2,-1,-67,16,-6,1,.09],
 [44,-2,-66,-60,-92,-88,-91,1,-2,-70,14,-5,1,.08],
 [50,-2,-67,-60,-94,-94,-73,1,-1,-57,16,-4,1,.07],
 [57,-2,-67,-60,-94,-93,-76,1,0,-61,17,-5,1,.09],
 [68,-2,-67,-60,-94,-93,-81,1,0,-58,17,-5,1,.1],
 [78,-2,-67,-60,-94,-93,-81,1,0,-58,17,-5,1,.1]]
UP=[
 [0,*DOWN[-1][1:]],
 [8,-2,-67,-60,-94,-93,-73,2,-1,-59,16,-5,1,.12],
 [20,-4,-67,-60,-87,-72,-39,8,-7,-63,14,-4,1,.13],
 [31,-5,-68,-58,-74,-52,-19,12,-9,-55,12,-6,1,.15],
 [39,-5,-68,-56,-69,-47,-20,13,-8,-52,12,-5,1,.15],
 [49,-4,-66,-52,-41,-8,12,6,-6,-26,9,-7,1,.09],
 [60,-3,-60,-39,-5,26,31,0,-8,-7,8,-6,1,.05],
 [69,-1,-49,-28,19,40,34,-6,-5,0,10,-4,1,.01],
 [79,1,-37,-21,25,40,24,-9,1,2,7,-2,1,.035],
 [92,3,-21,-13,19,31,14,-6,3,6,4,0,1,.07],
 [103,3,-7,-7,8,15,3,-2,1,5,-1,2,.76,.08],
 [114,1,1,-1,-1,-4,-4,3,-1,-5,-3,1,.48,.03],
 [124,.2,-.4,.1,0,1,1,0,0,1,.2,0,.14,.01],
 [132,0,0,0,0,0,0,0,0,0,0,0,0,0]]
DEAD=[
 [0,0,0,0,0,0,0,0,0,0,0,0,0,0],
 [5,2,0,-3,-4,-17,-23,14,-7,-6,-3,1,.36,.02],
 [11,5,-4,-8,-8,-21,-30,25,-13,-22,3,4,.72,.07],
 [18,7,-11,-10,-1,0,-11,22,-16,-9,12,4,1,.045],
 [23,7,-15,-11,4,13,19,14,-12,-1,13,2,1,.0],
 [29,6,-18,-16,10,19,31,8,-8,7,14,0,1,.05],
 [38,1,-22,-28,-6,5,21,-1,-2,10,14,1,1,.06],
 [47,-7,-31,-47,-26,-14,-3,-10,4,2,14,1,1,.06],
 [56,-15,-49,-60,-49,-45,-37,-16,7,-16,14,1,1,.06],
 [63,-19,-68,-66,-76,-68,-57,-18,8,-35,14,1,1,.06],
 [68,-20,-66,-68,-92,-94,-79,-17,3,-55,14,1,1,.06],
 [71,-20,-67,-69,-95,-97,-91,-15,-2,-60,14,1,1,.06],
 [76,-20,-67,-69,-93,-91,-77,-14,-3,-60,14,1,1,.06],
 [83,-20,-67,-69,-95,-95,-88,-14,-2,-60,14,1,1,.06],
 [92,-20,-67,-69,-95,-95,-85,-14,-2,-60,14,1,1,.06],
 [107,-20,-67,-69,-95,-95,-87,-14,-2,-60,14,1,1,.06],
 [126,-20,-67,-69,-95,-95,-87,-14,-2,-60,14,1,1,.06]]

def hit_curve(path,t):
    d=np.load(path/'cw_mb_hit.npz')
    p=d['poses']
    r=R.from_rotvec(p[:,0]);a=[d['trans']*100,r.as_euler('YXZ',degrees=True)]
    for b in [3,6,9,12,15]:
        r=r*R.from_rotvec(p[:,b])
        if b in [9,15]:a.append(r.as_euler('YXZ',degrees=True))
    a=np.column_stack(a)
    time=table(t,[(0,0),(4,12),(7,17),(11,22),(21,35),(28,43),(38,52),(42,55)])[:,0]
    g=CubicSpline(np.arange(len(p)),a-a[0])(time).T
    env=np.sin(np.pi*t/t[-1])**2
    return np.column_stack((g[0]*.59,g[1]*.97,g[2]*.34,g[4]*.38,g[7]*.57,g[10]*.89,
        g[6]*.73,g[8]*.84,np.interp(t-3,t,g[7])*.33*(1-smooth(30,42,t)),g[11]*.75,env*4,env,env*.07))

def tracks(clip,path):
    t=np.arange(LENGTH[clip]+1)
    if clip=='Hit':return hit_curve(path,t)
    if clip=='Stun':
        u=2*pi*t/t[-1]
        sin,cos=np.sin,np.cos
        # Feet stay fixed. A long slump to one side and a shorter catch on the other.
        return np.column_stack((6.4*sin(u)-1.4*sin(2*u),-8+3.1*sin(2*u+.45)-.94*cos(3*u),
            -4+3*cos(u+.15),6-3*sin(u),14+7*cos(u-.42)+3*sin(2*u),
            25+11*cos(u-.92)+6*sin(2*u-.8),13*sin(u-.63)+3*sin(2*u),
            -10*sin(u)-2.4*cos(2*u),6+4.8*cos(u-1.1)+1.8*sin(2*u-.4),7+9*sin(u-.8),
            3.8+2.3*cos(u-1.4),1+u*0,.035+.025*sin(2*u)))
    return table(t,dict(Knockdown=DOWN,GetUp=UP,Death=DEAD)[clip])

# Individual toe pitch, sole clearance, fore-aft and lateral boot displacement.
def boots(name):
    n=LENGTH[name];t=np.arange(n+1)
    rest=[0]*8
    floor=[-39,0,0,4,-24,0,0,-1]
    if name=='Knockdown':
        return table(t,[[0,*rest],[11,*rest],[19,-10,3,2,1,-6,0,0,0],
            [31,-31,16,9,4,-22,9,4,0],[37,-47,22,10,6,-38,14,6,-1],
            [46,-51,8,8,7,-31,0,3,-1],[51,-43,0,3,6,-27,2,1,-1],
            [55,-45,2,2,5,-24,0,0,-1],[64,*floor],[78,*floor]])
    if name=='GetUp':
        return table(t,[[0,*floor],[14,-36,1,-2,4,-20,1,-1,-1],
            [28,-19,4,-10,2,-5,4,-10,0],[38,-4,0,-15,2,0,0,-13,0],
            [54,0,0,-15,2,0,0,-13,0],[73,0,0,-15,2,0,0,-13,0],
            [83,0,0,-15,2,9,8,-7,2],[92,0,0,-15,2,0,0,0,0],
            [102,9,7,-8,1,0,0,0,0],[113,*rest],[132,*rest]])
    if name=='Death':
        end=[-69,0,-10,4,-58,0,3,-17]
        return table(t,[[0,*rest],[23,*rest],[32,1,0,0,0,9,9,-16,-3],
            [42,0,0,0,0,0,0,-28,-8],[50,-7,3,-3,3,-1,0,-28,-8],
            [61,-39,19,-7,8,-16,5,-19,-11],[69,-57,15,-8,6,-39,9,-10,-14],
            [75,-64,0,-10,4,-50,1,-3,-16],[80,-58,4,-10,4,-55,0,0,-17],
            [88,*end],[126,*end]])
    return np.zeros((n+1,8))

def lagged(a,hz,cycle):
    if cycle:return np.vstack((spring(a[:-1],hz),spring(a[:-1],hz)[0]))
    x=a[0].copy();v=x*0;o=[x.copy()]
    for start,end in zip(a,a[1:]):
        for k in range(8):
            y=mix(start,end,(k+1)/8)
            v+=(hz*hz*(y-x)-2.12*hz*v)/480
            x+=v/480
        o.append(x.copy())
    return np.array(o)
class Author:
    def __init__(self,d):
        self.d=d;self.b=skeleton();self.h={k:b[1] for k,b in self.b.items()}
        self.names=list(self.b);self.idx=self.names.index
        self.idle=d['Idle'][0]
        self.r0={n:m[:,:3] for n,m in zip(self.names,self.idle)}
        self.p0={n:m@np.r_[self.h[n],1] for n,m in zip(self.names,self.idle)}
        self.mid=(self.p0['upperarm_l']+self.p0['upperarm_r'])*.5
        self.gmid=(self.p0['socket_l']+self.p0['socket_r'])*.5
        self.offset=self.gmid-self.mid
        self.piv=self.p0['shears']
        v=d['body']
        self.soles=[v[(v[:,1]<-87)&(v[:,0]*s>0)] for s,k in SIDES]
        self.mats={}
        self.hard=[self.idx(n) for n in ('lever_l','lever_r')]
        self.core=np.flatnonzero((v[:,1]>-35)&(abs(v[:,0])<42))
        self.grasp=[finger_pose(self.b,s,k,d['digits'][i]) for i,(s,k) in enumerate(SIDES)]
        self.rigid={n:d['shears'][d['lever']==self.idx(n)]-self.h[n] for n in (*ANCHORS,'lever_l','lever_r')}
    def at(self,n,q):
        r,t=self.mats[n];return r@q+t
    def loc(self,n):return self.at(n,self.h[n])
    def rot(self,n):return self.mats[n][0]
    def put(self,n,r,p=None):
        if p is None:p=self.at(self.b[n][0],self.h[n])
        self.mats[n]=r,p-r@self.h[n]
    def pack(self):
        return np.stack([np.column_stack(self.mats[n]) for n in self.names])
    def legs(self,q,boots,slump):
        center=self.p0['pelvis']+q[:3]
        feet=[]
        for i,(s,k) in enumerate(SIDES):
            angle,lift,dz,dx=boots[i*4:i*4+4]
            r=Y(-s*3+s*.19*abs(angle))@X(angle)
            a=self.p0['foot'+k]+V(dx,0,dz)
            a[1]=-100-((self.soles[i]-self.h['foot'+k])@r[1]).min()+lift
            feet.append((a,r))
        return center,feet
    def pose(self,name,j,q,b,lag,dy=0.):
        px,py,pz,hip,torso,head,yaw,roll,swing,bank,close,relief,draw=q
        slump=smooth(-32,-89,hip)
        if name=='GetUp':swing-=13.*smooth(36,56,j)*(1.-smooth(64,86,j))
        center,feet=self.legs(q,b,slump)
        center[1]+=dy
        self.mats={}
        put=self.put;loc=self.loc;h=self.h;r0=self.r0
        put('root',I,h['root'])
        hip_r=Y(.44*yaw)@Z(.35*roll)@X(hip+25*slump)
        rp=hip_r@r0['pelvis']
        for i,(s,k) in enumerate(SIDES):
            delta=feet[i][0]-(center+rp@(h['thigh'+k]-h['pelvis']))
            lim=np.linalg.norm(h['thigh'+k]-h['calf'+k])+np.linalg.norm(h['calf'+k]-h['foot'+k])-.35
            center[1]=min(center[1],center[1]+delta[1]+np.sqrt(max(1,lim**2-delta[0]**2-delta[2]**2)))
        put('pelvis',rp,center)
        chest=Y(yaw)@Z(roll)@X(torso-10*slump)
        for n,w in [('spine_01',.36),('spine_02',.81),('spine_03',1)]:
            put(n,arc(hip_r,chest,w)@r0[n])
        gaze=Y(yaw*.7)@Z(roll*.76)@X(head)
        if name=='Stun':
            gaze=gaze@Z(11*sin(j*pi/75-.76))@Y(15*sin(j*pi/75-1.31))
        if name=='Death':gaze=gaze@X(-20*slump)@Y(42*smooth(65,94,j))@Z(-10*smooth(62,81,j))
        put('neck_01',arc(chest,gaze,.53)@r0['neck_01'])
        put('head',gaze@r0['head'])
        put('cowl',gaze@r0['cowl']@X(.26*(lag[5]-head))@Z(.18*(lag[6]-yaw)))
        put('belt_satchel',hip_r@r0['belt_satchel']@X(np.clip(.52*(lag[1]-py),-9,9)))
        for i,(s,k) in enumerate(SIDES):
            target,foot=feet[i]
            a=self.at('pelvis',h['thigh'+k])
            ab=h['calf'+k]-h['thigh'+k];bc=h['foot'+k]-h['calf'+k]
            dv=unit(target-a)
            pole=V(.285*s,dv[2]*slump,1+(-dv[1]-1)*slump)
            knee=solve2(a,target,np.linalg.norm(ab),np.linalg.norm(bc),pole)
            thigh=shortest(ab,knee-a);shin=shortest(bc,target-knee)
            put('thigh'+k,thigh,a);put('calf'+k,shin,knee);put('foot'+k,foot,target);put('ball'+k,foot)
            # Wide skirt follows the supporting knee and rotates with the pelvis on the ground.
            angle=np.degrees(np.arctan2(-(knee-a)[2],-(knee-a)[1]))+11
            weight=smooth(-3,-43,py)
            idle_angle=-13.3 if s==1 else -4.0
            ap=r0['apron'+k]@X((angle-idle_angle)*.81)
            ap=arc(ap,thigh,weight*.64)
            put('apron'+k,ap)
            put('hem'+k,ap@X(-2.4+np.clip(.25*(lag[3]-hip),-5,5)+weight*(14+9*slump)))
            coat=arc(hip_r@r0['coat'+k],thigh,.28*weight)
            # Bend the trailing leather up from the hip as the wearer sits on it.
            pin=self.at('pelvis',h['coat'+k])
            guard=np.clip((pin[1]+98.)/60.,.03,1.)
            limit=-np.degrees(np.arccos(guard))-12.
            pitch=np.degrees(np.arctan2(coat[2,1],coat[1,1]))
            coat=X(min(0,limit-pitch)*smooth(-5,-32,py))@coat
            put('coat'+k,coat)
            put('clavicle'+k,chest@r0['clavicle'+k])
            put('bough'+k,chest@r0['bough'+k]@Z(s*np.clip(.51*(lag[1]-py),-6,6)))
        pivot=.5*sum(self.at('clavicle'+k,h['upperarm'+k]) for s,k in SIDES)
        delta=Y(.72*yaw)@Z(roll*.54)@X(swing)
        tool=delta@Z(bank)
        ctr=pivot+delta@(self.offset*(1.-draw))
        axis=tool@r0['shears']
        lever={k:tool@r0['lever'+k]@Z(-s*close) for s,k in SIDES}
        newhinge=ctr-sum(lever[k]@(grip(s)-REST) for s,k in SIDES)*.5
        put('shears',axis,newhinge)
        for i,(s,k) in enumerate(SIDES):
            put('lever'+k,lever[k]);put('socket'+k,lever[k])
            gripaxis=lever[k]@shaft(s)
            dr=R.from_rotvec(gripaxis*np.radians((-21 if i==0 else 9)*relief)).as_matrix()@lever[k]@r0['lever'+k].T
            hand=dr@r0['hand'+k]
            wr=loc('socket'+k)+hand@(h['hand'+k]-self.d['centers'][i])
            shoulder=self.at('clavicle'+k,h['upperarm'+k])
            ab=h['lowerarm'+k]-h['upperarm'+k];bc=h['hand'+k]-h['lowerarm'+k]
            diff=wr-shoulder
            if np.linalg.norm(diff)>np.linalg.norm(ab)+np.linalg.norm(bc)-.35:
                wr=shoulder+unit(diff)*(np.linalg.norm(ab)+np.linalg.norm(bc)-.35)
            elbow=solve2(shoulder,wr,np.linalg.norm(ab),np.linalg.norm(bc),delta@V(.79*s,-1.1,-.54))
            ru=shortest(ab,elbow-shoulder);rf=shortest(bc,wr-elbow)
            free=smooth(RELEASE+1,RELEASE+24+3*i,j) if name=='Death' else 0.
            if free>0:
                # Stagger shoulder, elbow and finger release. Neither hand follows the dropped shears.
                fold=smooth(39,68,j)
                kick=sin(pi*smooth(68+i*2,82+i*2,j))
                up=unit(mix(V(s*.54,-1,.12),V(s*(.58+.25*i),-.35+.19*kick,1),fold))
                fore=unit(mix(V(s*.48,-1,.65),V(s*(.63-.7*i),-.055+.22*kick,1),smooth(43,71,j)))
                weight=smooth(56+2*i,69+3*i,j)
                udown=unit(V(s*(.68+.32*i),0,1))
                foredir=unit(V(s*(.61-.39*i),0,1))
                lean=np.clip((-85.2+3.5*kick-shoulder[1])/np.linalg.norm(ab),-.93,.45)
                touchdown=udown*np.sqrt(1-lean**2)+V(0,lean,0)
                up=unit(mix(up,touchdown,weight))
                lean2=(.8-2*i+2.8*kick)/np.linalg.norm(bc)
                fore=unit(mix(fore,foredir*np.sqrt(1-lean2**2)+V(0,lean2,0),weight))
                ru=arc(ru,shortest(ab,up),free)
                rf=arc(rf,shortest(bc,fore)@Y(s*(12+9*fold)),free)
                elbow=shoulder+ru@ab
                wr=elbow+rf@bc
                hand=arc(hand,rf@Z(-s*12)@X(6+7*kick),free)
            twist_axis=unit(wr-elbow)
            rv=R.from_matrix(hand@rf.T).as_rotvec()
            twist=R.from_rotvec(twist_axis*(twist_axis@rv)*(.77+.12*relief)).as_matrix()
            put('upperarm'+k,ru,shoulder);put('lowerarm'+k,rf,elbow)
            put('lowerarm_twist'+k,twist@rf)
            put('hand'+k,hand,wr)
            uncurl=smooth(RELEASE-5+i,RELEASE+4+i,j) if name=='Death' else 0
            for n,(r,t) in self.grasp[i].items():
                if uncurl:
                    parent=self.b[n][0];pr=self.grasp[i].get(parent,(I,zero))[0]
                    put(n,self.rot(parent)@arc(pr.T@r,I,uncurl*(.92-.24*smooth(50,87,j))))
                else:self.mats[n]=hand@r,self.mats['hand'+k][1]+hand@t
        for n in ANCHORS:put(n,self.rot(self.b[n][0]))
        return self.pack()
    def prop(self,name,motion):
        if name=='Death':
            j0=RELEASE
            start=motion[j0];pivot=self.idx('shears')
            r=start[pivot,:,:3];p=r@REST+start[pivot,:,3]
            origin=(p+sum(start[self.idx('lever'+k),:,:3]@(grip(s)-REST) for s,k in SIDES)*.5)
            # Pivot about the tool's centre of mass. Let the handle ends land before the tips.
            m0=origin*.36+p*.64
            for j in range(j0+1,len(motion)):
                t=(j-j0)/60.
                fall=smooth(.01,.55,t)
                wobble=sin(pi*smooth(.5,.67,t))-.34*sin(pi*smooth(.67,.84,t))
                rest=Y(19)@X(90+4*wobble)
                rot=arc(r,rest,fall)
                change=rot@r.T
                pos=m0+V(23,0,136)*(min(t,.43)+.13*(1-np.exp(-max(0,t-.43)*7)))
                pos[1]+=t*16-490.5*t*t
                ang=1.35*fall-2.3*wobble
                for n in ('shears','lever_l','lever_r','socket_l','socket_r'):
                    ix=self.idx(n);s=1 if n.endswith('_l') else -1
                    orient=change@start[ix,:,:3]
                    if n!='shears':orient=orient@Z(-s*ang)
                    motion[j,ix]=np.column_stack((orient,pos+change@(p-m0)-orient@REST))
                low=min((v@motion[j,self.idx(n),1,:3]).min()+motion[j,pivot,1,:3]@REST+motion[j,pivot,1,3] for n,v in self.rigid.items() if n.startswith('lever'))
                bounce=2.5*sin(pi*smooth(.49,.628,t))+.44*sin(pi*smooth(.63,.75,t))
                motion[j,pivot:pivot+5,1,3]+=max(0.,-99.94-low)+bounce
        for n,(s,v) in ANCHORS.items():
            ix=self.idx(n);p=self.idx(self.b[n][0])
            a=motion[:,p,:,:3]@self.h[n]+motion[:,p,:,3]
            response=lagged(a,20 if n!='ring_chain' else 25,name=='Stun')
            axis=V(1,-.3,0) if n=='ring_chain' else V(0,-1,0)
            for j,m in enumerate(motion):
                target=V(.32 if n=='ring_chain' else .12,-1,-.26 if n=='blade_chain' else -.09)+.014*(response[j]-a[j])
                target[0]=max(target[0],.12)
                if name=='Death':
                    # A chain only has its attachment pivot. Let it splay when the tool is down.
                    blend=smooth(-65,-91,a[j,1])
                    target=mix(target,{'blade_chain':V(.94,-.06,.55),'tether':V(-.79,.06,.6),'ring_chain':V(.88,-.08,-.55)}[n],blend)
                rot=shortest(self.r0[n]@axis,target)@self.r0[n]
                if name=='Death' and j>=RELEASE:
                    points=self.rigid[n]
                    gap=a[j,1]+100.+min(points@rot[1])
                    if gap<0:
                        base=unit(rot@axis)
                        for _ in range(5):
                            to=base+V(0,max(.02,-gap/(16 if n!='ring_chain' else 9)),0)
                            rot=shortest(base,to)@rot
                            base=unit(to)
                            gap=a[j,1]+100.+min(points@rot[1])
                            if gap>=-.02:break
                m[ix]=np.column_stack((rot,a[j]-rot@self.h[n]))

    def floor(self,seq):
        # Use the visible skinned contact surface. The pelvis accommodates branches, rear coat and hood.
        v=self.d['body'][self.core];ji=self.d['joint'][self.core];w=self.d['weight'][self.core]
        return np.array([min(0.,float(((np.sum(m[ji,1,:3]*v[:,None,:],axis=2)+m[ji,1,3])*w).sum(axis=1).min())+99.96) for m in seq])
    def generate(self,name,path):
        q=tracks(name,path);foot=boots(name);lag=lagged(q,22,name=='Stun')
        seq=np.array([self.pose(name,j,x,y,z) for j,(x,y,z) in enumerate(zip(q,foot,lag))])
        if name in ('Knockdown','GetUp','Death'):
            adjustment=-self.floor(seq)
            adjustment=np.maximum(gaussian_filter1d(adjustment,1.18),adjustment)
            for j in range(len(seq)):
                if adjustment[j]>0:seq[j]=self.pose(name,j,q[j],foot[j],lag[j],adjustment[j])
        self.prop(name,seq)
        # Short endpoint blend in parent space, including the R2 reference grip and boot posture.
        if name=='Stun':
            seq[-1]=seq[0]
        else:
            if name!='GetUp':
                for j in range(4):seq[j]=self.blend(self.idle,seq[j],smooth(0,3,j))
            if name in ('Hit','GetUp'):
                for j in range(7):seq[-1-j]=self.blend(self.idle,seq[-1-j],smooth(0,6,j))
            if name=='Death':seq[-10:]=seq[-10]
        return seq
    def blend(self,a,b,w):
        if w<=0:return a.copy()
        if w>=1:return b.copy()
        out=np.empty_like(a)
        for j,n in enumerate(self.names):
            p=self.b[n][0]
            if not p:out[j]=a[j];continue
            k=self.idx(p)
            def local(m):
                return m[k,:,:3].T@m[j,:,:3],m[k,:,:3].T@(m[j,:,:3]@self.h[n]+m[j,:,3]-m[k,:,3])
            ar,ap=local(a);br,bp=local(b)
            r=out[k,:,:3]@arc(ar,br,w)
            t=out[k,:,:3]@mix(ap,bp,w)+out[k,:,3]-r@self.h[n]
            out[j]=np.column_stack((r,t))
        return out

def build_reactions(base,donor,output):
    data=dict(np.load(base/'Master/BriarHood.npz'))
    rig=Author(data)
    for name in LENGTH:
        data[name]=rig.generate(name,donor)
        print('Baked',name,len(data[name]),flush=True)
    for j in range(8):
        data['GetUp'][j]=rig.blend(data['Knockdown'][-1],data['GetUp'][j],smooth(0,7,j))
    np.savez(output,**data)
if __name__=='__main__':build_reactions(*map(Path,sys.argv[1:4]))
