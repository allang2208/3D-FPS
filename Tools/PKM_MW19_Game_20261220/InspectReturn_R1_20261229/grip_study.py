"""Offline evaluation of this change's PKM inspection contact and clearance, without running UE."""
from native_take import *
def dot(X,Y):return (X*Y).sum(-1)
def radrot(axis,radians):return R.from_rotvec(unit(axis)*radians[...,None]).as_matrix()
def twist(Q,A):
 q=R.from_matrix(Q).as_quat()
 return wrap(2*np.arctan2(dot(q[...,:3],unit(A)),q[...,3]))
def wrap(x):return (x+np.pi)%(2*np.pi)-np.pi
def sm(x):
 x=np.clip(x,0.,1.);return x*x*(3.-2.*x)
D0=bind[e,:3,3]-bind[u,:3,3]
F0=bind[h,:3,3]-bind[e,:3,3]
def anatomy(U,F):
 # MakeFromXZ(F, U cross F)
 goal=basis(F,-U)@basis(F0,-D0).T
 return radrot(F,np.radians(20.)*sm((angle(U,F)-30.)/40.))@goal
def total(g):
 U=g[:,e,:3,3]-g[:,u,:3,3];F=g[:,h,:3,3]-g[:,e,:3,3]
 return twist(T(anatomy(U,F))@rotations(g,h)@rotations(bind,h).T,F0)
def family(v,tag):
 g=pose(v)
 if tag=='stock':return g
 idle=pose(read('idle')[:1])
 data=read(tag)[:1];target=pose(data)
 full=sm(1.-(frame_index-16.)/12.)+sm((frame_index-254.)/16.)
 adapt=full
 GN=rotations(g,root)
 G=g[:,root,:3,3]
 base=local(g,h);goal=local(target,h)[0]
 yaw={'angled':0.,'canted':5.,'vertical':6.5,'prism':12.}[tag]
 rotation=R.from_euler('z',yaw,degrees=True).as_matrix()
 pivot=np.array([0.,35.5,0.])
 grip=pivot+rotation@(goal-pivot)
 HT=G+carry(GN,mix(base,grip,full)+(4*full*(1-full))[:,None]*[2.6,1.1,-.6])
 Hrot=GN@slerp(hand_turn(g),rotation@hand_turn(target)[0],full)
 collar=rotations(target,c)[0]@rotations(idle,c)[0].T
 swing=R.from_rotvec(R.from_matrix(collar).as_rotvec()*full[:,None]).as_matrix()
 offset=(target[0,c,:3,3]-idle[0,c,:3,3])*full[:,None]
 A,E,H=[g[:,c,:3,3]+offset+carry(swing,g[:,j,:3,3]-g[:,c,:3,3]) for j in [u,e,h]]
 UV,FV=E-A,H-E
 axis=unit(target[0,h,:3,3]-target[0,u,:3,3])
 base_elbow=collar@(idle[0,e,:3,3]-idle[0,u,:3,3])
 el=target[0,e,:3,3]-target[0,u,:3,3]
 swivel=np.arctan2(dot(axis,np.cross(base_elbow,el)),dot(base_elbow,el)-dot(axis,base_elbow)*dot(axis,el))
 psi=full*swivel*(1-adapt)
 V=carry(T(GN),-FV)
 limit=np.clip(27.45-goal[1],-6.,1.)
 V[:,1]+=np.maximum(0.,limit-V[:,1])*adapt
 a1,a2=magnitude(UV),magnitude(FV)
 V[:,::2]=unit(V[:,::2])*np.sqrt((a2**2-V[:,1]**2).clip(0))[:,None]
 hint=HT+carry(GN,V)
 wide=unit(hint-A)*a1[:,None]
 slide=(hint-wide-A)*adapt[:,None]
 A+=slide
 guide=mix(UV,wide,adapt)
 ray=unit(HT-A);reach=np.clip(magnitude(HT-A),abs(a1-a2)+1.e-3,a1+a2-1.e-3)
 along=(a1*a1-a2*a2+reach**2)/(2*reach)
 normal=unit(guide-ray*dot(guide,ray)[:,None])
 UE=ray*along[:,None]+carry(radrot(ray,psi),normal)*np.sqrt((a1*a1-along*along).clip(0))[:,None]
 HH=A+ray*reach[:,None];EE=A+UE;FF=HH-EE
 old=anatomy(UV,FV);new=anatomy(UE,FF)
 base_l=swing@rotations(g,e)@rotations(bind,e).T
 base_tw=swing@rotations(g,k)@rotations(bind,k).T
 upper=twist(base_l@T(old),FV);fore=1.5*twist(base_tw@T(base_l),FV)
 t0=twist(T(old)@swing@rotations(g,h)@rotations(bind,h).T,F0)
 raw=twist(T(new)@Hrot@rotations(bind,h).T,F0)
 branch=t0+full*wrap(total(target)[0]-total(idle)[0])
 t1=branch+wrap(raw-branch)
 limit=np.deg2rad(110)
 dt=t1-t0;df=np.clip(t1,-limit,limit)-np.clip(t0,-limit,limit)
 lowframe=radrot(FF,upper+dt-df)@new
 upframe=between(carry(lowframe,D0),UE)@lowframe
 m=g.copy()
 m[:,c,:3,:3]=swing@g[:,c,:3,:3];m[:,c,:3,3]+=offset+slide
 m[:,u,:3,:3]=between(UV,UE)@swing@g[:,u,:3,:3];m[:,u,:3,3]=A
 for j,station in [(a,1/3),(b,2/3),(e,0.),(d,1/3),(k,2/3)]:
  high=j==a or j==b
  x,y=(A,UE) if high else (EE,FF)
  fix=between((g[:,e,:3,3]-g[:,u,:3,3]) if high else (g[:,h,:3,3]-g[:,e,:3,3]),y)
  target_rot=(upframe if high else radrot(FF,(fore+df)*station)@lowframe)@rotations(bind,j)
  m[:,j,:3,:3]=slerp(fix@rotations(g,j),target_rot,full)*100.
  m[:,j,:3,3]=x+station*y
 m[:,h,:3,:3]=100.*Hrot;m[:,h,:3,3]=HH
 for j in range(h+1,a):
  par=parents[j];m[:,j,:3,3]=m[:,par,:3,3]+carry(m[:,par,:3,:3],v[:,j,:3])
  m[:,j,:3,:3]=m[:,par,:3,:3]@slerp(R.from_quat(v[:,j,3:7]).as_matrix(),R.from_quat(data[0,j,3:7]).as_matrix(),full)
 m[full==0.]=g[full==0.]
 return m
