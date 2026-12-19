"""V9 index. Recover the open-hand section at each distance from the MCP.
All dimensions are in cm. Frame X is dorsal, Y distal, Z toward the thumb."""
from library import *
raw_joints=origins[chain]
axes=-orient[chain,:,0]
L=norm(np.diff(raw_joints,axis=0))
def sweep(s,d,z,l=L):
    # A parabolic fillet around each hinge keeps neighbouring sections disjoint.
    p=s[:,None]*d[0]; tangent=np.tile(d[0],(len(s),1))
    for joint,span,delta in zip(l.cumsum(),[.69,.53],np.diff(d,axis=0)):
        y=s-joint;a=np.clip((y+span)/(2*span),0,1)
        p+=(span*a*a+np.maximum(y-span,0))[:,None]*delta
        tangent+=a[:,None]*delta
    y=unit(tangent);x=unit(np.cross(y,z))
    return p,x,np.cross(x,y)
orig=P0[zone]-raw_joints[0]
s=orig@axes[0]
for it in range(8):
    base,dx,dz=sweep(s,axes,orient[46,:,2])
    s+=((orig-base)*np.cross(dz,dx)).sum(1)
xd=((orig-base)*dx).sum(1)
zd=((orig-base)*dz).sum(1)
def blend3(a,b,u):return a+(b-a)*np.asarray(u)[...,None]
def skin_matrix(b):
    return (wts[zone]@(b@inv(bind))[:,:3].reshape(-1,12)).reshape(-1,3,4)
def skin(j,p):return mv(j[:,:,:3],p)+j[:,:,3]
def unskin(j,p):return np.linalg.solve(j[:,:,:3],p[...,None])[:,:,0]
def frames(d,z):
    x=unit(np.cross(d,z));return np.stack([x,d,np.cross(x,d)],-1)
def surface(p,ori,d,z,l,tip,style=0):
    t=s+(l[0]-L[0])*np.clip(s/L[0],0,1)+(l[1]-L[1])*np.clip((s-L[0])/L[1],0,1)+(tip-(s.max()-sum(L)))*np.maximum(s-sum(L),0)/(s.max()-sum(L))
    center,x,u=sweep(t,d,z,l)
    gain=smooth(.65,2.85,s)*smooth(.08,.97,weight[zone])
    if style==1:return blend3(p,ori+center+x*xd[:,None]+u*zd[:,None],gain)
    def bump(a,r):return np.exp(-((s-a)/r)**2)
    # Keep the knuckles and pulp relatively full, with a progressive distal taper.
    width=1.02+.036*bump(4,.58)-.060*smooth(4.5,8.6,s)+.016*bump(6.67,.41)
    depth=1.03+.038*bump(4.06,.5)-.046*smooth(4.6,8.3,s)
    xadj=xd*depth+.035*bump(4.02,.48)*smooth(0,.8,xd)
    zadj=zd*width
    return blend3(p,ori+center+x*xadj[:,None]+u*zadj[:,None],gain)
def dirs(heading,axis,pip,dip):
    d=unit(np.array(heading,dtype='d'))
    a=unit(np.cross(np.cross(d,axis),d))
    return Rotation.from_rotvec(np.radians([0,pip,pip+dip])[:,None]*a).apply(d),a
def pose9(a,variant=0):
    g=a['actors'][:,0].astype('d');m=inv(g)[:,None]@a['bones'][:,chain]
    ticks=np.arange(len(g))+(20 if len(g)==681 else 0)
    u=smooth(75,94,ticks)*(1-smooth(200,222,ticks))
    d,z=dirs(*[([.015,1,.246],[.08,0,1],14,5),([.015,1,.246],[.08,0,1],14,5),([-.013,1,.215],[.24,0,1],11,5)][variant])
    target=frames(d,z)
    lengths=L.copy()
    tr=m.copy()
    for j in range(3):
        tr[:,j,:3,:3]=turn(m[:,j,:3,:3],target[j],u)
        if j:
            length=(1-u)*norm(m[:,j,:3,3]-m[:,j-1,:3,3])+u*lengths[j-1]
            tr[:,j,:3,3]=tr[:,j-1,:3,3]+tr[:,j-1,:3,1]*length[:,None]
    b=a['bones'].copy()
    b[np.ix_(u>0,chain)]=(g[:,None]@tr)[u>0]
    i=156 if len(g)==555 else 124
    j=skin_matrix(b[i].astype('d'));old=skin(j,ref[zone])
    local=xform(old,inv(g[i]))
    fixed=surface(local,tr[i,0,:3,3],d,z,lengths,2.36)
    key=unskin(j,xform(fixed,g[i])-old)
    return b,u,key
def pose50(a,i,variant=0):
    g=a['actors'][i,0];tr=inv(g)@a['bones'][i,chain]
    u=smooth(122,160,i)*(1-smooth(701,738,i))
    d=tr[:,:3,1];z=unit(tr[:,:3,2].mean(0))
    l=norm(np.diff(tr[:,:3,3],axis=0))
    old=xform(a['p'][i,zone],inv(g))
    z=unit(np.array([-.08,-.35,.94]))
    fixed=surface(old,tr[0,:3,3],d,z,l+[.17,.14],2.58)
    gain=smooth(.4,2.9,s)*smooth(.08,.97,weight[zone])
    fixed+=gain[:,None]*(np.array([.03,.29,.17])+smooth(2.,9.,s)[:,None]*[-.428,-.169,-.077])
    fixed=blend3(old,fixed,[.72,.65,.5][variant])
    return blend3(a['p'][i,zone],xform(fixed,g),u)
