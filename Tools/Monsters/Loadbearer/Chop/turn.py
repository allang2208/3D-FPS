"""Offline reverse-to-forward grip. Author the exchange independently of the shoulder solve."""
import json,sys
import numpy as np
from pathlib import Path
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from scipy.sparse import csr_matrix
from scipy.ndimage import gaussian_filter1d
root=Path(sys.argv[1]);base=root/'Master'
heavy='--heavy' in sys.argv
axes=json.loads((base/'bind.json').read_text());names=list(axes)
cache=np.load(base/'skin.npz')
spec=json.loads((base/'grip.json').read_text())
idle=dict(zip(names,np.load(base/'Idle.npy')[0]))
A=np.load(base/'axe.npz')
V=A['v'];tri=A['t'];rest=np.load(base/'rest.npy')
C=np.array(spec['center']);S=np.array(spec['shaft']);wrist=np.array(axes['hand_r'][1])
fore=wrist-axes['lowerarm_r'][1]
def unit(a):return a/np.linalg.norm(a)
def spin(axis,theta):return Rotation.from_rotvec(axis*theta).as_matrix()
def ease(t):return np.clip(t,0,1)**2*(3-2*np.clip(t,0,1))
H=unit((C-wrist)-(C-wrist)@S*S)
K0=idle['hand_r'][:3,:3].T@idle['grip_r'][:3,:3]
# Turn the head around the open palm normal, then clock the bevel in the elbow's descent plane.
flipped=spin(H,-np.pi)@K0
cut=spin(S,np.radians(-16))@unit(fore-S*(S@fore))
x=flipped@rest[:,0]
bank=np.arctan2(S@np.cross(x,cut),x@cut)
K1=spin(S,bank)@flipped
shift=6.
stations=np.arange(-42.,43.,.5)
segments=V[np.vstack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]])]
radii=[]
for h in stations:
    pieces=segments[(segments[:,0,1]-h)*(segments[:,1,1]-h)<0]
    a,b=pieces[:,0],pieces[:,1]
    points=a+((h-a[:,1])/(b[:,1]-a[:,1]))[:,None]*(b-a)
    radii.append(np.percentile(np.linalg.norm(points[:,[0,2]],axis=1),94))
# Use original skin triangles including the webs, with one point in each triangle interior.
v=cache['V'];w=cache['W'];t=cache['T']
zone=(v[:,0]<-54)&(v[:,1]<-52)&(v[:,2]<58)
faces=t[zone[t].all(1)]
v=np.vstack([v[zone],v[faces].mean(1)])
w=np.vstack([w[zone],w[faces].mean(1)])
K=spec['keys'];b=np.array([axes[k][1] for k in K])
finger=w[:,[names.index(k) for k in K]]
skin=csr_matrix((finger[:,:,None]*np.c_[v,np.ones(len(v))][:,None,:]).reshape(len(v),-1))
pads=[weight>.43 for weight in finger.T]
initial=np.array(spec['euler'])
def pose(angles):
    r=Rotation.from_euler('xyz',angles.reshape(15,3),degrees=True).as_matrix()
    d=np.tile(np.eye(4),(15,1,1))
    d[:,:3,:3]=r;d[:,:3,3]=b-np.einsum('nij,nj->ni',r,b)
    for i in [1,2]:d[i::3]=d[i-1::3]@d[i::3]
    return d
def surface(d):
    return v+skin@(d[:,:3,:]-np.eye(4)[:3]).transpose(0,2,1).reshape(-1,3)
def gap(P,origin,s):
    u=(P-origin)@s
    return np.linalg.norm(P-origin-u[:,None]*s,axis=1)-np.interp(u,stations,radii)
def solve(q,goal,s,seed,spread,previous,release=None):
    def residual(vect):
        p=surface(pose(vect[3:]))
        separation=gap(p,vect[:3],s)
        grip=np.array([np.partition(separation[m],2)[:3].mean() for m in pads])
        centers=np.array([p[m].mean(0) for m in pads]).reshape(5,3,3)
        sides=np.linalg.norm(centers[:,None,:,None]-centers[None,:,None,:],axis=-1)
        clash=sides[np.triu_indices(5,1)]
        held=np.tile([.15,.65,1.45],5)*(1-spread)**2
        held[[1,4,7]]+=.61*spread
        if release is not None:
            held=np.tile([.22,.72,1.45],5)*(1.-np.repeat(release,3))**2
            held[[1,2,4,5,7,8]]+=np.array([.25,2.2,.42,1.96,.16,1.03])*spread
            return np.r_[4.2*np.minimum(separation-.18,0.),held*(grip-.31),
                    np.minimum(clash-10.3,0.).ravel(),(vect[:3]-goal)*.84,
                    (vect[3:]-seed.ravel())/np.tile([6,4,4],15),
                    (vect-previous)*np.r_[[.38]*3,np.tile([.14,.16,.16],15)]]
        return np.r_[3.6*np.minimum(separation-.10,0.),held*(grip-.35),
                np.minimum(clash-10.4,0.).ravel(),(vect[:3]-goal)*.86,
                (vect[3:]-seed.ravel())/np.tile([10,6,6],15),
                (vect-previous)*np.r_[[.31]*3,np.tile([.05,.08,.08],15)]]
    return least_squares(residual,q,diff_step=1.e-5,max_nfev=30).x
if '--reach' in sys.argv:
    # Begin with the saved V8 positive grip, keeping the same palm and web contact.
    from reach_grasp import extend
    extend(base,root,spin,pose,solve,S,H,C,rest,Rotation)
    sys.exit(0)
# Close the new grip first. The thumb now faces the head and wraps above the index.
grasp=np.r_[C-S*shift,initial.ravel()]
grasp=solve(grasp,grasp[:3],S,initial,0.,grasp)
records=[]
open_pose=initial.copy()
open_pose[::3,0]-=[19,20,16,18,11]
open_pose[1::3,0]-=[15,16,16,19,19]
open_pose[2::3,0]-=[15,19,17,16,17]
open_pose[:3,1]-=[17,13,5]
previous=np.r_[C,initial.ravel()]
steps=34 if heavy else 24
hints=[]
for i in range(steps+1):
    if heavy:
        # Pivot inside the thumb/index web and roll across the pads. Transfer the load
        # from little finger to index first, then re-close the three outer fingers.
        t=i/steps
        roll=ease((t-.045)/.89)
        tilt=np.radians(25.)*np.sin(roll*np.pi)
        T=np.cross(S,H)
        local=spin(S,tilt)@spin(H,-np.pi*roll)@K0
        s=local@rest[:,1]
        local=spin(s,bank*ease((t-.32)/.60)-tilt)@local
        slide=ease((t-.36)/.55)
        sweep=np.sin(roll*np.pi)
        # Let the thumb/index support the shaft while the ring finger and pinky let go.
        release=ease((t-np.array([.075,.11,.078,.035,0.]))/[.32,.31,.30,.26,.24])
        release*=1.-ease((t-np.array([.55,.56,.59,.63,.68]))/[.30,.29,.32,.32,.32])
        neutral=initial*(1-slide)+grasp[3:].reshape(15,3)*slide
        free=np.array([[0,-12,13],[0,-9,0],[5,-6,0],
                       [-12,2,3],[-8,2,0],[-9,0,0],
                       [-22,-2,-2],[-3,0,0],[-7,0,0],
                       [-25,-2,-3],[-5,0,0],[-12,0,0],
                       [-6,-2,-2],[-16,0,0],[-12,0,0]],float)
        target=neutral+free*np.repeat(release,3)[:,None]
        seat=C+(grasp[:3]+S*shift-C)*slide
        goal=seat-s*shift*slide+S*(9.*sweep)+H*(18.5*sweep**.85)+T*(5.*sweep)
        hints.append((goal,s,target,sweep,release))
        if i==steps:r=grasp
        elif i==0 or i>20:r=previous
        else:
            guess=previous.copy()
            guess[:3]=.28*previous[:3]+.72*goal
            r=solve(guess,goal,s,target,sweep,previous,release)
        records.append((r,local))
        previous=r
        continue
    t=i/24
    roll=ease((t-.10)/.79)
    loosen=np.sin(t*np.pi)**1.5
    local=spin(H,-np.pi*roll)@K0
    s=local@rest[:,1]
    local=spin(s,bank*ease((t-.35)/.59))@local
    seat=(C+(grasp[:3]+S*shift-C)*roll)
    goal=seat-s*shift*roll+H*loosen*10.
    neutral=initial*(1-roll)+grasp[3:].reshape(15,3)*roll
    target=neutral+(open_pose-initial)*loosen
    if i==24:r=grasp
    elif i==0:r=previous
    else:
        tentative=previous.copy()
        tentative[:3]=goal
        r=solve(tentative,goal,s,target,loosen,previous)
    records.append((r,local))
    previous=r
if heavy:
    # Solve backwards from the closed fist to avoid crossing the handle while curling the index.
    previous=grasp
    for i in range(steps-1,13,-1):
        goal,s,target,sweep,release=hints[i]
        guess=previous.copy()
        guess[:3]=.28*previous[:3]+.72*goal
        r=solve(guess,goal,s,target,sweep,previous,release)
        alpha=ease((i-14)/6.)
        prior,local=records[i]
        records[i]=((1-alpha)*prior+alpha*r,local)
        previous=r
samples=np.stack([r for r,_ in records])
if heavy:np.save(base/'exchange_keys.npy',samples)
smooth=gaussian_filter1d(samples,.92 if heavy else .66,axis=0,mode='nearest')
if heavy:
    # Keep the thumb following a continuous arc around the wood as the outer fingers pass it.
    for iteration in range(3):
        if iteration:
            smooth[0]=samples[0];smooth[-1]=samples[-1]
            smooth=gaussian_filter1d(smooth,.96,axis=0,mode='nearest')
        for i in range(1,steps):
            goal,s,target,sweep,release=hints[i]
            prior=smooth[i]
            def seat_pads(dx):
                P=surface(pose(prior[3:]+dx[3:]))
                sep=gap(P,prior[:3]+dx[:3],s)
                anchor=np.array([sep[mask].min() for mask in pads[:6]]).reshape(2,3).min(1)
                return np.r_[np.minimum(sep-.06,0.)*7.,np.maximum(anchor-.30,0.)*2.,
                             dx[:3]*1.1,dx[3:]*.35]
            smooth[i]+=least_squares(seat_pads,np.zeros_like(prior),max_nfev=9).x
smooth[0]=samples[0];smooth[-1]=samples[-1]
np.savez(base/'turn.npz',centers=smooth[:,:3],matrices=np.stack([r for _,r in records]),digits=np.stack([pose(row[3:])for row in smooth]))
info=dict(thumb_dot_start=float((K0@rest[:,1])@S),thumb_dot_end=float((K1@rest[:,1])@S),
          choke_cm=shift,angles=grasp[3:].reshape(15,3).tolist(),palm=grasp[:3].tolist(),blade_roll_deg=float(np.degrees(bank)))
(root/'Receipts/forward.json').write_text(json.dumps(info,indent=2))
print('FOREHAND',info['thumb_dot_start'],info['thumb_dot_end'],grasp[:3],np.degrees(bank))
