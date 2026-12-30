"""Contact-space motion authoring. All palms are measured from their own skin and bind.
Right-handed and left-handed take names describe the weapon hand, never the loading hand."""
from samples import *
from scipy.spatial.transform import Slerp
def invposes(poses):
    q=poses.copy()
    q[np.abs(np.linalg.det(q))<1.e-13]=np.eye(4)
    return np.linalg.inv(q)
def unit(a):return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
def clean(x):
    r=x.copy()
    r[...,:3,:3]=rot(r)
    return r
def RT(t=(0,0,0),q=np.eye(3)):
    p=np.eye(4)
    p[:3,3]=np.asarray(t)
    p[:3,:3]=q
    return p
def flip(M):
    B=np.diag([1,-1,1,1])
    return B@M@B
def curve(a,b,x):
    t=np.clip((x-a)/(b-a),0.,1.)
    return t**3*(10.-15.*t+6.*t**2)
def mix(a,b,t):
    if t<=0:return a.copy()
    if t>=1:return b.copy()
    delta=R.from_matrix(rot(b)@rot(a).T)
    return RT(at(a)+(at(b)-at(a))*t,R.from_rotvec(delta.as_rotvec()*t).as_matrix()@rot(a))
def euler(x=0,y=0,z=0):return R.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
def translate(v):return RT(v)
def pose_from(v,forward,up):
    z=unit(forward)
    x=unit(np.cross(-up,z))
    return RT(v,np.stack([x,np.cross(z,x),z],axis=1))
def feed_track(left):
    raw=np.array([list(map(float,r.strip('{},').replace('f','').split(','))) for r in (project/'Source/FPSGAME/Weapons/G18FeedKeys.inl').read_text().splitlines() if r.startswith('{')])
    if left:raw[:,[0,3,6]]*=-1
    return np.stack([pose_from(row[:3]-[0,13.27,-.94],row[3:6],row[6:9])for row in raw]),raw[:,9]
def anatomical(bind,idx,s):
    c=lambda n:at(bind[idx[n+'_'+s]])
    org=c('hand')
    f=unit(c('middle_01')-org)
    cross=unit(np.cross(f,c('index_01')-c('pinky_01')))
    return RT(org,np.stack([f,np.cross(cross,f),cross],axis=1))
def palm_map(A,B):
    # Rigid bone orientation correction. The origin of the wrist stays fixed.
    x=clean(A);y=clean(B)
    return RT(q=rot(x)@rot(y).T)
class R9:
    def __init__(self,left):
        s='r' if left else 'l';self.side=s
        d=np.load(art/('Left.npz' if left else 'Single.npz'))
        self.idx={str(n):i for i,n in enumerate(d['names'])}
        self.dart,self.lid=feed_track(left)
        self.rest=flip(d['rest']);self.rest[:,:3,3]*=100
        self.poses=flip(d['frames']);self.poses[:,:,:3,3]*=100
        self.port=clean(self.poses[:,self.idx['wpn_root']])@RT((0.,13.27,-.94))
        self.wrist=clean(self.poses[:,self.idx['hand_'+s]])
        self.hand=np.linalg.inv(self.port)@self.wrist
        self.hold=np.linalg.inv(self.dart[55])@self.hand[55]
        self.gun=clean(self.poses[:,self.idx['wpn_root']])
        self.path=np.linalg.inv(self.gun[0])@self.gun
    def grip(self,take,frame):
        s=self.side
        native=clean(np.linalg.inv(take.bind))
        b=clean(self.rest)
        d=clean(self.poses[frame])
        I=self.idx
        J=take.ids
        palmA=anatomical(b,I,s)
        palmB=anatomical(native,J,s)
        rel=lambda m,h:np.linalg.inv(h)@m
        wrist='hand_'+s
        src=rel(palmA,b[I[wrist]])
        dst=rel(palmB,native[J[wrist]])
        align=palm_map(src,dst)
        # Express articulation relative to the real reference hand.
        base=rel(b,b[I[wrist]])
        hold=rel(d,d[I[wrist]])
        goal=rel(native,native[J[wrist]])
        for j in take.fingers(s):
            k=I[take.bones[j]]
            goal[j]=np.linalg.inv(align)@hold[k]@np.linalg.inv(base[k])@align@goal[j]
        return align,{take.bones[j]:rot(np.linalg.inv(goal[take.parents[j]])@goal[j])for j in take.fingers(s)}


def between(x,y):
    u,v=unit(x),unit(y)
    return R.from_quat(np.r_[np.cross(u,v),1.+u@v]).as_matrix()
def twist(q,axis):
    x=R.from_matrix(q).as_quat(canonical=True);a=axis@x[:3]
    return 2*math.atan2(a,x[3])
def rotaxis(u,ang):return R.from_rotvec(u*ang).as_matrix()
def solve_arm(take,orig,s,goal,offset):
    key=lambda n:take.ids[n+'_'+s]
    root,up,lo,hand=[key(k) for k in ('clavicle','upperarm','lowerarm','hand')]
    p=at(orig[up]);e=at(orig[lo]);w=at(orig[hand])
    A=np.linalg.norm(e-p);B=np.linalg.norm(w-e)
    z=at(goal);f=unit(z-p)
    dr=np.linalg.norm(z-p)
    # Let the collar advance into a reach. Never stretch a segment.
    x=dr-A-B
    shift=(0 if x<=-.7 else x+.35 if x>=0 else (x+.7)**2/1.4)*f
    p=p+shift
    d=np.linalg.norm(z-p)
    old=unit(w-at(orig[up]))
    base=e-at(orig[up])
    transported=between(old,f)@unit(base-old*(base@old))
    hint=transported*16.+offset
    r=unit(hint-f*(f@hint))
    along=(A*A+d*d-B*B)/(2*d)
    j=p+along*f+math.sqrt(max(0,A*A-along*along))*r
    out={root:translate(shift)@orig[root]}
    def pivot(b,o,pt,m):return translate(pt)@RT(q=m)@translate(-o)@orig[b]
    out[up]=pivot(up,at(orig[up]),p,between(e-at(orig[up]),j-p))
    ph=between(w-e,z-j)
    axis=unit(z-j)
    torsion=twist(rot(goal)@rot(orig[hand]).T@ph.T,axis)
    out[lo]=pivot(lo,e,j,rotaxis(axis,torsion*.42)@ph)
    out[hand]=goal.copy()
    out[hand][:3,:3]*=np.linalg.norm(orig[hand,:3,:3],axis=0)
    if 'ik_hand_'+s in take.ids:
        ik=key('ik_hand');out[ik]=out[hand]@np.linalg.inv(orig[hand])@orig[ik]
    for label,ratio in [('lowerarm_twist_01',1.),('lowerarm_twist_02',.5),('lowerarm_aux',.25)]:
        if label+'_'+s not in take.ids:continue
        n=key(label)
        ref=out[lo]@np.linalg.inv(orig[lo])@orig[n]
        out[n]=ref
        out[n][:3,:3]=rotaxis(axis,torsion*.58*ratio)@ref[:3,:3]
    return out
def animate(a,action,which=0):
    g=a.ids['wpn_root']
    free=a.side;primary='l' if free=='r' else 'r'
    idle=a.pose[which].copy()
    u=clean(idle[g])
    main=clean(idle[a.ids['hand_'+primary]])
    org=clean(idle[a.ids['hand_'+free]])
    local=invposes(idle[a.parents])@idle
    a.pose=np.repeat(idle[None],len(action),axis=0)
    basis=np.linalg.inv(u)@a.port[which]
    for f,(path,wrist,fingers,dart,lid,w,alpha) in enumerate(action):
        final=u@path
        targets=solve_arm(a,idle,primary,final@np.linalg.inv(u)@main,rot(u)@np.array([2.6 if free=="r" else -2.6,1.,-1.3])*w[0])
        targets.update(solve_arm(a,idle,free,final@wrist,rot(u)@np.array([-5.0 if free=="r" else 5.0,1.5,-5.8])*w[1]))
        targets[g]=final@np.linalg.inv(u)@idle[g]
        for j,n in enumerate(a.bones):
            if j in targets:a.pose[f,j]=targets[j]
            elif a.parents[j]>=0:
                m=local[j].copy()
                if n in fingers:m[:3,:3]=fingers[n]*np.linalg.norm(m[:3,:3],axis=0)
                a.pose[f,j]=a.pose[f,a.parents[j]]@m
        a.port[f]=final@basis
        a.dart[f]=final@dart if dart is not None else np.eye(4)
        a.lid[f]=a.port[f]@lid
        a.motor[f]=np.eye(4)
    a.gun=a.b('wpn_root')
    return a
def serial(q):
    return np.round(R.from_matrix(q).as_quat(),8).tolist()
def control(t,v,keys,accuracy):
    data=np.array(v)
    xyz=data[:,:3]
    q=data[:,3:]
    keep={0,len(t)-1}
    def split(i,j):
        if j-i<2:return
        w=((t[i+1:j]-t[i])/(t[j]-t[i]))[:,None]
        vec=xyz[i]*(1-w)+xyz[j]*w
        r=q[i]*(1-w)+q[j]*w*(1 if q[i]@q[j]>=0 else -1)
        d=np.linalg.norm(vec-xyz[i+1:j],axis=1)/accuracy
        ang=np.arccos(np.minimum(1,np.abs(np.sum(unit(r)*q[i+1:j],axis=1))))*2
        err=np.maximum(d,ang/.00035)
        k=np.argmax(err)
        if err[k]>1:
            mid=i+1+k;keep.add(mid);split(i,mid);split(mid,j)
    split(0,len(t)-1)
    u=sorted(keep)
    keys.update(times=np.round(t[u],5).tolist(),values=np.hstack((data[u],np.zeros((len(u),3)))).round(8).ravel().tolist())
    return keys
