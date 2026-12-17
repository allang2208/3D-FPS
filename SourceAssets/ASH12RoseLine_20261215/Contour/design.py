"""RoseLine. Illustration-space authoring of the decorative game mesh."""
import math,json,sys
from math import cos,sin,pi,radians,sqrt
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import Polygon,Point,LineString,box
from shapely import affinity
D=Path(__file__).resolve().parent
W=D.parents[2]/'Work/ASH12RoseLine_20261215_R3'
# The compact numbers here are image coordinates, projected into the source pose frame.
parts=[]
def xy(u,v):return ((944-u)/1.085,(226-v)/1.22)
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
  special=module.startswith(('09','11','04 '))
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
  a=lo+t*.72;z=hi-t*.72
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
def switch(name):
 global module
 module=name

def path(seq):
 pts=[seq[0]]
 for a,b,c in seq[1:]:
  p=np.array(pts[-1]);q=np.array(a);r=np.array(b);s=np.array(c)
  count=max(6,int(np.linalg.norm(s-p)/4))
  for t in np.linspace(0,1,count+1)[1:]:
   pts.append(tuple((1-t)**3*p+3*(1-t)**2*t*q+3*(1-t)*t*t*r+t**3*s))
 return np.array(pts)

# Artwork coordinates are measured in the supplied side illustration.
U=1.085;V=1.22
def shell(label,p,lo,hi,m,b=.62,r=0,holes=()):slab(label,p,lo,hi,m,b,True,r,holes)
def line(p,d,col='black',w=1,b=.18):shell('Pin line',strip(p,w),d-.12,d+.18,col,b)
def cap(x,y,d,r=4,finish='gun',shade='black',kind=6):
 # Sunken polygon socket with silver light-catching shoulder.
 s=r/4.
 shell('Cup',circ(x,y,r*1.18,9),d-1.42*s,d+.14*s,shade,.36*s)
 ring('Fine trim',(x,y),2.89*s,3.89*s,d-.36*s,d+.47*s,'steel',.14*s,28)
 ring('Boss',(x,y),1.35*s,3.04*s,d-.22*s,d+.78*s,finish,.31*s,24)
 ring('Recess',(x,y),.57*s,1.62*s,d-.05*s,d+.64*s,'black',.13*s,kind,30)
def axial(tag,xa,xb,y,d,r1,r2,m,b=.28,n=48,both=True):
 le=(xb-xa)/U
 b=min(b,le*.35,min(r1,r2)*.28)
 vs=[];fs=[]
 for x,r in [(0,r1-b),(b,r1),(le-b,r2),(le,r2-b)]:
  for k in range(n):
   a=k*2*pi/n
   vs.append([xy(xa,y)[0]-x,d+r*cos(a),xy(xa,y)[1]+r*sin(a)])
 for i in range(3):
  for j in range(n):
   p=i*n+j;q=i*n+(j+1)%n;fs.append([p,q,q+n,p+n])
 fs+=[list(range(n)),list(range(3*n,4*n))[::-1]]
 for sign in ([1,-1] if both else [1]):submit(tag,vs,fs,m,True,sign)
def top(label,p,y1,y2,m,b=.34,holes=()):
 # Map a plan view island to the dorsal face.
 a=len(parts)
 slab(label,p,y1,y2,m,b,False,holes=holes)
 for row in parts[a:]:
  row[3]=[[x,(226-z*V)/U+.35,(226-(d-.35))/V] for x,d,z in row[3]]
def skin(n,p,d1,d2,m,b=.54,holes=(),r=0):
 shell('FOLD '+n,p,d1,d2,m,b,r,holes)
def lozenge(u,v,w,h,sl,r=1.1):
 return rnd([(u,v),(u+w,v),(u+w+sl,v+h),(u+sl,v+h)],r)
def sloop(n,x0,x1,y0,y1,depth,chamfer,m,edge=.8,ry=1.5):
 # Chamfered outline lofts for the long closed decorative casing
 vs=[];fs=[]
 for x,k in [(x0,edge),(x0+edge,0),(x1-edge,0),(x1,edge)]:
  d=depth-k
  section=[(-d+chamfer,y0+k),(d-chamfer,y0+k),(d,y0+chamfer+k),(d,y1-chamfer-k),(d-chamfer,y1-k),(-d+chamfer,y1-k),(-d,y1-chamfer-k),(-d,y0+chamfer+k)]
  loop=list(rnd(section,ry).exterior.coords)[:-1]
  N=len(loop)
  vs+=[xyz(x,v,s) for s,v in loop]
 for j in range(3):
  for k in range(N):
   a=j*N+k;b=j*N+(k+1)%N;fs.append([a,b,b+N,a+N])
 fs+=[list(range(N))[::-1],list(range(3*N,4*N))]
 submit(n,vs,fs,m,True)

switch('01  Monolith')
sloop('Base volume',31,405,288.45,380.4,24.25,12,'dust',1.22,2.1)
sloop('Titan edge',23.4,39.6,289,380,25.65,13,'gun',2.6,2.35)
sloop('Thin return',29,35.6,288.2,380.9,26.04,13,'steel',.7,1.73)
sloop('Wrap pearl',37.8,86.9,287.2,380.8,26.81,12.35,'rose',1.27,1.16)
sloop('Dark divider',86.35,91.55,287.3,380.8,26.75,12,'steel',.45,1.4)
sloop('Upper shroud',90.8,355.7,287.24,380.8,26.74,12.2,'rose',1.2,1.35)
sloop('Split',355.4,359.8,287.17,380.82,26.7,11.93,'gun',.6,1.4)
sloop('Short return',359.75,401.96,287.2,380.76,26.81,12,'rose',1.15,1.45)
sloop('Reveal',401.9,418.5,287.2,380.8,27.5,12.47,'steel',1.4,1.75)
# Head end relief with nested pockets and a solid end face.
window=rnd([(46,314),(76,314),(84,320),(84,348),(74,356),(46,356)],3.1)
nose=[(38,300),(89,300),(106,340),(85,369),(38,369)]
skin('Head rim',nose,24.6,28.1,'petal',1.02,[window],1)
skin('Recess',window,26.54,26.97,'dust',.14)
for u in [48.,62.]:
 skin('Oblong bezel',rr(u-1,315.85,10.4,36.33,3.5),26.85,27.68,'wine',.34)
 skin('Depth',rr(u,317.2,8.5,33.85,2.9),27.45,27.98,'black',.33)
 line([(u+1.24,319.4),(u+1.24,348)],27.99,'gun',.92)
for y in [306,334,362]:
 skin('Notch',[(23.1,y-2.45),(29.7,y-2.9),(29.7,y+2.65),(23.1,y+2.5)],23.44,26.27,'black',.53)
# Inset seams wrap over the top plane; the ribs and edge lights remain separate geometry.
skin('Underprint',[(87.3,298),(399,298),(399,363),(373,370),(84,370),(104,340)],23.9,27.24,'gun',.42)
skin('Blush panel',[(92,299.0),(354,299.02),(353,305),(316.4,342.4),(109.8,342.4)],26.28,28.4,'petal',.69,r=1.1)
skin('Tail panel',[(358,299.05),(401.7,299.05),(401.7,321.9),(343.1,321.9),(357.5,306)],26.35,28.4,'rose',.61,r=1.)
skin('Key',[(347,323.3),(395.9,323.3),(374,346),(324.5,346)],26.96,27.63,'steel',.27)
for k in range(5):
 u=346+7*k
 line([(u,324.7),(u-18.8,344.33)],27.69,'rim',1.3)
skin('Lower blade',[(109.9,346.23),(370.2,346.23),(379.1,354.73),(379.1,369.3),(89.8,369.3)],25.39,28.23,'rose',.76,r=1.)
skin('Under lip',[(85.6,380.76),(92.8,368.19),(378.6,368.19),(378.6,380.65)],12.23,24.55,'mauve',.66)
skin('Edge splice',[(379,348),(401,325),(401,380.4),(379,380.4)],19.59,26.91,'rim',.51)
line([(109.2,344.2),(320.8,344.2),(340.8,323.8)],27.32,'black',2.18)
for x,y,m in [(164,344.22,'magenta'),(273,344.22,'blue'),(297,344.22,'magenta')]:
 line([(x-5,y),(x+6,y)],27.58,m,1.07)
for x,y in [(105,303.7),(105.8,364),(340,303.7),(339.2,364.0),(389.6,310.9)]:
 cap(x,y,28.3,4.3 if x<380 else 3.6)
for x in [105,344]:
 for j in [-1,1]:
  top('Inset',circ(x,j*11,3.3,7),286.7,287.95,'gun',.23)
  top('Inner',circ(x,j*11,1.45,2),286.45,286.8,'rim',.09)
# Inlaid serial cartouche and insignia border.
line([(117.6,309.2),(117.6,319)],28.6,'wine',.74)
for v in [329.8,333.6]:
 for i in range(18):
  x=155+i*1.17
  if i not in (3,7,10,15):line([(x,v),(x,v+2.9)],28.32,'rim',.43,.05)
def mark(x,y,d,s,m):
 p=poly([(x,y),(x+s,y-1.69*s),(x+2*s,y)])
 shell('Prism',p,d-.15,d+.22,m,.09,.15,[p.buffer(-s*.22)])
 line([(x+s,y-.38*s),(x+s,y-.85*s)],d+.1,m,s*.22)
mark(118.5,361.4,28.21,4.75,'rim')
switch('02  Obsidian')
sloop('Collar core',413.9,543.25,289.,379.5,25.,11.85,'black',1.4,2.85)
sloop('Graphite band',415.4,539.5,287.7,380.75,25.1,12.5,'gun',1.13,1.9)
sloop('Bridge seam',536.4,543.24,287.15,381.,26.46,14.29,'rim',.84,1.75)
# Vent motif carries around the upper edge.
ports=[strip([(445.3+15.43*j,291.49),(458.63+15.43*j,311.89)],6.96) for j in range(5)]
skin('Vented collar',[(419,282.1),(536,282.1),(536,323.7),(494,323.7),(469.7,346.35),(398.9,346.35),(418.8,326)],24.1,28.12,'graphite',.68,ports,.83)
for h in ports:skin('Vents',h.buffer(.27),24.06,26.84,'black',.37)
skin('Stepped groove',[(399.2,347.7),(471.8,347.7),(494,325.2),(536,325.2),(536,369),(399.2,369)],23.57,27.54,'black',.43,r=1.)
skin('Chevrons',[(399,350.1),(473.1,350.1),(495.3,329),(536.6,329),(536.6,367),(399,367)],23.73,28.59,'gun',.71,r=1.)
line([(402,348),(472.2,348),(495.3,326),(534,326)],27.89,'satin',.83)
line([(439,348.56),(471.2,348.56)],28.13,'magenta',1.25)
for x in (407,421,525):cap(x,359.54,28.51,3.66)
for x in (418,420,422):top('Scribe',rr(x,-11,1,22,.3),286.75,288,'gun',.12)
for y in (-3,3):top('Ridge',rr(418.5,y-1.2,42,2.4,.63),286.45,287.4,'rim',.24)
mark(520,344.6,28.62,4.,'ink')
for y in (341.7,344.5):line([(497,y),(518,y)],28.59,'ink',.72)
core('Under rail',[(417,376),(545,376),(545,388),(426,388)],13.5,'rim',1.1)
for i in range(9):
 u=425+12.95*i
 core('Bar',[(u,387),(u+9,387),(u+9,394),(u+2,394)],16.08,'gun',.66,r=.5)


switch('03  Spine')
# The silhouette bed is continuous; alternating lands and recessed planes create depth under the paint.
outline=[(542,288),(975,282),(997,278),(1283,279),(1290,289),(1287,397),(1263,404),(1093,418),(1069,429),(987,421),(958,400),(735,400),(722,405),(568,409),(565,412),(543,412)]
core('Chassis',outline,16.6,'gun',2.2,r=1.83)
core('Underside',[(547,379),(746,378),(737,403),(566,413),(544,411)],14.52,'black',1.53,r=1.8)
core('Top deck',[(543,280.4),(985,279.8),(1000,277.3),(1282,277.7),(1287,293),(544,293)],17.05,'rim',1.12,r=2.1)
core('Pale crown',[(984,284.3),(998,277.45),(1277,277.45),(1287,281.8),(1287,300),(979,299)],18.75,'pearl',1.24,r=2.06)
# Spine visible in overhead presentation.
top('Inlet',rr(981,-9.4,164,18.8,5),276.83,279,'steel',.7)
top('Channel',rr(987,-7.8,144,15.6,4),276.28,277.04,'gun',.38)
top('Rail stripe',rr(994,-6.55,131,13.1,3.5),276.04,276.8,'satin',.31)
for k in [1006,1109]:top('Dot',circ(k,0,3.53,7),275.44,276.6,'black',.28)
for k in range(22):
 x=555+8*k
 core('Sole ridges',[(x,403),(x+5,403),(x+5.2,412),(x,412)],15.3,'gun',.42,r=.48)
shell('Inside lip',[(619,318),(849,314),(907,307),(818,354),(612,354)],16.18,18.22,'black',1.01,r=1)
shell('Bar',rr(658,330,179,15.3,4.4),17.86,19.6,'rim',.8)
for j in range(8):shell('Recesses',rr(669+j*21.66,335.37,17.1,5.9,1.2),19.4,20.22,'gun',.45)
line([(674,333.9),(822,333.9)],19.95,'satin',.94)
line([(682,345),(822,345)],19.94,'steel',.53)
for j in (724,780,808):line([(j,343.1),(j+11,343.1)],20.4,'wine',1.38)
switch('04  Petal')
# Beveled relief in the upper and lower face, real negative space over the graphite bed.
s1=[lozenge(547.5+19.55*j,289.45,13.8,8.6,6,1.56) for j in range(4)]
s2=[lozenge(598.5+16.9*j,321.28,11.6,27.8,-22,1.45) for j in range(4)]
s3=[lozenge(607.75+31*j,360.4,30.9-10.3,36,-28.7,1.13) for j in range(3)]
s3=[lozenge(607.65+31.38*j,360.25,29.68,36.63,-28.49,1.24) for j in range(3)]
facade=[(543,287.4),(759,287.4),(719,323),(687,323),(654,359),(741,360),(702,399),(578,399),(568,411.6),(543,411.6)]
# Lower vents live on their own bridge plane.
front=[(543,287.4),(759,287.4),(719,323),(682,323),(653,360),(607,360),(567,411.9),(543,411.9)]
shell('Plate underlay',front,16.12,23.4,'mauve',1.46,1.12,s1+s2)
shell('Shoulder',[(543,287.4),(758.6,287.4),(732.6,310.3),(717.4,322),(606,322),(580,351.6),(542.8,351.6)],20.35,25.15,'rose',1.09,1.14,s1+s2)
shell('Lower tongue',[(543,326.8),(577.06,326.8),(600,311.33),(699,311.33),(684,322),(660,354.45),(588,354.45),(570,378.5),(543,378.5)],20.18,26.45,'rose',.88,.84,s2)
shell('Fairing',[(543,301.6),(716.5,301.6),(733.06,287.5),(758.24,287.5),(719.5,321.6),(685.94,321.6),(677.98,320.8),(605,320.8),(575,331.3),(543,331.3)],24.8,27.1,'rose',.53,.48,[box(578,320.6,685,355)])
shell('Rose facets',[(543,329.55),(568.7,329.55),(548,351.7),(543,351.7)],25.55,27.04,'mauve',.45)
shell('Rose crown',[(543,287.25),(734.21,287.25),(717,301.45),(543,301.45)],24.57,26.74,'petal',.65,.57,s1)
shell('Cheek',[(543,354.3),(587.34,354.3),(543.1,406.86)],22.64,26.89,'blush',.61,.62)
shell('Talon',[(544,407.53),(587.6,354.93),(614,354.93),(568.33,412.2),(544,412.2)],21.36,26.9,'rose',.87,1.04)
line([(546,406.7),(570,406.7)],26.8,'wine',.55)
shell('Lower screen',[(570,399.1),(606.4,355.77),(756,355.77),(717.5,399.1)],17.8,23.13,'black',.85)
for j in range(8):
 v=361+j*4.61
 shell('Louver',[(601-j*3.42,v),(704-j*3.42,v),(701-j*3.42,v+2.7),(599-j*3.42,v+2.7)],22.86,24.48,'gun',.51)
 line([(600-j*3.42,v),(700-j*3.42,v)],24.3,'steel',.51)
for j,h in enumerate(s1+s2):
 shell('Vent beds',h.buffer(.3),16.42,20.2,'black',.58)
 shell('Vent liner',h.buffer(.22),18.36,20.0,'gun',.37,0,[h.buffer(-1.32)])
for k in range(3):
 u=608.3+31.4*k
 shell('Inclined gull',[(u-9.25,359.3),(u,359.3),(u-29.,397.6),(u-38.6,397.6)],22.64,27.28,'mauve' if k else 'satin',.93,.7)
shell('Heel',[(661,351.9),(752.3,351.9),(713.57,398.72),(670.3,398.72),(699.6,360.42),(654.3,360.42)],22.71,27.47,'rose',1.08,.8)
shell('Heel polish',[(700.45,360.5),(732.6,360.5),(710.07,388.3),(678.94,388.3)],27.13,27.91,'blush',.46)
cap(717.96,311.65,27.23,3.05)
cap(727,359.62,27.66,3.1)
line([(721.86,288.12),(705.02,301.4)],26.81,'mauve',.51)
# Dorsal insert and parallel speed stripes.
core('Pink canopy',[(542.9,287.3),(755,287.3),(717,319),(543,315)],21.11,'rose',1.01,r=.54,holes=s1)
for sign in (-1,1):
 for i in range(4):
  x=547+i*19.35
  top('Top inlay',lozenge(x,sign*18.7-2.8,13.7,5.55,-4*sign),286.9,287.85,'black',.21)
switch('05  Alabaster')
# Narrow white planes define the line from the front to the black centre.
shell('Understep',[(637,360),(675,322.2),(720,322.2),(759.4,287.2),(987,287.2),(1012,284),(962,326),(842,333.1),(831,345.55),(823,345.55),(840,328.7),(691,328.7),(666,360)],18.07,23.98,'rim',.74,1.)
shell('Nickel liner',[(643,359.7),(676.2,323.35),(720,323.35),(760.22,287.73),(917.34,287.73),(835.46,319.2),(801.7,319.2),(790,329.05),(687.54,329.05),(663.24,359.7)],23.64,26.43,'steel',.79,1.1)
shell('Upper pearl',[(724,321.47),(762,287.35),(913.1,287.35),(864.38,304),(824,314.36),(778,314.36),(766.23,321.47)],24.64,28.97,'pearl',1.3,.93)
shell('Facet',[(781.5,313.91),(817.95,282.56),(930.4,282.56),(846.4,313.91)],28.06,29.4,'white',.93,.84)
shell('Facet shade',[(836.64,313.93),(889.9,289.36),(905.57,289.36),(861.62,314.88)],28.82,29.54,'nickel',.51)
shell('Anchor wing',[(859,312.85),(910,284),(983,284),(997,277.4),(1122,277.4),(1157,304.4),(1188,317),(1160.9,317),(1120,284.23),(1001,284.23),(978.03,300.38),(939.56,300.38),(914.04,313.4)],19.71,25.92,'pearl',.86,.78)
shell('Sill',[(714,399.35),(753.37,352.54),(903.44,352.54),(932.35,374),(1009.77,374),(1046,392.73),(1116,392.73),(1092,418.72),(985.19,418.72),(957.1,400.65),(877.4,400.65),(865.95,395.73),(748,395.73),(740.46,399.35)],16.52,23.81,'nickel',1.35,1.09)
shell('Lower ivory',[(730.1,397.86),(766.8,354.07),(901.36,354.07),(931.1,376.26),(1016.61,376.26),(1045.3,393.6),(1118.56,393.6),(1110.25,402.19),(1020.9,402.19),(1002.64,393.19),(754.27,393.19),(741.41,397.86)],23.16,28.64,'pearl',1.12,1)
shell('Chisel',[(846,354.01),(899.43,354.01),(949.39,388.78),(893.83,388.78)],28.12,29.13,'white',.53)
shell('Sweep',[(946.5,379.29),(1011.65,379.29),(1036.58,392.22),(1117,392.22),(1106,400.9),(1021.4,400.9),(1002,392),(928.7,392)],27.77,29.38,'white',.52)
shell('Yoke',[(959.67,398.67),(1016.22,398.67),(1023.6,402.8),(1092.6,402.8),(1078.3,427.36),(1061.85,429.5),(1046.5,422.7),(987.08,420.46)],16.35,22.48,'milk',1.52,1.03)
shell('Heel return',[(975,402.45),(1078.48,402.45),(1075.73,417.92),(1064.34,424.6),(1050.64,418.7),(991.64,417.9)],21.86,23.94,'pearl',.88)
for x,y,d,r in [(764,297.9,28.98,3.45),(768.35,385.04,28.74,3.93),(1065.7,412.28,24.18,5.15)]:cap(x,y,d,r)
# Selector inlay
shell('Selector lozenge',rr(803.6,378.71,50.4,8.47,3.24),28.1,29.18,'nickel',.3)
shell('Selector tab',circ(826,383,8.12,15).union(rr(824,378.9,26.5,6.67,3.25)),29.03,31.56,'gun',1)
line([(830,380.09),(848,380.09)],31.59,'satin',.9)
cap(826,382.9,31.55,4.7)
line([(844,372.5),(847.78,372.5)],28.83,'wine',1.31)
for i in range(3):line([(804,383.8+i*1.3),(810-i,383.8+i*1.3)],29.24,'gun',.61)


switch('06  Gallery')
# Continuous black escutcheon and reveal. The centre is a decorative layered relief.
outer=rnd([(834,350),(868,315),(911,315),(940,299.3),(978,299.3),(1001,282.7),(1112.4,282.7),(1157.15,320.9),(1212,320.9),(1230,350.4),(1211.68,354.42),(1164.5,354.42),(1115.34,392.94),(1042.47,392.94),(1011.44,377.1),(936,377.1),(902,351.58)],3.77)
inner=rnd([(916.1,324.4),(947.2,310.5),(982.9,310.5),(1003.7,296.1),(1108,296.1),(1151.68,330.6),(1199.76,330.6),(1204.6,336.4),(1201,348.59),(1150.87,348.59),(1106.79,380.24),(1043.36,380.24),(1013.5,365.91),(943.01,365.91),(916.1,350.64)],4.)
shell('Window dark',outer,16.61,19.07,'black',.9)
shell('Fine pearl rim',outer.buffer(1.25),20.27,28.17,'satin',.63,0,[inner])
shell('Outer reveal',outer,26.48,29.38,'rim',.94,0,[inner])
shell('Raised race',outer.buffer(-2.04),28.8,30.12,'graphite',.83,0,[inner.buffer(2.5)])
shell('Window piping',inner.buffer(3),25.6,30.63,'steel',.62,0,[inner.buffer(1.08)])
shell('Throat',inner.buffer(1.32),18.82,27.78,'gun',.67,0,[inner.buffer(-2.25)])

for x,y in ((944,306),(1007,291.4),(1103.04,291.51),(1209.5,332.4),(1108.3,385.24),(1044.3,384.47),(945.34,369.1)):
 cap(x,y,30.13,3.1,'gun','black')
shell('Inset badge',[(850,346.55),(870,324.55),(916.6,324.55),(916.6,355.83),(904.45,346.55)],29.15,30.45,'rim',.78,1.4)
shell('Nickel pip',[(855,343.3),(871,327.3),(915.31,327.3),(915.31,346.3),(902,343.3)],30.23,30.87,'gun',.38,.68)
mark(869.1,338.5,30.93,4.17,'gold')
for i in range(3):line([(881,333.8+1.7*i),(901.-i*2.97,333.8+1.7*i)],30.92,'steel',.77)
line([(906.6,338.5),(911.7,333.42),(911.7,339.31)],30.84,'ink',.7)
line([(849.9,350),(873.1,350)],29.48,'steel',.45)
carriage=len(parts)
# Layered art for the tinted viewing pane. All elements use the cosmetic rest frame.
shell('Noir chamber',inner.buffer(-1.95),18.87,19.33,'cavity',.31)
shell('Brushed rear wall',inner.buffer(-3.32),19.21,19.61,'burnish',.32)
shell('Silk frame',inner.buffer(-3.6),19.55,20.74,'rim',.37,0,[inner.buffer(-5.3)])
shell('Upper dark scallop',[(974.26,318.16),(1004.42,300.2),(1105.46,300.2),(1126.8,318.29),(1102,318.29),(1093.19,311.7),(1044.62,311.7),(1038.44,318.16)],19.46,20.28,'rim',.41,1.4)
shell('Lower dark scallop',[(998.01,361.17),(1019.82,361.17),(1045,375.48),(1105.14,375.48),(1129.81,356.29),(1115.3,356.29),(1093.5,363.72),(1047.08,363.72),(1035.72,356.52),(1003.34,356.52)],19.51,20.32,'rim',.36,1.29)
line([(975.35,317.65),(1005.1,300.92),(1081.55,300.92)],20.34,'steel',.71)
for k in range(9):
 x=1004.64+k*3.08
 shell('Serial mark',lozenge(x,304.7,1.01,3.15,-1.69,.24),20.25,20.46,'gun' if k%4 else 'steel',.08)
for k in range(3):
 shell('Red index',rr(1049.48+k*8.38,369.4,6.68,1.27,.51),20.21,20.53,'wine' if k!=0 else 'red',.14)
shell('Inner plaque',rr(959.45,331.83,60.8,16.36,5.17),19.48,20.47,'rim',.7)
shell('Plaque inset',rr(966.7,333.1,47.75,13.4,4.5),20.39,20.66,'gun',.19)
shell('Pearl glint',rr(972.16,337.71,21.97,1.2,.56),20.54,20.98,'steel',.23)
for z in (325.49,354.47):
 axial('Palladium band',939.61,1024,z,21.67,2.45,2.45,'silver',.26,28)
 for u,w,r,m in [(939.5,4.8,3.11,'rim'),(944.3,4.1,4.24,'steel'),(944.9,1.13,4.38,'satin'),(948.4,3,3.28,'gun'),(1011.28,4.49,3.73,'steel'),(1014.41,5.33,5.48,'silver'),(1017.2,1.56,5.69,'satin'),(1019.78,4.03,5.74,'rosemetal')]:
  axial('Polished ferrule',u,u+w,z,21.76,r,r,m,.17,28)
 for j in range(2):
  axial('Subtle index',952.27+2.16*j,953.03+2.16*j,z,21.67,2.49,2.49,'graphite',.11,20)
axial('Main faceted band',989.33,1110,340,21.4,5.57,5.57,'gun',.46,32)
axial('Inset flash',989.51,1019,340,21.45,5.91,5.91,'wine',.71,28)
axial('Satin crown',1014.4,1027.2,340,21.6,7.99,7.99,'steel',.58,36)
for i in [1015.47,1024.96]:axial('Piping',i,i+1.49,340,21.6,8.14,8.14,'silver',.2,32)
axial('Fine black band',1093,1199,340,21.41,4.88,4.82,'gun',.31,28)
axial('Shadow',1106.1,1140,340,21.41,6.03,5.02,'black',.31,24)
# Fine swept decorative coil across a dark field, with tapered turns.
def braid():
 vs=[];fs=[];steps=250;n=8
 for j in range(steps+1):
  t=j/steps
  a=t*math.tau*8.6
  radius=6.6-t*1.26
  for k in range(n):
   r=k*math.tau/n
   vs.append(xyz(1107.13+t*33.5+.92*cos(r),340+V*(radius+.88*sin(r))*sin(a),21.52+(radius+.88*sin(r))*cos(a)))
 for i in range(steps):
  for k in range(n):
   a=i*n+k;b=i*n+(k+1)%n;fs.append([a,b,b+n,a+n])
 fs.extend([list(range(n)),list(range(steps*n,(steps+1)*n))[::-1]])
 for sign in [1,-1]:submit('Turned ornament',vs,fs,'steel',True,sign)
braid()
for x in [1140.,1177.55,1192.27,1196.7]:
 axial('End band',x,x+2.45,340,21.5,5.42,5.42,'steel',.23,24)
axial('Ferrule',1097,1109.21,340,21.94,8.89,8.89,'copper',.43,36)
axial('Fine cut',1106.88,1108.76,340,21.94,9.01,9.01,'silver',.28,32)
for v in (318.36,361.18):
 shell('Sill edge',rr(1034.73,v,58.62,3.27,1.35),22.73,25.2,'rosemetal',.37)
for x in [1027,1095]:
 for v in [324,356]:
  shell('Rosette',circ(x,v,5.11,10),19.71,26.4,'rosemetal',.59)

switch('07  Crosslight')
# Die-cut four-spoke brooch with open centres, recessed jewel and direction changes in its polish.
xshape=rnd([(1021.5,315.3),(1078.01,315.3),(1086.5,305),(1096,305),(1101,316.5),(1101,326.15),(1090,326.15),(1083.11,335),(1083.11,345.3),(1091,353),(1100.1,353),(1100.1,364.16),(1095.7,376.36),(1086.2,376.36),(1080.56,366.32),(1072.22,361.71),(1050.8,361.71),(1043.7,369),(1033.7,369),(1021.5,359.76)],2.56)
holes=[rnd(p,2.08) for p in [[(1031,325.8),(1039.96,325.8),(1051.1,335.9),(1051.1,343.24),(1040.62,353.7),(1031,353.7)],[(1044,320.4),(1080.1,320.4),(1067.46,332.01),(1057.81,332.01)],[(1078.1,326),(1078.1,351.2),(1066.43,340)],[(1045.63,358.39),(1057.6,346.44),(1067.95,346.44),(1079.91,358.39)]]]
shell('Back X',xshape,24.1,27.24,'wine',1.09,0,holes)
arms=rnd([(1020.1,318.68),(1042,318.68),(1057.76,332.5),(1066.58,332.5),(1085.79,315.74),(1100.65,315.74),(1100.65,326.68),(1091.58,326.68),(1084.88,333.44),(1084.88,346.24),(1091.53,353.45),(1100.22,353.45),(1100.22,363.37),(1084.63,363.37),(1066.36,346.52),(1057.16,346.52),(1040.4,360.8),(1020.12,360.8)],2.18)
shell('Forged X',arms,26.65,32.37,'rosemetal',1.1,0,[holes[0],holes[2]])
shell('Cut highlight',arms.buffer(-1.17),32,32.77,'copper',.47,0,[holes[0].buffer(1.1),holes[2].buffer(1.1)])
# Fine bevels and layered translucent-red enamel give the centre brooch a cast, machined appearance.
shell('Crown recess',rr(1054.47,335.73,14.76,7.47,2.32),32.7,33.26,'wine',.39)
shell('Raised centre',rr(1055.41,336.7,12.79,5.39,1.43),33.12,33.63,'rosemetal',.22)
line([(1057.47,338.17),(1066.55,338.17)],33.65,'roselight',.68)
for x,y in [(1091.98,309.06),(1091.3,371.1),(1027,325.36),(1027,354.4),(1094,322.01),(1094,357.85)]:
 d=27.32 if y<314 or y>365 else 32.78
 cap(x,y,d,3.31,'satin','wine',6)
for g in ([(1044.76,322.18),(1055.37,332.33)],[(1043.41,355.02),(1055,344.99)],[(1069,345.5),(1083.5,358.23)],[(1069,333.45),(1085.31,319.25)]):
 line(g,32.9,'roselight',.71)
sideplate=rnd([(1087,333),(1093.86,329.43),(1101.1,329.43),(1106.7,333.15),(1106.7,346.58),(1101.1,350.5),(1094.05,350.5),(1087,346.82)],2.96)
shell('Crescent',sideplate,24.6,30.8,'wine',1.)
ring('Dark band',(1097.17,339.84),5.11,8.61,29.85,31.35,'rosemetal',.52,40)
ring('Polish',(1097.17,339.84),4.58,5.92,30.7,31.75,'silver',.19,36)
shell('Inset button',circ(1097.17,339.84,5.3,14),30.68,31.38,'rim',.54)
shell('Rose flag',rr(1095.09,336.75,11.28,6.56,1.2),31.06,32.34,'rosemetal',.61)
line([(1096.57,338.31),(1105.23,338.31)],32.43,'roselight',.58)
# Bring the artwork behind the clear shield, retaining all animation-space anchors.
for entry in parts[carriage:]:
 entry[3]=[[x,.35+np.sign(d-.35)*(19+(abs(d-.35)-19)*.641),z] for x,d,z in entry[3]]
switch('06  Gallery')
shell('Graphite seal',inner.buffer(1.32),27.42,30.82,'rim',.38,0,[inner.buffer(-.39)])
shell('Silver filet',inner.buffer(1.24),30.36,31.22,'silver',.22,0,[inner.buffer(.54)])
shell('Black line',inner.buffer(.32),30.47,30.94,'black',.14,0,[inner.buffer(-.38)])
switch('16  Resin')
shell('Clear pane',inner.buffer(-.56),28.98,30.63,'resin',.77)

switch('08  Arcade')
core('Track',rr(543,274.22,442,11.91,3.62),13.08,'rim',1.24)
for k in range(7):
 u=671+12.42*k
 core('Tooth',rr(u,273.84,6.11,6,1),12.82,'rose',.69)
# Curved bridge, two true windows and two relieved shoulders.
arch=[(549.4,279.66),(549.4,272.86),(587.64,270.5),(733.73,231.43),(765.14,224.53),(939.71,224.53),(956.33,236),(975.67,279.66)]
c1=rnd([(661,279.86),(666.85,263.49),(743.1,243.41),(754.55,243.3),(761.75,248.32),(760.79,276.1),(755.2,280.3)],6.1)
c2=rnd([(781.2,243.44),(889.71,243.44),(901.6,272.83),(781.21,272.83)],6.8)
core('Arcade',arch,10.76,'rose',1.2,r=1.64,holes=[c1,c2])
shell('Inner bevel',arch,9.8,13.4,'mauve',1.11,1.38,[c1.buffer(.26),c2.buffer(.26)])
relief=rnd([(629.5,269),(657.66,261.75),(656.11,272.65),(629.5,272.65)],2.)
inlay=rnd([(913.86,249.07),(951.71,249.07),(956.37,262.87),(913.95,262.87)],2.66)
shell('Arch outer',arch,12.92,15.24,'rose',1.38,1.72,[c1.buffer(1.09),c2.buffer(1.38),relief,inlay])
shell('Arch upper',[(558.3,273.92),(737.21,227.82),(767.63,224.14),(943.3,224.14),(953.3,236.08),(900.33,236.08),(891.89,232.01),(745.98,232.01),(578,275.9)],14.46,15.77,'petal',.58,1.23)
shell('Incision',inlay.buffer(-.26),13.04,14.11,'dust',.39)
line([(915.64,250.33),(949.44,250.33),(952.11,256.77)],14.23,'gun',1.06)
for v in (254.6,258.9):line([(927,v),(949,v)],14.35,'mauve',.76)
shell('Return',[(953.24,237.71),(961.36,237.71),(979.24,279.36),(970.79,279.36)],13.23,15.34,'gun',1.08,.74)
core('Upper raised rail',rr(747.08,224.33,194.2,6.3,2.11),12,'mauve',.73)
for i in range(9):
 u=789.47+12.43*i
 core('Aligned teeth',rr(u,220.72,6.8,6.38,.58),13.68,'petal',.52)
core('Rail tip',rr(766.48,220.85,17.27,5.56,.72),12.72,'rose',.54)
for x in (769.5,938.46):
 core('Gusset',rr(x-8.33,265,16.65,17.7,6.7),14.94,'rose',1.3)
 shell('Mount',circ(x,274,8.27,15),13.87,19.8,'satin',1.07)
 cap(x,274,19.8,6.1,'gun')
core('Front hood',[(547,280),(547,266),(553,252.5),(563,252.5),(572,264.4),(588,264.4),(593,270.1),(578,274.7),(575,280)],10.63,'gun',1.08,r=1.2)
shell('Tip',rr(548,265.37,27.2,14.98,1.21),9.71,12.3,'steel',.74)
for y in (267.54,271.8):line([(549,y),(573,y)],12.55,'rim',1.45)
cap(560.3,275.58,12.5,3.2)
core('Apex',[(917.55,218.79),(929.8,218.79),(932.2,210.42),(940.3,210.42),(951.58,235.7),(923.35,235.7)],11.65,'gun',1.16,r=1.2)
shell('Apex facet',[(918.8,219.17),(941.18,219.17),(950.1,233.96),(924.36,233.96)],10.54,13.1,'steel',.75)
cap(935.85,226.51,13.21,5.14,'blueglass')
# Long recessed graphic on the sloping spine, shaped to be legible from overhead.
def ramp(n,pts,h,k,material):
 i=len(parts);top(n,pts,h,k,material,.23)
 for entry in parts[i:]:
  for p in entry[3]:
   u=944-p[0]*U
   p[2]-=(270.55-(u-588)*.265+max(0,u-747)*.14)/V
ramp('Ramped bezel',rnd([(600,-5.5),(749,-9.2),(764,-8.2),(766,8.2),(749,9.2),(600,5.5)],3.6),-2.21,1.72,'petal')
ramp('Inset',rnd([(606,-3.64),(748.3,-6.01),(757,-5.34),(758,5.35),(746.46,6.1),(606,3.64)],3.),-2.86,-1.63,'mauve')
ramp('Shadow',rr(662,-4.93,80.6,9.86,2.4),-3.02,-2.22,'wine')
for n in range(10):ramp('Inset steps',rr(666+n*7.58,-4.6,4.85,9.2,.48),-3.32,-2.9,'dust')
for x,z in [(560.6,262.33),(935.7,218.4)]:
 top('Stop cap',rr(x-6.66,-9.62,13.32,19.24,2.4),z-1.22,z+2.65,'rim',.62)
 top('Inner channel',rr(x-4.61,-7.65,9.22,15.3,2.32),z-1.61,z-.98,'steel',.27)
switch('10  Tail')
tail=path([(1076,399),((1146,394),(1199,393),(1277.12,395.84)),((1277.2,425),(1279.96,461),(1283,483.5)),((1264,484.53),(1221.9,484.93),(1209.08,483.4)),((1198,468),(1195.51,426),(1174,419.84)),((1158.25,415.26),(1107,425.66),(1077,427.3))])
core('Buttress',tail,19.29,'dust',1.81,r=1.52)
shell('Return pad',tail,18.85,22.25,'mauve',1.95,1.75)
side=path([(1079.27,405.21),((1121,400),(1160,399),(1233,399.4)),((1243,426),(1254,457),(1260.88,482.63)),((1242,483.26),(1229,483),(1212.83,483)),((1197.43,449),(1201,424.3),(1175,415.79)),((1157.86,409.9),(1119,420.48),(1080,424.96))])
shell('Porcelain insert',side,21.88,24.6,'rose',1.84,1.18)
shell('Facet',[(1214,483.2),(1225.2,461.2),(1263.75,461.2),(1267.59,483.35)],24.13,24.85,'dust',.62,.93)
shell('Ivory anchor',[(1231.7,397.1),(1288,388.74),(1284,483.57),(1267.3,483.57)],21.61,25.32,'pearl',1.35,1.27)
# Coordinates on the original drawing. The rear edge rolls out at both ends, with a longer scoop below centre.
from silhouette import rear
def ease(t):
 t=max(0.,min(1.,t));return t*t*(3.-2.*t)
def outline_at(v):
 waist=ease((v-293)/95.)*(1-ease((v-399.)/72.))
 a=1289.76+.79*ease((v-282)/25.)-2.2*ease((v-309)/101.)-1.92*ease((v-441)/44.)
 d=25.73-1.31*waist-2.48*ease((v-475)/10.2)-2.94*ease((292-v)/10.1)
 return a,float(rear(v)),d
def seq_curve(v,r):
 a,b,d=outline_at(v)
 arc=min(8.8,(b-a)*.435)
 # Low, rolling bands interrupt the specular edge only. Keep the outline continuous.
 phase=(v-297.7)*math.tau/10.43
 fluting=(.5+.5*cos(phase))**2*ease((v-289.)/11.)*ease((480.-v)/10.)
 b-=.46*fluting
 curve=[]
 for side in [1,-1]:
  k=side*(d-r)
  half=[(a+r,k-side*5.8),(a+1.06+r,k-side*2.14),(a+3.05+r,k-side*.64),(a+4.68+r,k)]
  r0=arc-.67*fluting
  for j in range(14):
   t=j*pi/26
   half.append((b-r0+r0*sin(t),side*(d-r-r0+r0*cos(t))))
  for j in range(1,6):
   w=j/5.5
   half.append((b+.22*math.sin(w*math.pi*.53),side*(d-r-r0)*(1-w)))
  curve+=half if side==1 else half[::-1]
 return curve
def form():
 vs=[];fs=[]
 rows=[282.05,282.39,283,283.72,284.97,286.56,287.77,289.04]+list(np.linspace(290,479,234))+[480.,481.,482.,483.,483.7,484.29,484.8,485.18]
 for v in rows:
  r=1.77*ease((287.-v)/5.)+1.46*ease((v-481.)/4.21)
  border=seq_curve(v,r);n=len(border)
  vs.extend(xyz(u,v,d) for u,d in border)
 for i in range(len(rows)-1):
  for j in range(n):
   a=i*n+j;b=i*n+(j+1)%n
   fs.append((a,b,b+n,a+n))
 fs.extend((list(range(n))[::-1],list(range(len(vs)-n,len(vs)))))
 submit('Sculpted back roll',vs,fs,'arcskin',True)
 (W/'tail_topology.json').write_text(json.dumps({'N':n,'M':len(rows)}))
form()
# Keep the slim dark insert inside the uninterrupted soft curve.
# Sidewall echo, graphite undercut, lacquer reveal, inset black elastomer.
cover=rnd([(1279,281.4),(1291,281.4),(1295.1,286.1),(1295.2,308.44),(1293.4,326.8),(1292.58,380.1),(1292.55,445),(1292.76,480.2),(1289.69,484.75),(1277.89,484.75),(1277.88,467),(1280.3,438.7),(1280.1,331.2),(1277.3,305.12)],2.45)
core('Heel rim',cover,23.79,'rim',1.29)
shell('Gasket trim',cover.buffer(-.4),23.35,25.14,'steel',.55)
shell('Inlaid return',cover.buffer(-1.26),24.9,26.43,'gun',.88)
shell('Mould line',rnd([(1287.57,285.56),(1290.85,285.56),(1291.45,309.4),(1289.71,328.43),(1288.71,441.1),(1289.1,480.35),(1286.15,480.35),(1285.47,441.21),(1286.91,329.22),(1288.08,309.41)],.94),26.03,26.61,'black',.25)
shell('Pewter reveal',strip([(1287.81,287.3),(1288.63,309.21),(1287,327.91),(1286.57,376.58),(1285.75,438.9),(1286.55,478.02)],.76),26.52,26.95,'satin',.17)
padface=rnd([(1297.6,290.7),(1305.1,290.7),(1307.3,301.8),(1304.7,324.01),(1303.81,339.87),(1302.67,354.56),(1301.82,373.28),(1301.34,391.55),(1301.62,409.97),(1302.8,429.44),(1304.86,449.44),(1306.05,466.8),(1304.5,474.37),(1296.43,478.84),(1294.51,473.83),(1293.92,440.72),(1293.47,386.78),(1294.57,321.4)],2.67)
shell('Side mould',padface,22.77,26.75,'softtouch',.82)
shell('Inlaid pinstripe',padface.buffer(-.94),26.47,26.97,'padgrain',.26,0,[padface.buffer(-1.69)])
shell('Stippled centre',padface.buffer(-1.98),26.44,27.02,'microtex',.24)
for j in range(3):
 y=305.78+4.1*j
 line([(1298.2,y),(1303.57,y+2.42)],27.09,'dust' if j==0 else 'gun',1.37,.25)
for y in (339.,428.92):
 shell('Bridge tab',rr(1286.18,y,6.86,11.23,1.2),26.18,26.95,'rim',.43)
 line([(1287.2,y+.82),(1292.23,y+.82)],26.97,'steel',.63)
 line([(1287.12,y+10.39),(1292.27,y+10.39)],26.97,'steel',.59)
 for n in range(3):
  line([(1288.45,y+3.35+n*2.11),(1291.35,y+3.35+n*2.11)],26.98,'graphite',.76)

shell('Tapered face',[(1113,279.71),(1282.56,278.11),(1287,292.7),(1284.15,350.4),(1230,350.4),(1213,321.56),(1156,321.56)],18.61,26.22,'milk',1.44,1.98)
shell('Satin step',[(1115,281.99),(1159.08,281.99),(1174.84,300.86),(1224,300.86),(1241.3,348.37),(1229.1,348.37),(1214.88,323.23),(1156.58,323.23)],25.87,26.62,'pearl',.48,1.04)
line([(1227,312.6),(1241.47,345.45)],26.6,'red',3.01)
line([(1238.3,327.88),(1242.5,332.43)],26.59,'satin',1.48)
for x,y in [(1276.2,301.37),(1276.11,341.12)]:cap(x,y,26.28,4.17)
shell('Shadow sill',[(1110.2,401),(1160.7,353.25),(1211.4,353.25),(1228,350.7),(1285.42,350.7),(1285.42,403.87)],16.14,23.76,'rim',1.14,1.35)
shell('Sill frame',[(1113.84,400.97),(1162.45,357.9),(1213.3,357.9),(1223.2,351.6),(1285.63,351.6),(1282,359.66),(1241.1,359.66),(1218.31,380.4),(1189.7,380.4),(1167.72,400.97)],23.19,27.73,'rose',1.02,1.38)
shell('Kick',[(1141.21,378.51),(1162.52,359.17),(1210,359.17),(1186.9,378.51)],27.65,27.98,'petal',.53,.31)
for k in range(2):shell('Recess',lozenge(1194+k*17.3,383.16,14.12,17.1,-16.44),23.54,24.87,'steel',.58)
shell('Corner',[(1210.87,401.1),(1240.9,371.9),(1270.1,371.9),(1285.78,358.33),(1285.78,378.59),(1262.34,400.64)],23.25,26.67,'rose',.85,1.14)
line([(1231.6,399.24),(1253.4,379.24),(1283.1,379.24)],26.83,'dust',1)
shell('Inlay',[(1230,401),(1254,379.6),(1285,379.6),(1262,401)],25.55,26.47,'mauve',.78)
# Porcelain return with a recessed iris, silver lip and dark countersunk centre.
chev=rnd([(1235.91,404.7),(1282.27,404.7),(1281.6,436.62),(1260.52,436.62),(1251.79,428.18)],2.18)
shell('Chamfer line',chev,25.14,25.74,'nickel',.37)
shell('Pale lower facet',chev.buffer(-.89),25.53,26.03,'pearl',.39)
eye=(1269.69,421.51)
shell('Iris shadow',circ(*eye,11.21,16),25.69,26.18,'rim',.4)
ring('Iris bevel',eye,7.82,9.81,25.98,26.76,'satin',.28,56)
ring('Iris collar',eye,5.29,7.92,25.86,27.09,'steel',.42,56)
ring('Iris inner lip',eye,4.57,5.47,26.01,27.21,'nickel',.16,48)
shell('Dark core',circ(*eye,5.24,12),26.06,26.52,'black',.19)
ring('Iris cut',eye,1.74,3.75,26.48,26.6,'gun',.05,6,11)
line([(1258.38,444.6),(1265.33,444.6),(1268.7,441.95),(1279.26,441.95)],25.4,'nickel',.85)
for i in range(4):
 line([(1266+i*3.41,452.62),(1267.5+i*3.41,456.22)],25.34,'red' if not i else 'nickel',1.3)
line([(1215.4,476.88),(1224.35,464.5),(1255.03,464.5)],24.97,'mauve',1.09)
line([(1224.61,465.14),(1255.28,465.14)],24.99,'petal',.47)
cap(1222.1,454.1,24.52,4.58)
cap(1272.4,470.33,25.42,2.4)
# Scribe bordering the colour break.
line([(1262.8,291.21),(1276.08,291.21),(1279.89,295.36)],26.16,'nickel',.81)
line([(1237.12,312.8),(1248.27,342.04)],26.34,'nickel',.88)
for j in range(3):
 line([(1245.1+j*3,327.7),(1246.7+j*3,331.57)],26.24,'red' if not j else 'nickel',1.31)

switch('11  Pillow')
pad=rnd([(1119,275),(1124.08,271.17),(1262.12,271.17),(1267.78,277.28),(1264.5,287.73),(1240.8,308.72),(1159.52,308.72)],4.1)
core('Gasket',affinity.translate(pad,yoff=2),23.19,'rubber',1.83)
shell('Lip',affinity.translate(pad,yoff=1.5),21.6,28.02,'gun',1.6)
core('Mould',pad,24.75,'rose',3.96)
shell('Cap side',pad,22.62,29.21,'rose',2.13)
shell('Crown bevel',[(1120,275.12),(1124,271.43),(1263,271.43),(1267.8,277.54),(1264.2,287.84),(1134,287.84)],23.98,29.58,'petal',1.18,2.69)
top('Cushion top',rr(1122,-29.63,144.5,59.26,12.34),270.82,277.3,'petal',2.04)
for x in (1168,1233.6):cap(x,296.41,29.29,4.28)


switch('09  Cell')
u0=53.
angle0=.142
arcR=1215.
endv=186.
def ribbon_frame(u,v):
 s=min(v,endv)/V
 t=angle0+s/arcR
 tail=max(0,v-endv)/V
 x=(arcR+(u-u0)/U)*cos(t)-arcR*cos(angle0)-tail*sin(t)
 z=(arcR+(u-u0)/U)*sin(t)-arcR*sin(angle0)+tail*cos(t)
 return 999.9+U*x,412.1+V*z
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
  hw=w/(2*U)
  for q in range(4):
   a0=q*pi/2;cx=(hw-r)*(1 if q in (0,3) else -1);cy=(dep-r)*(1 if q in (0,1) else -1)
   for i in range(seg+1):
    a=a0+i*pi/(seg*2)
    vs.append(mpt(u0+U*(cx+r*cos(a)),v,cy+r*sin(a)))
 n=4*(seg+1)
 for j in range(len(profiles)-1):
  for k in range(n):
   r=j*n+k;l=j*n+(k+1)%n;fs.append([r,l,l+n,r+n])
 fs.extend([list(range(n))[::-1],list(range(len(vs)-n,len(vs)))])
 submit(label,vs,fs,m,True)
loft('Smooth continuous shell',[(-23,97.,12.6,3.27),(-16,105,13.2,3.84)]+[(v,106.33,14.73,4.37) for v in np.linspace(-12.,184.,48)]+[(190,103.18,14.1,4.2)],'sleeve')
black=rnd([(1.1,-6),(39,-6),(39,146),(33,164.39),(26,173.37),(25,184),(1,184)],3.03)
body=rnd([(38,-8),(105,-8),(105,188),(25,188),(25,175),(35.4,161.1),(38,148)],3.21)
slot=rr(54.25,18.11,11.69,110,5.76)
tri=rnd([(48,166.9),(95.4,133.61),(99.15,133.61),(99.15,175.46),(48,175.46)],3.51)
layer('Soft black spine',black,11.2,16.05,'sleeve',1.52)
layer('Edge detail',rr(4.05,3.5,2.75,172.75,1.2),15.51,16.65,'graphite',.31)
layer('Mid stripe',rr(33.7,3.45,2.86,144.73,1.22),15.51,16.63,'gun',.32)
layer('Ivory sleeve',body,11.87,16.82,'milk',1.51,[slot,tri])
layer('Foot shadow',tri.buffer(.46),14.53,15.04,'nickel',.25)
layer('Foot emboss',tri.buffer(-2.),14.7,15.86,'pearl',.73)
layer('Lens lip',slot.buffer(.67),16.15,17.01,'satin',.24,[slot.buffer(-.48)])
layer('Smoked well',slot.buffer(.22),14.42,15.34,'black',.28)
for j in range(8):
 v=23.34+j*13.02
 layer('Indicator',rr(54.35,v,11.4,11.02,.89),15.03,15.62,'ochre',.46)
 layer('Brass',rr(54.65,v+1.55,11,5.03,.62),15.48,16.15,'gold',.38)
 layer('Glint',rr(54.82,v+2.21,10.6,1.53,.61),15.98,16.33,'gilt',.14)
layer('Edge inlay',rr(95.3,2,2.84,127,1.29),16.54,17.34,'pearl',.33)
def rib(v,rightside):
 sign=1 if rightside else -1
 start=20 if rightside else 13
 stations=[(start,16.3,0,1,.01),(start+.7,16.3,0,1,.81),(start+1.7,16.3,0,1,1),(34,16.3,0,1,1)]
 for j in range(10):
  t=j*pi/18
  stations.append((46.73+6.98*sin(t),10.2+6.1*cos(t),sin(t),cos(t),1.))
 stations.extend([(53.71,5.,1,0,1),(53.71,0,1,0,1)])
 stations+= [(x,-d,nx,-nd,f) for x,d,nx,nd,f in reversed(stations[:-1])]
 section=[(-3.59,-3.2),(-3.59,1.18),(-3.35,1.81),(-2.56,2.51),(-1.87,2.55),(1.96,2.55),(2.79,2.4),(3.47,1.92),(3.59,1.26),(3.59,-3.2)]
 vs=[];fs=[];ns=len(section)
 for u,d,nx,ny,f in stations:
  for h,q in section:vs.append(mpt(u0+sign*(u+U*nx*q*f),v+h*(.89+.11*f),d+ny*q*f))
 for j in range(len(stations)-1):
  for i in range(ns):
   a=j*ns+i;b=j*ns+(i+1)%ns;fs.append([a,b,b+ns,a+ns])
 fs.extend([list(range(ns)),list(range(len(vs)-ns,len(vs)))[::-1]])
 submit('Return rib',vs,fs,'pearl' if rightside else 'graphite',True)
for k in range(5):
 rib(17.42+k*31.65,False)
 if k<4:rib(20.62+k*33.17,True)
loft('Heel core',[(181.3,106,16.25,4.7),(186,108,17.2,5.5),(189.64,106.4,17,4.7)],'gun')
loft('Ceramic shoe',[(182.2,108,16.94,4.85),(183.7,112.4,18.03,5.1),(185.1,114.1,19.48,5.8),(192.18,114.1,19.48,5.8),(194.03,111.3,18.3,5.18),(195,108,17.65,4.79)],'rose',11)
loft('Sole',[(194,110,18.41,5.2),(195.61,110.2,18.47,5.2),(197.13,108,17.6,5.1)],'rim',10)
layer('Shoe stripe',[(0,182.4),(29,182.4),(31.06,178.4),(103.51,178.4),(105,188.44),(.24,188.44)],16.4,19.67,'petal',.67)

switch('12  Grip')
def cb(p):return path(p).tolist()
# The profile and seam paths share the image frame; all render angles see the same sculpted shell.
from silhouette import left,right,smooth,cushion
from scipy.interpolate import PchipInterpolator
N=192
def make_grip():
 stations=np.r_[np.arange(393.,512.,.48),np.linspace(512.4,524.49,37),525.12,525.68,526.03,526.52,526.7]
 theta=np.arange(N)*math.tau/N
 # Arc-length distribution on the rounded rectangular section.
 param=np.linspace(0,math.tau,4097)
 xx=np.sign(np.cos(param))*abs(np.cos(param))**.613
 yd=np.sign(np.sin(param))*abs(np.sin(param))**.613
 arc=np.r_[0,np.cumsum(np.hypot(np.diff(xx)*1.67,np.diff(yd)))]
 t=np.interp(theta/(2*math.pi)*arc[-1],arc,param)
 s=np.sign(np.cos(t))*abs(np.cos(t))**.613
 w=np.sign(np.sin(t))*abs(np.sin(t))**.613
 s[[0,N//2]]=[1,-1];w[[0,N//2]]=0.
 h=stations[:,None]
 q=(s[None,:]+1)/2
 tip=smooth(522.,526.85,h)
 v=h-q*(12.90*smooth(471.,516.4,h))+1.04*np.sin(q*np.pi)*smooth(502.,524.,h)
 v-=smooth(523.,526.7,h)*.5*(np.abs(w)[None,:]**2)
 # Keep heel rolled around the bottom seam, with uninterrupted front and back silhouettes.
 u=left(np.clip(v,393,526.7))*(1-q)+right(np.clip(v,393,513.8))*q
 u+=(1.-q)*smooth(522.8,526.7,h)*1.08
 depth=PchipInterpolator([393,402,415,424,437,451,475,492,506,514,523,526.7],[14.8,15.3,15.28,15.62,16.91,17.48,17.99,17.69,16.89,17.31,17.9,14.45])(stations)[:,None]
 belly=depth+cushion(u,v)
 belly+=.46*np.sin((q-.18)*math.pi)-.24
 D=belly*w
 # Bottom bevel and continuously rounded back, modelled rather than a flat stack of plates.
 D[-3:]*=np.array([.982,.949,.913])[:,None]
 a=np.stack([(944-u)/U,D,(226-v)/V],axis=2)
 M=len(stations)
 vs=a.reshape((-1,3)).tolist()
 fs=[]
 for r in range(M-1):
  for k in range(N):
   i=r*N+k;j=r*N+(k+1)%N;fs.append([i,j,j+N,i+N])
 # Close the two ends as parallel strips to preserve the heel's shallow twist.
 for start in [0,(M-1)*N]:
  for k in range(N//2):
   row=[start+k,start+k+1,start+(N-k-1)%N,start+(N-k)%N]
   fs.append(list(dict.fromkeys(row)))
 submit('Continuous grip',vs,fs,'shell_grip',True)
 (W/'grip_topology.json').write_text(json.dumps({'N':N,'M':M}))
make_grip()
# Dark inset mark and silver pin on the graphite border.
cap(862.64,501.98,17.44,3.36,'graphite','rim')
ring('Lower key',(862.64,501.98),2.07,2.31,17.97,18.26,'steel',.056,24)
shell('Throat',rnd([(853.2,518.7),(855.43,515.14),(865.22,513.01),(867.5,514.41),(856.83,516.76),(855.45,518.4)],.41),16.32,18.38,'black',.27)
line([(855.34,517.97),(864.51,515.83)],18.3,'steel',.52,.09)
switch('13  Bow')
a=cb([(742,396),((750,402),(740,434),(757,438)),((774,438),(798,439),(819.93,437.74)),((822,421),(819.23,398),(824.37,390))])
b=cb([(750.01,398),((756,410),(744,432),(762.74,432.86)),((774.77,433.23),(792,435.62),(802.81,432.05)),((810.4,427.17),(803.65,406.6),(806.17,397.1))])
p=rnd(a,3.2);q=rnd(b,2.68)
core('Frame',p,8.69,'gun',1.42,holes=[q])
shell('Reveal',p.buffer(-.64),8.34,9.66,'graphite',.71,0,[q.buffer(.72)])
shell('Inner rim',q.buffer(1.64),9.16,9.78,'satin',.27,0,[q.buffer(.9)])
switch('13a  Stem')
s=cb([(780,396),((791.25,408.45),(791,423),(779.8,429.75)),((791.12,431.09),(799,411),(794,398.4)),((790.2,391.3),(786.26,390.11),(780,396))])
s=rnd(s,1.22)
core('Crescent',s,5.73,'gun',1.02)
shell('Return',s.buffer(-.86),5.66,6.3,'steel',.54)
shell('Shadow',s.buffer(-1.72),6,6.64,'graphite',.39)
switch('14  Tab')
core('Heel switch',[(1063,414),(1072,416.98),(1076.23,449.03),(1070.57,449.68),(1063,428.22)],4.6,'rim',.78,r=1.64)


# The right-side ornament follows the existing game animation track.
switch('15  Slider')
def star(label,p,a,b,m,rad=.8):
 slab(label,affinity.translate(poly(p),yoff=30.6),a+4.1,b+4.1,m,rad,True,.85,sides=(-1,))
star('Runway',rr(694,257.4,123,25.28,4),10,21.36,'rim')
star('Trough',rr(698,261,112,14.42,2.27),21.11,21.95,'gun')
star('Mark',rr(705,263.8,98.03,1.82,.85),21.74,22.41,'steel',.31)
switch('15a  Shuttle')
star('Shadow',[(700,266),(719,260),(740,262),(747,274),(740,279),(708,279)],22.11,26.87,'rim')
star('Bead',[(701,265),(719,259),(740,261),(746,274),(741,277),(709,277)],25.86,28.35,'rosemetal')
star('Rose',[(701,264.83),(719,258.85),(736,260.1),(727.44,274.22),(707,274.2)],27.81,29.48,'rose')
star('Lustre',[(703,265),(719,259),(728,259),(725,262),(704,267)],28.99,29.64,'petal',.32)
for j in range(4):star('Groove',lozenge(735+j*2.31,265.34,1.28,8.16,-4.28,.52),28,29.37,'black',.24)
star('Flash',rr(708,269.5,13,1.33,.61),29.43,29.76,'magenta',.14)
(W/'shapes.json').write_text(json.dumps(parts,separators=(',',':')))
print('SHELLS',len(parts))
