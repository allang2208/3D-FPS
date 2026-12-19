"""Game conversion. Use the approved take of each role, one shared Manny hierarchy and centimetre motion."""
from pathlib import Path
import os,sys,json
os.environ['OPENBLAS_NUM_THREADS']='5'
os.environ['OMP_NUM_THREADS']='5'
tool=Path(__file__).resolve().parent
project=tool.parents[1]
job=project/'Work'/tool.name
export=job/'Export'
sys.path.insert(0,str(tool.parent/'DE50X_Thumb_R12_20261217'))
from base12 import *
from thumb11 import RAW
r7=w7
chosen=dict(idle=r7,equip=root11,inspect=w10,reload=w9,empty=root12,fire=w9,last=w9)
names_map=dict(equip='equip_charge',inspect='inspect',reload='reload',empty='reload_empty',fire='fire',last='fire_last',idle='idle')
arm=np.load(job/'single.npz')
names=arm['names'].tolist()
parents=arm['parents'].tolist()
rig=arm['rest'].copy()
rig[:,:3,3]*=100
armidx=np.array([names.index(n) for n in bones])
raw_basis=np.array(meta['rigid_corrections'])
T=np.array(meta['v9_bind_origins'])
align=mat(raw_basis,bind[:,:3,3]-mv(raw_basis,T))
chain=inv(bind)@align
# One unit conversion and a proper basis change (+Y R12 -> -Y Blender pistol).
D=mat(np.diag([-1.,-1.,1.]))
origin=np.array([-.11,38.95,-10.08])
def take(n):
    return np.load(chosen[n]/('idle/motion.npz' if n=='idle' else n+'.npz'))
def frame_camera(m):
    return D@mat(CAM)@inv(m[:,5])
def sample(n):
    d=take(n);step=6 if n=='idle' else 3
    return d['m'][::step],d['bones'][::step],np.load(chosen[n]/n/'evaluated.npy','r')[::step]
def section(n):
    if n=='Shell':return np.load(root11/'Shell.npz')
    return np.load(prior/(n+'.npz'))
catch=np.load(root11/'lever.npz')
trigger=np.load(w9/'fire/trigger.npz')
slot=mat(Rotation.from_euler('x',-13.7,degrees=True).as_matrix(),[-.11,34.425,-20.5])
def get_steps(n,count):
    release=catch[n] if n=='last' else catch['track'] if n=='empty' else np.zeros(count*3)
    press=np.load(w9/n/'trigger.npz')['track'] if n in ('fire','last') else np.zeros(count*3)
    return release[::3],press[::3]
