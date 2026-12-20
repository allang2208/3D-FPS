from grip import *
from tailor import panel,smooth
from scipy.ndimage import gaussian_filter1d as filt
from scipy.interpolate import PchipInterpolator
import sys,time
G=read('grips');G.update(read('grips2'));G.update({key[:-2]:v for key,v in read("tight").items() if key.endswith("_0")})
def nor(a):return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-9)
def align(a,b):
 a=unit(a);b=unit(b);c=np.cross(a,b);sn=np.linalg.norm(c)
 if sn<1e-7:return np.eye(3) if a@b>0 else rot(unit(np.cross(a,[0,1,0]))*180)
 return R.from_rotvec(c/sn*np.arctan2(sn,a@b)).as_matrix()
def spin(m,j,r):
 shift(m,below(j),r,m[j,:3,3].copy())
def smoothq(q,sig=1.6,loop=True):
 a=R.from_matrix(q).as_quat()
 for j in range(1,len(a)):
    if a[j-1]@a[j]<0:a[j]*=-1
 return R.from_quat(filt(a,sig,axis=0,mode='wrap' if loop else 'nearest')).as_matrix()
def blendv(a,t,x):
 a=np.asarray(a);return a+(x-a)*np.asarray(t)[...,None]
def prep_arm(m,s,X,E,T,angles):
 side='l' if s==1 else 'r'
 u,a,h=[I[n+'_'+side] for n in ['upperarm','lowerarm','hand']]
 S=m[u,:3,3].copy()
 # Reconstruct each chain at its native bone lengths. Twist segments carry the forearm roll.
 at=m[a,:3,3].copy()
 spin(m,u,align(at-S,E-S))
 E=m[a,:3,3].copy()
 spin(m,a,align(m[h,:3,3]-E,X-E))
 # The Smith wrist carries a ninety degree bind offset. Transport that frame
 # directly, with no signed angle wrapping at 180 degrees.
 Fs=m[a,:3,:3].copy()
 target=T@b.inv[h,:3,:3]@b.rest[a,:3,:3]
 wanted=align(target[:,0],Fs[:,0])@target
 spin(m,a,wanted@Fs.T)
 for n in ['lowerarm_twist_01_','lowerarm_twist_02_']:
    i=I[n+side]
    r=wanted@b.inv[a,:3,:3]@b.rest[i,:3,:3]
    spin(m,i,r@m[i,:3,:3].T)
 # Reset finger pose before applying the calibrated curl.
 m[below(h)]=m[h]@b.inv[h]@b.rest[below(h)]
 spin(m,h,T@m[h,:3,:3].T)
 bend(m,side,angles)
def solve(shoulder,W,d,pole):
 s=shoulder
 a,b=25.75,25.60
 v=W-s;dist=np.linalg.norm(v,axis=-1,keepdims=True);z=nor(v)
 length=np.clip(dist,11.,a+b-.38)
 wrist=s+z*length
 h=(length**2+a*a-b*b)/(2*length);rad=np.sqrt(np.maximum(0.,a*a-h*h))
 P=pole-1.9*d
 proj=P-z*(P*z).sum(axis=-1,keepdims=True)
 E=s+h*z+rad*nor(proj)
 forward=nor(wrist-E)
 return wrist,E,forward,np.abs(length-dist)[...,0]
def pole(s):return vec([s*.75,-.40,-.90])
def arms_for_handle(poses,s,centers,axes,base,radius,loop=True,deg=0,low=False):
    side='l' if s>0 else 'r';S=poses[:,I['upperarm_'+side],:3,3]
    ang=np.array({**read("angle_grips"),**read("tight")}[f"{radius}_{deg}"] if deg else G[str(radius)]);x,y=ang[-2:]; A=nor(axes);ref=nor(base);mirror=nor(np.cross(A,ref));ref=nor(np.cross(mirror,A))
    def sample(t):
        D=np.cos(t)[...,None]*ref[:,None]+np.sin(t)[...,None]*mirror[:,None]
        P=s*np.cross(A[:,None],D)
        if deg:
            a=math.radians(deg)
            D=D*math.cos(a)+A[:,None]*math.sin(a)
        W=centers[:,None]-D*x-P*y
        W,E,F,err=solve(S[:,None],W,D,pole(s))
        cost=5.0*np.sum((D-F)**2,axis=-1)+err**2*.15
        cost+=.022*np.maximum(0,16-s*E[:,:,0])**2+.018*np.maximum(0,24-W[:,:,1])**2
        if low:
            cost+=.125*np.maximum(0.,E[:,:,2]-S[:,None,2]+9.)**2
            cost+=.018*np.maximum(0.,-E[:,:,0]-43.)**2
        else:
            cost+=.016*np.maximum(0,E[:,:,2]-np.maximum(S[:,None,2]+3,W[:,:,2]-11))**2
        cost+=.003*np.maximum(0,92-E[:,:,2])**2
        cost+=np.maximum(0.,-P[:,:,2])*.22
        return W,E,F,err,D,P,cost
    count=72;ts=np.arange(count)*np.pi*2/count
    W,E,F,err,D,P,cost=sample(ts)
    dif=1.-np.cos(ts[None,:]-ts[:,None])
    path=[]
    # Cyclic dynamic programme on roll about the handle, bounded by hand and elbow continuity.
    for it in range(2):
        val=np.zeros(count)
        if it:val=250*dif[path[0]]
        idx=[]
        for i in range(len(S)):
            j=i-1
            dv=val[:,None]+dif*58+np.sum((E[j,:,None]-E[i,None,:])**2,axis=2)*.002
            idx.append(dv.argmin(0));val=cost[i]+dv.min(0)
        last=np.argmin(val if it==0 else val+dif[path[0]]*110)
        path=[]
        for j in range(len(S)-1,-1,-1):
            path.append(last);last=idx[j][last]
        path=path[::-1]
    t=ts[path];t=np.arctan2(filt(np.sin(t),1.20,mode='wrap'),filt(np.cos(t),1.20,mode='wrap'))
    W,E,F,err,D,P,cost=sample(t[:,None])
    T=np.stack([D[:,0]*s,-P[:,0]*s,-np.cross(D[:,0],P[:,0])],axis=2)
    return W[:,0],E[:,0],T,ang[:21],err[:,0]
def simple(poses,s,W,T,angles):
    S=poses[:,I['upperarm_l' if s>0 else 'upperarm_r'],:3,3]
    D=T[:,:,0]*s
    X,E,F,err=solve(S,W,D,pole(s))
    return X,E,T,angles,err
def colab(k,N):
 tag='Board' if k.startswith('Board') else 'Alight' if k.startswith('Alight') else 'Sit' if k in ['DriveWagon','SitTavern'] else k
 if tag=='Walk':return None
 files=sorted((source/'Colab'/tag/'Candidates').glob('*.npz'))
 if not files:raise FileNotFoundError(tag)
 index={'Board':2,'Alight':3,'ChopTree':2,'SplitLog':1,'PickaxeMine':2,'SawLog':3,'CarryStone':4,'CarryLog':3,'ChiselStone':2,'Idle':3,'Sit':1}[tag]
 raw=np.load(files[index-1])['joints3d'][:,:,[0,2,1]]*100
 # Normalise against the hips, preserving captured shoulder and elbow timing.
 raw=raw-raw[:,0:1]
 height=raw[:,[20,21],2].mean(1);norm=raw[:,[20,21],1].mean(1)
 if tag in ['SplitLog','PickaxeMine','ChopTree','ChiselStone']:
    q=height if tag not in ['ChopTree','ChiselStone'] else -raw[:,[20,21],0].mean(1) if tag=='ChopTree' else raw[:,21,2]
    peak=int(np.argmax(filt(q[8:75],2)))+8;trough=peak+int(np.argmin(filt(q[peak+6:],1)))+6
    u=np.interp(np.linspace(0,1,N),[0,.30,.50,.82,1],[max(0,peak-23),peak,trough,min(trough+20,95),95])
 else:u=np.linspace(0,len(raw)-1,N)
 a=PchipInterpolator(np.arange(len(raw)),filt(raw,1.7,axis=0),axis=0)(u)
 if tag not in ['Board','Alight']:
    t=np.linspace(0,1,N)
    a=a-(a[-1]-a[0])[None]*smooth(t[:,None,None])
    a=filt(a,1.,axis=0,mode='wrap')
 return a
def bend_root(m):
    pelvis=b.idx['pelvis'];delta=m[pelvis]@b.inv[pelvis]
    angle=[]
    for side in ['l','r']:
        d=delta[:3,:3].T@unit(m[I['calf_'+side],:3,3]-m[I['thigh_'+side],:3,3])
        angle.append(math.atan2(d[1],-d[2]))
    excess=max(0.,max(angle)-1.51)
    if excess>0:
        # Tilt around both hip centres. Keep the planted feet, wagon seat and timing unchanged.
        pivot=(m[I['thigh_l'],:3,3]+m[I['thigh_r'],:3,3])*.5
        axis=unit(m[I['thigh_l'],:3,3]-m[I['thigh_r'],:3,3])
        r=R.from_rotvec(axis*excess).as_matrix()
        p=m[2,:3,3].copy()
        shift(m,np.array([pelvis]),r,pivot)
        m[below(2),:3,3]+=r@(p-pivot)+pivot-p
def make_body(k):
    poses=clip(k).copy();N=len(poses)
    c=colab(k,N)
    transfer=k.startswith(('Board','Alight'))
    for i,m in enumerate(poses):
        if transfer:bend_root(m)
        if c is not None:
            box=c[i]
            # Retarget chest tilt, counter-rotation and shoulder loading. Feet and impact markers remain anchored.
            sl=box[16]-box[17];up=box[12]
            base=np.mean(c[:,16]-c[:,17],axis=0);h=np.mean(c[:,12],axis=0)
            def tri(v,g):
                return np.array([math.atan2(-g[1],g[2]),math.atan2(-v[2],np.hypot(*v[:2])),math.atan2(v[1],v[0])])
            dx=tri(sl,up)-tri(base,h);dx=(dx+np.pi)%(2*np.pi)-np.pi
            t=i/(N-1);env=np.sin(np.pi*t)**2 if transfer else 1.
            weight=.30 if k in jobs else .21
            if k.startswith(('Carry','Saw','Chisel')):weight=.16
            delta=np.clip(dx*weight,-.15,.15)*env
            for name,part in [('spine_01',.28),('spine_03',.32),('spine_05',.40)]:
                spin(m,I[name],R.from_rotvec(delta*part).as_matrix())
        poses[i]=panel(m)
    return poses,c
def prop_anchors(k,poses,c):
    N=len(poses);p0=clip(k)
    T={n:np.stack([tools(k,m)[n] for m in p0]) for n in tools(k,p0[0]).keys()}
    for n,tf in T.items():
        if n in ('BattleAxeSM','PickaxeSM'):
            # Keep the cutting edge on the same impact target. Shorten the unused butt beyond the lower palm.
            scale=np.array([.772,.772,.86]) if n=='BattleAxeSM' else np.array([1.,1.,.85])
            tip=np.array([11,0,30]) if n=='BattleAxeSM' else np.array([14.,0,38])
            tf[:,:3,3]+=np.einsum('nij,j->ni',tf[:,:3,:3],tip*(1-scale))
            tf[:,:3,:3]*=scale
        if k=="SplitLog":
            tf[:,2,3]-=4.0*np.exp(-((np.linspace(0,1,N)-.338)/.083)**2)
        if n not in ['CarriedLogSM','CarriedStoneSM','ChiselSM']:
            cc=c[:,[20,21]].mean(1) if n!='HammerSM' else c[:,21]
            dr=cc-np.mean(cc,axis=0)
            if k=='SawLog':dr[:,0]*=.12
            # Blend captured wrist travel into the tool path, with the strike frame pinned.
            lock={'SplitLog':.50,'PickaxeMine':.50,'ChopTree':.46,'ChiselStone':.45}.get(k)
            g=1. if lock is None else smooth(np.abs(np.linspace(0,1,N)-lock)/.18)[:,None]
            tf[:,:3,3]+=np.clip(dr*.105,[-5,-3,-5],[5,4,6])*g
    return T
