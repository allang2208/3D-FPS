"""Re-sculpt three display surfaces from the supplied side silhouette.
All control points are illustration pixels. The decorative shells are for shading and animation only."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import surface as S
from surface import *
from shapely.affinity import scale,translate
from unchanged import trim
S.WK=WK=here.parents[2]/'Work'/here.parent.name/'V4'
prev=here.parent.name
base=Path('F:/FPSGAMEData/ArtProduction')/prev/'V3/Inputs/uv.pkl'
old,ch,lab,pal,gps=pickle.load(base.open('rb'))
S.charts.extend(ch);S.labels.extend(lab)
S.pack.extend(p for p in old if p['label'][:2] not in ['11','12','40','50'])
def swatch(k,col,rough,metal):
 S.palette[k]=(col,rough,metal,'cosmetic')
 S.names.append(k)
swatch('cf_face',(62,62,61),.392,.65)
swatch('cf_night',(26,25,25),.409,.41)
swatch('cf_chips',(35,35,37),.443,.21)
swatch('volcanic',(24,24,25),.553,.08)
swatch('grit',(29,29,30),.578,.09)
swatch('sable',(20,19,18),.407,.29)
swatch('fillet',(39,38,36),.393,.17)
swatch('citrine',(185,128,55),.296,.89)
swatch('band',(236,121,29),.312,.91)
swatch('nacre',(73,72,70),.357,.91)
swatch('obsidian',(15,15,16),.46,.27)
# Right-facing markup is offset 60,-108 from the clean source. Mirror in the same
# registration as the two existing Blender orthographic cameras.
def flip(q):return translate(scale(q,xfact=-1,yfact=1,origin=(0,0)),xoff=1347)
def rpt(ls,r=0):return flip(pol(ls,r))
def rl(ls,w):return flip(path(ls,w))
def edge(x,y,x1,y1,r):return flip(rect(x,y,x1,y1,r))
def tone(x,y,z,r,s,hot=True):
 for lo,hi,fr,m in [(-.57,.21,1.12,'cut'),(.15,.43,1.,'nacre' if hot else 'frame'),(.36,.67,.77,'plane' if hot else 'jet'),(.60,.75,.45,'void')]:
  cyl(s*(z+lo),s*(z+hi),r*fr,m,1347-x,y,.18,'z',32,.72)
 panel(s,flip(pol([(x+cos(a)*r*.34,y+sin(a)*r*.34) for a in np.arange(6)*tau/6+.13])),z+.71,z+.82,'cut',.034,density=.77)
 panel(s,rl([(x-r*.55,y+r*.28),(x-r*.36,y+r*.51),(x-.03*r,y+r*.61),(x+.21*r,y+r*.57)],.27),z+.61,z+.713,'satin' if hot else 'frame',.03,density=.7)

start('02_SHROUD','11 • sculpted twin carbon terraces')
# Hand-traced silhouette. Three different openings, scalloped inner bridge, thin web.
roof=rpt([(686,295),(985,295),(990,299),(1000,310),(1001,314),(998,320),(991,326.8),(984,327.5),(932,327.5),(923,322),(889,322),(878,315),(870,314),(817,314),(813,315),(800,322),(759,322),(741,334.6),(701.2,334.6),(697,330),(691,314),(686,312)],2.25)
crest=rpt([(686,297.4),(991,297.4),(1001.5,311.8),(999.2,318.2),(997,321.5),(887,321.5),(874,312.5),(814,312.5),(801,321.5),(694,321.5),(691.5,312.6),(686,312)],2.12)
vents=[rpt([(756.1,305.7),(761.1,299.3),(800.9,299.3),(807.9,305.2),(795.9,314.6),(769.6,314.6)],2.65),
 rpt([(816.7,305.8),(822.5,300.1),(862.3,300.1),(870.5,306.7),(867.4,307.75),(818.3,307.75)],2.1),
 rpt([(877.7,305.2),(884,299.7),(925,299.7),(928.2,306),(922,314.7),(890.4,314.7)],2.7)]
foot=rpt([(692.5,364.8),(701,349.1),(738.5,349.1),(753,358.7),(759,360.6),(799,360.6),(817.5,369.9),(868.2,369.9),(887.8,360.7),(923.9,360.7),(933,356.7),(986,356.7),(995,360.2),(1002,369.6),(1006,378.8),(1004.5,381.6),(752.7,381.6),(744.4,384.9),(692.5,384.9)],2.6)
cutlines=[rpt([(760.5,373.6),(767.8,368.8),(800.3,368.8),(805.8,373.9),(798,377.6),(765.5,377.6)],2.9),
 rpt([(886,374.8),(893.5,368.8),(921.6,368.8),(928.3,375.2),(923,377.5),(890.6,377.5)],2.55),
 rpt([(938.2,373.9),(944.3,369.3),(971.4,369.3),(978.2,375.1),(974,376.4),(940.9,376.4)],2.4)]
lowerLip=rpt([(691,370),(691,342),(743,342),(792,357),(819,367),(864,367),(897,355),(989,349),(1010,363),(1004,365),(986,364),(938,364),(924,366.1),(891,366.1),(871,373.9),(817,373.9),(797,366.1),(757,366.1),(736,363.2),(696,363.2)],2.1).intersection(foot)
for s in (-1,1):
 # Dark inset between levels on the root side and a shallow satin return.
 panel(s,rpt([(683.2,310),(692.8,314),(700.9,331),(702.1,350.5),(696.2,366.4),(694.3,381.86),(685.7,380.76)],1.95),11.9,21.6,'frame',1.34,rim='ti',side='jet')
 panel(s,rpt([(684.6,315.2),(689.9,318.51),(694.71,330.9),(694.8,351.3),(690.44,364.8),(685.6,373.15)],1.42),21.08,23.27,'ti',.73,rim='satin')
 panel(s,cuts(roof,[v.buffer(.38) for v in vents]),10.2,26.9,'cf_night',1.2,side='jet',rim='frame',density=.9)
 panel(s,cuts(crest,vents),25.9,30.58,'cf_face',1.19,rim='satin',side='frame',density=1.29)
 # Additional planes give the top ledge a long, rolling light break.
 for x0,x1 in ((686.1,755.3),(870.4,877.3),(929.1,991.6)):
  shp=rpt([(x0,297.53),(x1,297.53),(x1+.44,302.66),(x0,302.66)],.73)
  def upperRamp(x,y,z):return x,y,s*(z+min(1,max(0,(y-297.5)/5.2))*1.75)
  extr('',shp,26.22,29.22,'cf_face',.53,side='cf_night',rim='satin',mode=upperRamp,density=1.19)
 for x0,x1 in [(693.5,804.1),(884.46,997.41)]:
  panel(s,rl([(x0,319.47),(x1,319.47)],1.06),29.18,30.78,'satin',.35,rim='ti')
 for x0,x1 in [(757.5,807.16),(878.3,927.18)]:
  panel(s,edge(x0,309.78,x1,312.08,.79),9.25,12.6,'frame',.56,rim='ti',side='jet')
 # Forged bevels immediately under the bright side plane
 for geo in [rpt([(694.1,319),(765,319),(742,334.6),(701,334.6)],1.8),rpt([(922,319),(997.8,319),(988,327.3),(931.9,327.3)],1.72)]:
  def shoulder(x,y,z):return x,y,s*(z-max(0,y-320.)*.332)
  extr('',geo,20.7,30.13,'cf_night',1.01,side='jet',rim='frame',mode=shoulder,density=1.08)
 panel(s,cuts(foot,cutlines),10.35,29.6,'cf_night',1.05,side='jet',rim='frame',density=1.11)
 def lip(x,y,z):return x,y,s*(z-min(5.4,max(0,364-y)*.34))
 extr('',lowerLip,21.4,30.19,'carbon',.75,rim='satin',side='frame',mode=lip,density=1.16)
 # Fine reveal under the daylight edge
 panel(s,rl([(703,349.8),(738.3,349.8),(753.6,359.54),(759,361.2),(798.65,361.2),(817.6,370.54),(868.2,370.54),(887.8,361.4),(924,361.4),(934.2,357.35),(984.2,357.35)],.62),22.2,25.1,'ti',.12)
 for x,y,r in [(709.4,312.88,4.81),(736,312.88,4.97),(936.1,312.88,4.94),(979.6,312.88,5.01)]:tone(x,y,30.56,r,s)
 for x in [709.7,735.9]:tone(x,372.67,29.56,4.95,s,False)
 for ix,x in enumerate((936.05,980.18)):
  # Wrap the thin orange graphic around the black insert rather than paint flat squares.
  if s>0:continue
  spin([(x-4.79,16.24),(x-4.4,16.92),(x-4.21,17.46),(x-3.65,17.63),(x+3.65,17.63),(x+4.19,17.46),(x+4.37,16.92),(x+4.79,16.24)],
      axis=lambda a,v,w:(1347-a,342.25+v,w),n=72,mat='jet',sides=['cut','ember','orange','band','orange','ember','cut'],texture=1.2)
# Slightly vaulted border around the three inset silhouettes.
for side in (-1,1):
 def canopy(x,y,z):return x,-z+max(0,abs(y)-17)*.25,y
 q=rect(360,min(side*13.2,side*29.9),661,max(side*13.2,side*29.9),1.7)
 shapes=[]
 for a,b in [(420,470),(479,529),(539,586)]:
  d=21.8*side
  shapes.append(pol([(a,d),(a+7,d-5.94),(b-6,d-5.94),(b,d),(b-6,d+5.94),(a+7,d+5.94)],1.91))
 extr('',cuts(q,shapes),-301.46,-291.78,'cf_night',1.21,side='jet',rim='jet',mode=canopy,density=1.2)
 for x in (376,392,613,630,644):topscrew(x,side*22.26,292.97,2.81)
 for x in (362.25,401.86):
  panel(side,rect(x,378.9,x+7.1,381.35,.4),14.3,15.9,'ember',.43)
# Hidden crossbars limited to solid sections leave the open silhouette clear.
for x in [356,407,616,638]:
 block(x,312,x+10,324,17,'blued',.88,.92)
 block(x,366,x+8,380,15,'jet',1.09,1.8)
extr('',cuts(rect(361,-17,661,17,2),[rect(x,-8.9,x+34,8.9,5) for x in (416,469,522,575)]),-302,-296,'blued',.84,mode='top')
extr('',cuts(rect(346,-16.2,655,16.2,4),[rect(x,-6.3,x+22,6.3,2) for x in (372,410,543,583,621)]),-381.9,-378.8,'jet',.99,mode='top')
done()
start('02_SHROUD','12 • satin spiral and amber ribbon')
# Broad overlaid swirls taper into unbroken, polished ends.
def swirl(start,end,r,turns,pitch,inner=False):
 def fn(a,rad,q):
  t=(a-start)/(end-start)
  phase=(q/tau*6+pitch*turns*t)%1
  k=min(1.,max(0.,t*(21 if inner else 8)),max(0.,(1-t)*(5 if inner else 15)))
  k=k*k*(3.-2.*k)
  g=math.exp(-((phase-.5)/.212)**2)
  return rad-r*(.22 if inner else .205)*k*g
 length=end-start
 ring=[(start+length*i/124,r) for i in range(125)]
 spin(ring,y=342.12 if inner else 342.4,n=184,mat='nacre' if inner else 'tube',texture=1.15,distort=fn)
swirl(149,302,13.12,3.78,-1)
swirl(415,573,16.37,2.55,-1,True)
for a,b,r,m in [(115,125.68,12.6,'jet'),(125,137,13,'ti'),(137,151,12.3,'frame'),(296,309,12.54,'frame'),(306,318,15,'blued'),
 (317,332,14.3,'tube'),(328,355,15.7,'tube'),(350,417,15.3,'jet'),(571,606,16.39,'nacre'),(604,624,16.04,'satin'),(623,646,17.36,'satin'),(644,664,20.32,'ti')]:
 cyl(a,b,r,m,be=.82,n=64)
for x,r in [(119,13),(122,14),(136,14.6),(139,13.3),(147,12.9),(296,13),(307,15.2),(315,15.5),(319,14.95),(327,16.3),(604,16.4),(621,16.94),(644,17.4)]:
 cyl(x,x+1.48,r,'satin',be=.29,n=56)
spin([(645,18.5),(649,22.5),(653,28.7),(656,30.7),(662.4,30.7)],n=64,mat='satin',sides=['frame','ti','satin','frame'])
cyl(626,631,17.64,'cut',be=.38,n=52)
cyl(625,626.7,17.68,'frame',be=.46,n=52)
trim()
done()

# Profiled palm core: successive rings follow the actual drawn contour through
# the cove and heel. Smooth the transition to a shallow carved finger scallop.
start('05_GRIP','50 • contoured palm skin and pressed carbon inlay')
outline=[(365,382),(390,378),(400,398.4),(445,398.4),(447,403),(446.5,445.95),(440.5,446.9),(435.5,450.4),(432.2,455.7),(428.4,462.8),(414,496),(402,524),(397.4,535.45),(394.6,543),(394.8,548),(397,554.6),(395.2,560.2),(390.8,563.8),(383,561.6),(344.4,546.9),(320,535),(318.9,531.4),(324.7,516.2),(334.8,494.2),(346.6,472.4),(357.8,454.3),(370.3,435.8),(377.1,424.3),(380.3,414),(380.6,406.5),(379.2,399.1),(375.1,391.1),(370,387)]
profile=rpt(outline,2.36)
def height(x,y):
 x=1347-x
 return 18.23+1.18*math.exp(-((x-376-.43*(495-y))/19)**2-((y-499)/75)**2)-4.22*math.exp(-((x-411)/20.)**2-((y-421)/13.)**2)
def palm():
 S.I={}
 layers=[(0,7.85),(.26,10.08),(1.,12.33),(2.49,14.36),(4.3,16.23),(6.5,17.3),(9.11,18.23)]
 rings=[sh.set_precision(profile.buffer(-a,join_style='round',quad_segs=4).simplify(.135),.001) for a,b in layers]

 for s in (-1,1):
  c=chart(1.42)
  def skin(face2,tex,d):
   pp=[(x,y,s*(d[(x,y)]+(height(x,y)-18.23)*min(1,(d[(x,y)]-7.85)/9))) for x,y in face2]
   face(pp,face2,c,tex)
  for i,ring in enumerate(rings):
   lo=layers[i][1]
   d=dict.fromkeys(ring.exterior.coords,lo)
   if i!=len(rings)-1:
    nxt=rings[i+1]
    d.update(dict.fromkeys(nxt.exterior.coords,layers[i+1][1]))
    group=Polygon(ring.exterior,[nxt.exterior])
   else:
    group=ring
   for tri in sh.get_parts(sh.constrained_delaunay_triangles(group)):
    xy=list(tri.exterior.coords)[:3]
    if i==len(rings)-1:
     # Add intermediate vertices with shared boundary for a curved relief.
     def split(a,b,c1):
      # Never cut a perimeter segment. Other segments get an identical
      # bisection on either side, including shared edges of different sizes.
      lengths=[]
      for x1,x2,x3 in ((a,b,c1),(b,c1,a),(c1,a,b)):
       m=((x1[0]+x2[0])*.5,(x1[1]+x2[1])*.5)
       if math.dist(x1,x2)>5.1 and ring.exterior.distance(Point(m))>.04:lengths.append((math.dist(x1,x2),x1,x2,x3,m))
      if not lengths:
       skin([a,b,c1],'volcanic',d);return
      _,u,v,k,h=max(lengths);d[h]=lo
      split(u,h,k);split(h,v,k)
     split(*xy)
    else:skin(xy,'volcanic',d)
 xy=list(rings[0].exterior.coords);us=0;c=chart(.94)
 for a,b in zip(xy,xy[1:]):
  vt=us+math.dist(a,b)
  if vt>210:c=chart(.94);vt-=us;us=0
  face([(*a,-7.85),(*b,-7.85),(*b,7.85),(*a,7.85)],[(us,0),(vt,0),(vt,15.7),(us,15.7)],c,'mesh')
  us=vt
palm()
for s in (-1,1):
 # sink the side pocket and sweep the orange accent up a continuous soft corner
 def skinmap(x,y,z):return x,y,s*(z+height(x,y)-18.23)
 def lay(shape,lo,hi,mt,b,**kw):
  extr('',shape,lo,hi,mt,b,mode=skinmap,**kw)
 stripe=[(395.9,402.85),(431.6,402.85),(434.65,403.8),(436.86,406.9),(437.2,410.3),(437.2,443.65),(438.3,445.15)]
 panel(s,rl(stripe,5.35),10.4,18.37,'cut',.71)
 panel(s,rl(stripe,3.74),16.62,18.79,'orange',.59,rim='ember')
 panel(s,rl([(397,401.8),(430,401.8),(433.3,402.35),(435.28,403.8)],.52),18.54,18.95,'band',.13)
 # A continuous soft rectangular insert inside the wider dark pocket.
 pocket=rpt([(340.7,527.85),(342.62,521.37),(350.7,504.6),(366.01,478.),(387.5,443.21),(391.4,442.9),(408.63,449.0),(410.67,452.7),(407.3,463.6),(396.08,490.7),(376.15,536.4),(372.1,540.34),(366.87,539.82),(343.8,531.12)],3.22)
 panel(s,pocket.buffer(1.53,quad_segs=4),13.1,19.49,'volcanic',.66,rim='grit',density=1.3)
 panel(s,pocket.buffer(.72,quad_segs=3),19.16,19.61,'obsidian',.19,density=1.28)
 panel(s,pocket.buffer(-.56,quad_segs=4),19.24,19.81,'cf_chips',.35,rim='frame',density=1.6)
 # Stippled outer stripe, reverse face has a separate pebbled cushion.
 trail=[(328.67,515.74),(338.6,495.4),(351.7,473.2),(367,448.9),(373.67,438.65)]
 lay(rl(trail,9.58),6.83,17.51,'rubber',1.2,rim='jet',density=1.33)
 lay(rl(trail,7.98),12.75,18.28,'grit',.95,density=1.65)
 fore=[(393.55,535.05),(405.02,508.1),(420.6,472.34)]
 lay(rl(fore,10.84),11.1,18.38,'obsidian',.93,rim='handle',density=1.16)
 lay(rl(fore,9.1),16.1,18.65,'rubber',.62,density=1.22)
 for j in range(19):
  for z in range(3):
   x=394.38+j*1.399+(z-1)*2.5
   y=535.36-j*3.425+(z-1)*.95+1.57*(z%2)
   d=rpt([(x-1.23,y-.05),(x-.62,y-1.53),(x+.88,y-.92),(x+1.23,y+.19),(x+.68,y+1.61),(x-.86,y+1.02)],.16)
   lay(d,18.28,19.77,'volcanic',.39,side='obsidian',density=.91)
 # Flush curved heel with an orange inlay and a fine recessed dividing line
 heel=rpt([(321.98,517.8),(347.46,529.8),(370.6,539.2),(395.4,546.83),(397.21,555.1),(394.28,561.59),(390.69,564),(382.1,561.89),(337.56,544.16),(319.06,535.54),(318.7,531.8)],2.12)
 panel(s,heel,6.1,17.98,'volcanic',2.79,side='mesh',rim='volcanic',density=1.24)
 plate=rpt([(334.7,543.12),(339.63,536.98),(366.1,547.21),(368.24,555.29)],1.6)
 panel(s,plate.buffer(1.15,quad_segs=4),15.3,18.44,'obsidian',.43)
 panel(s,plate.buffer(-.36),17.88,18.82,'orange',.38,rim='ember')
 panel(s,rl([(341.62,540.6),(363.54,549.22)],1.09),18.69,18.98,'ember',.11)
 panel(s,rl([(341.8,540.54),(363.46,549.17)],.65),18.9,19.06,'jet',.055)
 tone(383.89,555.64,17.87,2.56,s,False)
done()

# Each row of the drawn window follows paired offset silhouette samples. The
# inserts are artist's relief ornaments inside a smoky, rounded display skin.
start('04_MAG','40 • curved smoke skin and embossed ladder','WPN_SOCKET_Magazine')
from scipy.interpolate import PchipInterpolator
# Image-space 2D guide curves sampled from the side view.
ts=[-.055,0,.1,.2,.3,.4,.5,.6,.7,.8,.9,1,1.07]
L=np.array([(558.7,380),(562.9,395),(567.74,421.7),(571.9,448.2),(578.21,473.8),(585.54,500.32),(594.86,526.3),(606.34,551.8),(618.64,577.67),(633.18,602.09),(649.15,627.75),(666.34,652.22),(679,669)])
R=np.array([(660.3,380),(663.43,395),(666.78,414.6),(671.38,434.1),(676.81,453.29),(683.28,472.7),(690.01,492.1),(698.75,511.1),(708.66,530.3),(719.65,550.14),(734.34,570.03),(748.58,588.72),(760,603)])
co=PchipInterpolator(ts,np.column_stack([L,R]))
from functools import lru_cache
@lru_cache(maxsize=65536)
def rail(t):
 x0,y0,x1,y1=co(t)
 return 1347-x0,y0,x0-x1,y1-y0
def uv(u,v):
 x,y,a,b=rail(v)
 return x+u*a,y+u*b
def mp(u,v,a,b,k=14):
 return pol([uv(u,t) for t in np.linspace(a,b,k)]+[uv(v,t) for t in np.linspace(b,a,k)])
# A single mapped coordinate field aligns the front and back of the translucent
# skin, perimeter layers and embossed details. Tangential UVs follow the curve.
def bulge(u,v):return 1.67-5.1*(u-.5)**2-.52*math.cos(pi*(v-.5)*2)
def sheet(u0,u1,v0,v1,lo,hi,s,material,edgemat=None,n=4,m=18,den=1.,radius=.15,arc=True):
 S.I={}
 W=(u1-u0)*102;H=(v1-v0)*251
 rad=min(radius,(hi-lo)*.39,W*.23,H*.23)
 xlist=np.linspace(u0+rad/102,u1-rad/102,n+1);ylist=np.linspace(v0+rad/251,v1-rad/251,m+1)
 rings=[(u0+rad/102,u1-rad/102,v0+rad/251,v1-rad/251,lo),
 (u0,u1,v0,v1,lo+rad),(u0,u1,v0,v1,hi-rad),(u0+rad/102,u1-rad/102,v0+rad/251,v1-rad/251,hi)]
 def pos(u,v,z):return (*uv(u,v),s*(z+bulge(u,v) if arc else z))
 def at(i,j,k):
  a,b,c,d,e=rings[k]
  return pos(a+(b-a)*i/n,c+(d-c)*j/m,e)
 for k in (0,3):
  chartno=chart(den*(1 if k else .67))
  for i in range(n):
   for j in range(m):
    ids=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
    face([at(u,v,k) for u,v in ids],[(u*W/n,v*H/m) for u,v in ids],chartno,material)
 for a,b,l in [((0,0),(n,0),W),((n,0),(n,m),H),((n,m),(0,m),W),((0,m),(0,0),H)]:
  chartno=chart(den*.82);count=max(abs(a[0]-b[0]),abs(a[1]-b[1]))
  def along(i,k):return at(int(a[0]+(b[0]-a[0])*i//count),int(a[1]+(b[1]-a[1])*i//count),k)
  heights=[0,rad*1.414,hi-lo-.586*rad,hi-lo+.828*rad]
  for i in range(count):
   for k in range(3):
    ids=[(i,k),(i+1,k),(i+1,k+1),(i,k+1)]
    face([along(j,h) for j,h in ids],[(j*l/count,heights[h]) for j,h in ids],chartno,edgemat or material)
for s in (-1,1):
 sheet(.008,.992,-.04,.952,17.98,18.92,s,'transparent',n=15,m=38,den=1.26,radius=.38)
 # The top contact patch tapers down to a badge with a raised lower rim.
 sheet(.028,.966,-.041,.046,18.12,19.59,s,'sable',n=9,m=4,den=1.13,radius=.58)
 sheet(.159,.785,-.012,.037,19.36,19.99,s,'fillet',n=7,m=2,den=1.,radius=.22)
 sheet(.176,.769,-.007,.0305,19.74,20.18,s,'sable',n=8,m=2,den=1.2)
 for u0,u1 in [(.007,.046),(.95,.993)]:
  sheet(u0,u1,.015,.959,18.17,19.56,s,'sable','fillet',2,29,1.05,.49)
 # Narrow double ridges are visible through the gold and smoke window.
 for u0,wd in [(.114,.013),(.20,.016),(.232,.010),(.738,.013),(.803,.017),(.919,.009)]:
  sheet(u0,u0+wd,.026,.949,18.72,19.26,s,'transparent','fillet',1,18,1.06,.22)
 for i,t in enumerate((.251,.44,.628,.811)):
  sheet(-.011,1.011,t-.0079,t+.008,18.51,19.76,s,'transparent','fillet',13,1,1.17,.44)
  sheet(.018,.987,t+.0042,t+.0088,19.56,19.97,s,'fillet','rim',10,1,.97,.12)
  for u0 in (-.010,.942):
   sheet(u0,u0+.071,t-.0088,t+.009,17.75,20.07,s,'sable','fillet',2,1,1.,.64)
 # Two banks of fine ruled lines and a rounded step in the lower corner.
 for row in (np.linspace(.74,.79,5).tolist()+np.linspace(.829,.918,7).tolist()):
  sheet(.242,.729,row,row+.00425,18.75,19.19,s,'fillet','sable',8,1,.92,.18)
 for a in (.224,.726):
  sheet(a,a+.019,.708,.946,18.68,19.62,s,'sable','fillet',1,9,.99,.22)
 for a in [.041,.814]:
  sheet(a,a+.10,.832,.929,18.62,19.28,s,'transparent','rim',3,3,1.,.21)
  for i in range(3):
   sheet(a+.02,a+.078,.861+.018*i,.868+.018*i,19.18,19.47,s,'sable',n=1,m=1,den=.82,radius=.1)
# Dark sidewalls, locking the two bevelled skins into a single visual shell.
for a,b in [(-.002,.032),(.966,1.002)]:
 extr('',mp(a,b,-.04,.963,38),-18.92,18.92,'sable',.91,rim='fillet',side='sable',density=1.12)
for z in (.251,.44,.628,.811):
 for a,b in [(-.010,.029),(.968,1.014)]:
  extr('',mp(a,b,z-.008,z+.009,2),-18.93,18.93,'sable',.83,rim='fillet',side='sable')
extr('',mp(.028,.976,-.042,.963,31),-5.8,5.8,'obsidian',.96,side='cut')
extr('',mp(.027,.976,.701,.965,18),-15.45,15.45,'volcanic',1.16)
# Rounded bottom band with off-centre bi-level heel inset and warm tab.
def patch(ls,r=0):
 return pol([uv(u,v) for u,v in ls],r)
basepatch=patch([(-.037,.943),(.73,.943),(.78,.936),(1.035,.936),(1.045,.998),(1.014,1.007),(-.021,1.01),(-.043,.997)],1.46)
extr('',basepatch,-21.31,21.31,'sable',1.52,side='volcanic',rim='obsidian',density=1.19)
for s in [-1,1]:
 panel(s,patch([(-.022,.945),(.727,.945),(.774,.963),(.792,.977),(1.031,.977),(1.03,.993),(-.024,.997)],1.19),20.9,21.84,'sable',.41,rim='frame',density=1.2)
 panel(s,patch([(.748,.943),(.779,.934),(1.039,.934),(1.036,.978),(.808,.978),(.768,.966)],.75),20.8,22.29,'volcanic',.61,rim='frame',density=1.24)
 panel(s,mp(.074,.72,.953,.961,3),21.65,22.05,'fillet',.11)
 panel(s,patch([(-.027,.971),(.045,.971),(.045,.991),(.035,1.007),(-.028,1.007)],.83),20.33,22.2,'obsidian',.4)
 panel(s,patch([(-.031,.996),(.01,.996),(.018,.978),(.038,.978),(.037,1.007),(-.031,1.007)],.48),22.03,22.48,'ember',.18)
# Ten warm relief ornaments in the illustrated window, with a soft burnished edge.
for i,t in enumerate(np.linspace(.091,.681,10)):
 a=np.asarray(uv(.013,t+.011-.01*i/9));b=np.asarray(uv(.962,t-.040+.048*i/9))
 u=(b-a)/np.linalg.norm(b-a)
 for s in (-1,1):
  def foil(p,y,z):
   h=a+(b-a)*(p/100)
   return h[0]+u[1]*y*.973,h[1]-u[0]*y*.973,s*10.68+z*.916
  spin([(0,6.3),(2.1,7.75),(4.57,7.82),(5.36,6.78),(6.62,6.81),(7.3,7.52),(65.2,7.43),(70,6.72),(75,4.4),(79,4.38),(85,3.43),(96,1.87),(100,.64)],
       axis=foil,n=40,mat='citrine',sides=['trough','gilt','trough','trough','gilt','citrine','gilt','gilt','citrine','copper','copper','copper'],texture=.83)
done()
pack.sort(key=lambda o:o['label'][:2])
finish()
