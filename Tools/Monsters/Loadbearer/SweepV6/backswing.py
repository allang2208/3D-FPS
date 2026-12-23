"""V10 conditional backswing. Local FK, planted toes and a separate +X blade sweep (cm, 60 Hz)."""
import sys,json
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator,CubicSpline
from scipy.spatial.transform import Rotation,RotationSpline
from scipy.ndimage import gaussian_filter1d

root=Path(sys.argv[1]);out=root/'Master'
spec=json.loads((out/'bind.json').read_text())
names=list(spec)
a={k:np.array(v[1],float) for k,v in spec.items()}
source=dict(zip(names,np.load(out/'Slash.npy').transpose(1,0,2,3)))
raw=np.load(out/'axe.npz')['v']
rest=np.load(out/'rest.npy')
axe=raw@rest.T
frames=np.arange(97);n=len(frames)
# Lengthen the pull, then let the axe carry past the flank outside the damage window.
F=PchipInterpolator([0,5,11,16,24,30,35,44,57,78,96],
                    [0,5,11,14,20.7,25.8,30,39,55,78,96])(frames)
start=78
first,last=16,35
def curve(keys):
    key=np.array(keys,float)
    return PchipInterpolator(key[:,0],key[:,1:],axis=0)(F)
def norm(v):return np.linalg.norm(v,axis=-1)
def unit(v):return v/np.maximum(norm(v)[...,None],1e-9)
def mv(r,x):return np.einsum('nij,nj->ni',r,x)
def pos(frame,p):return frame[:,:3,:3]@p+frame[:,:3,3]
def transform(r,p,t):
    m=np.repeat(np.eye(4)[None],len(r),axis=0)
    m[:,:3,:3]=r;m[:,:3,3]=t-r@p
    return m
def angles(x):return Rotation.from_euler('xyz',x,degrees=True).as_matrix()
def spin(axis,deg):return Rotation.from_rotvec(axis*np.deg2rad(deg[:,None])).as_matrix()
def steer(u,v):
    x,y=unit(u),unit(v);axis=np.cross(x,y)
    return spin(unit(axis),np.rad2deg(np.arctan2(norm(axis),(x*y).sum(1))))
def smooth(t):
    t=np.clip(t,0.,1.)
    return t*t*t*(10.-15*t+6*t*t)
def pulse(i,j,k,l):return smooth((F-i)/(j-i))*smooth((l-F)/(l-k))
def sample(k,m,t):
    frames=np.arange(len(m))
    r=RotationSpline(frames,Rotation.from_matrix(m[:,:3,:3]))(t).as_matrix()
    p=CubicSpline(frames,pos(m,a[k]))(t)
    return transform(r,a[k],p)
def world(k):return pos(m[k],a[k])
def orient(k):return m[k][:,:3,:3]
def hinge(k,r):
    pivot=world(k)
    delta=transform(r,np.zeros(3),pivot-mv(r,pivot))
    descendants={k}
    for name in names:
        if spec[name][0] in descendants:descendants.add(name)
    for name in descendants:m[name]=delta@m[name]

# Treat the first swing as a library of keyed local poses. Each chain has its own
# clock and offsets. The incoming V6 velocity is 1.30 at the cut on source frame 78.
times=curve([
    # frame, pelvis, thorax, shoulder, forearm, off hand, head
    (0,78,78,78,78,78,78),(2,80.55,80.55,80.55,80.55,80.55,80.55),
    (6,84,85,85.3,85.4,85,84),(9,82,85.4,86.7,87,87,81),
    (13,76,81,83,84,85,75),(17,69,74,77,78,81,68),
    (22,61,67,70,71.5,74,61),(27,54,59,63,65,67,55),
    (32,47,52,56,58,58,48),(37,42,46,50,51,49,45),
    (44,35,40,43,44,40,42),(50,32,35,38,39,34,39),
    (58,29,30,32,33,28,35),(68,22,23,24,26,21,24),
    (78,14,14,15,16,15,15),(88,5,6,6,7,6,6),(96,0,0,0,0,0,0)])
belt,torso,arm,fore,off,eyes=times.T
timing={k:torso for k in names}
for k in names:
    if k.startswith(('apron','thigh','calf','foot','ball')):timing[k]=belt
    elif k.endswith('_l') or k.startswith('chain'):timing[k]=off
    elif k.endswith('_r'):timing[k]=fore
timing.update(root=belt,pelvis=belt,upperarm_r=arm,clavicle_r=arm,head=eyes,neck=eyes)
m={}
# The bind file lists the wrist chain before its parent. Evaluate it last.
for k in sorted(names,key=lambda name:name.startswith('chain_')):
    parent=spec[k][0]
    local=source[k] if not parent else np.linalg.inv(source[parent])@source[k]
    joint=sample(k,local,timing[k])
    m[k]=joint if not parent else m[parent]@joint

# The left leg catches the first cut. Recoil through the hips and pull toward the
# weapon side. The sternum and elbow follow while the blade stays out past the chest.
shift=curve([(0,0,0,0),(3,0,0,0),(10,3,0,-5),(17,0,-10,-5),(21,-2,-20,-3),(24,-4,-11,-1),
    (31,-7,-8,3),(41,-8,-2,0),(50,-5,1,-3),(64,0,2,-1),(79,0,0,0),(96,0,0,0)])
for k in names[1:]:m[k][:,:3,3]+=shift
hinge('pelvis',angles(curve([(0,0,0,0),(3,0,0,0),(10,2,1,-2),(16,1,-1,-6),(23,0,-2,-5),
    (33,-2,-1,-2),(45,1,1,-6),(57,2,0,-3),(76,0,0,0),(96,0,0,0)])))
hinge('chest',angles(curve([(0,0,0,0),(5,0,0,0),(13,1,2,5),(22,1,0,4),(30,0,-2,-1),
    (39,-1,-3,-5),(50,0,-1,-7),(63,2,0,-1),(78,0,0,0),(96,0,0,0)])))
hinge('neck',angles(curve([(0,0,0,0),(4,0,0,0),(13,-3,2,-10),(24,-5,0,-4),(37,-3,2,7),
    (48,0,1,10),(60,0,0,3),(79,0,0,0),(96,0,0,0)])))
# Keep the upper arm and elbow in the same bend plane while pulling across the body.
hinge('upperarm_r',angles(curve([(0,0,0,0),(4,0,0,0),(12,0,0,5),(20,0,0,7),
    (27,0,0,5),(34,0,0,3),(44,0,0,-5),(51,0,0,-4),(66,0,0,2),(80,0,0,0),(96,0,0,0)])))
hinge('upperarm_l',angles(curve([(0,0,0,0),(4,0,0,0),(13,0,-4,-3),(26,-2,-8,8),
    (39,-7,-6,9),(51,-3,1,3),(64,0,0,-2),(79,0,0,0),(96,0,0,0)])))

# Rebuild both knees about anchored toes. These targets never translate the capsule.
for side in ('r','l'):
    high,low,foot,toe=[x+'_'+side for x in ('thigh','calf','foot','ball')]
    target=sample(foot,source[foot],belt)
    pitch=curve([(0,0),(4,0),(13,2),(26,6),(38,10),(48,5),(60,0),(96,0)])[:,0] if side=='r' else F*0.
    roll=angles(np.column_stack((pitch,F*0.,-.65*pitch)))
    ankle=pos(target,a[toe])+mv(roll,pos(target,a[foot])-pos(target,a[toe]))
    ankle[:,2]+=.072*pitch
    thigh=world(high);oldKnee=world(low);oldAnkle=world(foot)
    d=unit(ankle-thigh)
    pole=oldKnee-thigh
    pole=unit(pole-d*(pole*d).sum(1)[:,None])
    length=norm(ankle-thigh);la=norm(a[low]-a[high]);lb=norm(a[foot]-a[low])
    proj=(la*la-lb*lb+length**2)/(2.*length)
    knee=thigh+d*proj[:,None]+pole*np.sqrt(np.maximum(0.,la*la-proj**2))[:,None]
    m[high]=transform(steer(oldKnee-thigh,knee-thigh)@orient(high),a[high],thigh)
    m[low]=transform(steer(oldAnkle-oldKnee,ankle-knee)@orient(low),a[low],knee)
    relative=np.linalg.inv(m[foot])@m[toe]
    m[foot]=transform(roll@target[:,:3,:3],a[foot],ankle)
    m[toe]=m[foot]@relative

# A low catch rises through the center. Roll the entire limb around the shoulder
# to set edge height, never pull the mesh free of grip_r or lengthen the arm.
def hub():return world('grip_r')+orient('grip_r')@rest[:,1]*108.
def floor():return world('grip_r')[:,2]+(axe@orient('grip_r')[:,2,:].T).min(0)
def raise_by(dz):
    v=hub()-world('upperarm_r')
    cross=unit(np.column_stack((v[:,1],-v[:,0],F*0.)))
    elev=np.arcsin(np.clip(v[:,2]/norm(v),-1.,1.))
    new=np.arcsin(np.clip((v[:,2]+dz)/norm(v),-1.,1.))
    hinge('upperarm_r',spin(cross,np.degrees(new-elev)))
height=curve([(0,107),(6,110),(14,99),(19,100),(27,111),(34,122),
              (39,125),(46,119),(52,101),(62,71),(75,50),(96,50)])[:,0]
raise_by((height-hub()[:,2])*pulse(3,12,58,77))
for _ in range(3):
    raise_by(gaussian_filter1d(np.maximum(0.,.18-floor()),.9)*pulse(6,12,84,95))
# Delayed links and apron follow the change of direction.
hinge('apron_01',angles(curve([(0,0,0,0),(4,0,0,0),(15,2,-2,7),(24,5,1,23),
    (34,1,3,32),(47,-3,2,14),(58,2,0,-7),(74,0,0,0),(96,0,0,0)])))
lag=curve([(0,0,0,0),(4,0,0,0),(13,6,-4,-8),(22,9,2,-16),(36,-8,-6,-10),
    (49,-14,6,13),(63,5,3,-7),(74,-2,1,1),(87,0,0,0),(96,0,0,0)])
for j in range(1,6):
    k=f'chain_0{j}';parent=spec[k][0]
    anchor=pos(m[parent],a[k])
    direction=angles(lag*(.52+.1*j))@sample(k,source[k],off)[:,:3,:3]
    v=direction@(np.array(spec[k][2])-a[k])
    dst=v.copy()
    dst[:,2]=np.maximum(dst[:,2],(6 if j==5 else 10)-anchor[:,2])
    dst[:,:2]=unit(dst[:,:2])*np.sqrt(np.maximum(0.,norm(v)**2-dst[:,2]**2))[:,None]
    m[k]=transform(steer(v,dst)@direction,a[k],anchor)
for k in names:
    m[k][0]=source[k][start]
    m[k][-1]=source[k][0]
poses=np.stack([m[k] for k in names],axis=1)
np.save(out/'Backswing.npy',poses)
# The unused side of the double axe now leads. Sample actual +X bevel vertices.
anchors=[]
for y in (77.,108.,143.):
    band=raw[np.abs(raw[:,1]-y)<5.]
    anchors.append(band[band[:,0].argmax()])
local=np.array([[0,-54.,0],[0,68.,0],[0,108.,0],*anchors])@rest.T
samples=[]
for f in range(first,last+1):
    pts=local@orient('grip_r')[f].T+world('grip_r')[f]
    samples.append(pts[:,[1,0,2]]*[-1,-1,1]-[0,0,124.15])
lines=['// Generated by SweepV6/backswing.py. Opposite bevel, actor-space cm, 60 Hz.',
       f'constexpr int32 FirstSample={first};','static const FVector Path[][6]={']
for row in samples:lines.append('    {'+', '.join('FVector(%.3f,%.3f,%.3f)'%tuple(pt) for pt in row)+'},')
(out/'LoadbearerBackswingArc.inl').write_text('\n'.join(lines+['};','']))
(out/'arc.json').write_text(json.dumps(np.round(samples,3).tolist()))
(root/'Receipts/motion.json').write_text(json.dumps({'Backswing':dict(frames=n,seconds=(n-1)/60,
    first=first,last=last,branch_frame=start)},indent=2))
for j in (0,6,12,16,18,21,24,26,28,30,33,35,44,55,70,85,96):
    print(j,'hub, grip, butt, floor',np.r_[hub()[j],world('grip_r')[j],world('grip_r')[j]-orient('grip_r')[j]@rest[:,1]*54,floor()[j]].round().astype(int))
