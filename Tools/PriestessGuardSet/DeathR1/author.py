"""60 Hz Jason guard fatal falls. Work in the native rig's component frame (+Y forward, cm)."""
from rig import *
from scipy.signal import savgol_filter
from scipy.interpolate import PchipInterpolator
from scipy.spatial import ConvexHull
from functools import lru_cache

N=145
T=np.arange(N,dtype=float)
KD=loadanim('Knockdown')
original=tracks(KD)
ref=fk(original)
@lru_cache(None)
def curve(pts):
    return PchipInterpolator([p[0] for p in pts],[p[1] for p in pts])
def path(t,*pts):
    return float(curve(pts)(np.clip(t,pts[0][0],pts[-1][0])))
def smooth(t,a,b):
    u=np.clip((t-a)/(b-a),0.,1.)
    return u*u*(3-2*u)
def blend(A,B,k):
    if k<=0:return A
    if k>=1:return B
    return Rotation.from_rotvec(Rotation.from_matrix(B@A.T).as_rotvec()*k).as_matrix()@A
def axisrot(v,angle):
    return Rotation.from_rotvec(unit(v)*np.radians(angle)).as_matrix()
def frame(a,b):
    m=unit(a);n=unit(np.cross(m,b))
    return np.array([m,np.cross(n,m),n]).T
def worldrot(L,W,name,Q):
    j=idb[name]
    L[j,:3,:3]=W[parents[j],:3,:3].T@Q
    W[j,:3,:3]=Q
def worldrotpair(L,W,upper,lower,point,elbow,child):
    # Rotate the existing limb into a bent anatomical two-link solution,
    # preserving bone lengths and the plane of elbow or knee flexion.
    s=loc(W,upper).copy();a=loc(W,lower).copy();b=loc(W,child).copy()
    A=np.linalg.norm(a-s);B=np.linalg.norm(b-a)
    direction=unit(point-s);d=np.clip(np.linalg.norm(point-s),abs(A-B)+.08,A+B-.16)
    along=(d*d+A*A-B*B)/(2*d)
    pole=elbow-s;pole=unit(pole-np.dot(pole,direction)*direction)
    mid=s+direction*along+pole*np.sqrt(max(0,A*A-along*along))
    wrist=s+direction*d
    q=orient(a-s,mid-s)
    worldrot(L,W,upper,q@W[idb[upper],:3,:3])
    worldrot(L,W,lower,orient(q@(b-a),wrist-mid)@q@W[idb[lower],:3,:3])
    W[idb[lower],:3,3]=mid;W[idb[child],:3,3]=wrist
def destarm(W,side):
    sign=1 if side=='l' else -1
    nameside=lambda n:n+'_'+side
    # Arm at ease. Palms upward with asymmetrical wrist rotation; the fingers
    # remain partly flexed. The elbows are intentionally not locked straight.
    (az,el,fore,fel,wrist,roll)=((40,-19,22,-9,20,-21) if sign>0 else (32,-19.5,14,-9.5,12,28))
    def vector(angle,elevation):
        u,v=np.radians([angle,elevation])
        return np.array([sign*np.cos(u)*np.cos(v),np.sin(u)*np.cos(v),np.sin(v)])
    arm=vector(az,el);forearm=vector(fore,fel)
    u=nameside('upperarm');l=nameside('lowerarm');h=nameside('hand')
    def orient_arm(n,v0,v1):
        supine=euler(90,0,0)@bind[idb[n],:3,:3]
        return orient(euler(90)@v0,v1)@supine
    A=orient_arm(u,loc(bind,l)-loc(bind,u),arm)
    B=orient_arm(l,loc(bind,h)-loc(bind,l),forearm)
    palm=loc(bind,nameside('middle_01'))-loc(bind,h)
    thumb=loc(bind,nameside('index_01'))-loc(bind,nameside('pinky_01'))
    forward=vector(wrist,-5)
    end=axisrot(forward,roll)@frame(forward,[0.,-1.,0.])@frame(palm,thumb).T@bind[idb[h],:3,:3]
    return A,B,end
def handoff(L,W,f,ground):
    # Support hand opens first. Both wrist keys are driven by the same shaft
    # while in contact. Release velocities are read from this very motion.
    if ground:
        t=f-72
        R=ref[100]
        shaft=halberd(R)
        pivot=transform(shaft,[0.,0.,62.])
        yaw=path(t,(0,0),(5,2),(15,39),(22,71),(26,85),(30,89))
        pitch=path(t,(0,0),(8,10),(19,6),(25,2),(31,-3))
        m=axisrot([0,0,1],yaw)@axisrot([0,-1,0],pitch)@shaft[:3,:3]
        pivot=pivot+np.array([path(t,(0,0),(5,-4),(12,-14),(21,-27),(26,-36),(30,-38)),
                              path(t,(0,0),(7,3),(16,8),(26,8),(33,6)),
                              path(t,(0,0),(9,10),(16,8),(26,-5),(30,-14))])
        bar=m4(m,pivot-m[:,2]*62.)
        wgt=smooth(t,0,5)
    else:
        t=f
        shaft=halberd(ref[round(min(28,f))])
        # The last loaded beat carries the butt slightly forward; the heavy
        # head starts pitching down before the right hand lets go.
        dx=path(t,(0,0),(8,.4),(15,1.4),(20,4.7),(24,6.5))
        dy=path(t,(0,0),(9,1),(16,6),(21,14.8),(24,19.))
        dz=path(t,(0,0),(10,1.8),(16,4),(21,4.5),(25,3.1))
        pivot=transform(shaft,[0,0,62])
        m=axisrot([0,0,1],path(t,(0,0),(9,-1),(16,3),(22,10),(25,13)))@axisrot([0,1,0],path(t,(0,0),(12,0),(17,3),(22,10),(24,12)))@shaft[:3,:3]
        bar=m4(m,pivot+np.array([dx,dy,dz])-m[:,2]*62)
        wgt=smooth(t,2,9)
    for side in 'lr':
        lf=side=='l';s=1 if lf else -1
        name=lambda n:n+'_'+side
        u,l,h=[name(b) for b in ('upperarm','lowerarm','hand')]
        stop=(2 if lf else 25) if ground else (14 if lf else 20)
        # Once the right hand has carried the shaft over the hip, it must not
        # snap back to the old two-handed pose when the weapon separates.
        weight=wgt if ground and not lf else wgt*(1-smooth(t,stop,stop+(12 if ground else 11)))
        old=W.copy()
        if weight>0:
            rel=np.linalg.inv(shaft)@old[idb[h]]
            if not lf:rel=np.linalg.inv(inHand)
            tgt=bar@rel
            elbow=loc(old,l)+np.array([s*6,0.,1.])
            worldrotpair(L,W,u,l,loc(old,h)*(1-weight)+weight*tgt[:3,3],elbow,h)
            worldrot(L,W,h,blend(old[idb[h],:3,:3],tgt[:3,:3],weight))
        arm,fore,palm=destarm(W,side)
        if ground:
            x=t-(0 if lf else 24)
            amt=smooth(x,0,31)
            forew=smooth(x,4,35)
            hw=smooth(x,5,38)
            rise=path(x,(0,0),(9,10),(23,4),(31,0),(35,2),(41,0))
        else:
            x=t-(14 if lf else 20)
            amt=smooth(x,0,45)
            forew=smooth(x,3,48)
            hw=smooth(x,5,51)
            rise=path(x,(0,0),(14,8),(25,10),(39,5),(47,0),(52,4),(61,0))
        # Stagger shoulder, elbow and wrist, holding a bent elbow while the
        # shoulder descends. Use world-space goals, local-space keys.
        for n,target,phase in ((u,arm,amt),(l,fore,forew),(h,palm,hw)):
            j=idb[n]
            if phase<=0:continue
            goal=axisrot([0,1,0],-s*rise)@target
            worldrot(L,W,n,blend(W[j,:3,:3],goal,phase))
        if not lf and not ground:
            # A small check of the wrist as the guide hand opens takes spin
            # off the shaft. Its run-out then stays clear of the sliding boots.
            brake=path(f,(0,0),(12,0),(15,3.2),(17,1.85),(20,-3.85),(22,-7.65),(25,-9),(35,0))
            worldrot(L,W,h,euler(z=brake)@W[idb[h],:3,:3])
        for nr,dig in enumerate(('index','middle','ring','pinky','thumb')):
            for k in range(1,4):
                j=idb[name(dig+'_%02d'%k)]
                lag=nr*.4+(3-k)*.42
                # Relax the grip outward from the distal joints. A small
                # flexion remains rather than an unnatural five-finger fan.
                open=smooth(t,stop-4+lag,stop+3+lag)
                relax=smooth(t,stop+15,stop+36)
                L[j,:3,:3]=blend(L[j,:3,:3],rest[j,:3,:3],open*(.98-(.15+.025*nr)*relax))
        for k in ('lowerarm_twist_01','lowerarm_twist_02','lowerarm_correctiveRoot','upperarm_correctiveRoot'):
            if name(k) in idb:
                j=idb[name(k)]
                L[j,:3,:3]=blend(L[j,:3,:3],rest[j,:3,:3],forew*.78)

def legs(L,W,f,ground):
    for side in 'lr':
        sign=1 if side=='l' else -1
        th,ca,ft=[x+'_'+side for x in ('thigh','calf','foot')]
        # Independent leg arcs. The heel of the nearer leg strikes and
        # skids first. Both knees retain a few degrees of flexion.
        t=f-(72 if ground else 41)-(8 if sign>0 else 0)
        a=smooth(t,0,43 if ground else 47)
        b=smooth(t,4,48 if ground else 53)
        c=smooth(t,7,52 if ground else 56)
        if t<=0:continue
        overshoot=path(t,(0,0),(29,-3),(44,2.6),(56,-.9),(68,0))
        yaw=sign*(-8.2 if sign>0 else -10.7)
        twist=sign*((13.5 if sign>0 else 18.)+overshoot)
        def boneRot(key,rz,pitch,tw,amt):
            q=euler(0,0,rz)@euler(0,tw,0)@euler(90+pitch)@bind[idb[key],:3,:3]
            j=idb[key]
            worldrot(L,W,key,blend(W[j,:3,:3],q,amt))
        boneRot(th,yaw,.4+.19*overshoot,twist*.72,a)
        boneRot(ca,yaw,-4.4+.41*overshoot,twist*.87,b)
        boneRot(ft,yaw-2*sign,4+overshoot*2.6,twist*1.35,c)

def smooth_rotations(L,tag):
    z=L.copy()
    for name in KD['tracks']:
        if not name.startswith(('clavicle','hand','lowerarm','upperarm','thigh','calf','foot','index','middle','ring','thumb','pinky')):continue
        i=idb[name]
        q=Rotation.from_matrix(L[:,i,:3,:3]).as_quat()
        for a in range(1,len(q)):
            if np.dot(q[a],q[a-1])<0:q[a]*=-1.
        width=7 if name.startswith(('hand','lowerarm','upperarm')) else 5
        out=savgol_filter(q,width,2,axis=0)
        out[0]=q[0];out[-1]=q[-1]
        z[:,i,:3,:3]=Q(out)
    return z

def leg_foot_support(seq,is_down,shape):
    verts,js,wt=meshdata(shape)
    # Support each articulated gauntlet and boot independently. Rotate about
    # the proximal joint instead of pulling the wrists or stretching the legs.
    groups=np.array([names[i] for i in js[np.arange(len(js)),wt.argmax(1)]])
    masks={}
    for side in 'lr':
        for part,region in [('arm','Gauntlets'),('leg','Boots')]:
            _,start,size=next(row for row in shape['regions']if row[0]==region)
            ids=np.arange(start,start+size)
            ids=ids[np.char.endswith(groups[ids],'_'+side)]
            masks[(part,side)]=ids
    for f in range(18,N):
        t=f-72 if is_down else f-40
        if is_down and t<0:continue
        L=seq[f];W=fk(L)
        for side in 'lr':
            for part in ('arm','leg'):
                ids=masks[part,side]
                A,B,C=[idb[x+'_'+side] for x in (('upperarm','lowerarm','hand') if part=='arm' else ('thigh','calf','foot'))]
                anchor=W[A,:3,3];v0=W[C,:3,3]-anchor
                # A selected pose may still be airborne. Correct penetration
                # first, then ease into the final supported position.
                q=skin(W,verts[ids],js[ids],wt[ids])
                idx=q[:,2].argmin()
                z=q[idx,2]
                target=.92 if part=='arm' else .21
                k=smooth(t,31,51) if part=='arm' else smooth(t-(7 if side=='l'else 0),33,49)
                delta=(target-z)*(k if z>target else 1.)
                if abs(delta)<.01:continue
                # Rotate all descendants around the shoulder / hip. The
                # chosen point gains delta while preserving link lengths.
                vec=q[idx]-anchor; horizontal=np.linalg.norm(vec[:2])
                if horizontal<9:continue
                axis=unit([vec[1],-vec[0],0])
                correction=np.arcsin(np.clip((vec[2]+delta)/np.linalg.norm(vec),-1.,1.))-np.arctan2(vec[2],horizontal)
                turn=Rotation.from_rotvec(axis*np.clip(correction,-.35,.35)).as_matrix()
                L[A,:3,:3]=W[parents[A],:3,:3].T@turn@W[A,:3,:3]
    return seq

def make(is_down=False):
    clip='DeathDown' if is_down else 'Death'
    result=original.copy()
    for i in range(N):
        if is_down:
            # Identical entry to an interrupted knockdown. Reach the held
            # supine pose without replaying the fall on a prone kill.
            f=path(i,(0,0,1),(51,51,1),(57,57,1.3),(67,82),(72,102),(144,144))
            lo=min(143,int(f));u=f-lo
            for j in range(len(names)):
                result[i,j,:3,:3]=blend(original[lo,j,:3,:3],original[lo+1,j,:3,:3],u)
            result[i,:,:3,3]=(1-u)*original[lo,:,:3,3]+u*original[lo+1,:,:3,3]
        L=result[i];W=fk(L)
        handoff(L,W,i,is_down)
        legs(L,W,i,is_down)
    result=smooth_rotations(result,clip)
    result=leg_foot_support(result,is_down,body)
    # During the short compression at the hips, accommodate the thickness
    # of the skirt and the boot edge. Spread millimetre-scale corrections
    # into adjacent frames rather than popping a heel on one sample.
    xyz,ids,wt=meshdata(shape)
    count=shape['regions'][-1][1]
    xyz,ids,wt=xyz[:count],ids[:count],wt[:count]
    gaps=[]
    for pose in fk(result):
        mats=(pose@ibind)[:,2,:]
        z=np.zeros(count)
        for j in range(wt.shape[1]):
            joint=mats[ids[:,j]]
            z+=(np.einsum('ij,ij->i',joint[:,:3],xyz)+joint[:,3])*wt[:,j]
        gaps.append(z.min())
    lift=np.max(np.maximum(0.,.11-np.asarray(gaps))[:,None]*np.exp(-((T[:,None]-T[None,:])/3.2)**2),axis=0)
    lift*=smooth(T,0,6)
    release=97 if is_down else 20
    # Keep both release velocity samples unchanged, not just the release key.
    lift*=smooth(abs(T-release),3,7)
    result[:,idb['pelvis'],2,3]+=lift
    return result

def dump(seq,tag,release):
    rows={}
    for name in KD['tracks']:
        i=idb[name]
        q=Rotation.from_matrix(seq[:,i,:3,:3]).as_quat()
        for f in range(1,N):
            if np.dot(q[f-1],q[f])<0:q[f]*=-1
        rows[name]=np.column_stack((seq[:,i,:3,3],q,np.ones((N,3)))).round(9).tolist()
    data=dict(name=tag,frames=144,loop=False,fps=60,root_motion=False,tracks=rows,events={'Release':release/60.,'Settled':2.38})
    (out/(tag+'.json.gz')).write_bytes(gzip.compress(json.dumps(data,separators=(',',':')).encode(),mtime=0))
    np.save(work/(tag+'.npy'),fk(seq))
if __name__=='__main__':
    out=source.parent/'DeathR1/Anim60'
    out.mkdir(exist_ok=True,parents=True)
    body=loadmesh(0)
    for key,flag,release in [('Death',False,20),('DeathDown',True,97)]:
        data=make(flag)
        dump(data,key,release)
        print(key,'baked',flush=True)
