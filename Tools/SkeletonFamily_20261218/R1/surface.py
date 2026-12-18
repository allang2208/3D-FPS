"""Studio surface builder. Artist coordinates in the View3 illustration.
Decorative shells and solid display inserts, not a mechanical model."""
import math, os, sys, time, json, pickle, itertools
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import Polygon,Point,box
from shapely.geometry.polygon import orient
from math import sin,cos,pi,sqrt,tau
TOOL=Path(__file__).resolve().parent
ROOT=TOOL.parents[2]; WK=ROOT/'Work'/TOOL.parent.name/TOOL.name
PROD=Path("F:/FPSGAMEData/ArtProduction")/TOOL.parent.name/TOOL.name
REV=Path("F:/FPSGAMEData/ArtReviews")/TOOL.parent.name/TOOL.name
SRC=ROOT/'SourceAssets'/TOOL.parent.name/TOOL.name
origin=np.array([922.,342.4,0.])
# albedo (sRGB), roughness, metallic, finish
palette={
 'jet':((31,33,37),.34,.8,'coat'),'cut':((15,17,20),.49,.42,'inset'),
 'void':((6,7,9),.61,.12,'inset'),'frame':((60,61,63),.38,.89,'titanium'),
 'satin':((96,98,101),.358,.92,'titanium'),'blued':((43,46,52),.295,.88,'steel'),
 'tube':((56,58,60),.29,.88,'steel'),'flute':((102,104,107),.31,.94,'steel'),
 'edge':((127,130,133),.285,.91,'steel'),'ti':((88,89,91),.335,.88,'titanium'),
 'upper':((116,118,120),.34,.865,'titanium'),'plane':((78,78,82),.34,.86,'titanium'),
 'lower':((85,86,87),.414,.71,'coat'),'handle':((45,46,48),.5,.06,'grain'),
 'carbon':((50,52,55),.317,.35,'forged'),'rubber':((24,25,26),.63,.015,'rubber'),
 'orange':((230,86,17),.325,.55,'anodic'),'ember':((171,53,9),.38,.42,'anodic'),
 'pearl':((193,191,181),.36,.46,'print'),'gilt':((181,132,66),.28,.9,'brass'),
 'copper':((157,82,42),.31,.84,'brass'),'transparent':((74,70,60),.212,.04,'smoke'),
 'rim':((53,49,43),.267,.18,'poly'),'trough':((66,47,29),.35,.73,'brass'),
 'rib':((98,89,75),.29,.31,'poly'),'mesh':((30,31,33),.6,.08,'grain')}
names=list(palette)
parts={'01_BODY':0,'02_SHROUD':1,'03_CROWN':1,'04_MAG':2,'05_GRIP':2,'06_STOCK':3,'07_CHEEK':3,'08_SIGHTS':0}
pack=[];charts=[]; labels=[]; counters={}
def start(part,desc,bone='WPN_root'):
 global P,L,B,V,F,UV,CH,MA,I
 P=part;L=desc;B=bone;V=[];F=[];UV=[];CH=[];MA=[];I={}
def chart(scale=1):
 charts.append((parts[P],scale));return len(charts)-1
def vert(pt):
 k=tuple(round(float(x),5) for x in pt)
 if k not in I:I[k]=len(V);V.append(k)
 return I[k]
def face(p,uv,c,mat):
 inds=[vert(x) for x in p]
 for j in range(2,len(inds)):
  f=(inds[0],inds[j-1],inds[j])
  if len(set(f))!=3:continue
  F.append(f);UV.append((uv[0],uv[j-1],uv[j]));CH.append(c);MA.append(names.index(mat))
def done():
 if not F:return
 pack.append(dict(part=P,label=L,bone=B,p=np.array(V,'f'),f=np.array(F,'i'),uv=np.array(UV,'f'),ch=np.array(CH,'i'),mat=np.array(MA,'i2')))
def smooth(o,r,q=4):
 if not r:return o
 y=o.buffer(-r,quad_segs=q,join_style='mitre')
 return y.buffer(r,quad_segs=q) if not y.is_empty and y.geom_type=='Polygon' else o
def pol(q,r=0):
 return smooth(Polygon(q).buffer(0),r)
def rect(x0,y0,x1,y1,r=0):
 if r>0:
  r=min(r,(x1-x0)*.499,(y1-y0)*.499)
 return smooth(box(x0,y0,x1,y1),r,6)
def circ(x,y,r,n=9):return Point(x,y).buffer(r,quad_segs=n)
def path(pts,w):
 return sh.LineString(pts).buffer(w/2,quad_segs=5,join_style='round')
def cuts(q,ls):
 if not ls:return q
 return q.difference(sh.union_all(ls))
def pickaxes(t,mode):
 a,b,c=t
 if mode=='side':return a,b,c
 if mode=='top':return a,-c,b
 if mode=='end':return c,b,a
 return mode(a,b,c)
def extr(name,poly,z0,z1,mat='jet',bev=0.65,side=None,rim=None,mode='side',density=1,inside=.74):
 if z0>z1:z0,z1=z1,z0
 poly=sh.set_precision(poly,.0005)
 if poly.geom_type!='Polygon':
  for q in sh.get_parts(poly):
   if q.area>.01:extr(name,q,z0,z1,mat,bev,side,rim,mode,density,inside)
  return
 if poly.is_empty:return
 global I
 I={}
 poly=orient(poly,sign=1)
 b=min(bev,.42*(z1-z0))
 # Different outlines can have different counts at inset corners.
 for test in range(9):
  small=poly.buffer(-b,join_style='mitre',mitre_limit=3) if b>.007 else poly
  if small.geom_type=='Polygon' and len(small.interiors)==len(poly.interiors) and not small.is_empty:break
  b*=.6
 else:b=0;small=poly
 if b<=.007:b=0;small=poly
 def vec(x,y,z):return pickaxes((x,y,z),mode)
 def surface(o,c,z,m,edges=None):
  if o.is_empty:return
  for tri in sh.get_parts(sh.constrained_delaunay_triangles(o)):
   t=list(tri.exterior.coords)[:3]
   pp=[vec(x,y,z if edges is None else edges[(round(x,6),round(y,6))]) for x,y in t]
   face(pp,t,c,m)
 for z,dr in [(z0,1),(z1,-1)]:
  is_back=(z0>=0 and dr==1) or (z1<=0 and dr==-1)
  if mode=='top':is_back=dr==1
  c=chart(density*(inside if is_back else 1))
  surface(small,c,z,mat)
  if b:
   pts={}
   for obj,height in [(poly,z+dr*b),(small,z)]:
    for ring in [obj.exterior,*obj.interiors]:
     for x,y in ring.coords:pts[(round(x,6),round(y,6))]=height
   surface(poly.difference(small),c,z,rim or mat,pts)
 lo=z0+b;hi=z1-b
 for ring in [poly.exterior,*poly.interiors]:
  xy=list(ring.coords)
  c=chart(density*.86);u=0
  for v,w in zip(xy,xy[1:]):
   if u+math.dist(v,w)>401 and u>0:
    c=chart(density*.86);u=0
   e=u+math.dist(v,w)
   face([vec(*v,lo),vec(*w,lo),vec(*w,hi),vec(*v,hi)],[(u,0),(e,0),(e,hi-lo),(u,hi-lo)],c,side or mat)
   u=e
def panel(s,geo,x1,x2,mat,bev=.55,**kw):extr('',geo,s*x1,s*x2,mat,bev,**kw)
def block(x0,y0,x1,y1,d,mat='jet',b=.6,r=.4):extr('',rect(x0,y0,x1,y1,r),-d,d,mat,b)
def spin(rings,y=342.4,d=0,axis='x',n=48,mat='jet',sides=None,texture=1,arc=0.0,distort=None):
 # Circular and profiled ornamental shells. Axial UV strips plus separate planar ends.
 global I
 I={}
 a0=rings[0][0];a1=rings[-1][0]
 def to(a,v,w):
  if axis=='x':return (a,y+v,d+w)
  if axis=='z':return (y+v,d+w,a)
  if axis=='y':return (y+v,a,d+w)
  return axis(a,v,w)
 def pt(i,j):
  a,r=rings[i]
  th=tau*(j%n)/n+arc
  if distort:r=distort(a,r,th)
  return to(a,r*cos(th),r*sin(th))
 rr=np.mean([r for a,r in rings])
 c=chart(texture)
 u=0
 for i,(v,w) in enumerate(zip(rings,rings[1:])):
  t=u+math.dist(v,w)
  for j in range(n):
   l=rr*tau*j/n;h=rr*tau*(j+1)/n
   face([pt(i,j),pt(i,j+1),pt(i+1,j+1),pt(i+1,j)],[(u,l),(u,h),(t,h),(t,l)],c,sides[i] if sides else mat)
  u=t
 for i in (0,-1):
  a,r=rings[i];c=chart(texture*.75)
  for j in range(n):
   v=tau*j/n+arc;w=tau*(j+1)/n+arc
   face([to(a,0,0),pt(i,j),pt(i,j+1)],[(0,0),(r*cos(v),r*sin(v)),(r*cos(w),r*sin(w))],c,mat)
def cyl(a,b,r,mat="tube",y=342.4,d=0,be=.7,axis='x',n=48,den=.9):
 a,b=sorted([a,b]);be=min(be,(b-a)*.32,r*.33)
 spin([(a,r-be),(a+be,r),(b-be,r),(b,r-be)],y,d,axis,n,mat,texture=den)
def stud(s,x,y,dep,r=5,flush=False):
 def disk(v,w,rad,m):cyl((dep+v)*s,(dep+w)*s,rad,m,x,y,min(.42,r*.105),'z',28,.73)
 disk(-.38,.23,r*1.19,'cut');disk(.12,.52,r,'ti');disk(.43,.79,.79*r,'jet')
 pp=[]
 for i in range(24):
  ang=tau*i/24+.14
  ra=r*(.354+.064*cos(ang*6))
  pp.append((x+ra*cos(ang),y+ra*sin(ang)))
 panel(s,pol(pp),dep+.73,dep+.86,'void',.02,density=.72)
 if r>4:panel(s,path([(x-.24*r,y+.21*r),(x-.03*r,y+.36*r),(x+.2*r,y+.29*r)],.26),dep+.82,dep+.92,'plane',.02,density=.6)
def topscrew(x,z,dep,r):
 cyl(dep-.4,dep+.23,r,'cut',x,z,.23,'y',24,.74)
 cyl(dep-.68,dep-.23,r*.8,'ti',x,z,.18,'y',24,.74)
 spin([(dep-.86,r*.38),(dep-.57,r*.42)],x,z,'y',6,'void',texture=.8)
def tag(name,x,y,width,s,height,dep):
 labels.append((P,name,x,y,width,s,height,dep))
def finish():
 import trimesh
 for part in pack:
  tm=trimesh.Trimesh(part['p'],part['f'],process=False)
  tm.fix_normals(multibody=True)
  rev=(tm.faces[:,0]==part['f'][:,2])
  part['uv'][rev]=part['uv'][rev,::-1]
  part['f']=np.array(tm.faces,dtype='i')
 print('shapes',len(pack),'triangles',sum(len(x['f']) for x in pack),'UV islands',len(charts))
 with open(WK/'model.pkl','wb') as f:pickle.dump((pack,charts,labels,palette,parts),f,protocol=4)


import surface as S
def cubic_loop(begin,segments):
    p=np.array(begin,dtype=float);pts=[p]
    for curve in segments:
        if len(curve)==2:
            p=np.array(curve,dtype=float);pts.append(p);continue
        u,v,q=np.reshape(curve,(3,2))
        n=min(22,max(8,int(np.linalg.norm(q-p)*.46)))
        for a in np.linspace(0,1,n+1)[1:]:
            b=1.-a;pts.append(b**3*p+3*a*b*b*u+3*a*a*b*v+a**3*q)
        p=q
    return sh.set_precision(Polygon(pts).buffer(0),.0005)
def round_form(shape,z0,z1,mat,radius,side=None,rim=None,depth=None,density=1.,segments=7,mode=None):
    # Continuous quarter-round rails at both rims of a curved planar panel.
    # Inner and outer loops remain separate on the open frame.
    if z0>z1:z0,z1=z1,z0
    shape=sh.set_precision(shape,.001)
    if shape.geom_type!='Polygon':
        for part in sh.get_parts(shape):
            if part.area>.01:round_form(part,z0,z1,mat,radius,side,rim,depth,density,segments,mode)
        return
    if shape.is_empty:return
    S.I={}
    b=radius
    for _ in range(20):
        rings=[shape]
        for j in range(1,segments+1):
            a=.5*pi*j/segments
            poly=shape.buffer(-b*(1-cos(a)),join_style='mitre',mitre_limit=3)
            if poly.is_empty or poly.geom_type!='Polygon' or len(poly.interiors)!=len(shape.interiors):break
            rings.append(poly)
        if len(rings)==segments+1:break
        b*=.84
    if len(rings)!=segments+1 or b<.006:
        extr('',shape,z0,z1,mat,min(.12,radius),side,rim,density=density,mode=mode or 'side')
        return
    dz=min((depth if depth is not None else b),.463*(z1-z0))
    def xf(x,y,z):return (x,y,z) if mode is None else mode(x,y,z)
    for z,dr in ((z1,1),(z0,-1)):
        ci=chart(density if z*dr>0 else density*.7)
        for j,outer in enumerate(rings):
            inner=rings[j+1] if j<segments else None
            area=outer.difference(inner) if inner else outer
            def level(step):return z-dr*dz*(1.-sin(.5*pi*step/segments))
            heights={}
            for step,part in [(j,outer),(j+1,inner)]:
                if part is not None:
                    for bd in [part.exterior,*part.interiors]:
                        for x,y in bd.coords:heights[x,y]=level(step)
            for tri in sh.get_parts(sh.constrained_delaunay_triangles(area)):
                pts=list(tri.exterior.coords)[:3]
                face([xf(x,y,heights[x,y]) for x,y in pts],pts,ci,rim if rim and j<segments*.61 else mat)
    for bd in [shape.exterior,*shape.interiors]:
        points=list(bd.coords);u=0.;ci=chart(.87*density)
        for p,q in zip(points,points[1:]):
            length=math.dist(p,q)
            if u+length>286. and u>0:u=0.;ci=chart(.87*density)
            a=z0+dz;b=z1-dz
            face([xf(*p,a),xf(*q,a),xf(*q,b),xf(*p,b)],[(u,0),(u+length,0),(u+length,b-a),(u,b-a)],ci,side or mat)
            u+=length
def curved_plate(s,shape,lo,hi,mat,radius,**kw):
    round_form(shape,lo*s,hi*s,mat,radius,**kw)
