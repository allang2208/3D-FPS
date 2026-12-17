"""Pose in the virtual prop's local art frame. Input time in source frames, independent of gameplay speed."""
import math
from mathutils import Vector,Quaternion,Matrix
def smooth(a,b,x):
 w=min(1.,max(0.,(x-a)/(b-a)))
 return w*w*(3.-2*w)
def rot(v,w):
 v=Vector(v)
 return Quaternion(v.normalized(),math.radians(w*v.length)) if v.length>.00001 else Quaternion()
def estimate(t,src,offset):
 # Upper arm and forearm lengths are held constant. Rotate the hand independently in prop space.
 pose={n:q.copy() for n,q in src.items()}
 def pos(n):return pose[n].translation
 def turn(names,delta):
  pivot=Matrix.Translation(pos(names[0]))
  m=pivot@delta.to_matrix().to_4x4()@pivot.inverted()
  for n in names:pose[n]=m@pose[n]
 mix=smooth(128,137.2,t)*(1.-smooth(161,170,t))
 if mix<.0001:return pose
 wrist='hand_r'
 lower='lowerarm_r'
 upper='upperarm_r'
 fingers=['index','middle','thumb','ring','pinky']
 joints=[s+'_0'+str(i)+'_r' for s in fingers for i in (1,2,3)]
 hand=[wrist]+joints
 a,e,b=pos(upper),pos(lower),pos(wrist)
 touch=smooth(137.,140.3,t)*(1.-smooth(153.2,156.35,t))
 w=smooth(137.,140.25,t)*(1.-smooth(155.9,157.5,t))
 slide=Vector((18.444,14.334,-9.345))+offset
 clearance=smooth(154.,156.45,t)*(1.-smooth(162.4,167.7,t))
 pre=smooth(133,138.5,t)*(1.-smooth(138.5,140.25,t))
 reach=b+Vector((.527,6.17,.862))
 goal=b.lerp(reach.lerp(slide,w)+Vector((.26*pre,3.15*pre+3.76*clearance,.33*pre+.55*clearance)),mix)
 d=(goal-a).normalized();l=(e-a).length;r=(b-e).length
 s=min(l+r-.002,max(abs(l-r)+.002,(goal-a).length))
 target=a+d*s
 pole=e-a-d*d.dot(e-a);pole.normalize()
 along=(l*l-r*r+s*s)/(2.*s)
 elbow=a+d*along+pole*math.sqrt(max(0.,l*l-along*along))
 oldQ=pose[wrist].to_quaternion()
 turn([upper,lower]+hand,(e-a).rotation_difference(elbow-a))
 turn([lower]+hand,(pos(wrist)-pos(lower)).rotation_difference(target-pos(lower)))
 turn(hand,rot((-3.525,2.698,-4.475),mix)@oldQ@pose[wrist].to_quaternion().inverted())
 for k,closed,spread in [('index',(-4.23,-6.406,-9.728),(1.,-14.,-4.)),('index2',(.266,.945,-.657),(0,-8.,1.)),('middle',(-1.234,-.577,1.557),(0,-6.,2.)),('thumb',(-.602,8.35,-2.909),(4.,17.,1.)),('thumb2',(-.971,-4.407,-.087),(0,3.,1.)),('ring',(0,0,0),(0,-4.,0)),('pinky',(0,0,0),(0,-3.,0))]:
  keys=[k.rstrip('2')+'_0'+str(i)+'_r' for i in range(2 if k.endswith('2') else 1,4)]
  turn(keys,rot(Vector(spread).lerp(Vector(closed),touch),mix))
 return pose
