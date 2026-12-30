"""Grizzly R2. Fit the original axial motion to this bear's measured plantigrade limbs.

Coordinates are glTF metres (X lateral, Y up, Z forward). This profile is deliberately
specific to the Grab3D grizzly, not a preset for dogs or hoofed animals.
"""
from pathlib import Path
import sys
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
from prepare_gaits import Bear, GAITS, PAWS, ROOT, vec, norm, align

# Paw order: fore left/right, hind left/right. Mid-stance and half support interval.
PLANTS = {'walk':[(.04,.277),(.54,.277),(.935,.272),(.435,.272)],
          'run':[(.923,.075),(.808,.079),(.533,.074),(.677,.072)]}


def contact(name, idx):
    steps = GAITS[name][0]
    if name == 'idle':
        return np.ones(steps,dtype=bool)
    mid,half = PLANTS[name][idx]
    return np.abs((np.arange(steps)/steps-mid+.5)%1-.5) <= half


def track(bear,name,idx):
    """Return the wrist/hock position and world rotation of a single load-bearing pad."""
    n,stride = GAITS[name]
    fore = idx < 2
    side = 1 if idx%2==0 else -1
    carpus = bear.bind[PAWS[idx][2],:3,3]
    if name == 'idle':
        # Keep the heavy stance offset without the extreme splits of the library idle.
        xyz = [side*(.285 if fore else .272),carpus[1]-.001,(.527,.303,-.775,-.583)[idx]]
        return np.tile(xyz,(n,1)),np.tile(np.eye(3),(n,1,1))

    run=name=='run'
    mid,half = PLANTS[name][idx]
    u=(np.arange(n)/n-mid+half)%1
    tau=np.maximum(0,(u-2*half)/(1-2*half))
    span=half*stride
    # Linear retraction under load. Carry velocity continuously through lift and touchdown.
    if run:
        amp=.451 if fore else .405
        keys=[0,.12,.28,.47,.67,.86,1]
        values=[-span,-amp*.91,-amp*.60,-.025,amp*.72,amp,span]
        lift=.145 if fore else .131
        pitch=[0,13,31,21,4,-9,0] if fore else [0,19,33,21,4,-7,0]
    else:
        amp=.365
        keys=[0,.11,.28,.47,.67,.88,1]
        values=[-span,-amp,-.281,-.067,.218,amp,span]
        lift=.075 if fore else .064
        pitch=[0,5,15,13,3,-5,0] if fore else [0,8,18,14,2,-4,0]
    slope=-stride*(1-2*half)
    reach=CubicSpline(keys,values,bc_type=((1,slope),(1,slope)))(tau)
    z=np.where(u<=2*half,stride*(half-u),reach)
    z+= (.415 if fore else -.59) if run else (.375 if fore else -.619)
    swing=np.sin(np.pi*tau)**2
    x=side*((.266 if fore else .241) + swing*(.024 if fore else .035))
    x+=.005
    # Heel and claws rotate as a unit around their actual wrist. Ground height comes
    # from vertices in this paw's sole, not the height of a single toe joint.
    rad=np.radians(CubicSpline(keys,pitch,bc_type='clamped')(tau))
    rot=Rotation.from_euler('x',rad[:,None]).as_matrix()
    samples=bear.pos
    use=(samples[:,0]*side>.105)&(samples[:,1]<.088)&(samples[:,2]*(1 if fore else -1)>.12)
    local=samples[use]-carpus
    floor=-(rot[:,1,:]@local.T).min(axis=1)
    y=floor-.0006+lift*swing
    if run:
        # The trailing hock must rise with the pelvis before it passes under the belly.
        peak=np.clip(tau/.14,0,1)
        fade=np.clip((.37-tau)/.23,0,1)
        y+=(.033 if fore else .076)*(peak*peak*(3-2*peak))*(fade*fade*(3-2*fade))
    return np.column_stack((x,y,z)),rot


def fit_leg(bear,world,idx,goal,pad_rot,*,glide=1.0):
    """Two load-bearing links with a fixed anatomical pole. The paw is not an IK link."""
    a,b,c,d,e=PAWS[idx]
    bind=bear.bind[:,:3,3]
    upper,lower=bind[b]-bind[a],bind[c]-bind[b]
    l1,l2=map(np.linalg.norm,(upper,lower))
    start=world[:,a,:3,3].copy()
    fore=idx<2
    side=1 if idx%2==0 else -1
    # Modest fore/aft shoulder glide and lateral compliance. Keep hip motion small.
    start[:,2]+=(goal[:,2]-start[:,2])*(.20 if fore else .10)*glide
    start[:,0]+=(goal[:,0]-start[:,0])*.15*glide
    axis=vec(goal-start)
    reach=norm(goal-start)
    # Smoothly saturate near full extension. Never allow a straight limb to switch
    # branch when the estimated ground contact drifts across the reach sphere.
    max_len=(l1+l2)*.994
    soft=.016
    solved=max_len-soft*np.logaddexp(0,(max_len-reach)/soft)
    flex=np.arccos(np.clip((solved**2-l1*l1-l2*l2)/(2*l1*l2),-1.,1.))
    flex=gaussian_filter1d(flex,1.35,axis=0,mode='wrap')
    solved=np.sqrt(l1*l1+l2*l2+2*l1*l2*np.cos(flex))
    start=goal-axis*solved
    pole=np.array([.19*side if fore else -.095*side,0.,-1. if fore else 1.])
    normal=vec(pole-(pole*axis).sum(1,keepdims=True)*axis)
    along=(solved**2+l1**2-l2**2)/(2*solved)
    joint=start+along*axis+np.sqrt(np.maximum(l1*l1-along**2,0))*normal
    for i,pt,rest,limb in [(a,start,upper,joint-start),(b,joint,lower,goal-joint)]:
        world[:,i,:3,:3]=align(np.broadcast_to(rest,limb.shape),limb)
        world[:,i,:3,3]=pt
    for i in (c,d,e):
        world[:,i,:3,:3]=pad_rot
        world[:,i,:3,3]=goal+pad_rot@(bind[i]-bind[c])


def bake(bear,name):
    n=GAITS[name][0]
    local=bear.sample(name,n)
    if name=='run':
        # Dampen the source's snapping neck extension and high canine-like bounds.
        for i,factor in ((40,.73),(39,.83),(33,.72),(32,.8),(31,.85),(30,.78)):
            rv=Rotation.from_matrix(local[:,i,:3,:3]).as_rotvec()
            local[:,i,:3,:3]=Rotation.from_rotvec(gaussian_filter1d(rv,.85,axis=0,mode='wrap')*factor).as_matrix()
    origin=local[:,ROOT,:3,3]
    origin[:,1]=(origin[:,1]-origin[:,1].mean())*{'idle':.86,'walk':.68,'run':.78}[name]+{
        'idle':1.068,'walk':1.073,'run':1.111}[name]
    world=bear.global_pose(local)
    for idx in range(4):
        fit_leg(bear,world,idx,*track(bear,name,idx))
    for i in range(ROOT):
        local[:,i]=np.linalg.inv(world[:,bear.parent[i]])@world[:,i]
    return np.concatenate([local,local[:1]])


def build(source,out):
    bear=Bear(source/'Original/grizzly-bear-rigged/grizzly-bear-rigged.glb')
    # Keep donor positions and transfers in the original coordinate space.
    with np.load(source/'Rig/BearMotion.npz') as old:
        payload={k:old[k] for k in ('names','bind','parent','pos','joints','weights')}
    if list(payload['names']) != bear.names or not np.allclose(payload['bind'],bear.bind):
        raise ValueError('Source and rig refer to different skeletons')
    payload.update({name:bake(bear,name) for name in GAITS})
    (out/'Rig').mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/'Rig/BearMotion.npz',**payload)


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
