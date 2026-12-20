"""Author on the V6 skeleton, in metres and seconds, Z up, -Y forward.
Compose thorax, head, scapula, fingers, cloth cages and contact support as separate layers."""
from pathlib import Path
import os,sys,json
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from math import sin,cos,pi,tau,exp,radians
from functools import lru_cache

base=Path(os.environ['SW_DIR']);r=base/'Study'
lib=dict(np.load(r/'poses.npz'))
names=lib['names'].tolist();idx={n:i for i,n in enumerate(names)}
rest=lib['rest'].astype('d');parent=lib['parents']
I=np.eye(4);sk='mixamorig:'
def T(x):
 m=I.copy();m[:3,3]=x;return m
def R(x=0,y=0,z=0):
 m=I.copy();m[:3,:3]=Rotation.from_euler('xyz',(x,y,z),degrees=True).as_matrix();return m
def at(p,q):return T(p)@q@T(-p)
def pt(g,n):return (g[idx[n]]@rest[idx[n]])[:3,3]
def blend(a,b,u):
 # Rigid shortest-arc blend of batches of motion transforms.
 u=np.asarray(u,dtype='d')
 if u.ndim==0:
  if u<=0:return a.copy()
  if u>=1:return b.copy()
 shape=np.broadcast_shapes(u.shape,a.shape[:-2],b.shape[:-2])
 a=np.broadcast_to(a,(*shape,4,4));b=np.broadcast_to(b,(*shape,4,4));u=np.broadcast_to(u,shape)
 A=a.reshape(-1,4,4);B=b.reshape(-1,4,4);w=u.reshape(-1,1)
 out=A.astype('d');out[:,:3,3]+=(B[:,:3,3]-A[:,:3,3])*w
 q=Rotation.from_matrix(A[:,:3,:3]);rel=q.inv()*Rotation.from_matrix(B[:,:3,:3])
 out[:,:3,:3]=(q*Rotation.from_rotvec(rel.as_rotvec()*w)).as_matrix()
 return out.reshape(a.shape)
def sm(x):
 t=min(1.,max(0.,x));return t*t*(3-2*t)
def ease(x,a,b):return sm((x-a)/(b-a))
def pulse(x,a,b,c):return ease(x,a,b)*(1-ease(x,b,c))
def sat(x):return min(1.,max(0.,x))
@lru_cache(maxsize=256)
def curve(keys):return PchipInterpolator(*zip(*keys),extrapolate=False)
def k(t,*keys):
 return float(curve(keys)(max(keys[0][0],min(keys[-1][0],t))))
def spring(t,w,d):
 return sin(w*max(t,0))*exp(-max(t,0)*d)
IDLE=lib['SW_Idle'][0].astype('d')
hips=rest[0,:3,3];chest=idx[sk+'Spine2']
H0=IDLE[0];hip0=pt(IDLE,sk+'Hips')
B=np.linalg.inv(H0)@IDLE
inv=lib['SW_Invocation'].astype('d')
# Use the fitted ranges of the existing arm as a constrained pose palette, not a replay.
reaches=np.linalg.inv(inv[:,chest:chest+1])@inv
arm0=np.linalg.inv(B[chest])@B
S=('Left','Right')
sides=[]
for side in S:
 sides.append(([idx[n] for n in names if n.startswith(sk+side) and ('Arm' in n or 'Shoulder' in n or 'Hand' in n) or n.startswith('SW_'+side)],
 [idx[n] for n in names if n.startswith(side+'Fold')]))
def getarm(lift):
 if lift<=0:return blend(arm0,reaches[0],sat(-lift))
 # Use an elbow solution from the sleeve fitting take. Blend about joint centres.
 target=reaches[26]
 g=blend(arm0,target,lift)
 for j in range(len(g)):
  if (('Hand' in names[j]) or names[j].endswith(('Arm','Shoulder')) or names[j].startswith('SW_')):
   p=parent[j]
   if p==chest or p<0:continue
   pivot=rest[j,:3,3]
   g[j,:3,3]=g[p,:3,3]+(g[p,:3,:3]-g[j,:3,:3])@pivot
 return g
def pose(state):
 # pitch positive faces down, shift axes in character space
 def v(n):return state.get(n,0.)
 pose=B.copy();G=I.copy()
 # Flex the spine progressively. The lower yoke follows the clavicle base.
 for n,c in [('Spine',.20),('Spine1',.33),('Spine2',.47)]:
  name=sk+n
  G=G@at(pt(B,name),R(c*v('curl'),c*v('lean'),c*v('twist')))
  pose[idx[name]]=G@B[idx[name]]
 h=at(pt(B,sk+'Neck'),R(v('nod')*.41,v('cant')*.36,v('gaze')*.39))
 h2=h@at(pt(B,sk+'Head'),R(v('nod')*.59,v('cant')*.64,v('gaze')*.61))
 pose[idx[sk+'Neck']]=G@h@B[idx[sk+'Neck']]
 for n in (sk+'Head',sk+'HeadTop_End','headfront'):pose[idx[n]]=G@h2@B[idx[n]]
 pose[idx['SW_Plumb']]=G@at(pt(B,'SW_Plumb'),R(v('bob'),v('pend'),0))@B[idx['SW_Plumb']]
 armposes=[]
 for si,side in enumerate(S):
  sign=(1,-1)[si];l=sk+side
  def z(key):return v(key+side[0])
  th=at(pt(B,l+'UpLeg'),R(z('hip'),sign*z('legout'),0))
  knee=th@at(pt(B,l+'Leg'),R(z('knee'),0,0))
  ankle=knee@at(pt(B,l+'Foot'),R(z('toe'),0,0))
  for n,g in [('UpLeg',th),('Leg',knee),('Foot',ankle),('ToeBase',ankle),('Toe_End',ankle)]:
   pose[idx[l+n]]=g@B[idx[l+n]]
  a=getarm(z('raise'))
  ax=pt(a,l+'Arm');el=pt(a,l+'ForeArm');wrist=pt(a,l+'Hand')
  shoulder=at(pt(a,l+'Shoulder'),R(0,-sign*z('shrug'),-sign*z('scap')))
  upper=shoulder@at(ax,R(z('sweep'),-sign*z('open'),-sign*z('reach')))
  fore=upper@at(el,R(z('elbow'),-sign*z('bend'),-sign*z('cross')))
  # Twist travels up the radius. Preserve the forearm and rotate the distal helpers incrementally.
  u=wrist-el;u/=np.linalg.norm(u)
  def roll(f):
   q=I.copy();q[:3,:3]=Rotation.from_rotvec(u*radians(z('rollarm')*f)).as_matrix()
   return fore@at(el,q)
  hand=roll(1)@at(wrist,R(z('flick'),sign*z('flex'),z('fan')))
  armposes.append(shoulder@a)
  bones,folds=sides[si]
  for j in bones:
   key=names[j]
   g=upper
   if key.endswith('Shoulder'):g=shoulder
   elif key.endswith('ForeArm') or key.startswith('SW_'):g=fore
   elif 'Hand' in key:g=hand
   if key.startswith('SW_'+side):
    g=roll(.29 if 'Proximal' in key else .65 if 'Pronation' in key else 1.)
    if 'WristArc' in key:g=g@at(wrist,R(z('flick')*.5,sign*z('flex')*.5,z('fan')*.5))
   pose[j]=G@B[chest]@g@a[j]
  for digit,scale in (('Index',.78),('Middle',.94),('Ring',1.09),('Pinky',1.17),('Thumb',.31)):
   J=I.copy()
   for part,fraction in [(1,.8),(2,1.),(3,.68)]:
    j=idx[l+'Hand'+digit+str(part)]
    p=(pose[j]@rest[j])[:3,3]
    q=pose[idx[l+'Hand']][:3,:3]
    q4=I.copy();q4[:3,:3]=q
    J=J@at(p,q4@R((z('spreadhand')*({'Index':-1.,'Pinky':1.,'Thumb':-1.2,'Ring':.36}.get(digit,0)) if part==1 else 0.),sign*z('grip')*fraction*scale,0)@np.linalg.inv(q4))
    pose[j]=J@pose[j]
  sleeve=G@B[chest]@blend(upper,fore,np.repeat([0.,0.,0.,0.,.06,.23,.4,.62,.88,1.],2))@a[folds]
  for j,mat in zip(folds,sleeve):
   frac=int(names[j].split('Fold')[1][0])/9
   if names[j].endswith('_1'):
    mat=T((.01*sign*z('flare')*frac,.01*z('lag')*frac,.01*z('fall')*frac))@mat
   pose[j]=mat
 for j in range(12):
  th=j*tau/12;sign=1 if sin(th)>0 else -1
  n=idx['Mantle_'+str(j)]
  ar=blend(armposes[1][n],armposes[0][n],.5+.5*sin(th))
  pose[n]=G@B[chest]@ar
 # Air flowing past the skirt moves from the waist down rather than changing the root scale.
 for i,level in enumerate([1.26,1.05,.82,.59,.36,.16,.024]):
  u=(1.26-level)/1.236
  w=sm(u)
  for j in range(12):
   th=j*tau/12;dx=sin(th);dy=-cos(th)
   n=idx['Hem%d_%d'%(i,j)]
   rad=.01*(v('spread')+.47*v('ripple')*sin(3*th-v('phase')+2*u))*w
   offs=np.array([dx*rad+.01*v('tailx')*w,dy*rad+.01*v('taily')*w,.01*w*(v('tailz')+v('ripple')*sin(2*th+v('phase')-2.64*u))])
   pose[n]=T(offs)@blend(I,G,.50 if i==0 else 0.)@B[n]
 H=T(np.array([v('x'),v('y'),v('z')]))@at(hip0,R(v('pitch'),v('bank'),v('yaw')))@H0@at(hips,R(0,0,v('roll')))
 return H@pose
