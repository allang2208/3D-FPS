"""Eclipse-X. Illustration-space authoring of the decorative game mesh."""
import math,json,sys
from math import cos,sin,pi,radians,sqrt
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import Polygon,Point,LineString,box
from shapely import affinity
D=Path(__file__).resolve().parent
W=D.parents[2]/'Work/ASH12EclipseX_Solar_20261215'
# The compact numbers here are image coordinates, projected into the source pose frame.
parts=[]
def xy(u,v):return ((785-u)/1.55,(129-v)/1.75)
def xyz(u,v,y):
 x,z=xy(u,v);return (x,y,z)
def poly(p):
 if hasattr(p,'geom_type'):return p
 return Polygon(p)
def rnd(p,r):
 p=poly(p)
 return p.buffer(-r,join_style='mitre',mitre_limit=6).buffer(r,quad_segs=5) if r else p
def rr(x,y,w,h,r=0):return rnd(box(x,y,x+w,y+h),r)
def circ(x,y,r,n=20):return Point(x,y).buffer(r,quad_segs=n)
def strip(p,w):return LineString(p).buffer(w/2,quad_segs=6,join_style='round')
def spin(p,x,y,a):return affinity.rotate(poly(p),a,origin=(x,y))
def submit(label,vs,fs,m,b,sign=1):
 # Store separate modules, regions and finish identifiers, not baked imagery.
 if not fs:return
 parts.append([module,label,m,[[round(x,5),round(y*sign+.35,5),round(z,5)] for x,y,z in vs],fs,b])
def slab(tag,p,lo,hi,m='body',bevel=.65,both=True,r=0,holes=(),sides=(1,-1)):
 p=rnd(p,r)
 for cut in holes:p=p.difference(poly(cut))
 if not p.is_valid:p=sh.make_valid(p)
 for face in sh.get_parts(p):
  if face.geom_type!='Polygon' or face.area<.01:continue
  # Band between offset loops makes the small chamfer independent of support triangulation.
  special=module.startswith(('09','11'))
  if special:face=face.simplify(.030,preserve_topology=True)
  face=sh.orient_polygons(sh.set_precision(face,0.0005))
  if face.geom_type!='Polygon':continue
  t=min(bevel,(hi-lo)*.52)
  inner=face.buffer(-t,join_style='mitre',mitre_limit=3)
  while t>.01 and (inner.is_empty or inner.geom_type!='Polygon' or inner.area<face.area*.28 or len(inner.interiors)!=len(face.interiors)):
   t*=.6;inner=face.buffer(-t,join_style='mitre',mitre_limit=3)
  if t<=.01:t=0;inner=face
  if special and t>0:inner=inner.simplify(min(.022,t*.12),preserve_topology=True)
  vs=[];fs=[];ids={}
  def vert(pt,y):
   k=tuple(round(i,5) for i in xyz(pt[0],pt[1],y))
   if k not in ids:ids[k]=len(vs);vs.append(k)
   return ids[k]
  def contour(g):
   return [list(ring.coords)[:-1] for ring in [g.exterior,*g.interiors]]
  def tess(g):
   return [list(q.exterior.coords)[:3] for q in sh.constrained_delaunay_triangles(g).geoms if q.area>1.e-8]
  a=lo+t*.57;z=hi-t*.57
  for loop in contour(face):
   for j,q in enumerate(loop):
    p0=loop[j-1];fs.append([vert(p0,a),vert(q,a),vert(q,z),vert(p0,z)])
  for tri in tess(inner):
   for y in (lo,hi):fs.append([vert(q,y) for q in tri])
  if t:
   is_in={tuple(np.round(q,5)) for loop in contour(inner) for q in loop}
   for tri in tess(face.difference(inner)):
    for y,v in ((lo,a),(hi,z)):
     fs.append([vert(q,y if tuple(np.round(q,5)) in is_in else v) for q in tri])
  for sign in (sides if both else (1,)):submit(tag+('.L' if sign==1 else '.R'),vs,fs,m,False,sign)
def core(tag,p,h,m='body',b=1.5,**kw):
 slab(tag,p,-h,h,m,b,False,**kw)
def lathe(tag,pos,profile,m,n=96,axis=1,both=True,phase=0,ang=360):
 vs=[];fs=[];start=np.array(pos);count=len(profile)
 for j in range(n+(ang!=360)):
  a=radians(phase+ang*j/n)
  for u,r in profile:
   v=[-cos(a)*r,u,-sin(a)*r] if axis==1 else [u,cos(a)*r,sin(a)*r]
   vs.append((start+v).tolist())
 for j in range(n):
  j2=(j+1)%n if ang==360 else j+1
  for k in range(count):
   l=(k+1)%count;fs.append([j*count+k,j*count+l,j2*count+l,j2*count+k])
 if ang!=360:
  fs.append(list(range(count)));fs.append([n*count+i for i in range(count)])
 for side in ([1,-1] if both else [1]):submit(tag,vs,fs,m,n>=24 and ang==360,side)
def ring(tag,uv,ri,ro,y0,y1,m,b=.22,n=128,phase=0,ang=360):
 b=min(b,(ro-ri)*.38,(y1-y0)*.38)
 lathe(tag,xyz(*uv,0),[(y0,ri+b),(y0+b,ri),(y1-b,ri),(y1,ri+b),(y1,ro-b),(y1-b,ro),(y0+b,ro),(y0,ro-b)],m,n,1,True,phase,ang)
def bolt(x,y,d,s=1,mat='steel'):
 uv=x,y
 ring('Socket lip',uv,2.32*s,3.58*s,d-.45*s,d+.32*s,'rim',.16*s,32)
 ring('Bolt',uv,.98*s,2.4*s,d-.31*s,d+.42*s,mat,.24*s,24)
 ring('Hex',uv,.47*s,1.13*s,d+.22*s,d+.47*s,'black',.055*s,6,15)
def hatch(pts,lo,hi,m='rim',b=.2):
 slab('Accent',pts,lo,hi,m,b)
def switch(name):
 global module
 module=name

switch('09  Cell')
# Single local tangent frame for the outer silhouette, inlays and end panels.
# The end overlay is planar. Its side walls follow the tangent with no shear.
u0=74.
angle0=.109
arcR=903.
add=2*39.6
endv=239.+add
def ribbon_frame(u,v):
 s=min(v,endv)/1.75
 t=angle0+s/arcR
 tail=max(0,v-endv)/1.75
 x=(arcR+(u-u0)/1.55)*cos(t)-arcR*cos(angle0)-tail*sin(t)
 z=(arcR+(u-u0)/1.55)*sin(t)-arcR*sin(angle0)+tail*cos(t)
 return 870+1.55*x,369+1.75*z
def mpt(u,v,d):return xyz(*ribbon_frame(u,v),d)
def curve(p):
 edge=list(poly(p).exterior.coords)
 loop=[]
 for a,b in zip(edge,edge[1:]):
  n=max(1,int(abs(a[1]-b[1])/5.)+1)
  for k in range(n):
   t=k/n
   loop.append(ribbon_frame(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t))
 return Polygon(loop)
def layer(name,p,d1,d2,m,be=.7,holes=()):
 slab(name,curve(p),d1,d2,m,be,holes=[curve(h) for h in holes])
def loft(label,profiles,m,seg=9):
 vs=[];fs=[]
 for v,w,dep,r in profiles:
  hw=w/3.1
  for q in range(4):
   a0=q*pi/2;cx=(hw-r)*(1 if q in (0,3) else -1);cy=(dep-r)*(1 if q in (0,1) else -1)
   for i in range(seg+1):
    a=a0+i*pi/(seg*2)
    vs.append(mpt(u0+1.55*(cx+r*cos(a)),v,cy+r*sin(a)))
 n=4*(seg+1)
 for j in range(len(profiles)-1):
  for k in range(n):
   r=j*n+k;l=j*n+(k+1)%n;fs.append([r,l,l+n,r+n])
 fs.extend([list(range(n))[::-1],list(range(len(vs)-n,len(vs)))])
 submit(label,vs,fs,m,True)
loft('Continuous moulded shell',[(-10,139,12,3),(-5,146,13.55,4.2)]+[(v,148,13.9,4.75) for v in np.r_[np.linspace(0,234,56),np.linspace(234,234+add,20)[1:]]]+[(241+add,146,13.6,4.25),(245+add,142,12.85,3.9)],'sleeve')
# Floating shoulder and sculpted negative channels
body=rr(3,-3,142,246+add,6)
left=rnd([(10,18),(50.5,18),(50.5,200),(47,211),(32,228),(10,228)],5)
right=rnd([(98,19),(138,19),(138,161),(99,161)],5)
tri=rnd([(83,216),(129,171),(137,171),(137,231),(83,231)],4)
left=sh.transform(left,lambda p:np.c_[p[:,0],p[:,1]+np.where(p[:,1]>150,add,0.)])
right=sh.transform(right,lambda p:np.c_[p[:,0],p[:,1]+np.where(p[:,1]>120,add,0.)])
tri=affinity.translate(tri,yoff=add)
slot=rr(62.2,33.2,22.8,146.8,11.28)
layer('Inset fascia',body,11.91,16.45,'sleeve',2.2,[left,right,tri,slot])
for shape in (left,right,tri):
 layer('Lining',shape.buffer(.35),13.62,14.06,'charcoal',.27)
 layer('Perimeter keyline',shape.buffer(-.84),13.90,14.43,'rim',.21,[shape.buffer(-1.85)])
for u,l in [(14,196),(128,129)]:
 layer('Margin',rr(u,24,3.9,l+add,1.9),13.76,14.95,'sleeve',.6)
layer('Foot pad',tri.buffer(-3.),13.83,14.71,'rubber',.48)
# A continuous gasket and recessed smoked light tiles. The dim outer rim remains visible.
layer('Recessed gasket',slot.buffer(.92),13.77,16.63,'rim',.47,[slot.buffer(-2.2)])
layer('Chamfered silver inlay',slot.buffer(-.28),15.7,16.78,'steel',.28,[slot.buffer(-1.27)])
layer('Smoked well',slot.buffer(-1.3),13.57,14.41,'shade',.32)
for k in range(8):
 y=39.9+16.98*k
 layer('Lens cushion',rr(65.3,y-.1,16.45,13.22,3.2),14.3,14.92,'reddish',.35)
 layer('Refractor',rr(65.95,y+1.4,15.18,10.27,2.1),14.82,15.47,'brass',.64)
 layer('Amber core',rr(66.2,y+3.63,14.73,5.7,1.73),15.34,15.72,'amber',.31)
 layer('Fine light',rr(67.26,y+5.18,12.5,1.86,.79),15.55,15.99,'straw',.27)
# Each rib runs across a single continuous U shaped path, including both rounded corners.
def rib(v,rightside):
 sign=1 if rightside else -1
 stations=[]
 for dx,f in ((-.92,.24),(-.38,.85),(0,1),(12,1),(26,1),(39,1)):
  stations.append((23.2+dx,16.25,0,1,f))
 for i in range(11):
  t=i*pi/20;stations.append((65.8+8.95*sin(t),10.47+5.78*cos(t),sin(t),cos(t),1))
 stations+= [(74.75,6,1,0,1),(74.75,0,1,0,1)]
 stations+=[(x,-d,nx,-nd,f) for x,d,nx,nd,f in reversed(stations[:-1])]
 cross=[(-4.4,-4.05),(-4.4,1.10),(-4.1,1.83),(-3.29,2.32),(-2.51,2.41),(2.45,2.41),(3.28,2.32),(4.12,1.84),(4.4,1.14),(4.4,-4.05)]
 def sweep(n,section,m):
  ns=len(section);vs=[];fs=[]
  for u,d,nx,ny,f in stations:
   for h,q in section:
    vs.append(mpt(74+sign*(u+1.55*nx*q*f),v+h*(.86+.14*f),d+ny*q*f))
  for row in range(len(stations)-1):
   for i in range(ns):
    a=row*ns+i;b=row*ns+(i+1)%ns
    fs.append([a,b,b+ns,a+ns])
  fs.extend([list(range(ns)),list(range(len(vs)-ns,len(vs)))[::-1]])
  submit(n,vs,fs,m,True)
 sweep('Folded ribbon',cross,'graphite')
 sweep('Fold accent',[(-2.7,2.35),(-2.33,2.51),(-1.73,2.51),(-1.46,2.35)],'body')
for k in range(7):
 v=28+39.6*k
 rib(v,False)
 if k<6:rib(v,True)
loft('Top shadow',[(-2,147,14,3.7),(1,151,16.95,4.9),(14,151,16.95,4.9),(17,147,15,3.9)],'gun')
loft('Top reveal',[(11,151,16.86,4.9),(12.1,152.5,17.18,4.9),(14.5,152.5,17.18,4.9),(15.6,151.25,16.76,4.9)],'rim')
# One continuous planar end section with concentric rolled borders.
def finish_band(n,p,m,*args):loft(n,[(y+add,w,h,r) for y,w,h,r in p],m,*args)
finish_band('Sill',[(235,145,15.5,3.7),(239,150,16.8,4.7),(244,151,17,5.1),(260,151,17,5.1)],'rubber')
finish_band('Profile seat',[(238,148,16.6,4),(239.6,154,18.35,5.5),(242,157.4,19.38,5.7),(248,157.4,19.38,5.7),(249.5,155.5,18.85,5.2)],'graphite')
finish_band('Seal',[(248,154,18,5.0),(250.1,156.3,18.9,5.4),(257.8,156.3,18.9,5.4),(259.4,154,18,5.0)],'rubber')
finish_band('Base plinth',[(257,154.8,18.6,5.6),(258,159,19.7,6.4),(259.8,161,20.5,6.85),(265,161,20.5,6.85),(266.9,158.6,19.9,6.4),(268.2,153.5,18.35,5.9)],'graphite',12)
finish_band('Sill glint',[(259.3,160.6,20.42,6.8),(260,161.4,20.6,6.9),(261,161.4,20.6,6.9),(261.4,160.8,20.48,6.8)],'steel')
# End face inlays: modelled in its tangent plane, so a raking camera still shows the reveal.
def below(n,p,w,h,y,d,m,rad=2.1,holes=()):
 start=len(parts)
 core(n,rr(p,y,w,h,rad),d*.5,m,min(.39,d*.4),holes=holes)
 for a in parts[start:]:
  a[3]=[mpt(785-x*1.55,268.07+add+dep-.35+d*.5,(129-z*1.75)/1.55) for x,dep,z in a[3]]
below('Recess under',9,130,44,-22,1.14,'rim',6)
below('Inset under',11,126,39,-19.5,1.8,'rubber',5)
for k in range(9):
 below('Tread under',28+k*11,5.5,29,-14.5,2.25,'poly',2.1)
# quiet angled keyline on the foot; no overlapping flat cap
layer('Triangle inset',rr(111,214+add,17,1.6,.67),14.5,15.16,'gun',.26)
for k in range(3):
 layer('Dot',rr(112+5*k,220+add,2.4,2.4,1.15),14.35,15.1,'body',.29)

(W/'shapes.json').write_text(json.dumps(parts,separators=(',',':')))
