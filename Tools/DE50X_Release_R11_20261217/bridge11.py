"""Bridge the source insert to its own return pose without the overhand excursion."""
from thumb11 import *
from scipy.interpolate import PchipInterpolator
arms=[np.array([j for j,s in enumerate(bones) if s.endswith('_'+k)]) for k in 'lr']
def arc(a,b,t):
    # Vectorized quaternion interpolation of world or reference-local transforms.
    return mat(turn(a[:,:3,:3],b[:,:3,:3],t),a[:,:3,3]*(1.-t)+b[:,:3,3]*t)
def mix(a,b,t):
    return mat(blend_rot(a[:3,:3],b[:3,:3],t),a[:3,3]*(1.-t)+b[:3,3]*t)
def interpMat(d,t):
    j=int(t)
    return arc(d[j],d[j+1],t-j)
def interpV(d,t):
    j=int(t)
    return d[j]+(t-j)*(d[j+1]-d[j])
def swing_arm(Q,s):
    upper,elbow,hand=[index[k+'_'+s] for k in ['upperarm','lowerarm','hand']]
    for a,b,kind in [(upper,elbow,'upperarm'),(elbow,hand,'lowerarm')]:
        direction=Q[b,:3,3]-Q[a,:3,3]
        rot=swing(Q[a,:3,1],direction)
        Q[a,:3,:3]=rot@Q[a,:3,:3]
        for num in ('01','02'):
            j=index[kind+'_twist_'+num+'_'+s]
            Q[j,:3,:3]=swing(Q[j,:3,1],direction)@Q[j,:3,:3]
            fraction=norm(bind[j,:3,3]-bind[a,:3,3])/norm(bind[b,:3,3]-bind[a,:3,3])
            Q[j,:3,3]=Q[a,:3,3]+direction*fraction
def rebuild(P,Q,T,p0,q0,p1,q1,amt,isright):
    # Resolve each skin vertex in its actual weighted attachment frames.
    choose=groups[int(isright)]
    for j,ids,w in choose:
        d0=Q[j]@inv(q0[j]);d1=Q[j]@inv(q1[j])
        x=xform(p0[ids],d0);y=xform(p1[ids],d1)
        P[ids]+=(x+(y-x)*amt)*w
groups=[[(j,np.flatnonzero(wts[:,j]>0),wts[wts[:,j]>0,j,None]) for j in arm if np.any(wts[:,j])] for arm in arms]
def curve(keys):return PchipInterpolator(*np.array(keys).T)
def bridge():
    base=np.load(w9/'empty.npz')
    P=base['p'];B=base['bones'];M=base['m']
    p=P.copy();b=B.copy();m=M.copy()
    v=np.load(root11/'lever.npz')
    h=inv(M[:,0]);l=h[:,None]@B;obj=h[:,None]@M
    # Full motion in 180 Hz sample space, including the original release of the discarded prop.
    reverse=curve([(0,0),(190,190),(200,200),(206,203),(213,204),(408,204)])
    left_from=curve([(0,0),(200,200),(211,207),(223,208),(408,208)])
    to_grip=curve([(0,311),(214,311),(242,313),(259,317),(280,325.5),(298,332),(326,336),(350,350),(409,409)])
    # Preserve the slide's own travel curve, trim out the extra rearward pull.
    progress=np.clip((obj[274:289,1,1,3]-obj[268,1,1,3])/-obj[268,1,1,3],0.,1.)
    slide=curve([(0,0),(206,0),(209,.036),(212,float(progress[4])),(215,float(progress[8])),(217,float(progress[11])),(219,1),(409,1)])
    pivot=np.array([0.,35.5,-11.6])
    for i in range(201,350):
        t0=float(reverse(i));t1=float(to_grip(i));tl=float(left_from(i))
        g=smooth(202.,307.,i);armg=smooth(200.,285.,i);leftg=smooth(205.,252.,i)
        dst=interpMat(M,t1);src=interpMat(M,t0)
        gun=mix(src[0],dst[0],g)
        # Rotate about the grip. The hand and side controls follow the same anchor.
        rock=np.exp(-((i-213)/5.3)**2)*.38-np.exp(-((i-220)/7.1)**2)*.14
        gun[:3,:3]=gun[:3,:3]@Rotation.from_euler('x',np.deg2rad(rock*1.5)).as_matrix()
        gun[:3,3]=((src[0]@np.r_[pivot,1])*(1-g)+(dst[0]@np.r_[pivot,1])*g)[:3]-gun[:3,:3]@pivot+[.22*rock,rock,-.3*rock]
        m[i,0]=gun
        m[i,5]=mix(src[5],dst[5],g)
        # The installed magazine stays attached. Inactive slot remains below the view.
        m[i,2]=gun@mix(obj[200,2],obj[332,2],g)
        m[i,3]=gun@obj[i,3]
        m[i,4]=M[i,4]
        closure=float(slide(i))
        m[i,1]=gun@mix(obj[200,1],obj[290,1],closure)
        left0=interpMat(B,tl);right0=interpMat(B,t0);end=interpMat(B,t1)
        from_l=interpMat(l,tl);from_r=interpMat(l,t0);to=interpMat(l,t1)
        new=b[i]
        new[:]=arc(right0,end,armg)
        rightids=arms[1]
        for j in rightids:
            if not bones[j].startswith(('lowerarm','upperarm','clavicle')):
                new[j]=gun@mix(from_r[j],to[j],g)
        j=index['hand_l']
        a=from_l[j];c=to[j]
        wrist=mix(a,c,leftg)
        lift=4*leftg*(1.-leftg)
        wrist[:3,3]+=np.array([-3.4,1.35,-1.15])*lift
        new[arms[0]]=arc(left0[arms[0]],end[arms[0]],leftg)
        where=gun@wrist
        rel=arc(inv(a)@from_l,inv(c)@to,leftg)
        for k in arms[0]:
            if not bones[k].startswith(('lowerarm','upperarm','clavicle')):
                new[k]=where@rel[k]
        # Elbow pole correction for the bridged wrist. Preserve the endpoint distances.
        for s,first,w in [('l',left0,leftg),('r',right0,armg)]:
            j=index['hand_'+s];elbow=index['lowerarm_'+s]
            length=norm(first[j,:3,3]-first[elbow,:3,3])*(1-w)+norm(end[j,:3,3]-end[elbow,:3,3])*w
            new[elbow,:3,3]=new[j,:3,3]+length*unit(new[elbow,:3,3]-new[j,:3,3])
            swing_arm(new,s)
        pp=np.zeros_like(p[i]);last=interpV(P,t1)
        rebuild(pp,new,i,interpV(P,tl),left0,last,end,leftg,False)
        rebuild(pp,new,i,interpV(P,t0),right0,last,end,g,True)
        # Follow the tail of the captured pose exactly once the two hands are settled.
        aout=0.
        p[i]=pp+(P[i]-pp)*aout
        b[i]=arc(new,B[i],aout)
        m[i]=arc(m[i],M[i],aout)
    for i in range(136,252):
        thumb(p[i],b[i],m[i],i,v['track'][i],(-.015,.012,.11))
    np.savez(root11/'bridge.npz',p=p,bones=b,m=m,contact=base['contact'])
    print('bridge',len(p),np.round(progress,2),flush=True)
if __name__=='__main__':bridge()
