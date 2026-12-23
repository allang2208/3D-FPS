"""V4: solve pole and hand roll jointly, constrained by the actual haft and the rib cage."""
import sys,json,math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.optimize import least_squares
from scipy.sparse import eye,kron,vstack
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
from scipy.sparse import csr_matrix

old,drag,out=[Path(x)/'Master' for x in sys.argv[1:4]]
spec=json.loads((out/'bind.json').read_text());names=list(spec)
a={k:np.array(v[1],float)for k,v in spec.items()}
fit=json.loads((out/'grip.json').read_text())
S=np.array(fit['shaft']);C=np.array(fit['center'])
axe=np.load(out/'axe.npz')['v']@np.load(out/'rest.npy').T
U,L,W=[a[k]for k in ['upperarm_r','lowerarm_r','hand_r']]
def norm(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(1e-10,norm(x)[...,None])
def mv(r,v):return np.einsum('...ij,...j->...i',r,v)
def dot(x,y):return np.sum(x*y,axis=-1)
def spin(n,r):return Rot.from_rotvec(n*np.asarray(r)[...,None]).as_matrix()
def aim(x,y):
    x=unit(x);y=unit(y);u=np.cross(x,y)
    return spin(unit(u),np.arctan2(norm(u),dot(x,y)))
def tr(x):return x.swapaxes(-1,-2)
def angle(x,y):return np.degrees(np.arccos(dot(unit(x),unit(y)).clip(-1,1)))
def rot(d):return Rot.from_euler('xyz',d,degrees=True).as_matrix()
def put(R,o,p):
    T=np.zeros((len(R),4,4));T[:,:3,:3]=R;T[:,:3,3]=p-mv(R,o);T[:,3,3]=1
    return T
def smooth(x):
    x=np.clip(x,0,1)
    return x*x*x*(10-15*x+6*x*x)
def interp(q,r,x):
    return Rot.from_rotvec(Rot.from_matrix(r@tr(q)).as_rotvec()*x[:,None]).as_matrix()@q
def position(m,k):return mv(m[k][:,:3,:3],a[k])+m[k][:,:3,3]
def direction(m,k):return m[k][:,:3,:3]
def align_twist(basis,goal,axis,fraction,cap):
    q=Rot.from_matrix(goal@tr(basis)).as_quat()
    radians=2*np.arctan2(dot(q[:,:3],axis),q[:,3])
    radians=np.unwrap((radians+np.pi)%(2*np.pi)-np.pi)
    return spin(axis,np.clip(radians*fraction,-cap,cap))@basis
H=unit(C-W-dot(C-W,S)*S);T=np.cross(S,H)
F=np.stack([S,H,T],axis=1)
palm=unit(a['middle_01_r']-W)
def ground(azimuth,down,roll):
    z,e=np.radians(azimuth),np.radians(-down)
    shaft=np.stack([np.sin(z)*np.cos(e),-np.cos(z)*np.cos(e),np.sin(e)],axis=1)
    p=np.stack([np.sin(z)*np.sin(e),-np.cos(z)*np.sin(e),-np.cos(e)],axis=1)
    return spin(shaft,np.radians(roll))@np.stack((shaft,p,np.cross(shaft,p)),axis=2)@F.T
def extent(R): return -(axe@R[:,2,:].T).min(0)
def baseGrip(n):
    R=ground(np.full(n,-172.),np.full(n,12.),np.full(n,61.))
    v=np.argmin(axe@R[0,2])
    return R,v
def weapons(name,m,t):
    n=len(t);w=2*np.pi*t
    R0,v=baseGrip(n)
    pivot=np.array([-148.,161.,-.28])
    G0=pivot-mv(R0,axe[v])
    lift=np.zeros(n)
    yaw=np.full(n,-172.);pitch=np.full(n,12.);roll=np.full(n,61.)
    G=G0.copy()
    if name=='Idle':
        yaw+=.68*np.sin(w);pitch+=1.25*np.sin(w-.45);roll+=1.*np.sin(w+.58)
    if name=='Move':
        yaw+=1.33*np.sin(w-.9);pitch+=2.62*np.sin(2*w-.8)+1.4*np.cos(w+.5);roll+=2.6*np.sin(w-.4)
        G[:,0]+=5.*np.sin(w-1.16);G[:,1]+=2.55*np.cos(w-.6)+.76*np.sin(2*w)
    if name=='Stun':
        yaw+=1.4*np.sin(w-.92);pitch+=-3+2.1*np.cos(2*w);roll+=-5+3*np.sin(w)
        G[:,0]+=7*np.sin(w-.7);G[:,1]-=6*np.sin(2*w)
    if name in ('Hit','Push'):
        force=np.sin(np.minimum(1,t*2.1)*np.pi)**2-.19*np.sin(np.pi*t)**2
        G[:,0]-=9*force;G[:,1]+=2*force
        pitch+=force*6;lift+=force.clip(0)*(14 if name=='Push' else 7)
        yaw-=4*force;roll+=6*force
    if name=='Death':
        fall=smooth((t-.065)/.18)
        yaw+=-2*fall;pitch-=4*fall;roll-=8*fall;G[:,0]-=13*fall
    R=ground(yaw,pitch,roll)
    if name=='Idle':G=pivot-mv(R,axe[v])
    G[:,2]=extent(R)-.28+lift
    if name=='Slash':
        # Lift outward from the trailing edge, and keep all actual contact samples unchanged.
        f=np.arange(n)
        b=smooth((f-1)/39)*smooth((123-f)/45)
        R=direction(m,'grip_r').copy()
        # Continuous unwrapped angles keep the return outside the elbow. Shortest-path SLERP changes
        # branches as the old forward pose crosses 180 degrees relative to a rear carry.
        for times,knots in [
                ([0,8,19,28,36,40,43], [(-172,12,61),(-161,3,56),(-124,-17,40),(-94,-34,23),(-77,-43,14),(-72,-40,15),(-67,-37,16)]),
                ([78,86,93,101,109,117,123],[(71,-3,-4),(49,-7,-6),(5,-15,0),(-54,-22,17),(-119,-14,39),(-161,4,57),(-172,12,61)])]:
            zone=f[:37] if times[0]==0 else f[86:]
            angles=CubicSpline(times,knots,axis=0,bc_type='clamped')(zone)
            R[zone]=ground(*angles.T)
        G=G*(1-b[:,None])+position(m,'grip_r')*b[:,None]
        G[:,0]-=22*np.sin(b*np.pi)
        G[:,2]=np.maximum(G[:,2],extent(R)-.28+5*np.sin(np.pi*b))
    return G,R
def right(m,G,R,loop,wide=False):
    # Unknowns per frame: angular position around the grip, and pole around shoulder-to-wrist.
    start=position(m,'upperarm_r')
    cl=direction(m,'clavicle_r')
    shaft=-mv(R,S)
    ref=unit(np.cross(shaft,G-start))
    planes=np.stack([shaft,np.cross(ref,shaft),ref],axis=2)@F.T
    n=len(G)
    length1=norm(U-L);length2=norm(W-L)
    def fk(params):
        phi,theta=params.reshape(-1,2).T
        hand=spin(shaft,phi)@planes
        wrist=G-mv(hand,C-W)
        d=unit(wrist-start)
        reach=norm(wrist-start)
        radial=unit(d*dot(d,shaft)[:,None]-shaft) if wide else unit(np.cross(d,np.array([0.,0.,1.])))
        pole=mv(spin(d,theta),radial)
        dst=np.minimum(reach,length1+length2-.08)
        seg=(length1**2+dst**2-length2**2)/(2*dst)
        elbow=start+seg[:,None]*d+np.sqrt(np.maximum(.001,length1**2-seg**2))[:,None]*pole
        return hand,wrist,elbow,reach
    def errors(p):
        hand,wr,el,reach=fk(p)
        fore=unit(wr-el)
        desired=mv(hand,palm)
        offset=el-start
        # Keep elbow lateral, reduce strain at shoulder, protect the head and continuous skin.
        high=unit(offset)
        neutral=unit(np.array([-.76,.57,-.37]))
        cosax=dot(unit(el-start),unit(wr-el))
        if wide:
            # Keep the pole on the blade side of the elbow circle throughout the follow-through.
            guard=position(m,'head')
            elbowClear=np.maximum(0.,69.-norm(el-guard))
            wristClear=np.maximum(0.,59.-norm(wr-guard))
            upAxis=mv(cl,unit(L-U))
            localUp=mv(tr(cl),high)
            behind=np.maximum(0.,localUp[:,0]-.20)
            shoulderBend=np.maximum(0.,-.17-dot(high,upAxis))
            highR=aim(upAxis,high)@cl
            lowR=aim(mv(hand,unit(W-L)),fore)@hand
            mismatch=Rot.from_matrix(lowR@tr(highR)).magnitude()
            return np.column_stack(((fore-desired)*1.75,(fore-mv(hand,unit(W-L)))*.62,
                (high-neutral)*.16,behind*1.5,shoulderBend*1.1,
                mismatch*.22,np.maximum(0.,mismatch-2.1)*1.25,elbowClear*.045,wristClear*.05,
                np.maximum(0.,offset[:,2]-28.)*.011,np.maximum(0.,reach-length1-length2+.09)*.29,
                np.maximum(0.,-.53-cosax)*1.45))
        return np.column_stack(((fore-desired)*1.2,
            (fore-mv(hand,unit(W-L)))*.49,
            (high-neutral)*.195,
            np.maximum(0.,el[:,0]+99.)*.021,
            np.maximum(0.,offset[:,2]-10.)*.013,
            np.maximum(0.,reach-length1-length2+.09)*.29,
            np.maximum(0.,-.5-cosax)*.5,
            np.maximum(0.,wr[:,0]+65.)*.005))
    init=np.zeros((n,2));init[:,0]=.38
    d=unit(G-start)
    # Stable pole at the rear and at the front, without solving each frame on a different branch.
    refaxis=unit(np.cross(d,[0,0,1.]))
    toward=np.cross(d,refaxis)
    pole=np.array([-.83,.83,-.25])
    init[:,1]=np.unwrap(np.arctan2(toward@pole,refaxis@pole))
    if wide:
        # Discrete sweep across the pole circle selects a continuous outer-elbow branch.
        options=[];costs=[]
        for theta in np.linspace(-np.pi,np.pi,24,endpoint=False):
            for phi in np.linspace(-.75,1.5,10):
                candidate=np.tile([phi,theta],(n,1))
                options.append((phi,theta));costs.append(np.sum(errors(candidate)**2,axis=1))
        options=np.array(options);costs=np.stack(costs,1)
        delta=options[:,None,:]-options[None,:,:]
        delta=(delta+np.pi)%(2*np.pi)-np.pi
        arc=13.*np.sum(delta**2,axis=2)
        back=[]
        for i in range(1,n):
            score=costs[i-1,:,None]+arc
            back.append(score.argmin(axis=0))
            costs[i]+=score.min(axis=0)
        state=costs[-1].argmin()
        for i in range(n-1,-1,-1):
            init[i]=options[state]
            if i:state=back[i-1][state]
        init=np.unwrap(init,axis=0)
    # Project against the actual wrist axis to avoid any singularity of a near-vertical humerus.
    nm=errors(init).shape[1]
    dim=2*n
    diff=eye(dim,format='csr')-eye(dim,k=2,format='csr')
    diff=diff[:-2]
    if loop:diff=vstack([diff,eye(dim,format='csr')[:2]-eye(dim,format='csr')[-4:-2]],format='csr')
    bend=diff[2:]-diff[:-2]
    pattern=vstack([kron(eye(n),np.ones((nm,2))),abs(diff),abs(bend)],format='csr')
    def penalty(p):
        return np.r_[errors(p).ravel(),2.4*(diff@p),9*(bend@p)]
    sol=least_squares(penalty,init.ravel(),jac_sparsity=pattern,max_nfev=55,ftol=1.e-7)
    theta=sol.x.reshape(n,2)
    if loop:
        tmp=gaussian_filter1d(theta[:-1],1.45,axis=0,mode='wrap')
        theta=np.vstack((tmp,tmp[:1]))
    hand,wr,el,reach=fk(theta)
    lowdir=unit(wr-el);updir=unit(el-start)
    # Solve wrist swing in palm space, then share the remaining roll with upper arm and shoulder.
    low=aim(mv(hand,W-L),lowdir)@hand
    high=aim(mv(cl,L-U),updir)@cl
    high=align_twist(high,low,updir,.46,1.2)
    low=align_twist(low,high,lowdir,.18,.20)
    m['upperarm_r']=put(high,U,start)
    m['lowerarm_r']=put(low,L,el)
    m['hand_r']=put(hand,W,wr)
    return np.max(reach)-length1-length2
def release_arm(m):
    # After release, the arm clears the hip and slides forward on the floor.
    # Do not let the abandoned axe drive the corpse or suspend it on fingertips.
    f=np.arange(len(m['hand_r']))
    tq=[0,22,42,58,77,94,110,132]
    up=unit(CubicSpline(tq,[[-.28,.93,-.2],[-.28,.93,-.2],[-.62,.75,-.27],[-.78,.61,-.18],
        [-.86,-.41,-.26],[-.53,-.82,-.26],[-.40,-.90,-.20],[-.38,-.91,-.18]],bc_type='clamped')(f))
    lo=unit(CubicSpline(tq,[[-.65,-.12,-.74],[-.65,-.12,-.74],[-.53,-.55,-.65],[-.29,-.89,-.40],
        [.11,-.94,-.25],[.54,-.83,-.17],[.68,-.71,-.08],[.69,-.70,-.075]],bc_type='clamped')(f))
    w=smooth((f-21.)/22.)
    oldupper=direction(m,'upperarm_r')
    oldlower=direction(m,'lowerarm_r')
    oldpalm=direction(m,'hand_r')
    start=position(m,'upperarm_r')
    def swing(src,axis,to):
        original=mv(src,unit(axis))
        d=unit(original*(1-w[:,None])+to*w[:,None])
        # Parallel transport from the release frame so torso rollover cannot twist the planted forearm.
        q=aim(original,d)@src
        neutral=np.repeat(src[21:22],len(src),axis=0)
        anchored=aim(mv(neutral,unit(axis)),d)@neutral
        return interp(q,anchored,w),d
    collar=direction(m,'clavicle_r')
    up=unit(up+smooth((f-70)/38)[:,None]*.48*mv(collar,unit(L-U)))
    ru,armdir=swing(oldupper,L-U,up)
    ru=align_twist(ru,collar,armdir,.72*smooth((f-59)/34),1.45)
    rl,foredir=swing(oldlower,W-L,lo)
    rh,_=swing(oldpalm,palm,lo)
    el=start+norm(U-L)*armdir
    wr=el+norm(W-L)*foredir
    m['upperarm_r']=put(ru,U,start)
    m['lowerarm_r']=put(rl,L,el)
    m['hand_r']=put(rh,W,wr)

def solve(name):
    path=drag if name in ['Idle','Move'] else old
    src=np.load(path/(name+'.npy'))
    n=len(src);t=np.linspace(0,1,n)
    m={k:src[:,i].copy() for i,k in enumerate(names)}
    oldhand=m['hand_r']
    G,R=weapons(name,m,t)
    # Death follows the body roll after release. Solve in its de-rolled, co-moving frame.
    if name=='Death':
        hip=position(m,'pelvis')
        k=20
        a0=direction(m,'pelvis')[k]
        follow=direction(m,'pelvis')@a0.T
        follow[:k]=np.eye(3)
        G=hip+mv(follow,G-hip[k])
        G[:k]=weapons(name,m,t)[0][:k]
        R=follow@R
    loop=name in ('Idle','Stun','Move')
    over=right(m,G,R,loop)
    if name=='Death':release_arm(m)
    for key in fit['keys']:m[key]=m['hand_r']@np.linalg.inv(oldhand)@m[key]
    if name=='Death':
        release=20
        b=smooth((np.arange(n)-release)/36)
        land=rot([0,0,12.])@np.load(out/'rest.npy').T
        R[release:]=interp(np.repeat(R[release:release+1],n-release,0),np.repeat(land[None],n-release,0),b[release:])
        G[release:]=G[release]+b[release:,None]*(np.array([-213.,68.,0.])-G[release])
        G[release:,2]=np.maximum(extent(R[release:])+.4,G[release,2]-490.*((np.arange(n-release))/60.)**2)
    m['grip_r']=put(R,a['grip_r'],G)
    if name in ('Move','Idle'):
        world_z=axe@R[:,2].T
        edge=G+mv(R,axe[np.argmin(world_z,0)])
        (out/(name+'_edge.json')).write_text(json.dumps(edge.tolist()))
    poses=np.stack([m[k] for k in names],1)
    if name=='Death':
        skin=np.load(out/'skin.npz')
        pts=skin['V']
        matrix=csr_matrix((skin['W'][:,:,None]*np.c_[pts,np.ones(len(pts))][:,None,:]).reshape(len(pts),-1))
        z=matrix@poses[:,:,2,:].reshape(n,-1).T
        correction=gaussian_filter1d(z.min(0),.65)*smooth((np.arange(n)-22)/19)
        for i,k in enumerate(names):
            if k not in ('root','grip_r'):poses[:,i,2,3]-=correction
    np.save(out/(name+'.npy'),poses)
    print(name,'extra reach',round(float(over),2),flush=True)
    return dict(frames=n,seconds=(n-1)/60)
if __name__=='__main__':
    clips={name:solve(name) for name in ['Idle','Move','Hit','Push','Stun','Slash','Death']}
    (out.parent/'Receipts/motion.json').write_text(json.dumps(clips,indent=2))
