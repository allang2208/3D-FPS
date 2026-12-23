"""Constrained FK solve of a rigid humerus, hinged elbow, pronation and a separate haft roll."""
from drive import *
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import diags
from Drag.arms import align_twist
foundation()
guide=desired()
# The effective cutting surface is the same edge (-X of the raw axe) during the whole stroke.
weight=smooth((F-24.)/26)*smooth((109.-F)/30)
guide[:,6]=-18.
guide[:,1]+=weight*6.
guide[:,3]+=weight*4.
guide[:,4]+=smooth((F-63)/14)*smooth((114-F)/18)*11.
guide[:,4]-=6*smooth((F-50)/10)*smooth((F-70)/11*-1)
guide[:,1]-=3*np.exp(-((F-36)/12.)**2)
cross=smooth((F-66.)/10)*smooth((116.-F)/15)
guide[:,2]-=32.*cross
guide[:,0]+=22.*cross
guide[:,4]-=18.*cross
guide[:,3]-=6.*cross
def solve():
    shoulder=position(m,'upperarm_r')
    cl=direction(m,'clavicle_r')
    lower=position(m,'lowerarm_l');free=position(m,'hand_l')
    head=position(m,'head')
    mask=head+mv(direction(m,'head'),np.array([0,-20,-6]))
    chin=head+mv(direction(m,'head'),np.array([0,-25,-23]))
    scarf=head+mv(direction(m,'head'),np.array([12,-10,-55]))
    def penalty(q):
        u,v,s,e,w,h,g,t,N,R,T=pose(q)
        axis=mv(aim(mv(cl,u0),u)@cl,N0)
        roll=np.degrees(twist(u,axis,N))
        dev=angle(v,s)-90
        hSwing=angle(v,mv(h,palm))
        elbow=angle(u,v)
        shoulderBend=angle(mv(cl,u0),u)
        upper=norm(e-head)
        clip=lambda v:np.maximum(v,0.)
        k=weight
        active=smooth((F-45)/7)*smooth((82-F)/6)
        follow=smooth((F-67)/12)*smooth((112-F)/18)
        dist=norm(g[:,:2])
        def pointgap(p,x,y):
            D=y-x
            value=np.clip(dot(p-x,D)/dot(D,D),0.,1.)
            return norm(p-x-value[:,None]*D)
        level=122.-15.*smooth((F-49.)/34.)
        snap=smooth((F-46)/10)*smooth((70-F)/7)
        # Keep butt fitting and streamer outside mask and the tied cloth at the throat.
        guard=position(m,'head')+mv(direction(m,'head'),[11,-11,-84])
        tail=g-s*71.+np.stack((s[:,1],-s[:,0],s[:,2]*0),1)*24.
        return np.column_stack([
             (q-guide)/[11,6,11,6,9,5,6],
             (g[:,2]-106)*k/8.,(t[:,2]-level)*active/3.,
             dev/22.,clip(abs(dev)-23.)/2.,
             clip(hSwing-28.)/2.,clip(elbow-94.)*k/4.,clip(43.-elbow)/3.,
             clip(abs(roll)-35.)/2.2,roll/48.,clip(shoulderBend-88.)/3.,
             clip(72.-upper)/3.,clip(57.-pointgap(head,e,w))/2.,
             clip(64.-pointgap(free,w,g))/2.,clip(65.-pointgap(lower,w,g))/2.,
             clip(e[:,2]-shoulder[:,2]+12.)*k/2.,
             clip(t[:,2]-131.)/6.,clip(34.-g[:,2])/2.,
             clip(g[:,1]+142.)*cross/2.,clip(g[:,0]-193.)*cross/5.,
             (elbow-64)*snap/5.,clip(18.-norm(guard-tail))*smooth((F-66.)/5.)/.95,
             clip(g[:,1]+174.)*np.exp(-((F-74.)/4.3)**2)/3.,
             clip(norm((g-s*54.)[:,:2]-[0,-126])-39.)*np.exp(-((F-63.)/1.5)**2)/1.7,
             clip(73.-norm(free-tail))*.3,
             clip(57.-pointgap(mask,e,w))/.65,clip(46.-pointgap(chin,e,w))/.65,
             clip(32.-pointgap(scarf,e,w))/.75,
             clip(41.-pointgap(chin,w,g)),clip(42.-pointgap(mask,w,g)),
             clip(40.-pointgap(head,w,g)),
             clip(300.-norm(t[:,:2]))*active/50.,
             clip(dist-211.)*active/4.,clip(142.-dist)*active/3.,
             clip(139.-norm(t[:,:2]))/8.,
             clip(58.-pointgap(head,shoulder,e))/2.,
             clip(60.-pointgap(free,g,t))/3.,
             clip(59.-pointgap(lower,g,t))/3.])
    size=guide.size
    first=diags([-1.,1.],[0,7],shape=(size-7,size))
    second=diags([1.,-2.,1.],[0,7,14],shape=(size-14,size))
    third=diags([-1.,3.,-3.,1.],[0,7,14,21],shape=(size-21,size))
    local=kron(eye(n),np.ones((penalty(guide).shape[1],7)))
    jac=vstack([local,abs(first),abs(second),abs(third)],format='csr')
    def objective(delta):
        x=delta+guide.ravel()
        return np.r_[penalty(x.reshape(guide.shape)).ravel(),.23*(first@delta),1.7*(second@x),3.8*(third@x)]
    sol=least_squares(objective,np.zeros(size),jac_sparsity=jac,max_nfev=44,ftol=1.e-6,diff_step=1e-4)
    return gaussian_filter1d(guide+sol.x.reshape(guide.shape),1.1,axis=0,mode='nearest')

def assemble(q):
    u,v,s,e,w,h,g,t,N,R,T=pose(q)
    cl=direction(m,'clavicle_r')
    neutral=aim(mv(cl,u0),u)@cl
    # Honor the bend plane, preserving a little of the original sleeve orientation at high loads.
    roll=twist(u,mv(neutral,N0),N)
    RU=spin(u,np.clip(.91*roll,-.61,.61))@neutral
    natural=aim(mv(h,v0),v)@h
    foreTwist=twist(v,N,mv(natural,N0))
    RL=spin(v,foreTwist-.145*np.clip(foreTwist,-1.12,1.12))@T
    m['upperarm_r']=put(RU,U,position(m,'upperarm_r'))
    m['lowerarm_r']=put(RL,L,e)
    m['hand_r']=put(h,W,w)
    for k in fit['keys']:carry(k)
    # Clock the steel within the wrap during pickup. The edge rides level through contact.
    offsets=curve([(0,0),(14,7),(26,28),(38,61),(49,80),(59,82),(74,82),(86,77),(99,70),
                   (113,59),(130,38),(144,9),(156,0)])[:,0]
    grip=spin(s,np.radians(-offsets))@h@base['hand_r'][:3,:3].T@base['grip_r'][:3,:3]
    m['grip_r']=put(grip,a['grip_r'],g)
    return g,grip

def accessories(hip):
    # Lower body mechanics are keyed off the same hip compression as the backswing.
    hem=curve([(0,0,0,0),(28,-3,-3,9),(46,-8,-6,8),(64,-11,-9,-25),(78,-13,-7,-31),
        (93,-10,5,-6),(114,-4,6,20),(133,-2,-1,1),(146,-1,-1,-4),(156,0,0,0)])
    low=hem*.54;high=hem*.46
    high[:,0]-=np.clip(-hip[:,2],0,30)*.62
    low[:,0]-=np.clip(-hip[:,2],0,30)*1.20+10.*np.exp(-((F-114)/12.)**2)
    shift('apron_01',high);shift('apron_02',low)
    for j in range(1,6):
        k='chain_0'+str(j);parent=spec[k][0]
        start=position(m,parent)+mv(direction(m,parent),a[k]-a[parent])
        angles=curve([(0,0,0,0),(24,0,0,0),(48,-8,9,3),(62,-18,14,6),(77,-25,-9,14),
            (94,15,-13,10),(111,24,3,-8),(126,-9,3,-3),(142,4,1,0),(156,0,0,0)])
        q=rot(angles*(.52+.11*j))@base[k][:3,:3]
        end=mv(q,np.array(spec[k][2])-a[k])
        final=end.copy()
        final[:,2]=np.maximum(final[:,2],(6 if j==5 else 10)-start[:,2])
        mag=np.sqrt(np.maximum(0,norm(end)**2-final[:,2]**2))
        final[:,:2]=unit(final[:,:2])*mag[:,None]
        m[k]=put(aim(end,final)@q,a[k],start)
def follow_through(hip):
    # Release the remaining angular momentum around the planted lead foot. Keep every
    # upper-body joint angle unchanged instead of forcing the elbow into a second turn.
    follow=(smooth((F-64)/20)*smooth((117-F)/30))
    turn=np.radians(26.*follow)
    pelvis=position(m,'pelvis')
    axis=np.broadcast_to([0.,0.,1.],(n,3))
    trunk=put(spin(axis,turn),pelvis,pelvis)
    belt=put(spin(axis,turn*.4),pelvis,pelvis)
    prior_spine=m['spine'].copy()
    for k in names:
        if k=='root' or k.startswith(('thigh_','calf_','foot_','ball_')):continue
        if k=='pelvis':delta=belt
        elif k=='spine':delta=put(spin(axis,turn*.68),position(m,k),mv(belt[:,:3,:3],position(m,k))+belt[:,:3,3])
        elif k.startswith('apron'):delta=belt
        elif k=='chest':
            change=m['spine']@np.linalg.inv(prior_spine)
            target=mv(change[:,:3,:3],position(m,k))+change[:,:3,3]
            trunk=put(spin(axis,turn),position(m,k),target)
            delta=trunk
        else:delta=trunk
        m[k]=delta@m[k]
    for s in ('r','l'):
        hi,lo,end,toe=[k+'_'+s for k in ('thigh','calf','foot','ball')]
        R=spin(axis,turn*(.36 if s=='l' else .11))
        target=position(m,toe)+mv(R,position(m,end)-position(m,toe))
        pole=mv(rot(hip[:,3:]*[0,.1,.48]),p0(lo)-p0(hi))
        ik(hi,lo,end,target,R@direction(m,end),mv(R,pole))
        carry(toe)
def join():
    fade=np.maximum(smooth((17-F)/17),smooth((F-136)/20))
    raw={k:v.copy() for k,v in m.items()}
    done=set()
    def one(k):
        if k in done:return
        parent=spec[k][0]
        if parent:
            one(parent)
            local=np.linalg.inv(raw[parent])@raw[k]
            goal=np.linalg.inv(base[parent])@base[k]
            R=interp(local[:,:3,:3],np.broadcast_to(goal[:3,:3],(n,3,3)),fade)
            p=(mv(local[:,:3,:3],a[k])+local[:,:3,3])*(1-fade[:,None])+(goal[:3,:3]@a[k]+goal[:3,3])*fade[:,None]
            m[k]=m[parent]@put(R,a[k],p)
        done.add(k)
    for k in names:one(k)
    return np.stack([m[k] for k in names],1)
if __name__=='__main__':
    hip=foundation()
    q=solve()
    np.save(out/'joint_guides.npy',q)
    # Load and finish on a fixed bevel contact. Lift by folding the forearm, not translating the root.
    for repeat in range(7):
        assemble(q)
        accessories(hip)
        follow_through(hip)
        poses=join()
        edge=position(m,'grip_r')[:,2]-extent(direction(m,'grip_r'))
        correction=np.maximum(0.,-.23-edge)
        if correction.max()<.12 or repeat==6:break
        q[:,3]+=gaussian_filter1d(correction,1.6)*.91
        hip=foundation()
    np.save(out/'Slash.npy',poses)
    prop=Wield(out,spec,a)
    prop.trajectory(poses,first=52,last=76,inner=-54.)
    (out.parent/'Receipts/motion.json').write_text(json.dumps({'Slash':dict(frames=n,seconds=(n-1)/60,first=52,last=76)},indent=2))
    report(q)
