"""Eclipse-X. Illustration-space authoring of the decorative game mesh."""
import math,json,sys
from math import cos,sin,pi,radians,sqrt
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import Polygon,Point,LineString,box
from shapely import affinity
D=Path(__file__).resolve().parent
W=D.parents[2]/'Work/ASH12EclipseX_Signal_20261215'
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

# All construction below is in the existing illustration co-ordinate space.
# Anchor the moving cap to the contact patch in the right-hand animation.
def xy(u,v):return (u,v)
def xyz(u,v,y):return (u,y,v)
pose=json.loads((W.parent/'ASH12EclipseX_Motion_20261215'/'pose.json').read_text())
cx,cy,cz=pose['art_contact']
sx=pose['sweep'][0]
deep=-cy+.35
def art(label,g,back,front,finish,b=.22,r=0,voids=()):
 slab(label,affinity.translate(poly(g),cx,cz),back,front,finish,b,True,r,
      [affinity.translate(poly(a),cx,cz) for a in voids],sides=(-1,))
def pin(x,z,y,R=1.55):
 art('Socket',circ(x,z,R,10),y-.3,y+.14,'black',.085)
 art('Faceted trim',circ(x,z,.85*R,10),y+.07,y+.31,'steel',.105,voids=[spin(circ(x,z,R*.41,2),x,z,15)])
 art('Index',circ(x,z,R*.28,2),y+.11,y+.19,'graphite',.03)
switch('Rigid | channel')
left=sx-44.8
right=10.
outline=[(left,-9),(left+4,-12),(right-3,-12),(right+3,-6),(right+3,2),(right-2,6),(left+7,6),(left,0)]
groove=rr(sx-37,-6.95,42-sx,9.4,2.6)
art('Inset shadow',outline,11.6,19.0,'black',.85,1.0)
art('Satin bevel',outline,18.55,21.55,'graphite',.58,.90,[groove])
art('Recessed channel',groove,18.95,19.4,'black',.1)
art('Steel reveal',rr(sx-36,-6.53,40-sx,.64,.27),19.36,19.7,'steel',.08)
art('Upper reflection',rr(sx-35,1.43,39-sx,.48,.18),19.38,19.68,'gun',.06)
art('Rim',[(sx-38,3.55),(5.8,3.55),(3.7,5.42),(sx-35.8,5.42)],21.2,21.92,'steel',.14,.18)
art('Lower reveal',[(left+8,-9.4),(2,-9.4),(6,-7.66),(left+6,-7.66)],21.35,22.14,'gun',.19,.23)
art('Tail enamel',[(left+.6,-7.8),(left+4.4,-10.6),(left+12,-10.6),(left+9,-7.5)],21.48,22.15,'graphite',.22,.35)
for j in range(3):
 x=left+15+j*2.05
 art('Witness',[(x,-10.6),(x+1.14,-10.6),(x+2.27,-9.46),(x+1.15,-9.46)],21.43,21.75,'satin',.08)
pin(left+3.94,-3.6,21.6,1.67)
pin(9.12,-3.3,21.6,1.77)
# Fine breaks in the fixed black inlay give the lit artwork a stationary reference.
for i in range(4):
 x=sx-26+i*16
 art('Register',rr(x,-6.22,.75,1.38,.15),19.35,19.58,'satin',.065)
switch('Animated | Eclipse')
# Overlapping bevels, bright back-facing cap and a long, unbroken upper highlight.
# The palm surface and animated pivot are taken from the accepted Fit scene.
backing=[(-37,-4.5),(-32.5,-8.8),(-8.2,-8.8),(-3.6,-5.5),(-3.6,3.3),(-9.4,7.5),(-31,7.5),(-37,3.1)]
art('Undercut',backing,22.20,23.10,'black',.47,.98)
art('Edge return',backing,23.05,24.0,'satin',.42,.98)
art('Oxblood return',[(-36,-4),(-32,-8),(-11.4,-8),(-7,1.7),(-10.4,6.7),(-30.8,6.7),(-36,2.7)],23.87,26.0,'wine',.56,.76)
# Cross-grain ruby window wraps onto the trailing end. It remains visible in foreshortening.
art('Prism rim',[(-39,-3.1),(-35,-6.8),(-30,-6.8),(-30,5.3),(-34.4,5.3),(-39,1.5)],22.56,27.6,'rim',.6,.85)
art('Prism rear',[(-39.5,-2.7),(-36.3,-5.8),(-34.5,-5.8),(-34.5,4.2),(-36,4.2),(-39.5,1.45)],23.0,27.25,'rose',.38,.52)
art('Lens crown',[(-38,-3.3),(-35.6,-5.65),(-32.2,-5.65),(-32.2,5.1),(-35.4,5.1),(-38,2.6)],27.05,28.23,'peak',.42,.54)
# Interrupted enamel surrounds a dark trapezoidal lens with a bright moving chevron.
main=[(-34.7,-4.7),(-31.8,-7.6),(-11,-7.6),(-8.4,-3.9),(-8.4,3.28),(-11.2,6.44),(-31.2,6.44),(-34.7,3.31)]
art('Ceramic',main,25.91,28.85,'red',.69,.81)
inset=[(-32.45,-.48),(-27.95,-5.21),(-14.45,-5.21),(-11.13,-.48),(-14.44,4.24),(-27.94,4.24)]
art('Lens reveal',inset,28.68,29.18,'black',.17,.58)
art('Arrow glow',[(-31.45,-.45),(-27.7,-4.42),(-24.21,-4.42),(-27.73,-.45),(-24.21,3.46),(-27.7,3.46)],29.04,29.8,'rose',.21,.26)
art('Arrow line',[(-30.85,-.45),(-27.6,-3.98),(-25.92,-3.98),(-29.02,-.45),(-25.92,3.01),(-27.6,3.01)],29.76,29.98,'peak',.08,.15)
art('Stripe',[(-26.32,-.45),(-24.46,-2.19),(-14.37,-2.19),(-13.03,-.45),(-14.37,1.32),(-24.46,1.32)],29.11,29.58,'cherry',.14,.23)
art('Core',[(-25.43,-.45),(-24.2,-1.35),(-15.65,-1.35),(-14.66,-.45),(-15.65,.41),(-24.2,.41)],29.51,29.85,'peak',.12,.18)
# Contrasting silhouette across the top, outside of the finger contact patch.
art('Top bevel',[(-35,4.94),(-29.6,8.84),(-11.35,8.84),(-7.12,4.1),(-11.54,4.1),(-14.34,6.02),(-28.75,6.02),(-31.9,4.94)],22.83,27.2,'steel',.52,.48)
art('Bright dorsal',[(-33.5,6.35),(-29.4,9.26),(-12.04,9.26),(-10.22,7.28),(-28.96,7.28),(-31.06,6.35)],23.22,27.6,'rose',.28,.34)
art('Dorsal filament',rr(-29.1,8.79,15.52,.77,.25),23.78,26.31,'peak',.17)
art('Shadow keel',rr(-10.4,-5.85,14.3,7.42,1.46),19.32,22.27,'gun',.36)
art('Moving shoulder',[(-13,-7.36),(-9.5,-9.45),(3,-9.45),(6,-6.7),(6,1.1),(3.25,3.8),(-9.4,3.8),(-13,.31)],22.18,24.45,'rim',.52,.86)
art('Floating edge',[(-13,-7.1),(-10.1,-8.7),(3.2,-8.7),(5.7,-6.2),(5.7,1.1),(3.45,3.4),(-9.6,3.4),(-13,.1)],24.37,24.98,'steel',.18,.6)
pad=[(-12.6,-6.5),(-9.5,-8.23),(2.75,-8.23),(5.5,-5.35),(5.5,.92),(3.12,3.18),(-10.05,3.18),(-12.6,.5)]
art('Spine',pad,24.94,deep+1.27,'charcoal',.52,.78)
art('Copper red cap',[(-12,-4.4),(-8.25,-4.4),(-3.2,2.78),(-9.44,2.78),(-12.0,.47)],deep+.98,deep+1.99,'red',.24,.48)
art('Divider',[(-8.6,-5.3),(-7.85,-5.3),(-2.3,2.41),(-3.1,2.41)],deep+1.18,deep+1.68,'graphite',.10,.1)
art('Light slit',rr(-9.54,-7.16,8.36,1.75,.48),deep+1.16,deep+1.48,'black',.12)
art('Pulse',rr(-9.21,-6.86,7.55,1.12,.48),deep+1.45,deep+1.59,'peak',.09)
art('Contact face',[(.25,-5.6),(3.01,-5.6),(4.9,-3.48),(4.9,.61),(3.6,2.01),(-3.42,2.01),(-5.28,-.42)],deep+1.21,deep+1.58,'rubber',.13,.48)
for i in range(5):
 x=-1.48+i*1.31
 foot=max(-4.85,-2.-i*1.24)
 art('Diagonal rib',spin(rr(x-.33,foot,.73,1.44-foot,.29),x,1.46,18),deep+1.53,deep+2.12,'grip',.14)
pin(-8.63,-.06,deep+2.0,1.39)
(W/'motion_geometry.json').write_text(json.dumps(parts,separators=(',',':')))
