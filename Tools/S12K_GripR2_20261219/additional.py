"""Reseat the complete support arm while preserving the AKM receiver and camera clock."""
from hand import *
from scipy.spatial.transform import Slerp
from scipy.interpolate import CubicSpline
import hashlib
from arms import solve as stable_arm
def ease(f,a,b):
 t=np.clip((f-a)/(b-a),0,1)
 return t*.85+ramp(t,0,1)*.15
def interp(a,w):
 t=np.linspace(0,1,len(a));w=np.clip(w,0.,1.)
 if a.ndim==2:return CubicSpline(t,a)(w)
 return Slerp(t,R.from_matrix(a))(w).as_matrix()
def smoothrot(rot,sigma):
 q=R.from_matrix(rot).as_quat()
 q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0.,-1.,1.))[:,None]
 return R.from_quat(gf(q,sigma,axis=0,mode='nearest')).as_matrix()
def blend(a,b,w):
 if a.ndim==2:return a+(b-a)*w[:,None]
 result=a.copy();result[w>=1]=b[w>=1]
 t=np.where((w>0)&(w<1))[0]
 if not len(t):return result
 q=R.from_matrix(inv(a[t])@b[t]).as_quat()
 q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0.,-1.,1.))[:,None]
 if q[:,3].mean()<0:q*=-1.
 delta=unit(q[:,:3])*(2*np.arccos(np.clip(q[:,3:],-1.,1.))*w[t,None])
 result[t]=a[t]@R.from_rotvec(delta).as_matrix()
 return result
def fk(a):
 p,r,lp,lr=chain(a);x,y=local(p,r)
 return p,r,lp,lr,dict(pos=x.copy(),rot=y.copy(),**{n:lr[n].copy() for n in fingers})
def route(a,k,fam,hz=60):
 scale=hz//60
 p,r,lp,lr,goal=fk(a)
 dp,dr=local(p,r,mag)
 orig=goal['pos'].copy();f=np.arange(len(a),dtype=float)/scale
 def gate(a,b,c,d):return ramp(f,a,b)*(1-ramp(f,c,d))
 def apply(pose,w):
  for n,v in pose.items():goal[n]=blend(goal[n],v,w)
 def generic(t,w):
  data=np.load(O/('exit_'+fam+'.npz'))
  apply({n:interp(data[n],t) for n in goal},w)
 zero=f*0.;one=zero+1
 if k=='super_sprint_loop':return a
 if k=='super_sprint_in':
  generic(ease(f,1,19),1-ramp(f,15,25))
 elif k=='super_sprint_out':
  generic(1-ease(f,24,45),ramp(f,16,27))
 elif k in ['reload_drum','reload_empty_drum']:
  empty='empty' in k
  anchor=np.load(O/'exit_drum.npz')
  if empty:
   # Extend the incoming socket backwards in hand space. Never smooth the
   # outgoing and incoming physical objects through one another.
   joint=inv(goal['rot'][45*scale])@dr[45*scale]
   lever=inv(goal['rot'][45*scale])@(dp[45*scale]-goal['pos'][45*scale])
   dr[:45*scale]=goal['rot'][:45*scale]@joint
   dp[:45*scale]=goal['pos'][:45*scale]+vec(goal['rot'][:45*scale],lever)
   w=gate(12,20,71,87)
  else:w=gate(20,28,83,97)
  mp=p[root]+vec(r[root],dp);mr=r[root]@dr
  # Preserve seat and release contacts. Suppress isolated rotation impulses
  # in the under-screen turn together with the palm, not separately.
  sig=(3.85 if empty else 3.05)*scale
  rot=blend(mr,smoothrot(mr,sig),w)
  ctr=np.array([.072,-1.98,-7.334])
  center=mp+vec(mr,ctr)
  pos=blend(center,gf(center,sig,axis=0),w)-vec(rot,ctr)
  dp=vec(inv(r[root]),pos-p[root]);dr=inv(r[root])@rot
  start=45*scale if empty else 0
  lp[mag][start:]=dp[start:];lr[mag][start:]=dr[start:]
  dpose={n:interp(anchor[n],1-gate(15,23,103,116) if empty else 1-gate(13,21,109,123)) for n in goal}
  dpose['pos']=dp+vec(dr,dpose['pos']);dpose['rot']=dr@dpose['rot']
  if empty:
   apply(dpose,gate(11,24,113,124))
   generic(ease(f,0,11),1-ramp(f,8,21))
   generic(1-ease(f,124,142),ramp(f,112,124))
  else:
   apply(dpose,gate(9,19,122,134))
   generic(ease(f,0,12),1-ramp(f,10,19))
   generic(1-ease(f,133,151),ramp(f,122,134))
 elif k.startswith('reload'):
  generic(ease(f,0,9),1-ramp(f,6,14))
  t=147 if 'empty' in k else 111
  generic(1-ease(f,t,t+17),ramp(f,t-7,t+3))
 elif k=='inspect':
  generic(ease(f,1,13),1-ramp(f,10,22))
  generic(1-ease(f,253,273),ramp(f,242,255))
 elif k.startswith('melee'):
  generic(ease(f,0,7.5),1-ramp(f,6.,12.))
  generic(1-ease(f,49,63),ramp(f,32,47))
  goal['pos'][:,0]+=4.*(gate(6,8,9,13)+gate(32,37,41,47))
 elif k=='holster':
  generic(ease(f,11,25),1-ramp(f,25,37))
 else:generic(zero,one)
 for n in fingers:lr[n]=goal[n]
 wrist=p[root]+vec(r[root],goal['pos']);orient=r[root]@goal['rot']
 # Clear the parked wide rim before bringing the full hand behind it.
 if k=='reload_empty_drum':
  goal['pos'][:,0]+=6.65*gate(8,13,15,20)
  wrist=p[root]+vec(r[root],goal['pos'])
 # A detached palm follows the donor's component-space arc and never inherits
 # the receiver's strike flip. Smooth the breakaway and holster only in free space.
 if k.startswith('melee'):
  mid=gate(5.5,10.,45.,51.) if k.startswith('melee') else ramp(f,21,30)
  wrist=blend(wrist,gf(p[hh],2.2*scale,axis=0),mid)
  orient=blend(orient,smoothrot(r[hh],1.85*scale),mid)
  smooth=gate(5.,8.,48.,53.) if k.startswith('melee') else ramp(f,20.,27.)
  wrist=blend(wrist,gf(wrist,1.45*scale,axis=0),smooth)
  orient=blend(orient,smoothrot(orient,1.85*scale),smooth)
 if k.startswith('melee'):
  # The rollover crosses the fore-end. Lift the palm outside the housing before the strike.
  wrist+=vec(r[root],[9.,0.,0.])*(gate(4.9,7.7,11,12.6)+gate(35,43,49,53))[:,None]
  wrist+=vec(r[root],[.0,0.,12.3])*gate(6.,9.,39.,47.)[:,None]
 elif k=='holster':
  wrist+=vec(r[root],[3.,0.,-2.])*gate(22,27,34,41)[:,None]
 elif k=='inspect':
  wrist+=vec(r[root],[4.2,-1.87,0.])*gate(143.,157.,247.,257.)[:,None]+vec(r[root],[3.7,0.,.0])*gate(240.,247.,252.,257.)[:,None]
 elif k in ('reload_empty','reload_empty_ext'):
  wrist+=vec(r[root],[0.,-1.19,.05])*gate(109,118,127,138)[:,None]
 if k.startswith('reload') and not 'drum' in k and fam=='angled':
  if 'empty' in k:wrist+=vec(r[root],[.0,-1.67,-1.12])*gate(58.,69.,105.,111.)[:,None]
  else:wrist+=vec(r[root],[.0,-2.08,-1.12])*gate(51.,59.,88.,96.)[:,None]
 if k.startswith('melee'):
  w=gate(4.3,6.9,45.,51.)
  wrist=blend(wrist,gf(wrist,1.35*scale,axis=0),w)
  orient=blend(orient,smoothrot(orient,1.52*scale),w)
 # Anatomical pole carries the arm around the near side of the drum.
 planted=1-ramp(length(goal['pos']-np.array([5.,23.,-5.])),7.,20.)
 outer=vec(r[root],[1.,.23,-.47])
 natural=unit(np.array([[-.82,0.,-1.]]))
 bias=unit(outer*planted[:,None]+natural*(1-planted[:,None]))
 extra=k.startswith('melee') or k in ('holster','inspect','reload','reload_empty','reload_ext','reload_empty_ext','draw','draw_first')
 if extra:
  # Preserve the AKM elbow arc away from the receiver. The direction of a raised
  # support hand can coincide with the ordinary low-carry pole during a strike.
  refp=p['lowerarm_l']-p['upperarm_l']
  ax=unit(p[hh]-p['upperarm_l'])
  bend=unit(refp-ax*(ax*refp).sum(1)[:,None])
  if k.startswith('melee'): sweep=gate(0,6,48,59)
  elif k=='holster':sweep=ramp(f,15,27)
  elif k=='inspect':sweep=gate(5,20,243,266)
  elif k.startswith('reload'):sweep=gate(5,18,140 if 'empty' in k else 105,164 if 'empty' in k else 125)
  else:sweep=zero
  bias=unit(gf(blend(bias,bend,sweep),1.75*scale,axis=0,mode='nearest'))
  planted*=(1-sweep)
 if k.startswith('super_sprint'):
  refp=p['lowerarm_l']-p['upperarm_l']
  ax=unit(p[hh]-p['upperarm_l'])
  refp=unit(refp-ax*(ax*refp).sum(1)[:,None])
  blendout=ramp(f,17,30) if k.endswith('_in') else 1-ramp(f,12,24)
  bias=blend(bias,refp,blendout)
 shift=vec(r[root],[3.6,4.25,0.])*planted[:,None]
 if k=='melee_miss_01':shift+=vec(r[root],[-9.,0.,5.])*gate(17,24,34,41)[:,None]
 stable_arm(p,r,lp,lr,'l',wrist,orient,bias,shift)
 # Smooth only roll, then reproject onto the two solved arm segments.
 # The hand and all animated lengths remain exact.
 if 'drum' in k or k.startswith('super_sprint_') or extra:
  from fit import swing
  prev=r[parents['clavicle_l']]@lr['clavicle_l']
  def filtered(v,sigma,w):
   target=smoothrot(v,sigma*scale)
   for frame,fade in [(0,1-ramp(f,0,8)),(-1,ramp(f,f[-1]-8,f[-1]))]:
    if k=='super_sprint_in' and frame==-1 or k=='super_sprint_out' and frame==0:continue
    correction=v[frame]@target[frame].T
    target=R.from_rotvec(fade[:,None]*R.from_matrix(correction).as_rotvec()).as_matrix()@target
   return blend(v,target,w)
  for n in ['upperarm_l','lowerarm_l']:
   current=prev@lr[n];filt=filtered(current,3.2,one)
   aligned=swing(filt[:,:,0],current[:,:,0])@filt
   w=one if "drum" in k else gate(.01,5,f[-1]-7,f[-1])
   if 'drum' in k or extra:w=one
   adjusted=blend(current,aligned,w)
   lr[n]=inv(prev)@adjusted
   for j in ('01','02'):
    t=n[:-1]+'twist_'+j+'_l'
    tr=current@lr[t];tv=filtered(tr,3.,one)
    lr[t]=inv(adjusted)@blend(tr,swing(tv[:,:,0],tr[:,:,0])@tv,w)
   prev=adjusted
   if n=='upperarm_l':lr['lowerarm_l']=inv(adjusted)@current@lr['lowerarm_l']
  lr[hh]=inv(prev)@orient
 out=pack(a,lp,lr)
 # Leave donated right hand, weapon root, trigger, bolt and aim untouched.
 for n in left: a[:,names.index(n)]=out[:,names.index(n)]
 if 'drum' in k:
  j=names.index(mag)
  a[:,j,:3]=lp[mag]/100.
  q=R.from_matrix(lr[mag]).as_quat()
  q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0.,-1.,1.))[:,None]
  a[:,j,3:7]=q
 return a
def rate(k):
 return 240 if k in ('super_sprint_in','super_sprint_out','reload_drum','reload_empty_drum') else 120 if k in ('reload','reload_empty','reload_ext','reload_empty_ext','inspect','holster','draw_first','draw','melee_hit_01','melee_miss_01') else 60
def upsample(a):
 b=np.zeros((len(a)*2-1,len(names),10));b[::2]=a;b[1::2]=.5*(a[1:]+a[:-1])
 q=a[:,:,3:7]
 b[1::2,:,3:7]=unit(q[1:]+q[:-1]*np.where((q[1:]*q[:-1]).sum(2,keepdims=True)<0.,-1.,1.))
 return b
def make(fam,k):
 a=track(k)
 if rate(k)==240:a=upsample(upsample(a))
 elif rate(k)==120:a=upsample(a)
 return route(a,k,fam,rate(k))
def run(group):
 bank=dict(bones=names,mesh=old.rig['mesh'],clips=[])
 for c in read(W/'catalog.json')['Animations']['clips']:
  k=c['key']
  if rate(k)!=120:continue
  b=make(group,k)
  path='/Game/Weapons/Saiga12K/AKM_R2/'+group+'/A_S12K_'+group+'_'+k
  file=O/'Tracks'/group/(k+'.npz');file.parent.mkdir(exist_ok=True,parents=True)
  np.savez(file,pos=b[:,:,:3].astype('<f'),rot=b[:,:,3:7].astype('<f'),scl=b[:,:,7:10].astype('<f'),fps=np.array([rate(k)],dtype='<i4'))
  bank['clips'].append(dict(key=k,path=path,file=file.relative_to(O).as_posix(),keys=len(b),sha256=hashlib.sha256(file.read_bytes()).hexdigest(),donor=c['path']))
 print(group,len(bank['clips']),flush=True)
 return bank
if __name__=='__main__':
 catalog={f:run(f) for f in families}
 (O/'additional.json').write_text(json.dumps(catalog,indent=1),'utf8')
