from hand import *
import hand as handdata
from types import SimpleNamespace
U=O
from types import SimpleNamespace
def mat(r,p):
    z=np.zeros((*p.shape[:-1],4,4));z[...,3,3]=1.;z[...,:3,:3]=r;z[...,:3,3]=p
    return z
def inv(a):
    r=a[...,:3,:3].swapaxes(-1,-2)
    return mat(r,-mv(r,a[...,:3,3]))
def mv(r,v):return (r@v[...,None])[...,0]
def turn(a,b,u):
    return R.from_rotvec(R.from_matrix(b@a.transpose(0,2,1)).as_rotvec()*u[:,None]).as_matrix()@a
def norm(a):return np.linalg.norm(a,axis=-1)
m=SimpleNamespace(unit=lambda x:x/norm(x)[...,None].clip(1e-10),norm=norm,inv=inv,mat=mat,mv=mv,turn=turn,
    quat=lambda x:R.from_matrix(x.reshape(-1,3,3)).as_quat().reshape(*x.shape[:-2],4),
    mats=lambda x:R.from_quat(x.reshape(-1,4)).as_matrix().reshape(*x.shape[:-1],3,3),
    smooth=lambda a,b,x:(lambda u:u*u*(3.-2.*u))(np.clip((x-a)/(b-a),0.,1.)))
parents=[-1,0,1,2,-1,4,5,6,-1,8,3,10,11,12,3,14,15,16,3,18,19,3,21,22,23,3,25,26,27]

def load(fam):
    db={}
    blist=['clavicle_l','upperarm_l','lowerarm_l','hand_l','clavicle_r','upperarm_r','lowerarm_r','hand_r','WPN_root','WPN_SOCKET_Muzzle']
    for digit in ('index','middle','thumb','pinky','ring'):
        if digit!='thumb':blist.append(digit+'_metacarpal_l')
        blist.extend(digit+'_'+j+'_l' for j in ('01','02','03'))
    for k in ('sprint_loop','super_sprint_in','super_sprint_loop','super_sprint_out','idle'):
        data=source(k,'R2/'+fam)
        p,r,_,_=chain(data)
        z=np.stack([mat(r[n],p[n]) for n in blist],1)
        relative=z.copy()
        for j,i in enumerate(parents):
            if i>=0:relative[:,j]=inv(z[:,i])@z[:,j]
        db[k]=(m.quat(relative[...,:3,:3]),relative[...,:3,3],z)
    return db
def join(a,b,w):
    u=w[:,None,None]
    q=a[0]+(np.where((a[0]*b[0]).sum(2,keepdims=True)<0.,-b[0],b[0])-a[0])*u
    return m.unit(q),a[1]+(b[1]-a[1])*u
def component(local):
    q,p=local;z=m.mat(m.mats(q),p)
    for j,i in enumerate(parents):
        if i>=0:z[:,j]=z[:,i]@z[:,j]
    return z
def get(key,t):
    f=np.clip(t*120.,0,len(key[0])-1);a=f.astype(int);b=np.minimum(a+1,len(key[0])-1)
    qp=join((key[0][a],key[1][a]),(key[0][b],key[1][b]),f-a)
    return *qp,component(qp)
def mix(a,b,w):
    return m.mat(m.turn(a[:,:3,:3],b[:,:3,:3],w),a[:,:3,3]+(b[:,:3,3]-a[:,:3,3])*w[:,None])
def blend(a,b,u,method):
    l=join(a,b,u);z=component(l);x=a[2];y=b[2]
    if method:
        for j in [5,6,7]:z[:,j]=mix(x[:,j],y[:,j],u)
        for j in (6,5):z[:,j,:3,3]=z[:,j+1,:3,3]-m.mv(z[:,j,:3,:3],l[1][:,j+1])
    z[:,8]=z[:,7]@mix(m.inv(x[:,7])@x[:,8],m.inv(y[:,7])@y[:,8],u)
    z[:,9]=z[:,8]@(m.inv(x[:,8])@x[:,9])
    if method:
        first=m.inv(x[:,8])@x[:,3];second=m.inv(y[:,8])@y[:,3]
        goal=z[:,8]@(second if method==1 else mix(first,second,u))
        delta=goal@m.inv(z[:,3])
        z[:,:4]=delta[:,None]@z[:,:4]
        if method==1:z[:,10:]=(goal@m.inv(y[:,3]))[:,None]@y[:,10:]
        else:z[:,10:]=delta[:,None]@z[:,10:]
    return z
def raise_pose(db,t,weight,phase,legacy=False):
    carry=get(db['sprint_loop'],(.75+t*(.5 if legacy else 1.))*(.7+.12*weight))
    lo=get(db['super_sprint_loop'],phase+t*(.62+.1*weight))
    if legacy:return blend(carry,lo,m.smooth(0.,.30,t),0)
    move=get(db['super_sprint_in'],t*1.08)
    z=blend(carry,move,m.smooth(0.,.28,t),1)
    q=blend(move,lo,m.smooth(.425,.60,t),2)
    return np.where((t<.28)[:,None,None,None],z,q)
def maxima(z,N,baseline):
    peak=lambda x:round(float(x.max()),6)
    def step(n):return m.norm(np.diff(z[:,n,:3,3].reshape(-1,N,3),axis=1))
    delta=z[1:,8,:3,:3]@z[:-1,8,:3,:3].transpose(0,2,1)
    move=np.degrees(R.from_matrix(delta).magnitude())[np.arange(1,len(z))%N!=0]
    grip=m.inv(z[:,7])@z[:,8]
    d=m.norm(grip[:,:3,3]-baseline[:3,3])*10
    return dict(root_cm=peak(step(8)),angle_deg=peak(move),right_cm=peak(step(7)),left_cm=peak(step(3)),muzzle_cm=peak(step(9)),right_error_mm=peak(d),
                elbow_cm=peak(step(2)),shoulder_cm=peak(step(1)),left_peak_sample=int(np.unravel_index(step(3).argmax(),step(3).shape)[1]))

def kinetics(a):
    p,r,lp,lr=chain(a);rot=lambda r: np.degrees(R.from_matrix(r[:-1].transpose(0,2,1)@r[1:]).magnitude())
    return {n:{'step_cm':float(np.max(norm(np.diff(p[n],axis=0)))),'angle':float(rot(r[n]).max()),'local':float(rot(lr[n]).max())} for n in ['hand_l','lowerarm_l','upperarm_l']}
def grasp_stats(a,frame,space,fam):
    pts=skin.at(a[frame:frame+1],space)[0]
    d=field(fam)(pts)
    return dict(samples=len(pts),overlap_mm=max(0.,-float(d.min())*10),vertices_within_1_5mm=int((abs(d)<.15).sum()))
skin=Skin()
summary={}
for g in families:
    db=load(g);idle=db['idle'][2][0];ref=inv(idle[7])@idle[8]
    row={}
    n=73
    w,p,t=[x.ravel() for x in np.meshgrid([.36,.67,1.],np.arange(24)/48.,np.arange(n)/120,indexing='ij')]
    z=raise_pose(db,t,w,p)
    row['lift']=maxima(z,n,ref)
    # Preserve the motion's exact clock on early exits. Phase is frozen until the player resumes.
    u=np.arange(43)/120.
    p,t,w=[x.ravel() for x in np.meshgrid(np.arange(8)/16.,[.08,.14,.23,.29,.32,.44,.52,.595],u,indexing='ij')]
    fixed=raise_pose(db,t,1.,p);carry=get(db['sprint_loop'],(.75+t)*.82)
    lo=get(db['super_sprint_loop'],p+t*.72)
    at=np.maximum(0,t-1.48*w)
    move=get(db['super_sprint_in'],at*1.08)
    out=np.where((at<.28)[:,None,None,None],blend(carry,move,m.smooth(0.,.28,at),1),blend(move,lo,m.smooth(.425,.60,at),2))
    row['cancel']=maxima(out,len(u),ref)
    row['cancel_seam_cm']=float(norm(fixed[::len(u),3,:3,3]-out[::len(u),3,:3,3]).max())
    for k in ['reload_drum','reload_empty_drum','super_sprint_in','super_sprint_out']:
        raw=source(k,'R2/'+g);row[k]=kinetics(raw)
        if 'drum' in k:
            start,end=(45,103) if 'empty' in k else (28,108)
            loc,ori=local(*chain(raw)[:2],hh,mag)
            row[k]['locked_mm']=float(norm(loc[2*start:2*end+1]-loc[160]).max()*10)
            if 'empty' in k:
                mount=R.from_quat([.67276653,.73836164,.02469298,-.03996935]).as_matrix()
                row[k]['handoff_mm']=float(norm(ori[90].T@loc[90]+np.array([11.100711,-11.448446,-8.963085]))*10)
                row[k]['handoff_degrees']=float(np.degrees(R.from_matrix(ori[90]@mount).magnitude()))
    oldk='idle' if g=='base' else 'grip_'+('vertical' if g=='tactical_vertical' else g)
    row['old_hand']=grasp_stats(source(oldk),0,root,'fore' if g=='base' else g)
    row['new_hand']=grasp_stats(source('idle','R2/'+g),0,root,'fore' if g=='base' else g)
    summary[g]=row
    print(g,row['lift'],row['cancel_seam_cm'],row['reload_empty_drum']['locked_mm'],flush=True)
summary['R1']={k:kinetics(source(k)) for k in ['reload_drum','reload_empty_drum','super_sprint_in','super_sprint_out']}
(O/'handoff.json').write_text(json.dumps(summary,indent=1),'utf8')
