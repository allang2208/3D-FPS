"""V38. Author in centimetres facing -Y. Input is the saved V37 dual set.
Only the character skeleton and left weapon are baked. The right chain and
stone are simulated in the game. Usage: author.py <V38> <V37>.
"""
import numpy as np,json,sys
from pathlib import Path
from scipy.spatial.transform import Rotation as R
root=Path(sys.argv[1]); b=root/'Master'; original=Path(sys.argv[2])/'Master'
B=json.loads((b/'bind.json').read_text())
a={k:np.array(v[1]) for k,v in B.items()}
names=list(B);parents={k:v[0] for k,v in B.items()}
r=np.load(b/'power.npz')
lf,lc,digits=r['left'],r['left_center'],r['left_digits']
keys=r['keys'].tolist()
rest=np.load(b/'rest.npy')
def length(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(length(x)[...,None],1.e-8)
def dot(x,y):return (x*y).sum(-1)
def mv(r,v):return (r@v[...,None])[...,0]
def tr(x):return x.swapaxes(-1,-2)
def guide(u,v):
    u,v=unit(u),unit(v)
    cross=np.cross(u,v)
    return R.from_rotvec(unit(cross)*np.arctan2(length(cross),dot(u,v))[...,None]).as_matrix()
def q(m,k):return m[k][:,:3,:3]
def loc(m,k):return q(m,k)@a[k]+m[k][:,:3,3]
def load(name):
    clip=np.load(original/(name+'.npz'))
    return dict(zip(names,clip['poses'].swapaxes(0,1)))
def angle(q):return np.degrees(R.from_matrix(q).magnitude())
def smooth(x):
    x=np.clip(x,0.,1.)
    return x*x*x*(10.+x*(-15.+x*6.))
def blend(x,y,w):
    return R.from_rotvec(R.from_matrix(y@tr(x)).as_rotvec()*w[:,None]).as_matrix()@x
def put(m,k,mat,pt=None):
    if pt is None:
        parent=parents[k]
        pt=loc(m,parent)+q(m,parent)@(a[k]-a[parent])
    out=np.tile(np.eye(4),(len(mat),1,1))
    out[:,:3,:3]=mat
    out[:,:3,3]=pt-mat@a[k]
    m[k]=out
from scipy.interpolate import PchipInterpolator
def rot(x):return R.from_euler("xyz",x,degrees=True).as_matrix()
grip=load('Hold')
H0=q(grip,'hand_l')[0]
seat=H0.T@q(grip,'grip_l')[0]@rest
u=a['lowerarm_l']-a['upperarm_l']
v=a['hand_l']-a['lowerarm_l']
offset=lc-a['hand_l']
hinge=unit(np.cross(u,v))
flex0=np.rad2deg(np.arccos(dot(unit(u),unit(v))))
def deg(r):return np.degrees(R.from_matrix(r).as_rotvec())
def turn(x):return R.from_rotvec(np.radians(x)).as_matrix()
def vec(x):return np.rint(x).astype(int).tolist()
def angles(m):
 U,D,H=[q(m,k) for k in ('upperarm_l','lowerarm_l','hand_l')]
 flex=np.degrees(np.arccos(np.clip(dot(unit(U@u),unit(D@v)),-1.,1.)))
 hand=tr(D)@H
 twist=deg(tr(U@turn((flex[:,None]-flex0)*hinge))@D)@unit(v)
 return flex,twist,deg(hand)
from scipy.optimize import least_squares
from scipy.spatial import ConvexHull
from scipy.ndimage import gaussian_filter1d
axe=np.load(b/'axe.npz')['v'];hull=axe[ConvexHull(axe).vertices]
# With the index side towards the head the haft never inverts.
socket=seat@rot([0.,-99.,0.])
def unpack(m):
    f,t,w=angles(m)
    x=np.c_[deg(tr(q(m,'chest'))@q(m,'upperarm_l')),f,t,w]
    return x
def arm(x,S,C):
    U=C@turn(x[...,:3])
    F=U@turn((x[...,3:4]-flex0)*hinge)@turn(x[...,4:5]*unit(v))
    H=F@turn(x[...,5:8])
    E=S+U@u
    W=E+F@v
    P=W+H@offset
    A=H@socket
    return U,F,H,E,W,P,A,P+A[...,1]*121.
def lower(A,P):
    return (A[...,2,:]@hull.T).min(axis=-1)+P[...,2]
# Pelvis initiates. Rib cage and collar follow on separate clocks; the
# root and both contact feet keep the phase-one step and server clock.
def curve(frames,n):
    z=np.asarray(frames,dtype=float)
    return PchipInterpolator(z[:,0],z[:,1:],axis=0)(np.clip(np.arange(n),z[0,0],z[-1,0]))
def carry(m,src,k):
    if k in m:return
    p=parents[k];carry(m,src,p)
    m[k]=m[p]@np.linalg.inv(src[p])@src[k]
def plant(m,src,side):
    hip,knee,foot=[k+'_'+side for k in ('thigh','calf','foot')]
    p=loc(m,'pelvis')+q(m,'pelvis')@(a[hip]-a['pelvis'])
    ankle=loc(src,foot)
    h=unit(ankle-p)
    u=a[knee]-a[hip];v=a[foot]-a[knee]
    dist=np.clip(length(ankle-p),abs(length(u)-length(v))+.01,length(u)+length(v)-.01)
    pole=loc(src,knee)-p
    pole=unit(pole-dot(pole,h)[:,None]*h)
    t=(dist**2+dot(u,u)-dot(v,v))/(2*dist)
    aim=t[:,None]*h+np.sqrt(np.maximum(0.,dot(u,u)-t**2))[:,None]*pole
    put(m,hip,guide(q(src,hip)@u,aim)@q(src,hip))
    put(m,knee,guide(q(src,knee)@v,h*dist[:,None]-aim)@q(src,knee))
    put(m,foot,q(src,foot))
def transfer(src,key):
    n=len(src['root']);f=np.arange(n)
    # time advance, extra yaw, downward pitch and shoulder reach
    lines={
      'Slash':[(0,0,0,0,0),(23,1,5,1,5),(35,3,4,1,4),(46,3,-6,-4,-2),(56,2,-6,-3,-6),(66,1,-2,0,-6),(77,0,1,1,-2),(85,0,0,0,0),(102,2,5,0,4),(132,0,0,0,0)],
      'Backswing':[(6,0,0,0,0),(13,2.6,6,-2,1),(22,2,5,-4,6),(32,1,3,0,4),(46,0,-2,2,1),(70,0,0,0,0)],
      'Chop':[(0,0,0,0,0),(36,1,6,-1,5),(60,1,4,-3,3),(69,2,0,-4,1),(78,2,-5,1,-3),(85,1,-3,4,-3),(91,0,0,1,0),(102,0,0,0,0),(121,1,3,-2,3),(166,0,0,0,0)],
      'Reach':[(0,0,0,0,0),(39,1,6,-1,5),(63,1,3,-3,2),(71,2,-2,-4,-2),(80,2,-6,1,-6),(87,1,-3,3,-4),(93,0,0,0,0),(120,1,3,-1,1),(173,0,0,0,0)],
      'Pullback':[(0,0,0,0,0),(7,1.6,4,-2,2),(15,2,6,-4,4),(24,1,1,-1,1),(35,0,-3,2,0),(67,0,0,0,0)]}
    lead,yaw,pitch,reach=curve(lines[key],n).T
    m={'root':src['root']}
    for k,bias,z,p in [('pelvis',1.,1.,.38),('spine',.6,.83,.75),('chest',.22,.58,1.),('clavicle_l',-.18,.35,1.),('clavicle_r',.16,.60,.64)]:
        phase=np.clip(f+bias*lead,0.,n-1.);i=np.minimum(phase.astype(int),n-2);alpha=phase-i
        d=blend(q(src,k)[i],q(src,k)[i+1],alpha)
        fix=rot(np.c_[pitch*p,reach*(-.34 if k=='clavicle_l' else .1),yaw*z+(reach if k=='clavicle_l' else 0.)])
        put(m,k,fix@d,loc(src,k) if k=='pelvis' else None)
    for side in 'lr':plant(m,src,side)
    # Keep the eyes on the opponent; the chain arm counterbalances the swing.
    put(m,'neck',rot(np.c_[pitch*.23,reach*.1,yaw*.18])@q(src,'neck'))
    put(m,'head',q(src,'head'))
    for k,w in [('upperarm_r',.49),('lowerarm_r',.32),('hand_r',.27)]:
        put(m,k,rot(np.c_[pitch*w,reach*w*.2,yaw*w])@q(src,k))
    return m
HOME=unpack(grip)[0]
HOME[4]=-47.
HOME[5:]*=9./length(HOME[5:])
cross=[-55,-12,4,61,22,-2,-2,1]
far=[-60,-7,11,17,-17,7,-2,1]
# Upper arm in the moving rib cage, elbow flexion, forearm axial turn,
# wrist residual. Keep joints continuous even at the two branch points.
def keys_for(key):
    if key=='Slash':return [
        (0,*HOME),(12,6,-45,69,76,-54,5,-7,5),(31,-12,-60,82,80,-7,0,1,0),
        (39,-15,-61,81,77,3,-2,1,0),(48,-35,-51,44,46,10,-2,-1,1),
        (56,-46,-36,24,29,15,-2,-4,2),(62,-45,-24,24,36,19,-2,-3,2),
        (69,-43,-17,23,56,23,-2,-2,1),(76,-45,-17,19,61,24,-2,-2,1),
        (85,*cross),(92,*cross),(108,-35,-32,26,79,9,-2,-2,1),
        (126,-16,-44,47,72,-32,2,-5,3),(150,*HOME),(156,*HOME)]
    if key=='Backswing':return [
        (6,*cross),(10,-55,-17,9,65,21,-2,-2,1),(16,-46,-32,26,70,16,-2,-1,0),
        (21,-42,-38,31,70,13,-2,-1,0),(25,-37,-43,38,67,11,-2,0,0),
        (30,-41,-48,34,46,9,-1,-1,1),(35,-42,-53,36,45,9,-1,-1,1),
        (45,-30,-63,67,75,3,-2,0,0),(55,-20,-61,74,79,-5,0,1,0),
        (73,-3,-45,62,72,-42,4,-6,4),(92,*HOME),(96,*HOME)]
    if key=='Pullback':return [
        (0,*far),(5,-46,-27,3,30,-24,5,-2,1),(12,-13,-55,0,82,-32,3,-4,1),
        (20,4,-69,9,98,-34,1,-1,-1),(33,-6,-53,32,65,-39,-2,3,-2),
        (48,-11,-44,49,61,-41,1,-1,0),(69,3,-42,61,73,-48,5,-7,3),
        (94,*HOME),(99,*HOME)]
    opening=[(0,*HOME),(14,13,-44,58,74,-49,4,-7,3),(28,7,-46,43,72,-51,4,-6,3),
             (41,-31,-34,17,48,-39,-1,4,-2),(52,-68,-13,1,31,-37,-3,7,-4)]
    rest=[(134,-29,-34,27,49,-41,-1,5,-2),(158,6,-42,43,73,-48,5,-7,3),(185,*HOME),(192,*HOME)]
    if key=='Chop':return opening+[
        (62,-88,9,-9,37,-40,-3,6,-4),(72,-101,16,-18,36,-35,-3,7,-4),
        (77,-102,15,-17,29,-37,-4,8,-5),(81,-94,10,-9,22,-41,-5,8,-5),
        (85,-64,-8,9,31,-44,-3,6,-4),(88,-26,-33,27,59,-40,1,4,-2),
        (91,1,-56,39,85,-34,2,2,-1),(97,6,-63,39,92,-36,0,1,0),
        (105,4,-58,34,87,-38,-1,0,0),(118,-27,-36,34,54,-40,-2,5,-3)]+rest
    return opening+[
        (62,-90,15,-21,32,-40,0,6,-4),(72,-106,28,-33,26,-35,-2,6,-3),
        (76,-110,29,-35,22,-32,-3,7,-4),(82,-105,19,-16,18,-31,-4,6,-4),
        (86,-86,8,6,17,-30,-1,3,-1),(90,-65,1,14,16,-21,4,-3,1),
        (93,*far),(100,*far),(116,-53,-11,10,23,-27,2,3,-2)]+rest

def blade(sign):
    out=[]
    for y in [77.,108.,143.]:
        band=axe[abs(axe[:,1]-y)<5.]
        out.append(band[np.argmax(sign*band[:,0])])
    return np.array(out)
cut=blade(1.)
def envelope(f,points):
    return PchipInterpolator(*np.array(points).T,extrapolate=False)(f)
def solve(key,m,initial,start=None):
    # Refine the arc at native sample rate with start and branch poses pinned.
    from scipy.sparse import diags,eye,kron,vstack
    n=len(initial);f=np.arange(n);size=n*8
    C=q(m,'chest')
    S=loc(m,'clavicle_l')+q(m,'clavicle_l')@(a['upperarm_l']-a['clavicle_l'])
    head=loc(m,'head');hip=loc(m,'pelvis')
    sweep=key in ('Slash','Backswing')
    if sweep:
        track=np.asarray(([(0,58,280,165),(15,78,290,165),(37,117,315,135),(48,88,310,132),
            (52,64,295,130),(58,29,280,126),(63,0,269,121),(69,-33,285,114),
            (76,-64,312,108),(85,-87,319,110),(93,-88,320,107),(120,27,243,135),(156,58,280,165)]
           if key=='Slash' else [(6,-87,319,110),(12,-78,314,112),(16,-59,303,116),(21,-29,284,127),
            (25,0,269,133),(30,36,290,142),(35,70,312,152),(46,113,322,162),(60,103,310,145),
            (96,58,280,165)]))
        theta,radius,height=curve(track,n).T
        yaw=np.radians(theta)
        target=np.c_[np.sin(yaw)*radius,-np.cos(yaw)*radius,height]
        strength=(smooth((f-17.)/18.)*(1.-smooth((f-86.)/13.)) if key=='Slash'
                  else smooth((f-6.)/8.)*(1.-smooth((f-45.)/18.)))
    else:
        # Arc targets in cm at the middle of the active cheek. Sleeve, poll
        # and haft clear the floor as the contact patch changes direction.
        if key=='Chop':
            track=[(0,0,0,0),(76,25,-95,540),(82,2,-285,381),(86,0,-320,155),(89,0,-258,26),
                (91,0,-238,2),(98,0,-238,2),(104,6,-242,8),(118,91,-248,45),(192,0,0,0)]
            strength=smooth((f-72.)/17.)*(1.-smooth((f-101.)/14.))
            ground=smooth((f-88.)/3.)*(1.-smooth((f-98.)/6.))
        elif key=='Reach':
            track=[(0,0,0,0),(76,52,-102,530),(82,16,-262,433),(87,4,-407,231),(91,1,-409,41),
                (93,0,-393,2),(98,0,-393,2),(114,52,-338,26),(192,0,0,0)]
            strength=smooth((f-74.)/13.)*(1.-smooth((f-99.)/19.))
            ground=smooth((f-90.)/3.)*(1.-smooth((f-99.)/9.))
        else:
            track=[(0,0,-393,2),(4,1,-383,3),(7,7,-355,5),(10,21,-290,6),
                (13,37,-218,8),(16,72,-142,12),(19,135,-76,14),(22,209,-12,19),(32,300,130,48),(99,0,0,0)]
            ground=1.-smooth((f-8.)/12.)
            strength=1.-smooth((f-12.)/12.)
        target=curve(track,n)
    lock=np.where((f<=1)|(f>=n-3),40.,1.)
    if start is not None:
        j=6 if key=='Backswing' else 0
        initial[:j+1]=start
        lock[:j+1]=160.
    def err(x):
        U,F,H,E,W,P,A,B=arm(x,S,C)
        Z=lower(A,P)
        pos=lambda v:np.maximum(v,0.)
        terms=[(x-initial)*lock[:,None]/[15.,14.,17.,14.,13.,6.,6.,6.],
            pos(17.-x[:,3])*.75,pos(x[:,3]-117.)*.75,
            pos(abs(x[:,4])-49.)*.65,pos(length(x[:,5:])-10.5)*.75,
            pos(2.-Z)*.9,pos(65.-length(head-W))*.15,pos(66.-length(head-E))*.14,
            pos(83.-length(hip-P))*.13,pos(82.-length(head-B))*.18]
        if sweep:
            terms.extend([(B-target)*strength[:,None]/[11.,12.,9.],A[:,2,1]*strength*5.,A[:,2,0]*strength*4.])
        else:
            tip=P+A@cut[1]
            terms.extend([(tip-target)*strength[:,None]/[11.,13.,14.],(tip[:,2]-target[:,2])*ground/1.8,
                          A[:,2,1]*ground*6.,(A[:,2,0]+1.)*ground*7.,
                          pos(12.-Z)*.14*(1.-strength)])
        return np.column_stack(terms)
    ops=[diags(c,np.arange(len(c))*8,shape=(size-8*(len(c)-1),size)) for c in ([-1.,1.],[1.,-2.,1.])]
    jac=vstack([kron(eye(n),np.ones((err(initial).shape[1],8))),*(abs(o) for o in ops)],format='csr')
    def loss(z):
        return np.r_[err(z.reshape(n,8)).ravel(),.065*(ops[0]@z),.58*(ops[1]@z)]
    x=least_squares(loss,initial.ravel(),jac_sparsity=jac,max_nfev=40,ftol=1.e-5,diff_step=2.e-6).x.reshape(n,8)
    if start is not None:x[:j+1]=start
    return x
def relax(src,key):
    # Carry the relaxed wrist and forearm across the dual-weapon guard.
    f,t,w=angles(src)
    z=np.ones(len(f))
    if key=='Retrieve':z=smooth((np.arange(len(f))-43.)/29.)
    F=q(src,'lowerarm_l')@turn(unit(v)*((np.clip(t,-47.,47.)-t)*z)[:,None])
    H=F@turn(w*(1.-z[:,None]*np.maximum(0.,1.-9./np.maximum(length(w),1.))[:,None]))
    return F,H
def support(key):
    src=load(key)
    F,H=relax(src,key)
    put(src,'lowerarm_l',F)
    put(src,'hand_l',H)
    put(src,'grip_l',H@socket@rest.T,loc(src,'hand_l')+H@offset)
    return src
def lock(m,closed):
    # Copy an invariant hand-space fist. Do not relax individual fingers
    # during the crossing, hold, follow-up or recovery.
    for k in keys:
        frozen=grip['hand_l'][0]
        fixed=m['hand_l']@(np.linalg.inv(frozen)@grip[k][0])
        m[k][closed]=fixed[closed]
def attack(key,guard,start):
    src=load(key);m=transfer(src,key)
    x=solve(key,m,curve(keys_for(key),len(src['root'])),start)
    S=loc(m,'clavicle_l')+q(m,'clavicle_l')@(a['upperarm_l']-a['clavicle_l'])
    U,F,H,*_=arm(x,S,q(m,'chest'))
    for k,d in [('upperarm_l',U),('lowerarm_l',F),('hand_l',H)]:
        put(m,k,d)
    for k in names:carry(m,src,k)
    n=len(x);f=np.arange(n)
    ease=smooth((f-n+14.)/11.)
    if start is None:ease+=1.-smooth(f/12.)
    # Ease in local space to the exact dual guard. Recompute the grip only
    # after all transforms are resolved, never blend it as an independent key.
    original_pose=m.copy()
    for k in names[1:]:
        parent=parents[k]
        base=np.linalg.inv(original_pose[parent])@original_pose[k]
        dest=np.linalg.inv(guard[parent][0])@guard[k][0]
        aligned=blend(base[:,:3,:3],np.broadcast_to(dest[:3,:3],(n,3,3)),ease)
        p=base[:,:3,:3]@a[k]+base[:,:3,3]
        position=p+ease[:,None]*(dest[:3,:3]@a[k]+dest[:3,3]-p)
        put(m,k,q(m,parent)@aligned,loc(m,parent)+mv(q(m,parent),position-a[parent]))
    for k in names:
        if start is None:m[k][0]=guard[k][0]
        m[k][-1]=guard[k][0]
    hand=q(m,'hand_l')
    put(m,'grip_l',hand@socket@rest.T,loc(m,'hand_l')+hand@offset)
    return m,x
fields={'Slash':(52,76),'Backswing':(16,35),'Chop':(85,91),'Reach':(87,93),'Pullback':(3,21)}
curves=['// Forehand/author.py -- left power grip. Blade samples in actor cm.']
manifest={};report={}
def write(key,m):
    grip=loc(m,'grip_l');A=q(m,'grip_l')@rest
    f,t,w=angles(m)
    ix=36 if key=='Retrieve' else 0
    lock(m,slice(ix,None))
    poses=np.stack([m[k] for k in names],axis=1)
    np.savez_compressed(b/(key+'.npz'),poses=poses,axeP=grip,axeR=A)
    n=len(poses)
    manifest[key]=dict(frames=n,seconds=(n-1)/60.,fps=60)
    if key not in fields:return
    first,last=fields[key]
    # The two directions strike with opposite edges of the same fixed head.
    anchors=blade(-1 if key=='Slash' else 1)
    curves.append('namespace Left'+key+'\n{\n    constexpr int32 FirstSample='+str(first)+';\n    static const FVector Path[][6]={')
    for j in range(first,last+1):
        pts=np.array([[0.,20.,0.],[0.,68.,0.],[0.,108.,0.],*anchors])@A[j].T+grip[j]
        ue=pts[:,[1,0,2]]*[-1,-1,1]-[0,0,124.15]
        curves.append('        {'+', '.join('FVector(%.3f,%.3f,%.3f)'%tuple(pt) for pt in ue)+'},')
    curves.append('    };\n}')
    hand=q(m,'hand_l')
    sign=dot(A[:,:,1],hand@lf[:,1])
    report[key]=dict(frames=n,forward_dot=float(min(sign)),
      wrist_peak_deg=float(max(length(w))),forearm_peak_deg=float(max(abs(t))),
      elbow_min_deg=float(min(f)),lowest_edge_cm=float(min(lower(A,grip))),
      hand_space_drift_deg=float(max(angle(tr(hand)@A@socket.T))),
      edge_end_cm=np.round(ue[4]+[0.,0.,124.15],2).tolist())
    print(key,vec(report[key]['edge_end_cm']), 'wrist/forearm',np.round([max(length(w)),max(abs(t))],1),
          'min blade',round(min(lower(A,grip)),2),'forward',round(min(sign),5),flush=True)
def build():
    result={};prior={}
    for key in json.loads((original.parent/'Receipts/motion.json').read_text()):
        if key not in fields:result[key]=support(key)
    for key in fields:
        m,x=attack(key,result['Hold'],prior.get(key))
        if key=='Slash':prior['Backswing']=x[85]
        if key=='Reach':prior['Pullback']=x[93]
        result[key]=m
    for key,src,at,skip in [('Backswing','Slash',85,6),('Pullback','Reach',93,0)]:
        for bone in names:result[key][bone][:skip+1]=result[src][bone][at]
    for key,m in result.items():write(key,m)
    (b/'LoadbearerLeftArc.inl').write_text('\n'.join(curves)+'\n')
    (root/'Receipts/motion.json').write_text(json.dumps(manifest,indent=2))
    (root/'Receipts/hand-fit.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':build()
