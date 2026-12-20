from bake import *
def curve(points,t):return PchipInterpolator(*zip(*points))(t)
def arc(poses,x):
    a=np.floor(x).astype(int).clip(0,len(poses)-2);f=x-a
    p=poses[a]*(1-f[:,None,None,None])+poses[a+1]*f[:,None,None,None]
    for j in range(p.shape[1]):
        p[:,j,:3,:3]=Slerp(np.arange(len(poses)),R.from_matrix(poses[:,j,:3,:3]))(x).as_matrix()
    return p
def sample(k,poses,T,c):
    n=len(poses);count={'ChopTree':80,'SplitLog':80,'PickaxeMine':80,'ChiselStone':62,'SawLog':78}[k]
    u=np.linspace(0.,1.,count+1)
    hit={'ChopTree':.46,'SplitLog':.50,'PickaxeMine':.50,'ChiselStone':.45,'SawLog':.25}[k]
    if k=='SawLog':
        phase=u-.009*np.sin(4*np.pi*u)
    else:
        phase=curve([(0.,0.),(.17,.17),(hit-.108,hit-.12),(hit-.048,hit-.063),(hit,hit),(hit+.058,hit+.046),(.84,.84),(1.,1.)],u)
    x=np.clip(phase*(n-1),0,n-1)
    # Interpolate rotations in parent space. The upper arm IK below is evaluated
    # again at the new time, rather than time scaling solved wrist matrices.
    L=poses.copy();L[:,1:]=np.linalg.inv(poses[:,b.parents[1:]])@poses[:,1:]
    p=arc(L,x)
    for j in range(1,len(b.names)):p[:,j]=p[:,b.parents[j]]@p[:,j]
    out={}
    for name,tf in T.items():
        scale=np.linalg.norm(tf[0,:3,:3],axis=0)
        r=arc(tf[:,None],x)[:,0]
        r[:,:3,:3]=Slerp(np.arange(n),R.from_matrix(tf[:,:3,:3]/scale))(x).as_matrix()*scale
        r[:,:3,3]=PchipInterpolator(np.arange(n),tf[:,:3,3],axis=0)(x)
        out[name]=r
    return p,out,PchipInterpolator(np.arange(n),c,axis=0)(x)
def chisel(T):
    h=T['HammerSM']; ch=T['ChiselSM']
    times=np.arange(len(h))/(len(h)-1)
    contact=28./62.
    # Left hand sets the chisel, right hand swings across the working plane.
    # The centroid of the steel face is (6.30,0,21.50) in local cm.
    orig=ch.copy();ch[:]=orig[round(contact*62.)]
    ch[:,:3,3]+=(orig[:,:3,3]-ch[:,:3,3])*.15
    ang=curve([(0,16.),(.12,22.),(.28,42.),(.335,43.),(.385,33.),(.43,10.),(contact,0.),(.488,7.),(.54,11.),(.65,6.),(.80,9.),(1.,16.)],times)
    for i,u in enumerate(times):
        an=np.radians(ang[i])
        top=xf(vec([0.,0.,12.80]),ch[i])
        face=-ch[i,:3,2]
        shaft=unit(vec([.91,.41,.0])-face*vec([.91,.41,.0]).dot(face))
        lateral=unit(np.cross(shaft,face))
        base=np.stack([face,lateral,shaft],axis=1)
        new=R.from_rotvec(-an*lateral).as_matrix()@base
        pivot=top-base@vec([6.30,0.,21.50])
        recoil=np.sin(an)
        h[i,:3,:3]=new
        h[i,:3,3]=pivot+vec([-2.6,-4.0,4.5])*recoil +vec([-.5,0.,1.])*np.sin(an)**2
def solve_one(k):
    p,c=make_body(k);T=prop_anchors(k,p,c)
    if k!='CarryLog':p,T,c=sample(k,p,T,c)
    if k=='ChiselStone':chisel(T)
    apply(k,p,c,T)
    off=p[-1,0,:3,3]-p[0,0,:3,3]
    p[-1]=p[0];p[-1,:,:3,3]+=off
    for t in T.values():t[-1]=t[0];t[-1,:3,3]+=off
    np.savez('pose_'+k+'.npz',pose=p,**T)
    for side in ['l','r']:
        elbow=p[:,I['lowerarm_'+side],:3,3];wrist=p[:,I['hand_'+side],:3,3]
        shoulder=p[:,I['upperarm_'+side],:3,3]
        print(k,side,'max elbow excess cm',round(float(np.max(elbow[:,2]-shoulder[:,2])),1),'max frame jump elbow',round(float(np.max(np.linalg.norm(np.diff(elbow,axis=0),axis=1))),1),flush=True)
if __name__=='__main__':
 for k in sys.argv[1:] or ['ChiselStone','CarryLog','ChopTree','SplitLog','SawLog','PickaxeMine']:
    solve_one(k)
