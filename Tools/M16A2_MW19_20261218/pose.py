"""Retarget approved M4A1 game tracks to the three M16 assemblies. No gameplay writes."""
from core import *
from functools import lru_cache
lib=c.LIB['library']
titles={i['name']:i['title'] for i in lib}
titles.update(reload_ext='扩容弹匣换弹',reload_empty_ext='扩容弹匣空仓换弹',burst='三连发',burst_ads='瞄准三连发')
keys=list(titles)
def mix(x,y,u):
    u=np.asarray(u)
    return mat(turn(x[...,:3,:3],y[...,:3,:3],u),x[...,:3,3]*(1-u[...,None])+y[...,:3,3]*u[...,None])
def sample(track,frame):
    f=np.clip(frame,0,len(track)-1);a=np.floor(f).astype(int);b=np.minimum(a+1,len(track)-1)
    u=f-a
    if track.ndim==3:return mix(track[a],track[b],u)
    return mix(track[a].reshape(-1,4,4),track[b].reshape(-1,4,4),np.repeat(u,track.shape[1])).reshape(len(u),-1,4,4)
def events(v,k):
    if k.startswith('burst'):
        return [0.,.40] if v=='AO' else [0.,.080,.160,.340,.420,.500]
    return [0.] if k.startswith('fire') else []
def recoil(h,b,a,times,t):
    # Repeat the actual M4 single-shot residual with overlapping damped tails.
    # Bolt, sear and trigger always cycle from the most recent real shot.
    pos=np.zeros((len(t),3));rv=pos.copy();cam=pos.copy(); ct=pos.copy()
    ids=np.searchsorted(times,t+1e-8,side='right')-1
    fr=(t-np.array(times)[ids])*60.
    refbody=b[0];rc=a[0,7]
    for ts in times:
        d=t-ts;z=np.maximum(0.,d*60.)
        impulse=sample(b,z);camera=sample(a[:,7],z)
        q=(1.-smooth(.052,.225,d))[:,None]
        pos+=(impulse[:,:3,3]-refbody[:3,3])*q
        rv+=Rot.from_matrix(impulse[:,:3,:3]@refbody[:3,:3].T).as_rotvec()*q
        cam+=Rot.from_matrix(camera[:,:3,:3]@rc[:3,:3].T).as_rotvec()*q
        ct+=(camera[:,:3,3]-rc[:3,3])*q
    B=mat(Rot.from_rotvec(rv).as_matrix()@refbody[:3,:3],refbody[:3,3]+pos)
    A=B[:,None]@sample(inv(b)[:,None]@a,fr*1.09)
    A[:,7]=mat(Rot.from_rotvec(cam).as_matrix()@rc[:3,:3],ct+rc[:3,3])
    hands=sample(h,fr)
    delta=B@inv(sample(b,fr))
    hands=delta[:,None]@hands
    return hands,B,A
def rings(body,t):
    # Project Z rotation into the display convention, including the UE/Blender handedness change.
    ph=t*.50
    mount=mat(p=[.004,17.2,9.35])
    res=[]
    for x,y,z in [(-28.+180*ph,-58.,14+360*ph),(16.,74-180*ph,22-180*ph),(8.,4.+180*ph,180*ph)]:
        angles=np.column_stack(np.broadcast_arrays(x,-y,-z))
        res.append(body@mount@mat(Rot.from_euler('XYZ',angles,degrees=True).as_matrix()))
    return np.stack(res,axis=1)
def inside(d,n,cos):
    x=(d*n).sum(1);y=cos.clip(-.999,.999)
    return np.where((x<y)[:,None],n*y[:,None]+unit(d-x[:,None]*n)*np.sqrt(1.-y*y)[:,None],d)
def arm(h,side,cam):
    # Anchor the wrist, align twist bones, and keep the open shoulder edge below the view.
    ids=[m.bidx[n+'_'+side] for n in ['clavicle','upperarm','lowerarm','hand','lowerarm_twist_02','lowerarm_twist_01','upperarm_twist_01','upperarm_twist_02']]
    C,U,E,J,A,B,D,G2=ids
    ref=m.bind
    u0=ref[E,:3,3]-ref[U,:3,3];f0=ref[J,:3,3]-ref[E,:3,3]
    la,lb=norm(u0),norm(f0)
    H0=h[:,J,:3,3];motion=h[:,J,:3,:3]@ref[J,:3,:3].T
    f=mv(motion,unit(f0));sign=-1 if side=='l' else 1
    # Use donor elbow as pole with a small outward bias.
    guide=H0-np.array([19.*sign,14.,-36.]);guide[:,1]=np.maximum(guide[:,1],10.)
    guide=unit(guide)
    F1=unit(f+.46*(guide-f*(guide*f).sum(1)[:,None]))
    n=mv(cam[:,:3,:3],unit(np.array([0.,1.,-.81])))
    eye=cam[:,:3,3]
    F1=inside(F1,n,((n*(H0-eye)).sum(1)-la+14.)/lb)
    elbow=H0-F1*lb
    v=elbow-np.array([19.*sign,-6.,-24.]);v[:,1]=np.maximum(v[:,1],20.)
    v=unit(v)
    for j in range(2):
        dot=(v*F1).sum(1)[:,None]
        lateral=unit(v-dot*F1)
        co=dot.clip(-.63,.89)
        v=inside(F1*co+lateral*np.sqrt(1.-co*co),n,((n*(elbow-eye)).sum(1)+12.8)/la)
    shoulder=elbow-la*v
    align=between(f,F1)@motion
    base=mv(align,unit(np.cross(u0,f0)))
    angle=.54*(F1*np.cross(unit(np.cross(v,F1)),base)).sum(1)
    def roll(a):return Rot.from_rotvec(F1*a[:,None]).as_matrix()
    lower=roll(-angle)@align
    upper=between(F1,v)@lower@between(unit(u0)[None,:],unit(f0)[None,:])[0]
    for j in [C,U,D,G2]:
        h[:,j]=mat(upper@ref[j,:3,:3],shoulder+mv(upper,ref[j,:3,3]-ref[U,:3,3]))
    for j,q in [(E,lower),(A,roll(-.5*angle)@align),(B,align)]:
        h[:,j]=mat(q@ref[j,:3,:3],elbow+mv(q,ref[j,:3,3]-ref[E,:3,3]))
def released(k,i):
    ramps={'reload':(0,11,76,89),'reload_empty':(0,11,97,112),'reload_drum':(5,21,159,179),
           'reload_empty_drum':(4,20,217,237),'super_sprint_in':(1,22,999,1000),
           'super_sprint_out':(-2,-1,20,39),'super_sprint_loop':(-2,-1,999,1000),
           'inspect':(3,17,245,265),'melee_hit_01':(0,10,46,60),'melee_miss_01':(0,10,46,60),
           'draw':(-2,-1,5,24)}
    if k not in ramps:return i*0.
    a,b,d,e=ramps[k]
    return np.minimum(np.clip((i-a)/(b-a),0.,1.),np.clip((e-i)/(e-d),0.,1.))
def opened(v,f):
    p=fitpose(v,f)
    z=p.copy()
    rec=read(W/'Fits'/f'{v}_{f}_exit.json')
    z[[H]+FI]=np.array(rec['torso'])
    return p,z
def seat(h,b,v,f,k,i,t,cam,mag):
    p,op=opened(v,f)
    z=inv(b)[:,None]@h
    u=released(k,i)
    un=smooth(0.,.34,u);sl=smooth(.30,.72,u);fr=smooth(.57,1.,u)
    free=z[:,H].copy()
    if k.startswith('melee'):
        free[:,0,3]=np.minimum(-19.8,free[:,0,3]);free[:,2,3]+=3.2
    if k=='inspect':
        free[:,0,3]-=4.15*m.win(i,134,151,247,266)
        free[:,1,3]-=3.15*m.win(i,132,149,247,266)
    if k=='draw':
        free[:,0,3]-=6.5*(1.-smooth(15.,25.,i))
    if k.startswith('reload'):
        drum='drum' in k
        roll=(m.win(i,56,78,135,158) if not 'empty' in k else m.win(i,61,81,147,166)) if drum else (m.win(i,18,36,68,80) if 'empty' in k else m.win(i,25,38,76,86))
        delta=np.array([0.,1.62,.77] if drum else [0.,1.33,-.16 if mag!='ext' else -3.35])
        free[:,:3,3]+=roll[:,None]*delta
        if 'empty' in k:
            w=m.win(i,78,87,97,107) if not drum else m.win(i,186,197,216,228)
            free[:,:3,3]+=w[:,None]*np.array([-1.9,-2.5,1.8])
    if k=='draw_first':
        # Keep a solid support throughout the charging handle pull.
        z[:,:,:3,3][:,RIGHT]+=(1.-smooth(40.,58.,i))[:,None,None]*np.array([0.,-.6,3.12])
        h[:,RIGHT]=b[:,None]@z[:,RIGHT]
    if k in ('super_sprint_in','super_sprint_out','inspect','draw','holster') or k.startswith('reload'):
        fly=smooth(.53,.80,u)*(1.-smooth(.74,1.,u))
        free[:,0,3]-=np.maximum(0.,(20. if f=='canted' else 16.)+free[:,0,3])*fly
    mid=mix(p[H],op[H],un)
    side=np.array([-10.2,-.75,-3.8] if f=='base' else [-8.7,.8,-1.4] if f=='vertical' else [-7.8,-.15,.5] if f=='angled' else [-8.6,0.,-1.8])
    rec=W/'Fits'/f'{v}_{f}_exit.json'
    if rec.exists():
        sy,sz=read(rec)['slope']
        side=(11.8 if f=='base' else 9.4 if f=='vertical' else 8.3)*np.array([-1.,sy,sz])
    if v=='AO' and f=='base':
        mid[:,2,3]-=4.0*smooth(.29,.48,u)
        sl=smooth(.45,.73,u)
        side=[-11.8,0.,-1.65]
    mid[:,:3,3]+=sl[:,None]*side
    h[:,H]=b@mix(mid,free,fr)
    for j in FI:
        parent=m.bind_parents[j]
        a=inv(p[parent])@p[j];o=inv(op[parent])@op[j]
        local=inv(z[:,parent])@z[:,j]
        h[:,j]=h[:,parent]@mix(mix(a,o,un),local,fr)
    if k in ('reload_empty','reload_empty_drum','inspect','melee_hit_01','melee_miss_01','draw'):
        # Roll the palm off the port side of the higher receiver. Balance
        # regrasp clearance against late motion of the incoming magazine.
        if k.startswith('reload_empty'):
            phase=m.win(i,78,88,100,107) if mag!='drum' else m.win(i,187,204,219,230)
            h[:,[H]+FI]=mat(p=-2.35*phase[:,None]*b[:,:3,0])[:,None]@h[:,[H]+FI]
    arm(h,'l',cam)
    if k=='draw_first':arm(h,'r',cam)
    return h
def make(v,f,key):
    k=key.removesuffix('_ext').replace('burst','fire')
    mag='drum' if k.endswith('_drum') else 'ext' if key.endswith('_ext') else 'std'
    h,b,_=source(k)
    z=np.load(M/'Animation/Poses'/(k+'.npz'))
    a=z['actors'].astype('d');t=z['t'].astype('d');vis=z['vis_mag'].copy()
    iw=z['index_weight'] if 'index_weight' in z.files else np.zeros(len(t))
    if key.startswith('burst'):
        t=np.arange(85)/60.
        h,b,a=recoil(h,b,a,events(v,key),t)
        vis=np.tile(vis[0],(len(t),1));iw=np.zeros(len(t))
    h=h.copy();b=b.copy()
    i=np.arange(len(t),dtype=float)
    rel=inv(b)[:,None]@a
    for j,name in enumerate(['WPN_root','WPN_bolt','WPN_ChargingHandle','WPN_BoltCatch','WPN_Trigger','WPN_SOCKET_Magazine','WPN_SOCKET_Magazine']):
        if not j:continue
        old=c.MSCALE*m.M4_PIVOTS[name]
        new=piv[name].copy()
        if j in [5,6]:new=old+np.array([0.,1.62,.77] if mag=='drum' else [0.,1.33,-.16])
        rot=rel[:,j,:3,:3]
        rel[:,j,:3,3]+=new-old-mv(rot,new-old)
    # Match factory carry handle height and eye relief. Move the rig, not the camera.
    align=np.clip((b[:,2,2]*0.+22.9-b[:,1,3])/14.25,0.,1.) if k in ['ads_in','ads_out'] else np.ones(len(t)) if k in ['aim_idle','fire_ads'] else np.zeros(len(t))
    delta=np.column_stack((.035*align,1.5+2.9*align,-2.95-.44*align))
    h[:,:,:3,3]+=delta[:,None];b[:,:3,3]+=delta
    a[:,:7]=b[:,None]@rel[:,:7]
    h=seat(h,b,v,f,k,i,t,a[:,7],mag)
    if key.endswith('_ext'):
        n=1+round((len(t)-1)*1.25)
        tick=np.linspace(0.,len(t)-1,n)
        h=sample(h,tick);a=sample(a,tick);vis=vis[np.rint(tick).astype(int)]
        iw=np.interp(tick,np.arange(len(t)),iw);t=np.arange(n)/60.;b=a[:,0]
    a=np.concatenate([a,rings(b,t)],axis=1)
    return dict(bones=h.astype('f'),actors=a.astype('f'),vis_mag=vis,index_weight=iw.astype('f'),t=t)
def store(v,f,k):
    dest=W/'Clips'/v/f;dest.mkdir(exist_ok=True,parents=True)
    d=make(v,f,k)
    np.savez(dest/(k+'.npz'),**d)
if __name__=='__main__':
    for v in variants:
        for f in families:
            for k in (sys.argv[1:] or keys):store(v,f,k)
            print('Baked',v,f,flush=True)
