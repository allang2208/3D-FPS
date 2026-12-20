"""Reconstruct the two actual sprint slots on compressed UE keys, including the Support R2 wrist path."""
from diagnose import *
import json,re
fps=120
joints=['clavicle_l','upperarm_l','lowerarm_l','hand_l','clavicle_r','upperarm_r','lowerarm_r','hand_r','WPN_root','WPN_SOCKET_Muzzle']
parents=[-1,0,1,2,-1,4,5,6,-1,8]
data=json.loads((root/'compressed.json').read_text('utf8')) if (root/'compressed.json').exists() else None
tag='ue' if data else 'source'
@lru_cache(maxsize=15)
def keys(v,k):
    if data:
        a=np.array(data['data'][v][k])[:,:10]
        b=m.mat(m.mats(a[...,3:]),a[...,:3])
        y=b.copy()
        for i,j in enumerate(parents):
            if j>=0:y[:,i]=m.inv(b[:,j])@b[:,i]
        return m.quat(y[...,:3,:3]),y[...,:3,3],120
    b=rig(v,k)[0][:,[ix[n] for n in joints]]
    y=b.copy()
    for i,j in enumerate(parents):
        if j>=0:y[:,i]=m.inv(b[:,j])@b[:,i]
    return m.quat(y[...,:3,:3]),y[...,:3,3],60

def fk(q,p):
    t=m.mat(m.mats(q),p)
    for i,j in enumerate(parents):
        if j>=0:t[:,i]=t[:,j]@t[:,i]
    return t
def get(v,k,t):
    q,p,hz=keys(v,k)
    f=np.clip(t*hz,0,len(q)-1);a=f.astype(int);b=np.minimum(a+1,len(q)-1)
    x=blend(q[a],q[b],f-a);y=p[a]+(p[b]-p[a])*(f-a)[:,None,None]
    return x,y,fk(x,y)
def mix(a,b,w):
    return m.mat(m.turn(a[:,:3,:3],b[:,:3,:3],w),a[:,:3,3]+(b[:,:3,3]-a[:,:3,3])*w[:,None])
def combine(x,y,w,new):
    qa,pa,a=x;qb,pb,b=y
    loc=pa+(pb-pa)*w[:,None,None]
    z=fk(blend(qa,qb,w),loc)
    if new:
        for j in [5,6,7]:z[:,j]=mix(a[:,j],b[:,j],w)
        for j in [6,5]:z[:,j,:3,3]=z[:,j+1,:3,3]-m.mv(z[:,j,:3,:3],loc[:,j+1])
    z[:,8]=z[:,7]@mix(m.inv(a[:,7])@a[:,8],m.inv(b[:,7])@b[:,8],w)
    z[:,9]=z[:,8]@(m.inv(a[:,8])@a[:,9])
    if new:z[:,3]=z[:,8]@mix(m.inv(a[:,8])@a[:,3],m.inv(b[:,8])@b[:,3],w)
    return z
def simulate(v,clock,stride,phase,old):
    u=clock
    t0=.75*(.7+.12*stride)
    regular=get(v,'sprint_loop',t0+(.7+.12*stride)*u*(.5 if old else 1.))
    loop=get(v,'super_sprint_loop',phase+(.62+.10*stride)*u)
    if old:return combine(regular,loop,m.smooth(0.,.3,u),False)
    enter=get(v,'super_sprint_in',1.08*u)
    x=combine(regular,enter,m.smooth(0.,.28,u),True)
    y=combine(enter,loop,m.smooth(.425,.60,u),True)
    return np.where((u<.28)[:,None,None,None],x,y)
def cancel(v,z,w):
    """Outer sprint slot goes from the exact lift pose to the idle input."""
    idle=get(v,'idle',w*0.)[2]
    out=z.copy()
    for j in (5,6,7):out[:,j]=mix(idle[:,j],z[:,j],w)
    for j in (6,5):
        loc=(m.inv(idle[:,j])@idle[:,j+1])[:,:3,3]
        out[:,j,:3,3]=out[:,j+1,:3,3]-m.mv(out[:,j,:3,:3],loc)
    out[:,8]=out[:,7]@mix(m.inv(idle[:,7])@idle[:,8],m.inv(z[:,7])@z[:,8],w)
    out[:,3]=out[:,8]@mix(m.inv(idle[:,8])@idle[:,3],m.inv(z[:,8])@z[:,3],w)
    out[:,9]=out[:,8]@(m.inv(z[:,8])@z[:,9])
    return out

@lru_cache(maxsize=18)
def contact(v,f):
    s=(ROOT/'Source/FPSGAME/Weapons/ASH12SupportContacts.inl').read_text('utf8')
    raw=s.split('// '+v+' '+f+'\n')[1].split('        },')[0]
    floats=lambda x:np.array([float(i.strip().rstrip('f')) for i in x.split(',')])
    a,b,c,d=[floats(t) for t in re.findall(r'FVector\((.*?)\)',raw)[:4]]
    r0,r1=[R.from_quat(floats(t)).as_matrix() for t in re.findall(r'FQuat\((.*?)\)',raw)[:21:20]]
    return a,b,c,d,r0,r1
def hand(v,f,z,time,old=False,alpha=1.):
    pos=m.inv(z[:,8])@z[:,3]
    p=pos[:,:3,3];origin=contact(v,'base')[0]
    _,slide,held,opened,q0,q1=contact(v,f)
    dist=m.norm(p-origin)
    if not old:dist=30.*m.smooth(0.,.38,1.08*time)*alpha
    u=m.smooth(.48,6.2,dist);s=m.smooth(5.,16.,dist)
    h=m.smooth(5.,10.,p[:,2]-origin[2]);free=np.maximum(m.smooth(13.,29.,dist),h*m.smooth(10.,16.,dist))
    before=held+(opened-held)*u[:,None]+slide*s[:,None]
    before[:,1]-=3.*m.smooth(.78 if f=='vertical' else .42,1.,s)
    after=p.copy()
    after[:,0]+=np.maximum(0.,(21. if f=='canted' else 18.)-p[:,0])*(1.-m.smooth(24.,30.,dist))
    xyz=before+(after-before)*free[:,None]
    if not old:
        free=m.smooth(10.,30.,dist)
        t=1.08*time
        rec=m.smooth(.255,.51,t)*m.smooth(.56,1.,alpha)
        step=m.smooth(.132,.445,t)
        mid=np.column_stack([-(15.+6.*step),-(42.-12.*step),-(26.+2.*step)])
        path=mid+rec[:,None]*(z[:,3,:3,3]-mid)
        target=m.mv(m.inv(z[:,8])[:,:3,:3],path-z[:,8,:3,3])
        xyz=before+(target-before)*m.smooth(7. if f=='base' else 11.,22. if f=='base' else 24.,dist)[:,None]
    palm=m.turn(q0,q1,u)
    return z[:,8]@m.mat(m.turn(palm,pos[:,:3,:3],free),xyz)
def maxima(v,z,t,N,old=False,alpha=1.):
    def step(x):return np.diff(x.reshape(-1,N,3),axis=1)
    def rot(x):return np.degrees(R.from_matrix(x[1:]@x[:-1].transpose(0,2,1)).magnitude())[np.arange(1,len(x))%N!=0]
    def mag(x):return round(float(np.max(x)),5)
    def point(x):return mag(m.norm(step(x)))
    def deg(x):return mag(rot(x[:,:3,:3]))
    rel=m.inv(z[:,7])@z[:,8]
    pl=(m.inv(get(v,'idle',np.zeros(1))[2][0,7])@get(v,'idle',np.zeros(1))[2][0,8])
    out=dict(weapon_cm=point(z[:,8,:3,3]),rotation_deg=deg(z[:,8]),right_hand_cm=point(z[:,7,:3,3]),
        muzzle_cm=point(z[:,9,:3,3]),right_grip_drift_mm=mag(m.norm(rel[:,:3,3]-pl[:3,3])*10.),
        grip_angle_deg=mag(np.degrees(R.from_matrix(rel[:,:3,:3]@pl[:3,:3].T).magnitude())),
        weapon_step_change_cm=mag(m.norm(np.diff(step(z[:,8,:3,3]),axis=1))))
    for f in families:
        h=hand(v,f,z,t,old,alpha)
        out[f]=dict(left_cm=point(h[:,:3,3]),left_deg=deg(h),step_change_cm=mag(m.norm(np.diff(step(h[:,:3,3]),axis=1))))
    return out
def run(v):
    result={}
    # A full stride cycle at 24 start phases, low/medium/full stride weight.
    for old in (True,False):
        span=.3 if old else .6
        times=np.arange(round(fps*span)+1)/fps
        t,s,p=[x.ravel() for x in np.meshgrid([.36,.67,1.],np.arange(24)/48.,times,indexing='ij')][::-1]
        z=simulate(v,t,p,s,old)
        name='previous' if old else 'revised'
        result[name]=maxima(v,z,t,len(times),old)
        j=result[name];print(v,name,j['weapon_cm'],j['rotation_deg'],j['muzzle_cm'],j['right_grip_drift_mm'],max(j[f]['left_cm'] for f in families),max(j[f]['left_deg'] for f in families),flush=True)
    n=21
    phase,at,time=[x.ravel() for x in np.meshgrid(np.arange(8)/16.,[.05,.12,.18,.24,.28,.32,.425,.48,.54,.595],np.linspace(0.,1.,n),indexing='ij')]
    start=simulate(v,at,1.,phase,False);a=1.-m.smooth(0.,1.,time)
    z=cancel(v,start,a)
    result['interrupted_20_steps']=maxima(v,z,at,n,False,a)
    return result
if __name__=='__main__':
    result={v:run(v) for v in variants}
    (root/(tag+'_metrics.json')).write_text(json.dumps(dict(sample_hz=fps,source=tag,variants=result),indent=2),'utf8')
