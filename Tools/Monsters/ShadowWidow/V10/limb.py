"""V10. Continuous anatomical frames for hand, cuff, bell and yoke."""
import numpy as np,os
from pathlib import Path
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
from math import pi,sin,cos,radians
r=Path(os.environ['SW_DIR'])/'Study'
rig=np.load(r/'poses.npz');b=rig['rest'].astype(float);names=rig['names'].tolist()
src=np.load(Path(os.environ['SW_V9'])/'Study/reactions.npz')['SW_Cast01']
idle=src[0]
def unit(x):return x/np.linalg.norm(x)
def rot(axis,deg):return Rotation.from_rotvec(unit(axis)*radians(deg)).as_matrix()
def point(g,x):return g[:3,:3]@x+g[:3,3]
def mat(R,q,p):
 m=np.eye(4);m[:3,:3]=R;m[:3,3]=p-R@q;return m
def mix(A,B,f):
 if f==0:return A
 if f==1:return B
 return A@Rotation.from_rotvec(Rotation.from_matrix(A.T@B).as_rotvec()*f).as_matrix()
def frame(u):
 v=unit(u);w=unit(np.cross(v,[0.,0.,1.]))
 return np.column_stack([v,w,np.cross(v,w)])
def soft(t):
 v=max(0.,min(1.,t));return v*v*(3.-2.*v)
def pulse(t,i,j,k,l):return soft((t-i)/(j-i))*(1.-soft((t-k)/(l-k)))
def cast(f,g):
 def p(i,j,k,l):return pulse(f,i,j,k,l)
 w=p(0,25,111,150);rise=p(13,56,71,88);aim=p(70,84,92,135);lift=p(10,50,103,145)
 echo=p(84,97,99,123);catch=p(0,15,17,42)
 for side,sg in [('Left',1),('Right',-1)]:
  main=sg>0;pre='mixamorig:'+side
  def bone(n):return names.index(pre+n)
  sh,ar,fr,hd=[bone(k) for k in ['Shoulder','Arm','ForeArm','Hand']]
  A,E,H=[b[i,:3,3] for i in [ar,fr,hd]]
  AB=unit(E-A);EH=unit(H-E)
  near=point(g[sh],A)
  # Resolve elevation and azimuth first; never linearly interpolate the origins of rotation.
  if main:
   e1=-43-7*catch+55*rise+42*aim+6*echo
   e2=-26+7*catch+88*rise+42*aim+3*echo
   a1=16+8*catch-5*rise+39*aim
   a2=37+10*catch+3*rise+40*aim
  else:
   e1=-54+25*rise+42*aim+6*catch
   e2=-40+29*rise+35*aim+5*echo
   a1=9+12*catch-17*rise-22*aim
   a2=26-20*rise-19*aim
  def basis(v,ang,az):
   c=cos(radians(ang));z=sin(radians(ang));k=radians(az)
   return frame(np.array([sg*c*cos(k),-c*sin(k),z]))@frame(v).T
  U=mix(idle[ar,:3,:3],basis(AB,e1,a1),w)
  F=mix(idle[fr,:3,:3],basis(EH,e2,a2),w)
  g[ar]=mat(U,A,near);el=point(g[ar],E)
  g[fr]=mat(F,E,el);hand=point(g[fr],H)
  across=b[bone('HandPinky1'),:3,3]-b[bone('HandIndex1'),:3,3]
  across=unit(across-EH*np.dot(across,EH));perp=unit(np.cross(EH,across))
  # Twist on radius axis, flex around MCP row. Offset only rotations relative to the forearm.
  twist=(5-14*rise+10*aim-5*echo if main else -6+7*rise+2*aim)
  flex=sg*(3+7*catch+7*rise-21*aim+4*echo if main else 6+4*rise+3*aim)
  dev=sg*(-2.6*rise+3.4*aim)
  R=rot(EH,twist)@rot(across,flex)@rot(perp,dev)
  handrel=mix(idle[fr,:3,:3].T@idle[hd,:3,:3],R,w)
  g[hd]=mat(F@handrel,H,hand)
  q=Rotation.from_matrix(handrel).as_quat()
  twistAngle=np.degrees(2*np.arctan2(q[:3]@EH,q[3]));twistAngle=(twistAngle+180)%360-180
  tw=rot(EH,twistAngle)
  for label,ratio in [('ProximalRoll',.26),('Pronation',.62),('DistalRoll',.92),('WristArc',1.)]:
   j=names.index('SW_'+side+label)
   g[j]=mat(F@(rot(EH,twistAngle*ratio) if label!='WristArc' else mix(tw,handrel,.47)),H,hand)
  for digit,coeff,spread,dt in [('Middle',.84,0,1),('Index',.58,-1,0),('Ring',.97,.55,2),('Pinky',1.1,.94,3),('Thumb',.31,-.73,1)]:
   close=p(10+dt,47+dt,70+dt,84+dt);fan=p(74+dt,84+dt,89+dt,109+dt)
   val=coeff*((4+8*close-13*fan+4*echo) if main else (6+5*catch-3*rise+6*aim))
   prev=hd
   for k,ratio in [(1,.71),(2,.89),(3,.44)]:
    j=bone('Hand'+digit+str(k))
    # Integrate down the chain, so finger lengths and phalanx hinges are preserved.
    extra=rot(across,sg*val*ratio)
    if k==1:extra=extra@rot(perp,sg*spread*(1.6+5.6*fan))
    local=mix(idle[prev,:3,:3].T@idle[j,:3,:3],extra,w)
    g[j]=mat(g[prev,:3,:3]@local,b[j,:3,3],point(g[prev],b[j,:3,3]));prev=j
  # A transported upper rail and a gravity rail per sleeve. Roll of the hand cannot
  # drag the silk. Angular bend enters only beyond the elbow.
  for j,t in enumerate([0,.14,.28,.42,.56,.69,.76,.85,.93,1.]):
   k=names.index(side+'Fold%d_0'%j);h=k+1
   anchor=b[k,:3,3];tip=b[h,:3,3]
   blend=soft((t-.55)/.48)
   Q=mix(U,F,blend*.68)
   pos=point(g[ar] if t<=.76 else g[fr],anchor)
   pos+= (1-w)*(point(idle[k],anchor)-point(idle[ar] if t<=.76 else idle[fr],anchor))
   sideAxis=g[3,:3,0]*sg
   lead=soft((el[2]-near[2]+.20)/.25)
   fix=w*lead
   pos+=sideAxis*(.053*fix*max(0.,1-t/.53)**2)
   Q=mix(idle[k,:3,:3],Q,w)
   g[k]=mat(Q,anchor,pos)
   drop=tip-anchor
   direction=unit(np.array([sg*(.25-.13*rise+.05*(1-t)),.06+(.19*aim if main else .09*rise),-1.]))
   unweighted=point(idle[h],tip)-point(idle[k],anchor)
   hanging=unweighted*(1-w)+w*direction*np.linalg.norm(drop)
   Q2=mix(idle[h,:3,:3],Q,w)
   under=pos+hanging
   # The axilla lies outside the chest through the entire shoulder swing.
   root=point(g[3],np.array([0,.02,1.32]))
   correction=max(0.,.256-.14*t-np.dot(under-root,sideAxis))
   under+=sideAxis*fix*correction*max(0.,1-t/.50)
   under[2]-=.030*fix*max(0.,1-t/.5)
   g[h]=mat(Q2,tip,under)
  for j in range(12):
   alpha=sin(pi*j/6)*sg
   if alpha<=0:continue
   k=names.index('Mantle_'+str(j));pt=b[k,:3,3]
   delta=point(idle[k],pt)-point(idle[3],pt)
   d=el-near
   lead=soft((d[2]+.29)/.44)
   goal=point(g[3],pt)+(1-w)*delta+w*alpha**1.45*np.array([sg*(.014+.021*aim),.22*d[1],.036+.18*lead])
   g[k]=mat(mix(idle[k,:3,:3],g[3,:3,:3],w),pt,goal)
 return g
if __name__=='__main__':
 out=np.stack([cast(f,g.copy()) for f,g in enumerate(src)])
 # Inertial secondary motion of free edges. No low-pass of driven wrists or elbow anchors.
 for i,n in enumerate(names):
  if not ('Fold' in n and n.endswith('_1')):continue
  u=int(n[-3])/9
  y=(out[:,i,:3,:3]@b[i,:3,3])+out[:,i,:3,3]
  off=gaussian_filter1d(y,2.0,axis=0,mode='nearest')-y
  vel=np.gradient(y,axis=0)
  delta=.56*off-1.4*vel
  out[:,i,:3,3]+=delta*(.16+.66*u**2)*np.minimum(1,.072/(np.linalg.norm(delta,axis=1,keepdims=True)+1e-8))
 out[0]=out[-1]=idle
 np.save(r/'cast_base.npy',out)
 np.savez(r/'reactions.npz',SW_Cast01=out)
