"""V11 left-hand invocation. Preserve the authoritative 84/60 release.
Build the action from articulated V10 poses and two phases of the animated idle."""
import numpy as np
from scipy.interpolate import CubicSpline,PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation
import os
from pathlib import Path
r=Path(os.environ['SW_DIR'])/'Study'
rig=np.load(r/'rig.npz');b=rig['rest'];par=rig['parents'];names=rig['names'].tolist()
data=np.load(r/'source.npz');cast=data['SW_Cast01'];idle=data['SW_Idle']
N=186;lead=96
t=np.arange(N+1,dtype=float)
def smooth(x):
 x=np.clip(x,0.,1.);return x*x*x*(10.-15.*x+6.*x*x)
def rise(i,j):return smooth((t-i)/(j-i))
def arc(start,peak,end):
 return rise(start,peak)*(1-rise(peak,end))
def shape(seq):
 return np.asarray(seq,dtype=float)
def rotations(mat):
 return Rotation.from_matrix(mat.reshape(-1,3,3)).as_quat().reshape(*mat.shape[:-2],4)
def matrices(q):
 return Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape(*q.shape[:-1],3,3)
def sample(Q,times):
 # Interpolate rigid frames about their anatomical centres.
 a=np.arange(len(Q));P=Q@b
 center=CubicSpline(a,P[:,:,:3,3])(times)
 q=rotations(Q[:,:,:3,:3])
 q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(axis=-1)<0,-1.,1.),axis=0)[:,:,None]
 rot=matrices(CubicSpline(a,q)(times))
 g=np.tile(np.eye(4),(len(times),len(b),1,1))
 g[:,:,:3,:3]=rot;g[:,:,:3,3]=center-(rot@b[:,:3,3,None])[...,0]
 return g
def join(A,B,weight):
 # Local rotations and translations, preserving segment length even on the
 # moving idle overlap. Both input takes use an unscaled armature.
 def local(D):
  H=D@b;prev=H[:,par].copy();prev[:,0]=np.eye(4)
  return np.linalg.inv(prev)@H
 a=local(A);c=local(B);qu=rotations(a[:,:,:3,:3]);qv=rotations(c[:,:,:3,:3])
 qv*=np.where((qu*qv).sum(axis=-1)<0,-1.,1.)[:,:,None]
 w=weight[:,:,None]
 m=a.copy();m[:,:,:3,:3]=matrices(qu+(qv-qu)*w)
 m[:,:,:3,3]+=w*(c[:,:,:3,3]-a[:,:,:3,3])
 for j,i in enumerate(par):
  if i>=0:m[:,j]=m[:,i]@m[:,j]
 return m@np.linalg.inv(b)
# Anticipation -> lifting arc -> slight suspension -> fast push -> floating recovery.
clock=PchipInterpolator([0,12,20,34,48,59,69,74,78,84,88,95,106,123,138,155,176,186],
 [0,9,18,33.5,43.7,48.6,55.3,66.,73.,84.,89.,92.5,96.,104.,114.,125.,142.,150.])(t)
left=list(range(8,31))+list(range(149,169));right=list(range(31,54))+list(range(169,189))
A=sample(cast,clock)
# The supporting hand starts earlier, then follows the working arm on the return.
delay=2.9*arc(9,33,64)-3.8*arc(58,80,102)+4.4*arc(95,128,176)
A[:,right]=sample(cast,clock+delay)[:,right]
def pivot(D,j):return (D[:,j]@b[j])[:,:3,3]
def orient(anchor,axis,angles,subset):
 centers=pivot(A,anchor)
 V=np.array(axis,dtype=float);V/=np.linalg.norm(V)
 R=Rotation.from_rotvec(np.radians(angles)[:,None]*V).as_matrix()
 A[:,subset,:3,:3]=R[:,None]@A[:,subset,:3,:3]
 T=A[:,:,:3,3]
 T[:,subset]=centers[:,None]+np.einsum('fij,fkj->fki',R,T[:,subset]-centers[:,None])
# Lead from the sternum, let the chin follow. The wrist traces an outwards
# crescent on withdrawal, with the elbow folding before the fingertips fall.
whole=list(range(len(names)))
bow=arc(0,16,40);floatup=arc(17,53,83);coil=arc(51,73,85);strike=arc(76,85,101)
brake=arc(85,99,126);release=arc(94,125,162);sway=arc(120,150,186)
A[:,:,0,3]+=(-.024*bow+.045*floatup+.038*coil-.028*strike-.065*release+.018*sway)[:,None]
A[:,:,1,3]+=(.016*bow+.041*coil-.052*strike+.034*brake-.014*release)[:,None]
A[:,:,2,3]+=(-.013*bow+.039*floatup-.018*coil+.029*strike+.054*brake+.053*release-.018*sway)[:,None]
orient(0,[0,0,1],-3*bow+4*floatup-5*coil+3*strike+4.4*release-1.6*sway,whole)
upper=list(range(1,55))+list(range(149,201))
orient(1,[0,1,0],-2.5*bow+3.5*floatup-2*coil-1.4*brake+4.1*release-1.6*sway,upper)
orient(2,[1,0,0],3.5*bow-3.7*coil+2*strike-3*brake+2.8*release,upper[1:])
orient(4,[0,0,1],-6*arc(9,26,55)+5*arc(39,62,83)-5.5*arc(82,107,145)+3.8*arc(117,150,184),[4,5,6,7])
orient(4,[1,0,0],-3.4*arc(38,61,81)+5*arc(81,94,117)-3.8*arc(98,126,154)+2*arc(133,153,176),[4,5,6,7])
def rail(side,anchor,axis,deg):
 # Transfer the same gesture to the inner return, outer shell and ornament.
 chain=(list(range(9,31))+list(range(149,169))) if side==1 else (list(range(32,54))+list(range(169,189)))
 orient(anchor,axis,deg,chain)
rail(1,9,[0,0,1],-4*bow+7*arc(20,44,63)-8*coil+14*arc(88,114,154)+2*sway)
rail(1,9,[0,1,0],3*bow-3*arc(25,49,71)+2.8*coil-5*brake-5.4*release+2.5*sway)
rail(-1,32,[0,0,1],-4*bow-6*arc(28,53,83)+5*brake+5*release)
rail(-1,32,[0,1,0],3*arc(13,41,71)-2.7*coil+4.8*arc(80,96,122)-3.1*release)
# Repair shoulder origins after offsetting the counter-arm time.
shift=point_shift=(A[:,3]@b[31])[:,:3,3]-pivot(A,31)
A[:,:,:3,3][:,right]+=shift[:,None,:]
# Preserve the shoulder's authored translation at rest, including the moving idle.
# Re-angle hand flexion around the MCP row. The radius and wrist helper channels
# are derived from the final rotations by rebind.py.
for side,h,el,k in [(1,11,10,0),(-1,34,33,5)]:
 axis=b[h+10,:3,3]-b[h+4,:3,3];axis/=np.linalg.norm(axis)
 force=side*(3*arc(10+k,27+k,52+k)-4*arc(51+k,69+k,85+k)+3.7*arc(84+k,101+k,122+k)-5.4*arc(104+k,135+k,163+k)+2*arc(129+k,157+k,179+k))
 R=Rotation.from_rotvec(np.radians(force)[:,None]*axis).as_matrix()
 F=A[:,el,:3,:3];M=F@R@F.transpose(0,2,1)
 C=pivot(A,h);T=A[:,:,:3,3]
 take=slice(h,h+16)
 A[:,take,:3,:3]=M[:,None]@A[:,take,:3,:3]
 T[:,take]=C[:,None]+np.einsum('fij,fkj->fki',M,T[:,take]-C[:,None])
# Separate silk, train and pendulum time scales without delaying the cuff anchor.
for j,nm in enumerate(names):
 if not (nm.startswith('Hem') or 'Fold' in nm and nm.endswith('_1')):continue
 sleeve='Fold' in nm
 u=int(nm[-3])/9. if sleeve else int(nm[3])/6.
 v=1 if nm.startswith('Left') else -1
 p=pivot(A,j);drag=gaussian_filter1d(p,2.4,axis=0)-p-.85*np.gradient(p,axis=0)
 drag*=np.minimum(1,.033/(np.linalg.norm(drag,axis=1,keepdims=True)+1.e-8))
 drag[:,0]+=(.031*arc(85,101,134)-.021*arc(111,136,164))*(v if sleeve else 1)
 drag[:,1]+=(-.044*arc(76,94,118)+.036*arc(102,124,167))
 A[:,j,:3,3]+=u*u*drag*(.73 if sleeve else .45)
orient(54,[0,1,0],2.7*brake-2.9*release+1.75*sway-.7*arc(147,163,181),[54])
# Match the derivatives of the exact idle at both cuts. The GIF wraps from idle
# phase 94 to 96, and the engine resumes at idle phase 0 after the attack.
weights=np.zeros((N+1,len(names)))
for j,nm in enumerate(names):
 begin,end=117,176
 if j in left:begin,end=134,182
 if j in right:begin,end=116,173
 if j in (4,5,6,7):begin,end=132,181
 if nm.startswith('Hem') or 'Fold' in nm and nm.endswith('_1'):begin,end=137,182
 weights[:,j]=(1-rise(3,29))+rise(begin,end)
H=idle[np.where(t<60,t+lead,t-N).astype(int)%288]
C=join(A,H,weights)
C[:4]=H[:4];C[-5:]=H[-5:]
np.savez(r/'reactions.npz',SW_Cast01=C)
print('Cast',len(C),'Release at 84. Idle phases',lead,0)
