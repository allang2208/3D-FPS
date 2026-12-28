"""Surface-locked streams and ballistic droplets. Shared triangle stream for GPU and UE."""
import os,numpy as np,json
from pathlib import Path
root=Path(os.environ['TIDE3'])
a=np.load(Path(os.environ['STAR'])/'Tracks/Star.npz')
T,P,load=a['matrices'],a['positions'],a['carry']
names=a['joint_names'].tolist()
M=a['marker'];pin=M[:,-4].astype(float);tip=M[:,-3]
def ease(v):
 q=np.clip(v,0.,1.);return q*q*(3.-2.*q)
def point(name,p):return T[:,names.index(name)]@np.r_[p,1.]
eye=point('head',[0.,10.85,156.4])
bow=point('head',[2.36,14.43,150.45])
clock=np.arange(len(P))
u=ease((clock-21)/27.)[:,None]
boat=bow*(1-u)+pin*u+np.sin(np.pi*u)*[-2.,10.5,2.1]
pin+=ease((clock[:,None]-49.)/12.)*[-2.1,2.6,-1.]
def visible(m,f):
 if m==3:return True
 if m==7:return f<21
 if m<4:return f<153
 if m<9:return f<133
 if m==16:return f>93
 return f>=47
gold=np.array([1.,.56,.135])
white=np.array([.89,.99,1.])
pearl=np.array([.38,.89,1.])
blue=np.array([.047,.48,1.])
sea=np.array([.06,.83,.83])
Y=np.array([0.,1.,0.]);Z=np.array([0.,0.,1.]);X=np.array([1.,0.,0.])
def norm(p):return np.maximum(1.e-6,np.linalg.norm(p,axis=-1,keepdims=True))
def unit(p):return p/norm(p)
def geom(p,c,w):
 p=np.asarray(p)
 return np.column_stack([p,np.broadcast_to(c,p.shape),np.broadcast_to(w,(len(p),))])
def strip(out,p,axis,width,c,strength):
 if np.max(strength)<.005:return
 p=np.asarray(p)
 delta=unit(axis)*np.broadcast_to(width,(len(p),))[:,None]*.5
 cols=np.stack([geom(p-delta,c,strength),geom(p+delta,c,strength)],axis=1)
 out.append(np.concatenate([cols[:-1,[0,1]],cols[1:,[0,0]],cols[:-1,[1]],cols[1:,[1]]],1).reshape(-1,7))
def water(out,p,width,weight,col=blue,normal=Y,inner=.5):
 tang=unit(np.gradient(p,axis=0));axis=unit(np.cross(tang,normal))
 strip(out,p,axis,width,col,weight*.19)
 strip(out,p+axis*np.asarray(width).reshape(-1,1)*.42,axis,.135,pearl,weight*.83)
 strip(out,p-axis*np.asarray(width).reshape(-1,1)*.5,axis,.072,sea,weight*.83)
 strip(out,p,axis,.16,white,weight*inner)
def flare(out,p,r,k,c=gold):
 if k<=.004:return
 for dx,dy,l in [(X,Z,r*.96),(Z,X,r*1.52),(X+Z,X-Z,r*.45),(X-Z,X+Z,r*.45)]:
  q=p+np.array([-1.,-.16,0.,.16,1.])[:,None]*l*dx
  strip(out,q,dy,r*np.array([.002,.055,.14,.055,.002]),c,np.array([0.,.82,1.,.82,0.])*k)
 for b in [Z,X]:
  strip(out,[p-b*.35*r,p,p+b*.35*r],Y,[.01,.32*r,.01],white,[0.,k,0.])
def drops(out,p,vel,r,alpha,color):
 if not len(p):return
 w=unit(np.cross(vel,Y));front=unit(np.cross(w,vel))
 base=np.stack([w,front,-w,-front],axis=1)
 ring=p[:,None,:]+r[:,None,None]*base
 head=p-vel*.42
 tail=p+vel*.72
 z=np.stack([ring,np.roll(ring,1,axis=1),np.broadcast_to(head[:,None],ring.shape),ring,np.roll(ring,-1,axis=1),np.broadcast_to(tail[:,None],ring.shape)],axis=2)
 fac=np.array([.76,.42,.13,.15])[None,:,None]*np.array([.45,.77,.32,.65,.8,1.])[None,None,:]
 c=np.broadcast_to(color,p.shape)[:,None,None,:]
 out.append(geom(z.reshape(-1,3),np.broadcast_to(c,z.shape).reshape(-1,3),(alpha[:,None,None]*fac).ravel()))
rng=np.random.default_rng(318)
R=rng.random((280,7))
def geometry(f):
 if f<16 or f>168:return np.empty((0,7),'f')
 o=[];k=min(168,f);h=T[k,names.index('head')]
 def at(p):return np.asarray(p)@h[:,:3].T+h[:,3]
 def fade(a,b,c,d):return ease((f-a)/(b-a))*ease((d-f)/(d-c))
 def burst(t,w):return np.exp(-((f-t)/w)**2)
 # One folded hull, carried from the screen to the pin on a single curving wake.
 if 21<=f<49:
  s=np.linspace(max(20.,f-12.),f,27)
  p=np.column_stack([np.interp(s,clock,x) for x in boat.T])
  water(o,p,.82,np.linspace(0.,1.,len(s))*1.4)
  q=boat[k]
  size=1.+1.3*ease((f-21)/25)
  v=q+np.array([[-1.35,.05,.24],[-.66,0.,-.35],[.63,0.,-.35],[1.35,.05,.24],[0.,.51,-.17],[-.01,.0,.72],[-.65,.15,.03],[.64,.15,.03]])*size
  for ix,c in [([0,1,4],white),([4,1,2],pearl),([3,4,2],white),([5,6,4],gold),([4,7,5],white)]:
   o.append(geom(v[ix],c,.93))
 flare(o,pin[k]+Y*.4,6.,burst(48,5)*1.42+burst(149,6)*.54)
 # Cropped trails use actual index-pad coordinates, including the reversing fingertip.
 if 48<=f<=139:
  ss=np.linspace(max(46.,f-15.),f,32)
  q=np.column_stack([np.interp(ss,clock,x)for x in tip.T])
  a=np.linspace(0.,1.,len(ss));g=fade(48,59,116,139)
  q+=np.sin(a[:,None]*np.pi)*np.column_stack([np.cos(a*5+f*.2),np.zeros(len(a)),np.sin(a*5+f*.2)])*.75
  water(o,q,.06+1.66*a*(1.05-a)*3.2,g*a**1.15*1.24,blue)
  strip(o,q+np.cos(a[:,None]*6+f*.27)*(1.-a[:,None])*Z*2.,X+Z,.105,gold,g*a*.78)
  star=tip[k]+Z*(.16+2.5*burst(94,8))
  flare(o,star,2.1+3.4*burst(94,6),g*(.68+.85*burst(94,6)),white)
 # Paired wave fronts round the shoulders and travel down the coat.
 for direction in [-1,1]:
  for branch in [0,1]:
   duration=36 if not branch else 54
   t=(f-49.-branch*3.)/duration
   if not 0.<t<1.45:continue
   q=np.linspace(max(0.,t-.54),min(t,1.),42);e=ease(q)
   m=np.array([np.sin(q*np.pi*3.1),np.sin(q*15+1.8),np.cos(q*12.2)]).T
   m*=np.sin(np.pi*q)[:,None]*.72
   center=P[k,names.index('spine_05')]*(1.-e[:,None]*branch)+P[k,names.index('pelvis')]*e[:,None]*branch
   rad=5.+23.*np.sin(q*2.3+.58)+branch*7.*e
   angle=direction*(q*(4.25 if branch else 3.75))-.22
   r=np.column_stack([np.sin(angle)*rad,np.cos(angle)*rad,(10.+8.*np.sin(np.pi*q))*(1-branch)-branch*(23.*e)])
   r+=(pin[k]-center[0]-r[0])*(1.-ease(q/.29))[:,None]
   p=center+r+m
   v=ease((q-(t-.54))/.46)*ease((1.45-t)/.53)
   water(o,p,.28+2.1*v,v*1.25,sea,unit(np.column_stack([np.sin(angle),np.cos(angle),e*.22])))
   if t<1.:flare(o,p[-1],1.38,v[-1]*.72,pearl)
 # Two asymmetrical swells, open at the face. Their rims reunite behind her.
 if 60<f<141:
  t=(f-60)/81.;g=fade(60,79,109,141)
  for j in [0,1]:
   q=np.linspace(0.,1.,76)
   rad=36+20.*np.sin(np.pi*q)+10.*t+2.7*np.sin(q*9.+t*7+j)
   a=(-1 if j else 1)*(q*4.76+t*5.4)+j*.55
   z=58.+88.*t-47.*q+9*np.sin(q*8+t*9+j)+j*19.+3.3*np.cos(q*16+t*8)
   p=np.column_stack([np.sin(a)*rad,np.cos(a)*rad,z])
   p+=np.array([P[k,1,0],P[k,1,1],-9.])
   v=np.sin(q*np.pi)**1.18*g*(1.2+.32*np.cos(a))
   normal=unit(np.column_stack([np.sin(a),np.cos(a),q*.2]))
   water(o,p,.34+v*(4.1+1.8*np.cos(q*18.+t*5)),v,blue,normal,.16)
   for stream in range(4):
    off=np.sin(a*2.5+stream*1.4+t*6.)[:,None]*(1.+stream*.72)
    strip(o,p+Z*off+normal*.65*stream,Z,.14 if stream else .32,pearl if stream else sea,v*(.42 if stream else .75))
   for i in [17,27,35,49,58]:flare(o,p[i],1.3+.7*np.cos(f*.19+i),v[i]*.79)
 # Local sheet of water. Its broken ridges leave the visor horizontally.
 if 93<=f<=133:
  life=fade(93,108,113,127)
  for j in [-1,1]:
   q=np.linspace(0.,1.,48)
   angle=q*(1.85+.23*np.sin(f*.17))
   dist=ease((f-113)/19.)
   x=j*(np.sin(angle)*13.8+dist*19.)
   y=17.*np.cos(angle)+2.
   z=156.6+q*5.*np.sin(f*.28+q*9.)+dist*6.
   line=at(np.column_stack([x,y,z]))
   w=life*(1.-q**1.5)*(.95-.65*ease((f-114.)/4.))
   width=life*(1.+np.sin(q*8.+f*.2)*.28)*(19.-q*3.)
   water(o,line,.1+width,w*.74,blue,unit(np.column_stack([x,y,q*.2])),.19)
   for a in range(-3,4):
    shift=a*.144*width+.63*np.sin(q*6.+a*1.3+f*.41)
    p=line+shift[:,None]*Z
    strip(o,p,Z,.16 if a else .43,pearl if a else white,w*(.22 if a else .74))
   flare(o,line[12],2.2,life*(1.-.84*ease((f-114.)/4.)),pearl)
 # A narrow iris glint appears only after the passing palm has cleared the eyes.
 for sign in [-1.,1.]:
  flare(o,at([3.15*sign,11.12,156.46]),.85,burst(119,3.3)*.49,pearl)
 # Small water droplets follow ballistic paths, no particles fixed to the screen.
 seed=R[:170];t0=51.+seed[:,0]*65.;age=(f-t0)/60
 good=(age>0)&(age<.64)
 b=seed[good];d=age[good]
 if len(d):
  a0=b[:,1]*6.283;dir=np.column_stack([np.sin(a0),np.cos(a0),d*0])
  base=pin[t0[good].astype(int)].copy()
  base[:,2]-=b[:,2]*50
  base+=dir*(14.+b[:,2,None]*12.)
  vel=dir*(38.+69.*b[:,3,None])+Z*(36.+130.*b[:,4,None])
  p=base+vel*d[:,None]-Z*(199.*d[:,None]**2)
  v=unit(vel-Z*398.*d[:,None])
  alpha=ease(d/.09)*ease((.64-d)/.33)
  drops(o,p,v*(.36+1.21*b[:,5,None]),.11+b[:,6]*.34,alpha*.93,np.where(b[:,4,None]>.82,gold,pearl))
  for j in range(0,len(p),14):flare(o,p[j],.78+b[j,2]*.69,alpha[j]*.59,white)
 # Left foot makes contact at F137. The crest is sharp and the trough persists.
 if f>=137:
  foot=P[137,names.index('ball_l')].copy();foot[2]=.42
  for j in range(3):
   t=(f-137.-j*3.8)/31.
   if t<=0:continue
   a=np.linspace(0.,6.2832,89)
   r=4.+48.*(t**.78)+.56*np.sin(5*a+f*.24)
   p=foot+np.column_stack([np.sin(a)*r,np.cos(a)*r,np.sin(a*6)*.16])
   strength=ease((1.-t)/.76)*(.66+.27*np.sin(3*a+f*.34))*(1.-.19*j)
   water(o,p,1.16,strength,sea,Z)
  q=R[172:];ang=q[:,1]*6.28
  t=(f-137.)/60.;vel=(q[:,3]*60+42)[:,None]*Z+np.column_stack([np.sin(ang),np.cos(ang),ang*0])*(42+q[:,0,None]*82)
  points=foot+vel*t-Z*328*t*t
  drops(o,points,unit(vel-Z*656*t)*.76,q[:,5]*.29+.08,ease((points[:,2]-.1)/1.6)*.95,pearl)
 if 138<f<167:
  t=(f-138.)/29.
  p=pin[k]+[8.+t*4.,1.5,-.4-2.*t-44*t*t]
  drops(o,p[None],-Z[None]*1.16,np.array([.38]),np.array([ease((1.-t)*6)]),white)
 return np.concatenate(o).astype('<f4') if o else np.empty((0,7),'<f4')
