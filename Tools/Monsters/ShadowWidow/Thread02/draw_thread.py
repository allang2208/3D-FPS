"""Second attack motion design. Hanging needle and draw from the right side.
Units: source metres, 60 Hz. Authored against the V11 fitted rig, no controller change."""
from pathlib import Path
import os,sys,json
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
from concurrent.futures import ProcessPoolExecutor
r=Path(os.environ['SW_THREAD'])/'Study'
base=Path(os.environ['SW_V11'])/'Study'
rig=np.load(base/'rig.npz');b=rig['rest'];parent=rig['parents'];names=rig['names'].tolist()
idle=np.load(base/'source.npz')['SW_Idle']
N=204
t=np.arange(N+1,dtype=float)
def smooth(x):
 u=np.clip(x,0.,1.);return u*u*u*(10-15*u+6*u*u)
def edge(i,j):return smooth((t-i)/(j-i))
def span(i,j,k,h):return edge(i,j)*(1-edge(k,h))
def arc(i,j,k):return span(i,j,j,k)
def spin(A,pivot,ids,axes,degrees,local=-1):
 axis=np.array(axes,dtype='d')
 axis/=np.linalg.norm(axis)
 B=Rotation.from_rotvec(np.radians(degrees)[:,None]*axis).as_matrix()
 if local>=0:
  q=A[:,local,:3,:3];B=q@B@q.transpose(0,2,1)
 C=(A[:,pivot]@b[pivot])[:,:3,3,None].transpose(0,2,1)
 pos=A[:,:,:3,3];rot=A[:,:,:3,:3]
 pos[:,ids]=C+np.einsum('fij,fkj->fki',B,pos[:,ids]-C)
 rot[:,ids]=B[:,None]@rot[:,ids]
def unit(x):return x/np.linalg.norm(x)
def action():
 # Enter from the last 204 frames of an actual idle. The release point is a
 # stationary target, so the two hands can perform a counter-pull.
 A=idle[84:].astype('d').copy()
 dip=arc(2,17,42);raiseArm=span(8,46,73,88)
 hold=span(68,85,142,159);drop=arc(75,85,99)
 feel=arc(88,111,146);brace=arc(113,142,151)
 draw=span(141,151,155,191);tail=arc(153,172,201)
 breath=span(17,50,140,168)
 allbones=list(range(len(names)));upper=list(range(1,55))+list(range(149,201))
 A[:,:,2,3]+=(-.038*dip+.105*raiseArm-.052*drop+.047*feel+.042*brace+.107*draw-.019*tail)[:,None]
 A[:,:,0,3]+=(-.034*dip+.066*raiseArm-.032*hold+.060*draw)[:,None]
 A[:,:,1,3]+=(.053*raiseArm-.12*hold-.032*drop+.17*draw-.036*tail)[:,None]
 spin(A,0,allbones,[0,0,1],-5*dip+9*raiseArm+6*hold-7*draw+2*tail)
 spin(A,1,upper,[1,0,0],7*dip-4*raiseArm+6*drop+5*brace-10*draw+2*tail)
 spin(A,2,upper[1:],[0,0,1],6*breath+5*hold-8*draw)
 spin(A,4,[4,5,6,7],[0,0,1],12*arc(5,29,64)-9*hold+8*draw)
 spin(A,4,[4,5,6,7],[1,0,0],5*dip-9*raiseArm+10*drop+5*hold-4*draw)
 R=list(range(32,54))+list(range(169,189));L=list(range(9,31))+list(range(149,169))
 # The right wrist lifts the thread, presses the eye closed, then reels back.
 spin(A,32,R,[0,1,0],35*raiseArm+23*hold-7*drop+6*brace+16*draw-3*tail)
 spin(A,32,R,[0,0,1],23*raiseArm+42*hold+6*brace-8*draw)
 spin(A,9,L,[0,1,0],-10*raiseArm+6*drop-12*feel-23*draw-4*tail)
 spin(A,9,L,[0,0,1],-6*dip-15*raiseArm+11*hold+8*draw)
 for side,sg,arm,el,palm,cloth in [('Right',-1,32,33,34,169),('Left',1,9,10,11,149)]:
  right=sg<0
  handchain=list(range(el,palm+20))
  bend=(26*raiseArm+1.5*hold-13*drop+5*feel+24*draw-4*tail) if right else (-7*raiseArm-11*draw)
  yaw=(16*raiseArm+10*hold-4*drop+24*draw) if right else (-10*raiseArm+6*feel-8*draw)
  spin(A,el,handchain,[0,1,0],bend)
  spin(A,el,handchain,[0,0,1],yaw)
  for st in range(5,10):
   coeff=float(smooth((st-4)/5.))
   region=[cloth+2*st,cloth+2*st+1]
   spin(A,el,region,[0,1,0],bend*coeff*.51)
   spin(A,el,region,[0,0,1],yaw*coeff*.64)
  u=unit(b[palm,:3,3]-b[el,:3,3]);v=b[palm+10,:3,3]-b[palm+4,:3,3];v=unit(v-u*np.dot(v,u))
  twist=sg*(5*raiseArm-6*hold+6*draw)
  flex=sg*(8*raiseArm+11*drop-5*hold+8*draw-4*tail) if right else sg*(3*raiseArm-6*draw)
  spin(A,palm,list(range(palm,palm+16)),u,twist,el)
  spin(A,palm,list(range(palm,palm+16)),v,flex,el)
  for j,weight in enumerate([.26,.62,.92,1.]):
   k=palm+16+j;spin(A,palm,[k],u,twist*weight,el)
   if j==3:spin(A,palm,[k],v,.47*flex,el)
  for digit,gain,delay in [('Thumb',.47,0),('Index',.51,0),('Middle',.81,1),('Ring',.93,2),('Pinky',.90,3)]:
   first=names.index('mixamorig:'+side+'Hand'+digit+'1')
   shut=span(137+delay,149+delay,155+delay,184+delay)
   # The index leads the downward prick. Pinky and ring finger take up slack last.
   val=(6*raiseArm-6*drop+1*hold+21*shut) if right else (7*dip+3*raiseArm-4*hold-3*draw)
   if digit=='Index' and right:val+=10*raiseArm-9*hold
   for j,w in enumerate([.74,.84,.41]):
    spin(A,first+j,list(range(first+j,first+3)),v,sg*val*gain*w,palm)
  for j in range(10):
   h=cloth+2*j+1;top=h-1
   prior=(A[:,top]@b[top])[:,:3,3];end=(A[:,h]@b[h])[:,:3,3]
   dr=end-prior;L0=np.linalg.norm(dr,axis=1,keepdims=True)
   hanging=np.array([sg*.26,.095,-1]);desired=L0*unit(hanging)
   lag=gaussian_filter1d(prior,2.3,axis=0)-prior-np.gradient(prior,axis=0)*1.20
   amt=(.34+.44*(j/9.)**1.6)*span(4,36,155,200)
   A[:,h,:3,3]+=amt[:,None]*(desired-dr+.6*lag)
 for j in range(12):
  c=np.sin(j*np.pi/6)
  A[:,189+j,2,3]+=abs(c)**2*((.086*raiseArm+.054*hold+.044*draw) if c<0 else (.025*raiseArm+.048*draw))
 spin(A,54,[54],[0,1,0],4*raiseArm-3*drop-4*brace+6*draw-2*tail,3)
 for i in range(65,149):
  k=int(names[i][3])/6.
  A[:,i,1,3]+=k*k*(.022*raiseArm+.066*drop+.044*hold-.125*draw+.04*tail)
  A[:,i,2,3]+=k*k*(.034*dip+.045*drop+.043*tail)
 A[:3]=idle[84:87];A[-3:]=idle[-3:]
 return A
def relief(side):
 # Use V11 skin envelopes and four existing rail stations per side.
 import bias
 S=np.load(r/'raw.npy');h,*extra=st=bias.model(side)
 F=np.unique(np.r_[np.arange(0,N+1,6),np.arange(72,99,3),np.arange(138,160,3),N])
 data=np.stack([bias.solve(S[i],st) for i in F]);z=gaussian_filter1d(CubicSpline(F,data)(t),1.2,axis=0)
 z*=span(3,20,181,201)[:,None,None]
 sub=S[:,h].copy()
 for j,k in enumerate(h):
  old=sub[:,j,:3,:3].copy()
  Q=Rotation.from_rotvec(z[:,j,3:]).as_matrix()@old
  sub[:,j,:3,:3]=Q
  sub[:,j,:3,3]+=z[:,j,:3]+(old-Q)@b[k,:3,3]
 return h,sub
if __name__=='__main__':
 A=action()
 np.save(r/'raw.npy',A)
 with ProcessPoolExecutor(2) as pool:
  for h,q in pool.map(relief,['Right','Left']):A[:,h]=q
 np.savez(r/'reactions.npz',SW_Suture02=A)
 print('SUTURE',len(A),flush=True)
