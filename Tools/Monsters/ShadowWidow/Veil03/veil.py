"""Veil 03. Draw a thread from each flame, stretch both and press forward.
Units: source metres, 60 Hz. Authored against the V11 fitted rig, no controller change."""
from pathlib import Path
import os,sys,json
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
from concurrent.futures import ProcessPoolExecutor
r=Path(os.environ['SW_DIR'])/'Study'
base=Path(os.environ['SW_V11'])/'Study'
rig=np.load(base/'rig.npz');b=rig['rest'];parent=rig['parents'];names=rig['names'].tolist()
idle=np.load(base/'source.npz')['SW_Idle']
N=270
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
# Reuse the existing two-sided sleeve root solver with the fitted V11 body.
sys.path.insert(0,os.environ['SW_THREAD_TOOL'])

def trail(q,frequency,damping):
 # Semi-implicit 480 Hz angular response, sampled on the original action clock.
 h=1/480
 w=frequency*2*np.pi
 p=q[0].copy(); v=np.zeros_like(p); out=[p.copy()]
 for start,end in zip(q,q[1:]):
  for i in range(1,9):
   target=start+(end-start)*(i/8)
   v+=h*(w*w*(target-p)-2.*damping*w*v)
   p+=h*v
  out.append(p.copy())
 return np.array(out)

def action():
 A=idle[-(N+1):].astype('d').copy()
 dip=arc(3,15,37); inhale=span(12,57,75,97); coil=arc(56,76,85)
 push=span(75,85,91,118); brake=arc(85,96,119)
 conduct=span(86,113,148,212); loose=arc(129,167,203)
 after=arc(182,216,262); relax=arc(206,236,265)
 full=list(range(len(names)));upper=list(range(1,55))+list(range(149,201))
 # Rise, load the palms, throw the weight forward and ride the receding front.
 heave=-.044*dip+.144*inhale+.021*coil-.073*push+.109*conduct+.038*loose-.021*after
 thrust=.056*inhale+.092*coil-.181*push-.079*conduct+.024*after
 A[:,:,2,3]+=heave[:,None]
 A[:,:,1,3]+=thrust[:,None]
 A[:,:,0,3]+=(-.037*dip+.032*inhale-.022*brake+.042*loose)[:,None]
 spin(A,0,full,[0,0,1],-5*dip+6*arc(14,34,65)-4*coil+3*brake+4*loose-2*after)
 spin(A,1,upper,[1,0,0],5*dip-5*inhale-6*coil+10*push+2*conduct-2*loose+3*after)
 spin(A,2,upper[1:],[0,0,1],5*arc(8,28,47)-6*arc(30,54,83)+4*arc(94,140,183))
 spin(A,4,[4,5,6,7],[0,0,1],11*arc(4,20,40)-13*arc(16,39,69)+6*loose)
 spin(A,4,[4,5,6,7],[1,0,0],6*dip-8*inhale+7*push-5*loose+4*after)
 for side,sg,arm,el,palm,cloth in [('Right',-1,32,33,34,169),('Left',1,9,10,11,149)]:
  # One hand picks up the right thread six frames ahead of the left. Both
  # palms strike together. The high hand yields last while the mantle settles.
  delay=0 if sg<0 else 6
  high=span(8+delay,46+delay,70,87)
  pluck=arc(8+delay,22+delay,48+delay)
  separate=arc(26+delay,58+delay,82)
  ride=span(87,110+delay,146+delay,206+delay*2)
  lag=arc(155+delay,189+delay*2,239+delay)
  late=arc(214+delay,233+delay,263)
  travel=list(range(arm,palm+20))+list(range(cloth,cloth+20))
  elbowchain=list(range(el,palm+20))
  angle=(43 if sg<0 else 31)*high+10*pluck+5*separate+6*coil+(28 if sg<0 else 18)*push
  angle+=((20 if sg<0 else 21)*ride+(6 if sg<0 else -5)*lag-3*late-4*dip)
  reach=19*pluck+14*high-12*separate+8*coil+39*push+21*ride+8*lag-3*late
  spin(A,arm,travel,[0,1,0],-sg*angle)
  spin(A,arm,travel,[0,0,1],-sg*reach)
  bend=-sg*(5*pluck+12*high+14*coil-3*push+5*ride-5*lag)
  yaw=-sg*(18*pluck+8*high-8*separate+18*coil+11*push+9*ride-6*lag)
  spin(A,el,elbowchain,[0,1,0],bend)
  spin(A,el,elbowchain,[0,0,1],yaw)
  for st in range(5,10):
   q=float(smooth((st-4)/5.))
   pair=[cloth+2*st,cloth+2*st+1]
   spin(A,el,pair,[0,1,0],bend*.56*q)
   spin(A,el,pair,[0,0,1],yaw*.64*q)
  u=unit(b[palm,:3,3]-b[el,:3,3])
  v=b[palm+10,:3,3]-b[palm+4,:3,3];v=unit(v-u*np.dot(v,u))
  roll=sg*(7*pluck+9*high-9*coil-10*push-5*ride+5*lag)
  flex=sg*(8*pluck-6*separate+9*coil-12*push+5*brake-3*ride+5*lag)
  spin(A,palm,list(range(palm,palm+16)),u,roll,el)
  spin(A,palm,list(range(palm,palm+16)),v,flex,el)
  for j,weight in enumerate([.26,.62,.92,1.]):
   k=palm+16+j;spin(A,palm,[k],u,roll*weight,el)
   if j==3:spin(A,palm,[k],v,.47*flex,el)
  for digit,gain,offset in [('Thumb',.37,0),('Index',.34,0),('Middle',.55,1),('Ring',.84,2),('Pinky',.98,3)]:
   first=names.index('mixamorig:'+side+'Hand'+digit+'1')
   gather=span(13+delay+offset,24+delay+offset,70+offset,83+offset)
   unfurl=span(77+offset,86+offset,113+offset,164+offset)
   val=gain*(14*gather+9*coil-9*unfurl+4*lag+3*late)
   for j,w in enumerate([.70,.88,.48]):
    spin(A,first+j,list(range(first+j,first+3)),v,sg*val*w,palm)
  for j in range(10):
   h=cloth+2*j+1;top=h-1
   prior=(A[:,top]@b[top])[:,:3,3];end=(A[:,h]@b[h])[:,:3,3]
   dr=end-prior;L0=np.linalg.norm(dr,axis=1,keepdims=True)
   hanging=np.array([sg*.25,.10,-1])
   swing=trail(prior,4.2-.10*j,.86)-prior
   motion=L0*unit(hanging)+swing*.44
   desired=L0*motion/np.maximum(np.linalg.norm(motion,axis=1,keepdims=True),1.e-6)
   amt=(.33+.46*(j/9.)**1.62)*span(4,42,206,264)
   q=dr+amt[:,None]*(desired-dr)
   A[:,h,:3,3]+=L0*q/np.maximum(np.linalg.norm(q,axis=1,keepdims=True),1.e-6)-dr
 for j in range(12):
  c=np.sin(j*np.pi/6)
  A[:,189+j,2,3]+=abs(c)**2*((.068*inhale+.063*push+.047*conduct) if c<0 else (.037*inhale+.045*conduct))
 response=span(3,26,224,266)
 swing=trail(5*inhale+6*coil-10*push-3*conduct+2*after,2.15,.52)*response
 spin(A,54,[54],[1,0,0],swing,3)
 spin(A,54,[54],[0,1,0],trail(-4*pluck+5*separate-4*coil+4*loose,2.35,.56)*response,3)
 sway=(trail(thrust,2.1,.83)-thrust)*response
 for i in range(65,149):
  k=int(names[i][3])/6.
  A[:,i,1,3]+=k*k*(.55*sway+.048*push+.032*conduct-.024*after)
  A[:,i,2,3]+=k*k*(.033*dip+.071*push+.023*after)
 A[:3]=idle[-N-1:-N+2];A[-3:]=idle[-3:]
 return A

def relief(side):
 import bias
 S=np.load(r/'raw.npy');h,*extra=st=bias.model(side)
 F=np.unique(np.r_[np.arange(0,N+1,6),np.arange(69,108,3),N])
 data=np.stack([bias.solve(S[i],st) for i in F])
 z=gaussian_filter1d(CubicSpline(F,data)(t),1.2,axis=0)
 z*=span(3,18,249,267)[:,None,None]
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
 np.savez(r/'reactions.npz',SW_Veil03=A)
 print('VEIL',len(A),flush=True)
