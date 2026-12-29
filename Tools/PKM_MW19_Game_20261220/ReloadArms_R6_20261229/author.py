"""R6 PKM: bend the visible elbow, keep the planted palm and solve the box-side arc."""
from skin import *
from solve import between,carry,transpose,mix,ease
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import brentq
from solve import raw
keys=('reload','reload_empty')
c,u,a,b,e,d,k,h=[idx(n+'_l') for n in ('clavicle','upperarm','upperarm_twist_01','upperarm_twist_02',
                                        'lowerarm','lowerarm_twist_02','lowerarm_twist_01','hand')]
arm=[c,u,a,b,e,d,k,h]
def frame(x,y):
    z=unit(np.cross(x,y))
    return np.stack([unit(y),np.cross(z,unit(y)),z],axis=-1)
def pose(g,t):
    # Fit one steady hold in the receiver's moving frame; the two clips share
    # the contact section but empty skips the first belt lift (54 source frames).
    q=int(np.searchsorted(t,325))
    S,E,H=[g[:,i,:3,3] for i in (u,e,h)]
    U=E-S;V=H-E
    D=bind[e,:3,3]-bind[u,:3,3];W=bind[h,:3,3]-bind[e,:3,3]
    K=g[:,h,:3,:3]@np.linalg.inv(g[q,h,:3,:3])
    # Lift off the wall of the box without rolling the cuff under the palm.
    # Preserve both segment lengths and actual authored scale for every key.
    env=ease(194,220,t)*ease(418,401,t)
    env1=ease(195,222,t)*ease(418,403,t)
    path=PchipInterpolator([194,209,230,273,322,390,403,410,418,428,441,451,466,480,493,507],
                          [0.,4.0,7.6,8.45,8.6,8.6,8.6,9.,8.,7.,3.,1.,0.,0.,0.,0.],extrapolate=True)
    mag=np.clip(path(t.clip(194,507)),0.,10.)
    rotref=mix(np.tile(np.eye(3),(len(t),1,1)),K,env)
    side=np.stack((env,-mag,-5.1*env),axis=-1)
    forward=unit(V-carry(rotref,side))
    L1=np.linalg.norm(U,axis=-1,keepdims=True)
    L2=np.linalg.norm(V,axis=-1,keepdims=True)
    newE=H-forward*L2
    newU=unit(U-carry(rotref,np.asarray([5.,-2.2,-12.8]))*env1[:,None])
    newS=newE-newU*L1
    # Build rest-relative anatomical frames from the forearm axis and bend
    # normal. Keep helper quaternions on the same unwrapped branch as R5.
    hinge=frame(newU,forward)@frame(D,W).T
    upper=between(carry(hinge,D),newU)@hinge
    normal=unit(np.cross(newU,forward))
    adjU=between(U,newU)
    adjV=between(V,forward)
    outpose=g.copy()
    outpose[:,c,:3,3]+=newS-S
    # Mid-arm helpers are offset relative to the flexion plane; these are
    # fitted to the weighted vertices on the actual modular body mesh.
    for j,roll,off,shift in (
            (u,55.,(0,0),(0,0,0)),(a,55.,(0,0),(0,0,0)),
            (b,37.,(13.,-11.5),(-.86,-.54,.65)),
            (e,63.,(0,0),(0,0,0)),(d,122.,(-7.4,-.9),(.54,-.20,-1.5)),
            (k,180.,(0,0),(0,0,0))):
        high=j in (u,a,b)
        A=newU if high else forward
        axes=np.stack([A,normal,np.cross(A,normal)],axis=-1)
        basis=upper if high else hinge
        goal=R.from_rotvec(np.deg2rad(axes@[0.,*off])).as_matrix()@R.from_rotvec(np.deg2rad(roll)*A).as_matrix()@basis
        start=adjU if high else adjV
        original=start@g[:,j,:3,:3]@np.linalg.inv(bind[j,:3,:3])
        # Fixed wrist. Transport the original helper eccentricity into the
        # bend and then ease it into its fitted cross-section.
        oldoff=carry(start,g[:,j,:3,3]-E)-carry(original,bind[j,:3,3]-bind[e,:3,3])
        orient=mix(original,goal,env)
        outpose[:,j,:3,:3]=orient@bind[j,:3,:3]
        outpose[:,j,:3,3]=newE+carry(orient,bind[j,:3,3]-bind[e,:3,3])+oldoff*(1-env[:,None])+(axes@shift)*env[:,None]
    outpose[:,u,:3,3]=newS;outpose[:,e,:3,3]=newE
    outpose[t<=194]=g[t<=194];outpose[t>=466]=g[t>=466]
    return outpose
def bridge(x,i0,i1,via):
    # The old splice jumped from below the receiver to the lid in one frame.
    # Route the free hand round the outside of the box in weapon space. Palm
    # and both segment frames coincide with the authored keys at either end.
    js=np.arange(i0,i1+1); root=idx('WPN_root')
    inv=np.linalg.inv(x[js,root])
    src=inv[:,None]@x[js]
    result=src.copy()
    path=np.array([[i0,*list(src[0,h,:3,3]*100)],*via,[i1,*list(src[-1,h,:3,3]*100)]])
    wrist=PchipInterpolator(path[:,0],path[:,1:],axis=0)(js)*.01
    weight=ease(i0,i1,js)
    def interp(j):
        start,end=src[[0,-1],j,:3,:3]
        return mix(np.tile(start,(len(js),1,1)),np.tile(end,(len(js),1,1)),weight)
    for j in arm:result[:,j,:3,:3]=interp(j)
    result[:,h,:3,3]=wrist
    for parent,child in [(e,h),(u,e)]:
        offset=carry(transpose(src[:,parent,:3,:3]),src[:,child,:3,3]-src[:,parent,:3,3])
        result[:,parent,:3,3]=result[:,child,:3,3]-carry(result[:,parent,:3,:3],offset)
    for j,parent in [(a,u),(b,u),(d,e),(k,e),(c,u)]:
        p=carry(transpose(src[:,parent,:3,:3]),src[:,j,:3,3]-src[:,parent,:3,3])
        offset=p[:1]+weight[:,None]*(p[-1:]-p[:1])
        result[:,j,:3,3]=result[:,parent,:3,3]+carry(result[:,parent,:3,:3],offset)
    js=js[1:-1]
    for j in arm:x[js,j]=x[js,root]@result[1:-1,j]

def seat_clearance(g,empty):
    # Both the retiring and replacement box use WPN_root's local front
    # plane when seated. The hand stays fixed; move only the elbow arc and
    # compensate shoulder position before the runtime shoulder-rim pass.
    result=g.copy()
    root=idx('WPN_root')
    basis=g[:,root,:3,:3]/100.
    S,E,H=[g[:,j,:3,3] for j in (u,e,h)]
    loc=carry(transpose(basis),H-g[:,root,:3,3])
    reach=carry(transpose(basis),E-H)
    n=np.arange(len(g))
    # Do not affect the cover and belt manipulation with the off-hand raised.
    section=1.-ease(78,91,n)*ease((139 if empty else 193),(128 if empty else 178),n)
    grip=ease(4.,1.9,np.linalg.norm(loc-[5.6,30.8,.4],axis=1))*section
    floor=-3.8-1.05*np.clip((loc[:,0]-4.2)/2.55,0,1)
    y=reach[:,1]
    target=y+.5*(floor-y+np.sqrt((floor-y)**2+.18**2))*grip
    lateral=unit(reach[:,[0,2]])
    spread=np.maximum(0.,.74-lateral[:,0])
    lateral=unit(lateral+np.c_[1.35*spread,.60*spread])
    des=reach.copy();des[:,1]=target
    des[:,[0,2]]=lateral*np.sqrt(np.maximum(0,(reach*reach).sum(1)-target*target))[:,None]
    turn=between(E-H,carry(basis,des))
    turn=mix(np.tile(np.eye(3),(len(g),1,1)),turn,grip)
    elbow=H+carry(turn,E-H)
    w=ease(2.,10.,-.79*S[:,1]+S[:,2]+13.)*section
    tilt=gaussian_filter1d(w,1.85,mode='nearest')*ease(0,3,n)
    anchor=np.array([0.,1.2,-2.6])*ease(2.,.6,np.linalg.norm(loc-[4,31.2,.2],axis=1))[:,None]
    up=between(S-E,unit((S-elbow)+np.array([0.,8.,-16.])*tilt[:,None]+anchor))
    for j in (c,u,a,b,e,d,k):
        delta=up if j in (c,u,a,b) else turn
        result[:,j,:3,:3]=delta@g[:,j,:3,:3]
        result[:,j,:3,3]=elbow+carry(delta,g[:,j,:3,3]-E)
    return result

def air_arc(g,empty):
    # Lead the shoulder around the frame boundary instead of making the
    # camera rim solver switch escape sides while the hand clears the lid.
    n=np.arange(len(g))
    S,E,H=[g[:,j,:3,3].copy() for j in (u,e,h)]
    weight=ease(77,82,n)*ease(92,88,n)
    guide=PchipInterpolator([78,81,84,86,88,90,91],
        [[-25,-45,-21],[-28,-39,-15],[-28,-33,-8],[-28,-30,-3],[-27,-30,2],[-24,-27,10],[-23,-22,11]])(n.clip(78,91))
    target=E+(guide-E)*weight[:,None]
    back=n+(54 if empty else 0)
    recover=ease(181 if not empty else 186,190,back)*ease(200,192,back)
    target[:,1]+=recover*np.maximum(0.,-32.-target[:,1])
    elbow=H+unit(target-H)*np.linalg.norm(E-H,axis=1,keepdims=True)
    aim=S+([-35.,-4.,-11.]-S)*(weight+recover)[:,None]
    up=between(S-E,unit(aim-elbow));lo=between(E-H,elbow-H)
    for j in (c,u,a,b,e,d,k):
        rot=up if j in (c,u,a,b) else lo
        g[:,j,:3,:3]=rot@g[:,j,:3,:3]
        g[:,j,:3,3]=elbow+carry(rot,g[:,j,:3,3]-E)
    return g

def solve(role):
    v=take(role,'R5')
    t=np.arange(len(v))+(54 if role=='reload_empty' else 0)
    g=fk(v);goal=pose(g,t)
    bridge(goal,77,89,[[80,8.6,31.3,2.6],[83,15.8,31.2,10.5],[86,13.,23.8,19.]])
    if role=='reload':
        bridge(goal,184,200,[[188,16.8,23.,18.2],[192,15.,32.3,11.],[196,9.1,32.,2.4]])
    else:
        bridge(goal,134,147,[[138,12.,32.,12.],[142,8.5,32.,2.]])
    goal=air_arc(seat_clearance(goal,role=='reload_empty'),role=='reload_empty')
    out=v.copy();use=np.ones(len(v),bool)
    for j in arm:
        lm=np.linalg.inv(goal[use,parents[j]])@goal[use,j]
        out[use,j,:3]=lm[:,:3,3]
        out[use,j,3:7]=R.from_matrix(lm[:,:3,:3]/v[use,j,None,7:10]).as_quat()
        q=out[:,j,3:7];q[1:]*=np.cumprod(np.where(np.sum(q[:-1]*q[1:],axis=1)<0,-1.,1.))[:,None]
    return out
if __name__=='__main__':
    for role in keys:
        v=solve(role)
        (out/(role+'.json')).write_text(json.dumps({names[k]:v[:,k].round(10).tolist() for k in arm},separators=(',',':')))
        print(role,len(v),[names[i] for i in arm])
