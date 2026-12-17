"""Eclipse-X. Illustration-space authoring of the decorative game mesh."""
import math,json,sys
from math import cos,sin,pi,radians,sqrt
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import Polygon,Point,LineString,box
from shapely import affinity
D=Path(__file__).resolve().parent
W=D.parents[2]/'Work/ASH12EclipseX_20261215_R3'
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

switch('01  Spine')
core('Monocoque',[(188,221),(834,211),(865,207),(1030,207),(1078,244),(1267,245),(1267,366),(1081,366),(1034,384),(907,386),(830,370),(510,370),(490,358),(194,358)],22,'gun',2.4,r=2)
slab('Floating bed',[(195,223),(837,214),(868,211),(1029,211),(1074,245),(1269,245),(1269,368),(1053,368),(1010,382),(869,375),(803,365),(500,364),(453,361),(195,362)],19.8,24.8,'black',1.6)
core('Crown',[(188,217),(850,206),(1032,205),(1061,229),(1020,238),(190,242)],20,'steel',1.6)
core('Raised shoulder',[(1026,212),(1259,212),(1268,218),(1269,253),(1059,253)],21,'gun',1.6,r=4)
slab('Belt',[(479,312),(718,311),(849,352),(1051,351),(1094,311),(1269,311),(1269,375),(1060,375),(1009,387),(865,384),(780,370),(468,370)],21,28,'body',1.35,r=1.6)
# continuous inlaid rail under the red chin
switch('02  Crimson')
core('Front lip',[(184,236),(190,218),(209,219),(210,361),(187,364)],24,'black',2.1,r=2.8)
core('Chin backing',[(191,290),(428,297),(443,359),(439,368),(193,368)],27,'gun',1.35,r=2)
slab('Shadow panel',[(189,225),(504,219),(445,272),(377,272),(327,328),(254,365),(190,362)],21,27.5,'black',.9)
# upper row of small openings
slab('Upper bevel',[(190,218),(469,218),(444,240),(191,240)],20.4,32.6,'vermilion',1.05,holes=[rnd([(198+28*i,223),(218+28*i,223),(225+28*i,232),(205+28*i,232)],2.3) for i in range(4)])
slab('Scarlet ledge',[(470,218),(504,218),(481,240),(446,240)],21,32.6,'red',1)
core('Roof scarlet',[(190,218),(504,218),(499,233),(190,233)],22,'red',1.1)
vents=[rnd([(238+i*24,306),(263+i*24,275),(280+i*24,275),(255+i*24,306)],2.1) for i in range(4)]
slab('Red face',[(190,241),(480,241),(451,268),(376,268),(335,316),(258,316),(222,350),(191,350)],22.2,33.7,'red',2.1,r=1.5,holes=vents)
slab('Carmine foot',[(191,315),(256,315),(221,350),(192,350)],28,34.4,'wine',1.15)
slab('Facet',[(191,241),(435,241),(418,254),(278,254),(252,274),(191,274)],32,35.4,'vermilion',1,r=1.5)
slab('Scarlet haunch',[(191,276),(247,276),(204,309),(191,309)],32,35.4,'red',1.1)
for i,p in enumerate(vents):
 slab('Vent inset',p.buffer(.9),26.8,28.6,'black',.45)
 slab('Vent glint',[(245+i*24,303),(265+i*24,278),(268+i*24,278),(248+i*24,303)],28,29,'wine',.24)
bolt(446,253,33.7,.92)
slab('Brow trim',[(191,351),(220,351),(255,317),(341,317),(378,270),(472,270),(457,279),(386,279),(348,329),(262,329),(219,373),(193,373)],23,35,'red',1.25)
slab('Diagonal bezel',[(219,370),(262,321),(338,321),(379,270),(484,270),(470,278),(387,278),(354,315),(424,315),(413,326),(273,326),(235,370)],26.8,36,'steel',1.3)
slab('Chin window',[(238,370),(272,325),(422,325),(383,370)],26,30,'black',1.05)
for j in range(8):
 u=271-3.85*j;v=326+5.35*j
 slab('Louver',[(u,v),(u+143,v),(u+140,v+3.9),(u-3,v+3.9)],29,31.4,'red' if j%3==0 else 'wine',.58)
for j in range(3):
 u=233+j*45
 slab('Black brace',[(u,370),(u+36,325),(u+48,325),(u+13,370)],29,36,'gun',1.0)
slab('Chin edge',[(218,369),(427,369),(428,374),(216,374)],26,36,'black',.7)
slab('Red clasp',[(377,369),(424,313),(489,313),(439,369)],24,35.9,'red',1.65)
slab('Heel facet',[(410,369),(439,336),(465,336),(437,369)],34,37,'wine',1)
slab('Red latch',[(424,311),(498,311),(478,331),(409,331)],32,37,'vermilion',1)
bolt(460,322,37,.9)
switch('03  Mantle')
slab('Titan upper',[(450,268),(506,218),(837,214),(858,209),(897,209),(859,247),(824,256),(670,258),(639,275),(512,275),(501,268)],23,31.8,'body',1.6,r=1.3)
slab('Steel wedge',[(451,268),(507,219),(586,219),(517,272)],30,35.1,'steel',1.1)
slab('Brow',[(534,257),(591,216),(723,216),(655,257)],30,37,'satin',1.8)
slab('Brow facet',[(587,222),(595,216),(719,216),(700,222)],35.3,37.8,'edge',.65)
slab('Prow',[(644,253),(712,214),(851,214),(830,231),(717,231),(682,253)],29.8,35,'gun',1.2)
slab('Prow edge',[(709,215),(851,213),(833,226),(692,226)],34,36,'steel',.85)
slab('Upper jaw',[(679,275),(732,246),(818,246),(864,216),(899,216),(864,261),(779,276)],26.6,31.2,'body',1.0)
slab('Lower jaw',[(445,369),(497,313),(696,313),(776,351),(844,355),(872,377),(775,368),(726,352),(530,352),(511,369)],25,33,'gun',1.3,r=1.5)
slab('Inscription bed',[(466,363),(503,316),(684,316),(750,362),(711,362),(677,342),(481,342)],30,34.1,'body',1.2)
slab('Lower slash',[(672,315),(711,315),(758,345),(840,345),(883,377),(793,368),(756,368)],30,35.2,'steel',1.15)
slab('Heel',[(716,318),(800,340),(842,340),(857,351),(770,351)],32,36,'satin',.78)
slab('Plinth',[(764,368),(883,370),(1035,370),(998,395),(957,402),(841,398)],15,27,'body',1.6,r=3)
slab('Plinth lip',[(804,375),(979,376),(956,403),(839,399)],26,28.5,'gun',1.2,r=2)
slab('Right flank',[(1011,376),(1098,306),(1267,306),(1267,375),(1210,375),(1237,333),(1132,333),(1089,376)],23.8,32,'gun',1.5)
slab('Right sweep',[(1014,373),(1072,315),(1168,315),(1194,304),(1266,304),(1266,312),(1198,312),(1174,323),(1089,323),(1037,373)],29.7,35.2,'steel',1.1)
slab('Right rail',[(1044,373),(1103,321),(1228,321),(1198,346),(1118,346),(1088,373)],29,34,'body',1.5)
slab('Rear red corner',[(1154,375),(1205,326),(1244,326),(1267,310),(1267,375)],27,33.6,'red',1.3)
slab('Heel red slash',[(1190,375),(1214,345),(1261,345),(1236,375)],32.8,35,'vermilion',1.25)
slab('Rear rim',[(1025,212),(1262,214),(1268,222),(1268,302),(1192,302),(1174,269),(1080,269)],21,29,'carbon',1.5,r=2.3)
slab('Rear armor',[(1190,218),(1266,217),(1267,302),(1191,302),(1168,261),(1081,261),(1064,241)],25,30,'gun',1.6)
slab('Pattern overlay',[(1079,242),(1246,240),(1263,265),(1263,300),(1196,300),(1175,265),(1090,265)],29,31.4,'forged',.85)
slab('Witness',[(1183,253),(1188,253),(1209,299),(1205,299)],31,32.1,'red',.35)
for j in range(3):
 u=1104+j*18
 slab('Rear diagonal',[(u,368),(u+18,352),(u+31,352),(u+13,368)],27.4,30.7,'steel',.85)
for x,y,d,f in [(512,236,35.2,.99),(518,356,33,.94),(562,355,33,.68),(957,391,28.5,1.2),(1256,241,30,1),(1255,291,31.4,1),(597,351,35,1.45)]:
 bolt(x,y,d,f)
slab('Toggle',rr(590,347,49,9,4),32,37,'steel',.9)
slab('Toggle recess',rr(601,349,33,3,1.1),36.8,37.6,'black',.33)
switch('04  Eclipse')
# The drum is framed by two rings, three interrupted brushed covers and recessed light pipes.
C=(959,294)
def band(name,ri,ro,lo,hi,m,b=.24,ns=168,start=0,length=360):
 ring(name,C,ri,ro,lo,hi,m,b,ns,start,length)
def revolved(name,profile,m,n=192):lathe(name,xyz(*C,0),profile,m,n,1)
def ellipse_disk(name,n,ys,m):
 # An uninterrupted crown at centre with a clear optical falloff (solid fan).
 vv=[xyz(*C,ys[0][1])];ff=[]
 for r,h in ys[1:]:
  for i in range(n):
   a=2*pi*i/n;vv.append(xyz(959+1.55*r*cos(a),294+1.75*r*sin(a),h))
 for j in range(n):
  ff.append((0,j+1,(j+1)%n+1))
  for q in range(1,len(ys)-1):
   k=(q-1)*n+1;ff.append([j+k,(j+1)%n+k,(j+1)%n+k+n,k+j+n])
 cap=len(vv);vv.append(xyz(*C,ys[-1][1]))
 for j in range(n):ff.append((cap,cap-n+j,cap-n+(j+1)%n))
 for s in (1,-1):submit(name,vv,ff,m,True,s)
ellipse_disk('Shadow cassette',168,[(0,34),(53,34),(54.4,33),(54.4,24),(52,22.3)],'gun')
revolved('Outer bezel',[(30,44.7),(33,43),(39,43.3),(40.3,45),(40.4,48.7),(40.0,51.4),(38.7,53.1),(36,54.2),(33,54.2),(31,52.6)],'gun')
band('Machined outer lip',50.1,51.15,39.1,40.4,'satin',.16)
band('Isolator',42,49.95,39.8,40.75,'black')
band('Crimson trough',43.6,48.3,40.3,41.02,'wine')
band('Outer diffuser',44.1,47.7,40.6,41.35,'cherry')
band('Stepped guide',44.85,47.06,41,41.7,'rose',.17)
band('Optic vein',45.42,46.35,41.6,41.94,'peak',.08)
band('Nickel trim',43.0,43.78,40.2,42,'edge',.13)
band('Insulation',26.3,43.25,33.4,40.4,'black')
band('Brushed step',27.5,42.3,39.9,41.3,'steel')
band('Cup shadow',31.2,40.93,40.9,42.18,'rim')
# Very small index marks sit in the lower race, away from the light path.
for j in range(12):
 a=j*30
 band('Azimuth',32.1,40.38,41.66,42.83,'body' if j%3 else 'steel',.27,22,a+.65,28.7)
 band('Red inner race',32.8,33.55,42.7,42.96,'copper',.06,22,a+1.45,27.1)
 band('Etched race',38.85,39.6,42.7,43.05,'gun',.08,22,a+1.4,27.2)
 for k in range(1,6):
  band('Calibration',36.4 if k==3 else 37.77,38.86,42.72,43.04,'satin' if k==3 else 'steel',.045,2,a+k*5-.28,.56)
for j in range(8):
 a=45*j
 # alternating flush inset bridges and polished shouldered keepers
 band('Edge notch',48.4,53.45,38.4,40.8,'black',.26,10,a-5.9,11.8)
 band('Petal',40.5,53.5,39,43.37,'gun',.43,12,a-4.7,9.4)
 band('Tang',41.75,52.4,42.8,43.81,'satin' if j in (5,7) else 'body',.31,10,a-3.9,7.8)
 band('Stripe stop',41.4,42.45,43.35,44,'black',.16,10,a-3.5,7)
 angle=radians(a)
 x,y=959+74.4*cos(angle),294+84*sin(angle)
 ring('Seat',(x,y),.2,2.08,43.55,44.08,'rim',.11,40)
 ring('Micro fastener',(x,y),.64,1.66,43.8,44.39,'steel',.15,40)
 ring('Key',(x,y),.22,.74,44.12,44.42,'black',.04,6,30)
 if j%2==0:
  band('Shoulder',33,40.91,42.31,43.75,'steel',.18,12,a-4.6,9.2)
  band('Shoulder inset',35.3,39.9,43.65,44.19,'gun',.13,10,a-3,6)
  band('Lamp',36.1,38.6,44,44.36,'ember',.1,6,a-.65,1.3)
revolved('Lens cup',[(33,.25),(36,.25),(38.5,21),(41.5,24.2),(42.8,27),(43.58,29.6),(43.58,30.7),(43,31.98),(40.6,32.2),(39,30.6),(34,29.4)],'steel')
band('Silk edge',30.7,31.5,42.6,43.83,'satin',.17)
band('Shadow fillet',28.3,30.55,42.75,44.06,'black',.22)
band('Red mounting',24.8,28.9,40.4,43.18,'copper')
band('Inner veil',25.25,28.28,42.68,43.68,'cherry')
band('Inner glow',25.72,27.62,43.48,44.12,'rose',.13)
band('Hairline',26.18,27.05,44.04,44.45,'peak',.1)
band('Rim black',24.28,25.33,41.1,43.64,'wine')
band('Rim polished',24.52,24.97,43.53,43.92,'satin',.09)
ellipse_disk('Convex smoked crystal',160,[(0,43.07),(7,42.96),(13.2,42.81),(17.5,42.6),(21.7,42.34),(24.54,41.92),(24.6,40.3)],'glass')
# Lower intensity light sleeves, continuous soft shoulders with stepped black/chrome returns.
for sx in [-1,1]:
 def link(a,b,r,mat,be=.44,n=48):
  left=xyz(959+max(sx*b,sx*a),294,34.45);t=(b-a)/1.55
  e=min(be,.29*t)
  lathe('Conduit',left,[(0,.49),(0,r-e),(e,r),(t-e,r),(t,r-e),(t,.49)],mat,n,0)
 for a,b,r,m in [(78,95,4.8,'gun'),(82,98,3.25,'rose'),(93,100,6.65,'wine'),(98,102,8.1,'satin'),(101,117,9.35,'gun'),(116,121,10,'steel'),(120,124,9.7,'black'),(123,127,8.85,'satin'),(126,137,7.45,'body'),(136,162,6.45,'cherry'),(162,169,8.8,'gun'),(168,171,9.2,'edge'),(170,178,7.8,'steel'),(177,185,6.35,'body'),(184,188,5.6,'copper'),(187,194,4.6,'wine')]:
  link(a,b,r,m)
 for k in range(6):
  t=134+k*4.75;link(t,t+3.52,8.2,'steel' if k in (0,5) else 'gun',.48)
  if k!=5:link(t+3.4,t+4.8,7.6,'ember',.11,32)
 link(106,108.3,9.49,'rim',.13);link(110,111.4,9.5,'satin',.15)
 link(81,94,4.99,'ember',.37)
# Draw continuous ribbons with a swept profile. The reflected highlights are real facet transitions.
switch('04a  Light ribbons')
def path(seq):
 pts=[seq[0]]
 for a,b,c in seq[1:]:
  p=np.array(pts[-1]);q=np.array(a);r=np.array(b);s=np.array(c)
  count=max(6,int(np.linalg.norm(s-p)/4))
  for t in np.linspace(0,1,count+1)[1:]:
   pts.append(tuple((1-t)**3*p+3*(1-t)**2*t*q+3*(1-t)*t*t*r+t**3*s))
 return np.array(pts)
def ribbon(name,line,base,w,h,mat,b=.32,up=0):
 p=path(line)
 tangent=np.gradient(p,axis=0);tangent/=np.linalg.norm(tangent,axis=1)[:,None]
 n=tangent[:,::-1]*[-1,1]
 tot=np.insert(np.linalg.norm(np.diff(p,axis=0),axis=1).cumsum(),0,0)
 vs=[];fs=[]
 for i,(pt,vec) in enumerate(zip(p,n)):
  t=tot[i]/tot[-1]
  width=w(t) if callable(w) else w
  h0=base(t) if callable(base) else base
  width/=2
  bevel=min(width*.57,b)
  for u,d in [(-width+bevel,0),(-width,bevel*.4),(-width,h-bevel*.7),(-width+bevel,h),(width-bevel,h),(width,h-bevel*.7),(width,bevel*.4),(width-bevel,0)]:
   x,y=pt+vec*(u+up);vs.append(xyz(x,y,h0+d))
  if i:
   for ii in range(8):
    j=(ii+1)%8;a=(i-1)*8;fs.append([a+ii,a+j,a+8+j,a+8+ii])
 fs+=[list(range(7,-1,-1)),list(range(len(vs)-8,len(vs)))]
 for s in (1,-1):submit(name,vs,fs,mat,False,s)
upper=[(598,280.1),((620,280.1),(666,280.1),(697,280.1)),((743,280.1),(757,270.6),(788,264.3)),((817,258.4),(844,253),(854,243)),((866,232),(872,222),(884,214))]
lower=[(594,306.9),((631,306.9),(662,306.9),(695,306.9)),((730,306.9),(758,319.5),(783,324.9)),((809,330.5),(832,335.5),(841,341.6)),((846,344.8),(849,348.3),(853,351.8))]
for ix,line in enumerate([upper,lower]):
 z=37.65 if ix==0 else 36.55
 def taper(t):return min(1.,.11+min(t/.13,(1-t)/.08))
 for width,depth,height,material in [(14,-1.2,1.2,'gun'),(10,-.1,.48,'steel'),(8.9,.31,.45,'rim'),(6.6,.7,.33,'wine'),(4.1,.9,.38,'cherry'),(2.45,1.23,.36,'rose'),(.98,1.54,.24,'hot')]:
  ribbon('Arc',line,lambda t:z+depth-3*(1-min(1,t/.55)),lambda t:width*taper(t)+.15,height,material,min(height*.58,.42))
 for side in (-1,1):
  ribbon('Arc',line,lambda t:z-3.65-3*(1-min(1,t/.55)),lambda t:8*taper(t)+.1,3.08,'body',.36,side*1.32)
center=[(617,294),((664,294),(726,294),(771,294))]
slab('Arc trough',rr(380,286.5,394,15,4),23,28.4,'gun',1)
slab('Arc bed',rr(391,289,370,10,3),28,29,'black',.56)
for j in range(4):
 for w,h,d,m in [(30,6.25,29.38,'wine'),(24,3.1,29.86,'rose'),(19,1.25,30.15,'hot')]:
  slab('Pulse',rr(442+j*49-w/2,294-h/2,w,h,h*.33),d-.71,d,m,.21)
for width,e,d,m in [(10,15,29.7,'wine'),(6,12,30.2,'cherry'),(3.3,9,30.65,'rose'),(1.22,5.6,31,'peak')]:
 ribbon('Pulse bus',center,d-.65,lambda t:width*(.28+.72*min(1,t/.08))+e*(max(t-.76,0)/.24)**2,.77,m,.24)
# Elegant converging fan at the left of the coupler
for s in (-1,1):
 ribbon('Arc',[ (715,294+3*s),((733,294+3*s),(748,294+6*s),(764,294+10*s)) ],31.31,1.4,.8,'copper',.19)
slab('Arc end',rr(1147,290,34,8,3),25,32.6,'black',.72)
slab('Arc return',rr(1148,292.6,28,2.8,1.3),32,33,'rose',.34)

switch('05  Bridge')
core('Upper saddle',[(191,211),(819,211),(831,219),(819,225),(191,225)],18,'gun',1.55)
core('Arch',[(194,212),(200,199),(265,197),(513,141),(771,141),(809,204),(815,212)],11.55,'gun',2.3,r=2.3,holes=[rnd([(368,204),(377,187),(494,157),(509,157),(509,204)],7),rnd([(536,157),(699,157),(720,204),(536,204)],10),rnd([(304,204),(361,189),(353,204)],4)])
slab('Top strut',[(196,203),(264,195),(517,141),(775,141),(785,150),(509,150),(260,203)],9.7,13.25,'steel',.96)
slab('Anchor gusset',[(718,161),(784,161),(804,199),(732,199)],10.5,14.45,'body',1,r=2,holes=[[(730,168),(779,168),(790,187),(740,187)]])
slab('Arched stripe',[(780,145),(788,145),(811,197),(804,197)],9.7,13.7,'red',.7)
for i in range(3):slab('Grip lines',rr(755+i*2,173+i*4,23,2.4,.75),11,12.6,'steel',.23)
for x in (217,522,766):
 core('Pier',rr(x-19,192,38,21,3),14.5,'gun',1.4);bolt(x,202,14.6,1.77)
core('Crest',[(201,193),(205,172),(223,172),(236,193)],9.5,'gun',.85,r=1)
core('Cap',[(737,144),(749,122),(754,110),(767,110),(780,144)],10,'gun',.85,r=2)
bolt(762,130,10,1.1)
core('Deck',rr(498,137,245,9,1.2),10.32,'gun',.68)
for j in range(11):core('Tread',rr(501+14.78*j,134.19,8.2,7,.5),10.32,'body',.4)
switch('06  Comb')
core('Carbon pad',[(1028,211),(1035,199),(1238,199),(1243,206),(1210,246),(1080,246)],25.9,'rubber',2.2,r=5)
slab('Weave',[(1033,205),(1037,199),(1236,199),(1242,207),(1207,242),(1086,242)],24.2,34.4,'carbon',1.55,r=4)
for x in (1099,1193):bolt(x,229,34.4,1.23)
# Shallow inset and a continuous woven crown for high-angle views.
def top_tile(n,p,d,h,m,be,holes=()):
 first=len(parts);slab(n,p,d,h,m,be,False,holes=holes)
 for q in parts[first:]:
  q[3]=[(x,z+.35,y-.35) for x,y,z in q[3]]
top_tile('Crown piping',rr(1036,74,201,110,13),-42.1,-39.34,'rim',1.55)
top_tile('Twin weave',rr(1038,76,197,106,11),-40.3,-38.53,'carbon',1.32)
top_tile('Crown stripe',rr(1045,83,183,92,7),-38.81,-38.16,'gun',.52,[rr(1046.7,84.7,179.6,88.6,5.8)])
switch('08c  Dorsal inlay')
core('Bridge return',[(748,146),(786,146),(810,198),(796,198),(772,162),(750,161)],10.75,'gun',1.35,r=1.8)
top_tile('Bezel',rr(865,100,136,58,6.4),-42.3,-40.91,'rim',.86)
port=rr(886,118,96,22,5)
top_tile('Bevel',rr(866.7,101.6,132.6,54.8,5.4),-41.18,-39.94,'body',.78,[port])
for i in range(7):
 u=889+i*12.7
 top_tile('Inset fins',rnd([(u,136),(u+6,121.75),(u+13,121.75),(u+7,136)],1.35),-41.21,-40.5,'gun',.39)
for p in (877,990):
 top_tile('Fixing',circ(p,129,4.15,8),-40.55,-39.6,'rim',.32)
 top_tile('Cap',circ(p,129,3.07,8),-39.76,-39.18,'steel',.32,[circ(p,129,1.51,2)])
top_tile('Side red piping',rr(896,106,72,1.87,.75),-40.45,-39.66,'red',.22)
top_tile('Side red piping',rr(896,150,72,1.87,.75),-40.45,-39.66,'red',.22)
switch('06  Comb')

switch('07  Spur')
core('Spur',[(257,375),(480,375),(471,392),(445,434),(439,454),(428,458),(415,443),(337,401),(293,396),(272,407),(258,406)],11.2,'poly',2.1,r=4,holes=[rnd([(373,386),(459,386),(428,428)],7.1)])
slab('Wing',[(257,376),(378,376),(353,396),(292,394),(268,406),(256,405)],10.1,14.2,'gun',1,r=3)
core('Overmold',[(319,394),(338,391),(430,443),(427,450),(405,441)],12.8,'rubber',1.5,r=2.5)
for j in range(18):
 x=337+j*4.32;y=397+j*2.38
 core('Grip ridge',spin(rr(x,y,2.6,8,.8),x,y,29),13.28,'poly',.69)
for x,y,d in [(271,386,14.2),(357,385,14.2),(435,437,11.3)]:bolt(x,y,d,.9)
core('Spur sole',rr(262,374.45,214,5,1),12,'body',.54)
switch('08  Stock')
slab('Stock shell',[(1027,382),(1076,373),(1268,373),(1268,475),(1162,475),(1151,462),(1121,395),(1099,387)],13,24.5,'poly',2.2,r=5)
slab('Tail',[(1191,378),(1266,378),(1266,474),(1229,474)],23.6,26.5,'gun',1.15,r=3)
bolt(1246,400,26.6,1.62);bolt(1176,442,24.6,.82)
core('Elastomer heel',[(1272,217),(1309,217),(1320,229),(1314,357),(1322,464),(1315,478),(1271,478)],23.1,'rubber',3.5,r=9)
# R3 palm insets share a single outline and a recessed shoulder
switch('08b  Palm')
palm_base=rnd([(600,368),(678,367),(670,394),(677,418),(699,510),(691,520),(614,531),(617,490),(605,426),(589,388)],6)
frontmat=rnd([(601,397),(626,412),(644,489),(622,508),(617,494),(605,435)],4.1)
rearmat=rnd([(648,415),(669,394),(690,489),(668,493)],4.6)
slab('Palm outer',palm_base,8,16.75,'poly',2.04,holes=[frontmat,rearmat])
for ix,shp in enumerate([frontmat,rearmat]):
 slab('Palm insert surround',shp.buffer(.62),12,16.9,'rim',.64,holes=[shp.buffer(-1.05)])
 slab('Palm insert',shp.buffer(-.91),12,17.53,'grip',1.42)
# The trim envelops the old undercut without a second stepped ledge.
foot=rnd([(614,519),(696,502),(704,512),(706,528),(612,546),(607,540)],4)
core('Palm heel',foot,18.1,'rubber',2.65)
slab('Palm heel trim',rnd([(608,537),(706,518),(706,528),(613,546)],3),15,18.65,'graphite',1.18)
slab('Palm outlet',rnd([(641,534),(646,526),(668,522),(676,527)],1.87),18.05,19.10,'rim',.5)
slab('Palm outlet core',rnd([(648,530),(649,528),(665,525),(668,527)],.7),18.96,19.33,'steel',.23)
# Shield badge replaces the two old raised inserts
ring('Porthole',(655.5,505.5),.62,4.25,15.1,17.6,'black',.52,48)
ring('Halo',(655.5,505.5),1.5,3.32,17.11,18.06,'body',.22,40)
ring('Recess',(655.5,505.5),.35,1.56,17.34,17.89,'rim',.09,6,30)
switch('08  Stock')
bolt(650,501,14.6,.9)
switch('09  Cell')
# Single local tangent frame for the outer silhouette, inlays and end panels.
# The end overlay is planar. Its side walls follow the tangent with no shear.
u0=74.
angle0=.109
arcR=903.
endv=239.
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
loft('Continuous moulded shell',[(-10,139,12,3),(-5,146,13.55,4.2)]+[(v,148,13.9,4.75) for v in np.linspace(0,234,56)]+[(241,146,13.6,4.25),(245,142,12.85,3.9)],'sleeve')
# Floating shoulder and sculpted negative channels
body=rr(3,-3,142,246,6)
left=rnd([(10,18),(50.5,18),(50.5,200),(47,211),(32,228),(10,228)],5)
right=rnd([(98,19),(138,19),(138,161),(99,161)],5)
tri=rnd([(83,216),(129,171),(137,171),(137,231),(83,231)],4)
slot=rr(62.2,33.2,22.8,146.8,11.28)
layer('Inset fascia',body,11.91,16.45,'sleeve',2.2,[left,right,tri,slot])
for shape in (left,right,tri):
 layer('Lining',shape.buffer(.35),13.62,14.06,'charcoal',.27)
 layer('Perimeter keyline',shape.buffer(-.84),13.90,14.43,'rim',.21,[shape.buffer(-1.85)])
for u,l in [(14,196),(128,129)]:
 layer('Margin',rr(u,24,3.9,l,1.9),13.76,14.95,'sleeve',.6)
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
for k in range(5):
 v=28+39.6*k
 rib(v,False)
 if k<4:rib(v,True)
loft('Top shadow',[(-2,147,14,3.7),(1,151,16.95,4.9),(14,151,16.95,4.9),(17,147,15,3.9)],'gun')
loft('Top reveal',[(11,151,16.86,4.9),(12.1,152.5,17.18,4.9),(14.5,152.5,17.18,4.9),(15.6,151.25,16.76,4.9)],'rim')
# One continuous planar end section with concentric rolled borders.
loft('Sill',[(235,145,15.5,3.7),(239,150,16.8,4.7),(244,151,17,5.1),(260,151,17,5.1)],'rubber')
loft('Profile seat',[(238,148,16.6,4),(239.6,154,18.35,5.5),(242,157.4,19.38,5.7),(248,157.4,19.38,5.7),(249.5,155.5,18.85,5.2)],'graphite')
loft('Seal',[(248,154,18,5.0),(250.1,156.3,18.9,5.4),(257.8,156.3,18.9,5.4),(259.4,154,18,5.0)],'rubber')
loft('Base plinth',[(257,154.8,18.6,5.6),(258,159,19.7,6.4),(259.8,161,20.5,6.85),(265,161,20.5,6.85),(266.9,158.6,19.9,6.4),(268.2,153.5,18.35,5.9)],'graphite',12)
loft('Sill glint',[(259.3,160.6,20.42,6.8),(260,161.4,20.6,6.9),(261,161.4,20.6,6.9),(261.4,160.8,20.48,6.8)],'steel')
# End face inlays: modelled in its tangent plane, so a raking camera still shows the reveal.
def below(n,p,w,h,y,d,m,rad=2.1,holes=()):
 start=len(parts)
 core(n,rr(p,y,w,h,rad),d*.5,m,min(.39,d*.4),holes=holes)
 for a in parts[start:]:
  a[3]=[mpt(785-x*1.55,268.07+dep-.35+d*.5,(129-z*1.75)/1.55) for x,dep,z in a[3]]
below('Recess under',9,130,44,-22,1.14,'rim',6)
below('Inset under',11,126,39,-19.5,1.8,'rubber',5)
for k in range(9):
 below('Tread under',28+k*11,5.5,29,-14.5,2.25,'poly',2.1)
# quiet angled keyline on the foot; no overlapping flat cap
layer('Triangle inset',rr(111,214,17,1.6,.67),14.5,15.16,'gun',.26)
for k in range(3):
 layer('Dot',rr(112+5*k,220,2.4,2.4,1.15),14.35,15.1,'body',.29)
# Outer rim has a continuous radius into both ends. No one-sided faces.
switch('11  Guard')
def bcurve(p):return path(p).tolist()
outside=bcurve([(495,351),((497,369),(497,384),(498,398)),((499,420),(508,427),(525,428)),((546,429),(600,429),(619,429)),((620,407),(618,377),(623,351))])
inside=bcurve([(514,366),((511,381),(511,388),(512,396)),((513,407),(517,411),(530,412)),((547,413),(579,412),(588,411)),((597,403),(591,395),(587,383)),((583,376),(588,370),(593,366))])
hole=rnd(inside,3.2)
rim=rnd(outside,4.3)
core('Outer loop',rim,10.25,'gun',2.32,holes=[hole])
slab('Polished guard',rim.buffer(-1.72),9,11.6,'body',1.21,holes=[hole.buffer(1.49)])
slab('Liner',hole.buffer(2.52),10.12,11.96,'steel',.39,holes=[hole.buffer(.98)])
slab('Lower relief',strip([(526,421),(576,421),(597,420)],2.3),11.3,11.88,'black',.21)
slab('Metal inlay',rr(557,420.1,29,1.23,.56),11.74,12.05,'steel',.16)
slab('Return',rnd([(579,417),(594,406),(598,384),(617,372),(635,378),(630,399),(610,422)],3),8.12,12,'poly',1.37)
for k in range(3):slab('Chamfer',strip([(598+4*k,407),(602+4*k,399)],1.68),11.96,12.61,'rim',.25)
switch('11a  Crescent')
# Sculpted dark crescent with a narrow polished shoulder and an enamel centre.
sickle=bcurve([(540,350),((552,365),(558,379),(553,393)),((551,400),(545,404),(541,407)),((544,412),(552,410),(558,406)),((570,396),(574,377),(573,369)),((574,360),(571,356),(579,348))])
blade=rnd(sickle,1.9)
core('Crescent',blade,5.85,'gun',1.75)
slab('Facet',blade.buffer(-1),5.4,6.65,'steel',.64)
slab('Sweep',blade.buffer(-2.22),6.11,7.06,'gun',.63)
inset=bcurve([(557,363),((565,375),(565,394),(551,404)),((571,397),(570,368),(566,363))])
slab('Recess',rnd(inset,1.28),6.6,7.35,'rim',.27)
slab('Red hairline',strip(path([(564,372),((566,382),(563,391),(558,397))]),1.24),7.1,7.58,'wine',.2)
switch('10  Nose')
def roll(a,b,r1,r2,m,bev=.42,n=72):
 a,b=(785-b)/1.55,(785-a)/1.55
 h=(129-285)/1.75
 pr=[(a,r1+bev),(a+bev,r1),(b-bev,r1),(b,r1+bev),(b,r2-bev),(b-bev,r2),(a+bev,r2),(a,r2-bev)]
 lathe('Nose',(0,0,h),pr,m,n,0,False)
roll(88,132,7,15.6,'gun',1,12)
roll(104,129,13.5,16.4,'steel',.9,12)
roll(131,143,7,14.4,'body')
roll(19,98,.5,8.65,'black')
roll(19,29,8.5,15.75,'steel',.67,32)
roll(48,61,9,15.6,'gun',.72,32)
roll(78,95,9,15.7,'steel',.87,32)
for phase in (32,124,210,302):
 lathe('Nose flutes',xyz(0,285,0),[(-83/1.55,11),(-83/1.55,15.48),(-24/1.55,15.48),(-24/1.55,11)],'body',9,0,False,phase,40)
print('Generated',len(parts),'solid design details')
(W/'shapes.json').write_text(json.dumps(parts,separators=(',',':')))
switch('03  Mantle')
core('Dorsal arch',[(822,223),(856,202),(1028,202),(1081,247),(1044,253),(858,246)],22.9,'gun',1.45,r=3)
slab('Stiffener',[(836,219),(855,205),(1027,205),(1051,228),(1017,218),(859,218)],20,31,'steel',.9)
for x in [198,232,263,294,325,356,387,418]:
 slab('Inset spine',rr(x,218.8,22,2,.8),22,27,'wine',.4)
switch('08  Stock')
# Both R2 underlays stay below the recess to keep the surrounding contact artwork.
bolt(657,504,15.5,.83)
# Skin follows the warped liner.
switch('01  Spine')
core('Underside rail',rr(205,355,286,12,2),14.5,'black',.8)
(W/'shapes.json').write_text(json.dumps(parts,separators=(',',':')))
