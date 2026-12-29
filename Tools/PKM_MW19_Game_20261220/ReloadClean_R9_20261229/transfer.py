"""Map the full native take to a fresh PKM bind. All positions are in cm."""
from source_rig import *
W=bind[root,:3,:3]/100.
relbind=(bind[:,:3,3]-bind[root,:3,3])@W
def apply(g,i,rot,p):
 g[:,i,:3,:3]=rot@bind[i,:3,:3];g[:,i,:3,3]=p
def mechanics(g,src,rel,B,O):
 # Source motions relative to the weapon, mapped onto the physical pivots of the target.
 def world(p):return O+carry(B,p)
 def relative(n):return T(B)@P@src[:,joint(n),:3,:3]
 def delta(n):
  A=relative(n);return A@A[0].T
 def place(i,Q,pt):apply(g,i,B@Q@W.T,world(pt))
 for i in range(root, len(names)):
  if i==root or parents[i]>=root:
   place(i,np.eye(3),relbind[i])
 cov=delta('j_upperreceiver')
 for nn,sn in [('PKM_Cover','j_upperreceiver'),('PKM_Tray','j_tray'),('PKM_Trigger','j_trigger'),('PKM_CarryHandle','j_carryinghandleclasp')]:
  i=idx(nn);place(i,delta(sn),relbind[i])
 j=idx('PKM_Latch');depress=ramp(2.1,2.22,2.29,2.4)+ramp(6.72,6.82,6.86,7.0)
 place(j,cov,relbind[99]+carry(cov,relbind[j]-relbind[99])+depress[:,None]*[0,.38,0])
 y=rel[:,joint('j_boltpull'),1];dy=np.clip((y-y[0])*.88,-13.8,.3)
 for jj in ['PKM_Charge','PKM_InnerCarrier','WPN_bolt']:
  i=idx(jj);place(i,np.eye(3),relbind[i]+dy[:,None]*[0,1,0])
 box=joint('j_mag1_rattler')
 Rbox=delta('j_mag1_rattler')
 boxP=rel[:,box]-rel[0,box]+relbind[102]
 for i in (102,151):place(i,Rbox,boxP)
 # The project lid is a full-length panel, while the source rotates a small feed flap.
 lidDelta=R.from_matrix(T(Rbox)@delta('j_ammoboxflap')).as_rotvec()
 cover=Rbox@R.from_rotvec(lidDelta*.25).as_matrix()
 for i in (103,152):place(i,cover,boxP+carry(Rbox,relbind[i]-relbind[102]))
 # Source links form a moving chain through the feed mouth. Map distance along
 # the visible run to 21 rigid cartridge stations, with their own link joints.
 belt=rel[:,[joint(f'j_b_{i:02d}') for i in range(1,17)]]
 guide=carry(T(Rbox)[:,None],belt-boxP[:,None])+relbind[102]
 # Native shift: the leader rolls down when the outgoing box drops; at
 # insertion the fresh belt is hanging, then is raised through the feed arc.
 phase=ramp(3.36,3.64,5.62,6.06)
 stations=np.arange(10)
 slot=(7.+phase[:,None]*7.85)-stations[None]*.855
 lo=np.clip(np.floor(slot).astype(int),0,14);up=lo+1
 rows=np.arange(len(times))[:,None]
 pts=guide[rows,lo]+(guide[rows,up]-guide[rows,lo])*(slot-lo)[...,None]
 target=relbind[109:130]
 shift=(target[:10]-pts[0])
 pts+=shift[None]*(1.-phase[:,None,None])
 # Interpolate the last few links into the internal stack.
 pins=np.tile(target,(len(g),1,1))
 pins[:,:10]=pts
 pins[:,8:10]=mix_belt(pins[:,8:10],target[8:10],np.array([.28,.64]))
 # Keep the lead round pinched on the thumb side of the index rather than riding over it.
 lift=ramp(5.56,5.75,5.80,5.96)
 pins[:,:6]+=lift[:,None,None]*np.linspace(1.,0.,6)[None,:,None]*[-.42,-1.25,-1.25]
 # Sample the line of the moving belt by the project cartridge pitch.
 # Extra stations are fed from the hidden stack, never stretched across the opening.
 pitch=np.r_[0,np.cumsum(magnitude(np.diff(target,axis=0)))]
 for frame in range(len(pins)):
  segment=pins[frame]
  length=np.r_[0,np.cumsum(magnitude(np.diff(segment,axis=0)))]
  sample=pitch.copy()
  sample[12:]=np.linspace(pitch[12],min(pitch[-1],length[-1]),9)
  pins[frame]=np.column_stack([np.interp(sample,length,col) for col in segment.T])
 points=boxP[:,None]+carry(Rbox[:,None],pins-relbind[102])
 for j in range(21):
  p=points[:,j];aa=max(j-1,0);bb=min(j+1,20)
  # Preserve the barrel-parallel axis of each round. Only its web rotates around Y.
  def guide_rotation(l,r):
   rest=target[r]-target[l];driven=pins[:,r]-pins[:,l]
   turn=np.arctan2(rest[2],rest[0])-np.arctan2(driven[:,2],driven[:,0])
   return Q(np.array([0.,1.,0.]),np.rad2deg(turn))
  deltaR=guide_rotation(aa,bb)
  for i in [109+j,154+j]:place(i,Rbox@deltaR,p)
  if j<20:
   a0=guide_rotation(j,j+1)
   for i in [130+j,175+j]:place(i,Rbox@a0,.5*(p+points[:,j+1]))
 place(150,cov,relbind[99]+carry(cov,relbind[150]-relbind[99]))
def mix_belt(a,b,t):return a+(b-a)*t[None,:,None]
def smooth_flight(M,weight):
 # Quaternion averaging on only the free swing. Keep the sampled contact clock unchanged.
 q=R.from_matrix(M).as_quat()
 q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0,-1.,1.))[:,None]
 return R.from_quat(mix(q,smooth(q,1.35,axis=0,mode='nearest'),weight)).as_matrix()
def hands(g,side,src,p,rel,B,O):
 short='le' if side=='l' else 'ri'
 J=lambda name:joint('j_'+name.replace('*',short))
 G=lambda name:idx(name+'_'+side)
 v=lambda name:bind[G(name),:3,3]
 j=J('wrist_*')
 w=p[:,j]
 # The wrist rotation is taken directly from the model, calibrated with palm
 # landmarks in the neutral grip. Full animation roll is retained on the hand.
 neutral=basis(v('middle_01')-v('hand'),v('index_01')-v('ring_01'))
 origin=basis(p[0,J('mid_*_1')]-w[0],p[0,J('index_*_1')]-p[0,J('ring_*_1')])
 hand=P@src[:,j,:3,:3]@src[0,j,:3,:3].T@P.T@origin@neutral.T
 air=ramp(1.86,1.94,2.06,2.18)+ramp(2.59,2.72,2.88,3.) if side=='l' else ramp(1.,1.12,1.34,1.48)+ramp(6.32,6.49,6.62,6.74)
 # Rotate all digits with the smoothed palm on a rapid swing.
 clean=smooth_flight(hand,air)
 palmDelta=clean@T(hand)
 hand=clean
 # Detect a planted palm in receiver space. No phase matching to the old reload.
 err=magnitude(rel[:,j]-rel[0,j])
 grip=smooth(ease(4.6,.42,err),1.2,mode='nearest')
 shift=np.array([1.58,-1.19,-3.97]) if side=='l' else np.array([-1.2,1.26,-1.56])
 if side=='l':
  grip=smooth(ease(8.,.95,err),1.8,mode='nearest')
  turn=R.from_euler('xyz',grip[:,None]*[5.,13.,24.],degrees=True).as_matrix()
  hand=B@turn@T(B)@hand
 # Account for the thicker receiver and the working cover on the project model.
 fit=grip[:,None]*shift
 if side=='r':
  charge=ramp(.4,.64,1.56,1.74)+ramp(7.14,7.42,8.15,8.5)
  fit+=charge[:,None]*[-2.39,-.45,.52]+ramp(8.18,8.35,8.47,8.66)[:,None]*[-2.,0.,-.35]
  fit+=ramp(3.14,3.34,3.64,3.91)[:,None]*[-3.2,-.32,.74]
  fit+=ramp(4.46,4.76,5.53,5.71)[:,None]*[-3.0,.04,-.58]
  fit+=ramp(5.67,5.81,5.96,6.32)[:,None]*[-3.1,-3.32,1.76]
  fit+=ramp(5.87,5.945,6.20,6.64)[:,None]*[-.28,-1.16,1.68]
  fit+=ramp(6.52,6.72,7.16,7.32)[:,None]*[-1.,-.75,1.93]+ramp(6.8,6.88,6.91,7.02)[:,None]*[-.35,-.37,.7]
 else:
  fit+=ramp(2.01,2.24,2.48,2.62)[:,None]*[.65,-1.20,1.6]
  # Open around the back edge of the raised hinge, not through the panel.
  cover=T(B)@g[:,99,:3,:3]/100.
  fit+=carry(cover,ramp(2.32,2.47,2.54,2.67)[:,None]*[1.34,-.57,1.55])
 H=w+carry(B,fit)
 H=mix(H,smooth(H,1.,axis=0),air)
 apply(g,G('hand'),hand,H)
 # Transport the rest of each phalanx rigidly, swinging to the native bone
 # direction. Use a separate thumb ray. No vertex or bone scale is edited.
 for digit in ('index','middle','ring','pinky','thumb'):
  stem='mid' if digit=='middle' else digit
  last=G('hand')
  if digit!='thumb':
   last=G(digit+'_metacarpal')
   apply(g,last,hand,H+carry(hand,bind[last,:3,3]-v('hand')))
  prev=hand
  for n in range(1,4):
   i=G(digit+'_0'+str(n))
   loc=g[:,last,:3,3]+carry(prev,bind[i,:3,3]-bind[last,:3,3])
   sj=J(stem+'_*_'+str(n))
   ray=(p[:,J(stem+'_*_'+str(n+1))]-p[:,sj]) if n<3 or digit in ('index','thumb') else src[:,sj,:3,0]@P.T
   base_axis=bind[i+1,:3,3]-bind[i,:3,3] if n!=3 else bind[i,:3,0]*(1. if side=='l' else -1.)
   rot=between(carry(prev,unit(base_axis)),carry(palmDelta,unit(ray)))@prev
   apply(g,i,rot,loc)
   last=i;prev=rot
 def roll_digit(key,stage,axis,deg):
  n=G(key+'_0'+str(stage));origin=g[:,n,:3,3].copy()
  q=Q(B[:,:,axis],deg)
  for finger in range(n,G(key+'_03')+1):
   g[:,finger,:3,3]=origin+carry(q,g[:,finger,:3,3]-origin)
   g[:,finger,:3,:3]=q@g[:,finger,:3,:3]
 if side=='l':
  roll_digit('index',1,1,-16.*grip)
  roll_digit('middle',1,1,-5.*grip)
  roll_digit('pinky',1,1,-3.*grip)
  roll_digit('thumb',1,2,11.*grip)
  roll_digit('thumb',2,1,-9.*grip)
 else:
  for finger in ['middle','ring','pinky']:
   roll_digit(finger,1,2, 10.*grip)
  roll_digit('thumb',1,2,-26.*grip-14.*(ramp(3.11,3.28,3.65,3.82)+ramp(4.54,4.84,5.52,5.70)))
  roll_digit('index',1,2,11.*grip)
  roll_digit('index',2,2,22.*grip)
  roll_digit('pinky',1,2,7.*ramp(1.24,1.35,1.53,1.68))
 return H,hand
def limbs(g,side,p,H,hand,B,rel):
 short='le' if side=='l' else 'ri'
 cl,sh,ta,tb,el,fa,fb,wr=chain(side)
 shoulder,elbow,wrist=[p[:,joint('j_'+k+'_'+short)] for k in ('shoulder','elbow','wrist')]
 A,D,W0=bind[[sh,el,wr],:3,3]
 upper=D-A;fore=W0-D
 # Both segment directions come from the same time on the native animation.
 target=shoulder.copy();U=unit(elbow-shoulder);V=unit(wrist-elbow)
 if side=='l':
  # The project box sits further forward than the reference. Keep the
  # FOREARM outside the mouth of the box with a single contact constraint.
  close=smooth(ease(10.,1.8,magnitude(rel[:,joint('j_wrist_le')]-rel[0,joint('j_wrist_le')])),1.1)
  local=carry(T(B),-V*magnitude(fore))
  x,y,z=local.T
  limit=-4.92-7.3*ramp(3.76,4.18,4.48,4.84)
  n=y+np.logaddexp(0.,2.*(limit-y))*.5*close
  ratio=np.sqrt((magnitude(fore)**2-n*n)/np.maximum(x*x+z*z,1.e-8))
  V=unit(-carry(B,np.c_[x*ratio,n,z*ratio]))
 else:
  # Draw the elbow outboard while the right hand passes the buttstock.
  clearance=ramp(.3,.62,1.61,1.8)+ramp(7.01,7.31,8.25,8.48)
  local=carry(T(B),-V*magnitude(fore));w=carry(T(B),H-g[:,root,:3,3])
  delta=np.logaddexp(0.,local[:,0]+w[:,0]+12.)*clearance
  local[:,0]-=delta
  V=unit(-carry(B,local))
 V=unit(mix(V,smooth(V,1.4,axis=0),ramp(1.84,1.91,1.96,2.02)+ramp(2.68,2.8,2.88,2.98))) if side=='l' else V
 E=H-V*magnitude(fore)
 # Keep the shoulder opening safely outside the camera. Move only the
 # humeral direction, preserving elbow, palm and segment lengths.
 S0=E-U*magnitude(upper)
 tan=np.tan(np.radians(37.5))
 normals=np.array([[0.,-tan,1.],[1 if side=='l' else -1,-tan*16/9,0.]])
 normals=unit(normals)
 for _ in range(4):
  dists=S0@normals.T+np.array([8.7,8.7])
  weight=np.exp(-dists/1.7);weight=weight/weight.sum(1,keepdims=True)
  correction=(weight*np.logaddexp(0.,dists))@normals
  U=unit(U+smooth(correction,2.8,axis=0)/magnitude(upper))
  S0=E-U*magnitude(upper)
 # Reconstruct the frame with the real bend plane; unwrap the wrist roll once.
 hinge=basis(V,U)@basis(fore,upper).T
 humerus=between(carry(hinge,upper),U)@hinge
 projected=between(carry(hand,unit(fore)),V)@hand
 roll=np.unwrap((R.from_matrix(projected@T(hinge)).as_rotvec()*V).sum(1))
 roll=smooth(np.rad2deg(roll),1.5,mode='nearest')
 for i,t,power in [(sh,0.,.08),(ta,1/3,.09),(tb,2/3,.12),(el,0.,.20),(fa,1/3,.48),(fb,2/3,.79)]:
  high=i in (sh,ta,tb)
  seg,rot,x,y=(U,humerus,S0,E) if high else (V,hinge,E,H)
  apply(g,i,Q(seg,power*roll)@rot,x+(y-x)*t)
 collar=p[:,joint('j_clavicle_'+short)]
 direction=unit(shoulder-collar)
 apply(g,cl,between(A-bind[cl,:3,3],direction),S0-direction*magnitude(A-bind[cl,:3,3]))
def make(role):
 src,p,rel,B,O=native(role)
 # Bring the lowered feed tray into the frame. Operate on the entire source,
 # including the control points of both arms, before the IK solve.
 bank=Q(np.array([1.,0.,0.]),-1.-15.*ramp(2.30,2.99,3.91,4.27))
 weight=ramp(3.75,4.28,6.56,7.27)
 offset=weight[:,None]*[-2.2,5.65,-.65]+ramp(1.99,2.2,2.43,2.71)[:,None]*[0.,-3.,-1.6]
 p=p@T(bank)+offset[:,None];O=carry(bank,O)+offset;B=bank@B
 src=src.copy()
 # Source orientations are handled in their original basis by gun_delta.
 g=np.broadcast_to(bind,(len(times),*bind.shape)).copy()
 src[:,:,:3,:3]=(P.T@bank@P)[:,None]@src[:,:,:3,:3]
 mechanics(g,src,rel,B,O)
 for side in ('l','r'):
  H,hand=hands(g,side,src,p,rel,B,O)
  limbs(g,side,p,H,hand,B,rel)
 return g
def visibility(role):
 return np.stack([times<3.7,(times<3.7)&(role=='reload'),times>=4.5],axis=1)
if __name__=='__main__':
 for role in keys:np.save(job/(role+'.npy'),make(role))
