"""Offline reconstruction on UE compressed samples of the two evaluated tactical sprint slots."""
from pathlib import Path
import sys,json,gzip
import numpy as np
from scipy.spatial.transform import Rotation as R
T=Path(__file__).resolve().parent;P=T.parents[2];W=P/'Work'/T.parent.name;U=W/T.name
sys.path.insert(0,str(T.parent))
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
variants=['OT','DV','AO']
families=['base','angled','vertical','tactical_vertical','canted','prism']
parents=[-1,0,1,2,-1,4,5,6,-1,8,3,10,11,12,3,14,15,16,3,18,19,3,21,22,23,3,25,26,27]
def load(g):
    data=json.load(gzip.open(U/(g+'.json.gz')))
    out={}
    for k,v in data['clips'].items():
        a=np.asarray(v);b=m.mat(m.mats(a[...,3:]),a[...,:3]);l=b.copy()
        for j,i in enumerate(parents):
            if i>=0:l[:,j]=m.inv(b[:,i])@b[:,j]
        out[k]=m.quat(l[...,:3,:3]),l[...,:3,3],b
    return out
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
def check(g):
    db=load(g);idle=db['idle'][2][0];ref=m.inv(idle[7])@idle[8]
    row={}
    for old in [False,True]:
        n=37 if old else 73
        w,p,t=[x.ravel() for x in np.meshgrid([.36,.67,1.],np.arange(24)/48.,np.arange(n)/120,indexing='ij')]
        z=raise_pose(db,t,w,p,old)
        row['direct' if old else 'lift']=maxima(z,n,ref)
    n=21
    p,t,w=[x.ravel() for x in np.meshgrid(np.arange(8)/16.,[.04,.08,.12,.17,.21,.25,.28,.33,.42,.48,.55,.595],np.linspace(1.,0.,n),indexing='ij')]
    z=raise_pose(db,t,1.,p)
    a=get(db['idle'],0.*t);l=z.copy()
    for i,j in enumerate(parents):
        if j>=0:l[:,i]=m.inv(z[:,j])@z[:,i]
    row['aborted_20_steps']=maxima(blend(a,(m.quat(l[...,:3,:3]),l[...,:3,3],z),m.smooth(0.,1.,w),2),n,ref)
    for k in ('idle','aim_idle','sprint_loop','fire','group','group_ads'):
        if k not in db:continue
        y=db[k][2];hand=m.inv(y[:,8])[:,None]@y[:,[3]+list(range(10,29))]
        row[k+'_grip_mm']=round(float(m.norm(hand[:,:,:3,3]-hand[0,:,:3,3]).max()*10.),5)
    if 'group' in db:
        row['group_starts']=[round(float(m.norm(db['group'][2][48*j,8,:3,3]-db['group'][2][48*j-1,8,:3,3])),2) for j in [1,2]]
    print(g,row['lift'],flush=True)
    return row
if __name__=='__main__':
    rows={}
    for v in variants:
        for f in families:
            k=v+'_'+f;rows[k]=check(k)
            (U/'motion.json').write_text(json.dumps(rows,indent=1),'utf8')
