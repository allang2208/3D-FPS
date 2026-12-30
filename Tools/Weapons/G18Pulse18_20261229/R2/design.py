"""PULSE-18 | exterior model. Shared artwork coordinates for DXF, vector plate and Blender.
X increases toward the heel, Y downward, D toward the left face of the game mesh.
All sizes here are relative illustration units. No internal or functional components.
"""
from pathlib import Path
import json,math
import numpy as np
import shapely as sh
from shapely.geometry import Polygon, Point, LineString, box
from shapely.affinity import rotate,scale,translate
from paths import WORK,out

# sRGB finish / roughness / metal / noise. Separate clear glass and masked emission.
MAT={
 'void':('15191f',.72,0,2),'graphite':('373b43',.56,0,4),'core':('272b32',.56,0,4),
 'elastomer':('292d34',.74,0,8),'steel':('454b52',.32,1,3),'machined':('727981',.31,1,3),
 'black':('272d34',.34,1,2),'edge':('8c9598',.33,1,2),'slate':('535f65',.43,0,3),
 'fog':('767e82',.39,0,3),'white':('deded6',.38,0,2),'signal':('f1bf23',.39,0,3),
 'ochre':('c18c17',.33,1,2),'aqua':('48bfc9',.36,0,1),'light':('6bebfa',.24,0,0),
 'glass':('58aab7',.13,0,0),'led':('122830',.18,0,0),'ruby':('ff6350',.21,0,0)}
PARTS=[]
ROOT='WPN_root'
SLIDE='WPN_Slide'
MAG='WPN_SOCKET_Magazine'
def P(*xy):
    return Polygon(np.array(xy).reshape(-1,2))
def soft(g,r=3,n=4):
    return g.buffer(-r,join_style='mitre').buffer(r,quad_segs=n).simplify(.08)
def R(x,y,w,h,r=0):
    if not r:return box(x,y,x+w,y+h)
    r=min(r,w/2-.001,h/2-.001)
    return box(x+r,y+r,x+w-r,y+h-r).buffer(r,quad_segs=5).simplify(.065)
def C(x,y,r,n=36):return Point(x,y).buffer(r,quad_segs=max(3,n//4))
def slot(x,y,x2,y2,w,n=6):return LineString([(x,y),(x2,y2)]).buffer(w/2,quad_segs=n)
def path(start,*segments):
    pts=[start]
    for s in segments:
        if len(s)==2:pts.append(s);continue
        a=np.array(pts[-1]);b,c,d=np.reshape(s,(3,2))
        pts.extend([(1-t)**3*a+3*(1-t)**2*t*b+3*t*t*(1-t)*c+t**3*d for t in np.linspace(0,1,15)[1:]])
    return Polygon(pts).simplify(.17)
def rings(g):
    return [list(r.coords)[:-1] for r in [g.exterior,*g.interiors]]
def record(name,mat,verts,faces,b,axis,profile,limits,level=3,bone=None,grp=None):
    PARTS.append(dict(name=name,group=grp or GROUP,material=mat,v=verts,f=faces,bevel=b,
                      axis=axis,shape=profile,limits=limits,level=level,bone=bone or BONE))
def part(name,g,lo,hi,mat,b=1,axis='side',level=3,warp=None,bone=None,grp=None):
    lo,hi=sorted((lo,hi))
    for shape in sh.get_parts(sh.make_valid(g)):
        if shape.geom_type!='Polygon' or shape.area<.02:continue
        shape=sh.orient_polygons(shape)
        rr=rings(shape); pts=[p for ring in rr for p in ring]
        ids={p:i for i,p in enumerate(pts)}; count=len(pts)
        v=[];f=[]
        for h in (lo,hi):
            for a,t in pts:
                xyz={'side':(a,t,h),'end':(h,t,a),'top':(a,h,t)}[axis]
                v.append(warp(*xyz) if warp else xyz)
        for tri in sh.constrained_delaunay_triangles(shape).geoms:
            tri=sh.orient_polygons(tri)
            a,c,d=[ids[p] for p in list(tri.exterior.coords)[:-1]]
            f.extend([(d,c,a),(count+a,count+c,count+d)])
        for ring in rr:
            for p,q in zip(ring,ring[1:]+ring[:1]):
                a,c=ids[p],ids[q];f.append((a,c,count+c,count+a))
        record(name,mat,v,f,min((hi-lo)*.45,b),axis,rr,[lo,hi],level,bone,grp)
def pair(name,g,lo,hi,mat,b=1,level=3,**kw):
    for s in [1,-1]:part(name+('_L' if s==1 else '_R'),g,s*lo,s*hi,mat,b,level=level,**kw)
def group(name,bone=ROOT):
    global GROUP,BONE
    GROUP=name;BONE=bone
def fastener(x,y,d,r=7,name='Hex',sides=(1,-1)):
    for s in sides:
        z=lambda a:s*(d+r*a)
        shape=C(x,y,r,32)
        star=Polygon([(x+r*(.42 if i%2==0 else .29)*math.cos(i*math.pi/6),y+r*(.42 if i%2==0 else .29)*math.sin(i*math.pi/6))for i in range(12)])
        part(name+' socket',shape,z(-.16),z(.1),'void',r*.08,level=2)
        part(name+' bezel',C(x,y,.91*r,28)-C(x,y,.76*r,28),z(.03),z(.2),'machined',r*.047,level=1)
        part(name+' driver',C(x,y,.71*r,28)-star,z(.05),z(.23),'steel',r*.065,level=1)
def ribbed(name,x,y,w,h,n,angle,depth,s=1,bone=None):
    rect=lambda g:rotate(g,angle,origin=(x,y))
    part(name+' seat',rect(R(x-w/2-2,y-h/2-2,w+4,h+4,4)),s*(depth-6),s*depth,'void',1.4,bone=bone)
    part(name,rect(R(x-w/2,y-h/2,w,h,3)),s*(depth-2),s*(depth+6),'steel',1.6,bone=bone)
    for i in range(n):
        part(name+' rib',rect(R(x-w/2+2+(w-5)*i/(n-1),y-h/2+1,1.8,h-2,.7)),
             s*(depth+4),s*(depth+7.3),'machined',.6,level=1,bone=bone)
def endcap(n,x,x2,y,r,ri,m,d=0,b=.9,level=3):
    a=C(d,y,r,56)
    if ri:a-=C(d,y,ri,56)
    part(n,a,x,x2,m,b,'end',level)
def hood(y0,y1,w,cut=12):
    return P(-w+cut,y0,w-cut,y0,w,y0+cut,w,y1-5,w-5,y1,-w+5,y1,-w,y1-5,-w,y0+cut)


# R2 | recorded in the 1344 x 756 concept's illustration coordinate system.
from scipy.interpolate import PchipInterpolator
from scipy.spatial import Delaunay
from shapely.geometry import MultiPoint
# Restrained use of metallic finishes. The graphite grip remains dielectric.
MAT.update({'graphite':('303036',.49,0,5),'steel':('43454a',.37,1,3),
 'fog':('898d90',.34,1,2),'slate':('525c61',.42,0,3),'signal':('f1c220',.35,0,2),
 'white':('deded8',.37,0,2),'core':('23252a',.48,0,3),'elastomer':('29292e',.69,0,9),
 'shadow':('191a1e',.56,0,2),'gasket':('121416',.66,0,1),'pillar':('35363b',.4,1,3),
 'gunmetal':('53585d',.33,1,3),'crown':('85888b',.41,1,3),'spec':('acb4b5',.23,1,1),
 'amber':('cf9e19',.41,0,3),'prism':('182c33',.15,1,1),'led':('0c1b21',.17,0,0)})
def swept(name,rs,m,axis='loft',level=3,bone=None,shape=None):
    n=len(rs[0]);off=(len(rs)-1)*n
    faces=[list(reversed(range(n))),list(range(off,off+n))]
    for r in range(0,off,n):
        for i in range(n):
            j=(i+1)%n;faces.append((r+i,r+j,r+n+j,r+n+i))
    record(name,m,[v for line in rs for v in line],faces,0,axis,shape or [],[],level,bone)
    PARTS[-1]['silk']=True

def annulus(n,x,y,sections,m,sides=(1,-1),seg=36,level=2):
    # Each point is radius and depth. Draw a turned stepped bezel around the recess.
    for s in sides:
        rs=[[(x+r*math.cos(t),y+r*math.sin(t),d*s) for t in np.arange(seg)*math.tau/seg] for r,d in sections]
        f=[]
        for j in range(len(rs)):
            a=j*seg;b=((j+1)%len(rs))*seg
            for i in range(seg):
                k=(i+1)%seg;f.append([a+i,a+k,b+k,b+i])
        shp=C(x,y,max(r for r,d in sections),seg)-C(x,y,min(r for r,d in sections),seg)
        record(n,m,[v for line in rs for v in line],f,0,'side',rings(shp),[],level)
        PARTS[-1]['silk']=True
def screw(x,y,d,r,n='Seat',sides=(1,-1)):
    for s in sides:
        part(n+' well',C(x,y,r,40),s*(d-1.8),s*(d+.17),'gasket',.21,level=2)
        annulus(n+' countersink',x,y,[(r*.7,d+.08),(r*.76,d+.71),(r*.9,d+.8),(r,d+.18),(r,d-.55),(r*.68,d-.59)],'machined',[s],36)
        star=Polygon([(x+r*(.305+.057*math.cos(t*6))*math.cos(t),y+r*(.305+.057*math.cos(t*6))*math.sin(t))for t in np.arange(36)*math.tau/36])
        part(n+' dark slot',C(x,y,r*.68),s*(d-.26),s*(d+.56),'void',.34,level=1)
        part(n+' six lobes',C(x,y,r*.67)-star,s*(d+.23),s*(d+1.06),'steel',.27,level=1)
def bevelstep(n,g,a,b,c,m,offset=2):
    pair(n+' return',g,a,b,'black',.85)
    pair(n+' burnish',g.buffer(-1.1),b-.45,c-.45,'machined',.58)
    pair(n,g.buffer(-offset),c-1.3,c,m,.41)

# Slide formed from two planes meeting under the lettering, with notched top edge and swept termination.
group('01_Slide',SLIDE)
part('Spine',hood(128,217.8,47,13),227,1072,'black',2.2,'end')
# Long top chamfer: construct its stepped silhouette as the actual roof.
top=P(360,119.5,455,119.5,464,131,619,131,630,119.5,656,119.5,662,131,774,131,774,125,1010,125,1013,134,1042,134,1038,125,1065,125,1073,137,1074,146,360,146)
def crowntaper(x,y,d):return x,y,d*min(1.,.62+.38*(y-119.5)/25)
part('Upper bevel',top,-55.9,55.9,'crown',1.0,warp=crowntaper)
part('Crown bed',soft(P(451,120,637,120,623,135,463,135),1.7),-37,37,'shadow',1,warp=crowntaper)
part('Crown lock',soft(P(455,119,631,119,626,125,619,130,552,130,548,127,520,127,515,130,465,130,457,125),1.65),
     -55.8,55.8,'crown',1.17,warp=crowntaper)
part('Service key',soft(P(657,126,775,126,773,130,661,130),1),-54.4,54.4,'gunmetal',.7,warp=crowntaper)
for x,w in [(470,40),(562,46),(689,61)]:
    part('Top groove',R(x,-5,w,10,4),117.85 if x<650 else 125,122 if x<650 else 128,'steel',.92,'top',2)
part('Shoulder crease',R(359.5,143.3,711,3.7,1.45),-55.8,55.8,'fog',.61)
sidewall=soft(P(360,145,1075,145,1075,211,1072,218,377,218,377,181,360,167),1.55)
screen=R(808.5,160.5,87,43.4,8.2)
reargrips=[R(x,140.7,12.2,79,1.6) for x in (905,925,945,965,985,1005,1025)]
# A continuous slide with inset rear cuts. The crown closes under the shoulder.
part('Inner lining',P(361,145,1074,145,1074,218,378,218,378,181,361,167),-51,51,'pillar',1.2)
pair('Enamel foundation',sidewall-screen,49.5,56,'slate',1.1)
pair('OLED cavity',screen.buffer(.15),50,52,'gasket',.45)
pair('OLED rim',screen-screen.buffer(-2.15),51,56.1,'machined',.62)
pair('OLED seal',screen.buffer(-2)-screen.buffer(-5.1),51,55,'shadow',.75)
pair('OLED glass',screen.buffer(-4.6),51,54.25,'led',.92)
pair('Polarizer edge',R(816,166,69,1.1,.49),53.7,54.44,'prism',.19,1)
for j,g in enumerate(reargrips):
    x=905+j*20
    pair('Shoulder key',g,52.5,61.3,'gunmetal',1.13)
    pair('Grip cut',R(x+12.2,145,2.25,72,.65),55.1,56.45,'shadow',.31,2)
    pair('Flute polished edge',R(x+1,143,1,73,.47),60.4,61.47,'machined',.23,1)
# Recessed register key at the back, separate real keeper plate and seating hardware.
part('Heel cap',hood(131,218,54,15),1069,1076,'steel',1.7,'end',warp=lambda x,y,d:(x-max(0,146-y)*.38,y,d))
pair('Rear keyline',R(1069.2,145,2,69,.88),55,56.95,'machined',.4,2)
part('Firing pin cover seat',R(-38,135,76,78,10),1075,1079,'gasket',1.2,'end')
part('Back plate',R(-34,138,68,72,9),1076,1080,'graphite',1.4,'end')
for i in range(7):
    part('Back plate rib',R(-26,147+7.8*i,52,3.4,1.6),1079,1081,'steel',.76,'end',1)
part('Back telltale',R(-11,202,22,2,.9),1079,1081,'aqua',.4,'end',2)
part('RH relief',soft(P(602,144,767,144,765,175,750,184,617,184,602,172),4),-57.4,-54,'black',1.1)
part('RH breech finish',soft(P(610,145,757,145,754,170,746,177,625,177,610,168),2),-58.8,-56,'machined',1)
part('RH extractor',R(749,165,63,11,3),-60.7,-55,'steel',1.2)
screw(800,170,60.7,4,'Extractor',(-1,))
group('02_Nose',SLIDE)
# Nose: chamfered sheet with actual dark counterslopes around both banks of slots.
nose=P(224,144,227,126,231,119.6,250,119.6,254,127,290,127,297,119.6,358,119.6,358,167,375,181,375,217.8,225,217.8)
cuts=[]
for i in range(3):
    x=248+18*i
    cuts.extend([slot(x,140,x+12,169.4,10.3,9),slot(x,222,x+14,192,10.3,9)])
holes=sh.union_all(cuts)
part('Nose chassis',hood(128,217.5,47.8,17)-C(0,170,28,64),224,359,'steel',1.4,'end')
pair('Slot floor',R(230,134,82,84,3),45.7,48.7,'gasket',.95)
def slope(x,y,d):return x,y,d*min(1.,.64+.36*(y-119)/26)
pair('Louvred mask',soft(nose,1.5).intersection(box(220,143.35,376,219))-holes,47,56.45,'pillar',1.04)
pair('Nose bevel',(nose&box(224,119,358,144.3))-holes.buffer(.42),46,56.69,'fog',.39,warp=slope)
pair('Vertical corner',(P(224,144,231,119.8,230,146,230,217,225,217)),42,56.8,'gunmetal',.5,warp=slope)
for h in cuts:
    rim=(h.buffer(.76)-h.buffer(-.06))&nose
    pair('Polished louvre',rim,55.49,56.82,'gunmetal',.24,1,warp=slope)
part('Nose top',soft(P(227,128,232,120,251,120,254,127,291,127,297,120,358,120,358,143,225,143),1.15),-37,37,'gunmetal',1.2,warp=slope)
part('Nose crown latch',P(249,120,257,120,264,128,252,128),-34,34,'steel',.5)
for x in (305,325,345):
    part('Axial facet',R(x,-18,5,36,2),119.25,123,'steel',.48,'top',1)
group('03_FrontTrim','WPN_Barrel')
endcap('End profile',218,236,176,26,19,'steel')
endcap('Edge polish',217.8,220.1,176,25.2,20,'machined',0,.54)
endcap('Shadow ring',218,226,176,20,14,'black')
endcap('Dark blind',225,229,176,15,0,'gasket')
endcap('Sliding reveal',227,385,174,24,0,'black')
endcap('Trim band',238,246,174,24.7,0,'machined')
group('02_Nose',SLIDE)
endcap('Guide end',222,234,206,8.4,0,'steel')
group('04_Selector','WPN_Safety')
part('Selector socket',C(1006,184,27,72),51,62,'gasket',1.4)
annulus('Dial ring',1006,184,[(22,62),(22,64.1),(23.5,65),(25.8,63.5),(26,62),(24,61)],'black',(1,),68)
part('Selector dial',C(1006,184,23.9,72),60,65.4,'steel',1.4)
paddle=soft(P(962,157,976,144,990,155,995,161,1029,195,1016,209,981,173,972,170),2.4)
part('Thumb lever',paddle,61.2,71.3,'black',2.4)
part('Lever facet',soft(P(985,170,993,162,1026,195,1018,203),1.3),70,72,'steel',.79)
for i in range(6):
    x=968+3.65*i
    part('Thumb knurl',slot(x-4.9,x-809,x+4.9,x-818.8,2.9),68,73.4,'machined',.64,level=1)
part('Right hub',C(1006,184,17),-62,-54,'black',1.7)
screw(1006,184,62,11,'Right hub',(-1,))


group('05_Irons',SLIDE)
part('Front blade',soft(P(362,121,380,97,399,97,408,121),1.35),-10,10,'steel',1.65)
part('Front lamp',R(-4,102,8,10,3.7),399,401,'light',.63,'end',2)
part('Rear notch',P(-43,126,-42,103,-35,95,-12,95,-12,114,12,114,12,95,35,95,42,103,43,126),1013,1053,'black',2.15,'end')
for s in [-1,1]:
    part('Rear dot',C(s*26,104,4.4,24),1050,1053.4,'light',.65,'end',2)
pair('Rear shoulder',soft(P(1008,125,1018,95,1048,95,1060,125,1038,125,1042,133,1013,133,1017,125),.7),35,45,'steel',1.2)
pair('Rear bevel',P(1012,108,1018,95,1048,95,1053,108),42,45.35,'fog',.54,2)
group('06_Reflex',SLIDE)
part('Saddle foot',soft(P(810,121,817,104,991,104,996,111,996,134,816,134),2),-53,53,'black',2)
part('Upper shoe',P(881,104,990,104,992,107,877,107),-53.7,53.7,'gunmetal',.4)
part('Window arch',soft(P(-53,116,-53,65,-42,50,42,50,53,65,53,116),5)-R(-44,59,88,51,9),
     819,833,'steel',1.8,'end',warp=lambda x,y,d:(x+(75-y)*.18,y,d))
part('Sapphire',R(-46,56,92,57,12),828,831,'glass',.62,'end',warp=lambda x,y,d:(x+(75-y)*.18,y,d))
wing=soft(P(809,122,821,57,825,50,868,50,874,65,912,102,921,105,940,105,940,133,815,133),2.6)
aperture=soft(P(830,105,836,72,861,72,895,105),4.7)
# The side windows have a recessed smoke-grey wall. Keep the longitudinal glass path clear.
pair('Wing pocket',aperture.buffer(2),47,51,'pillar',.85)
pair('Optic wall',wing-aperture,50,59,'steel',1.56)
pair('Inset return',aperture.buffer(.3)-aperture.buffer(-2.8),50,56,'black',.82,2)
pair('Hood polish',P(822,63,825,50,868,50,873,63),54,59.35,'fog',.84)
pair('Flight stripe',P(845,132,892,84,912,103,919,104,891,132),57,59.45,'signal',.38)
pair('Front riser',P(810,123,821,56,825,51,816,123),49,59.7,'gunmetal',.7)
pair('Recess cover',soft(P(872,132,882,115,930,115,935,118,935,132),2.1),56,60,'black',.86)
pair('Gold key',P(873,130,883,117,909,117,895,130),59.6,60.55,'amber',.28)
pair('Standby bar',R(901,125,27,1.55,.69),59,60.7,'aqua',.32,1)
pair('Mount seat',soft(P(939,105,987,105,995,114,995,133,939,133),1.5),51,56.6,'steel',1.1)
for x,d in [(833,59),(974,56.6)]:screw(x,120,d,7.55,'Optic clamp')
part('Emitter nest',R(-15,103,30,9,4),936,969,'graphite',1.6,'end')
part('Emitter lens',C(0,106,3.1,20),935,939,'ruby',.45,'end',1)
group('07_Frame')
rail=soft(P(220,221,571,221,581,239,572,280,239,280,220,268),4)
# Continuous shadow seam beneath the slide. Exposed underside has three deep setbacks.
part('Shadow land',R(226,215,845,13,3),-46,46,'gasket',1.6)
part('Foreframe',rail,-47,47,'core',3.4)
railface=soft(P(220,221,561,221,554,230,551,248,220,248),2)
pair('Rail spine',railface,45,53,'steel',1.6)
pair('Rail gutter',R(220,248,333,11,2),45,49,'gasket',.93)
pair('Rail key',soft(P(221,257,552,257,552,268,233,269,222,263),2.1),45,53,'black',1.4)
pair('Rail band',P(358,221,448,221,448,257,438,269,358,269),47,53.45,'core',.84)
screw(343,232,53,6.1,'Rail pin')
for i in range(4):
    part('Rail lug',R(236+i*62,266,46,15,2.6),-49,49,'black',1.4)
for i in range(3):
    pair('Louvre return',slot(249+i*18,225,257+i*18,216,8.8),49,54,'gasket',.74,2)
# One swept lower receiver from the dust-cover end to the heel. PCHIP preserves
# finger scallops, neck undercut and the thumb dish; no intersecting grip block.
knots=[
 (220.6,557,1071,48),(221.8,553,1076,53),(224.4,549,1080,56),(230,547,1084,57.2),
 (238,547,1086,57.5),(245,547,1084,57.7),(250,547,1078,58),(252,547,1058,58),
 (257,547,1047,58),(265,547,1037,58.3),(274,549,1029,58.5),(279,552,1024,58.6),
 (282,563,1023,58.6),(283.4,628,1022,58.6),(286.7,696,1020.4,58.7),
 (289,725,1019,58.7),(293,753,1018,59),(298,773,1017.1,59.1),(304,785,1016.5,59.3),
 (313,796,1016.2,59.6),(329,804.6,1017.7,60),(339,805.5,1020,60),(356,802,1026,60),
 (367,794.5,1030,60),(377,784,1034,60),(388,791,1039,60.1),(392,817,1041,60.3),
 (398,827,1044.5,60.4),(407,838.5,1049,60.5),(417,845.3,1054,60.5),(436,848.6,1064,60.5),
 (444,848.4,1068,60.5),(456,846,1074,60.5),(459,847,1076,60.5),(464,859,1078,60.5),
 (471,866.7,1082,60.5),(489,871.1,1090,60.5),(499,873.8,1095,60.5),(507,873.5,1098,60.5),
 (518,871.1,1101,60.5),(521,872.6,1102,60.5),(526,884,1103.7,60.5),(534,890,1106,60.5),
 (557,898,1114,60.4),(577,902,1120,60.1),(588,900.6,1121,60),(595,898.5,1122,60),
 (609,896,1120,59),(615,902,1113,57)]
from math import sqrt,exp
interp=PchipInterpolator([i[0] for i in knots],np.array(knots)[:,1:])
def bounds(y):return interp(y)
def ramp(a,b,x):
    t=min(1,max(0,(x-a)/(b-a)));return t*t*(3-2*t)
def params(y):
    l,r,w=bounds(y);l=float(l);r=float(r);w=float(w)
    return l,r,w,8+14*ramp(288,341,y)+20*ramp(374,419,y),min(47,9+38*ramp(236,313,y))
def face(x,y,coef=1):
    l,r,w,f,b=params(y)
    # Raised thumb saddle around a pressed low point and broad, very slightly convex flanks.
    relief=-(10.5*exp(-((x-918)/51)**2-((y-310-.032*(x-915))/17.8)**2))
    relief+=3.1*exp(-((x-923)/40)**2-((y-336)/10.5)**2)
    relief+=1.84*exp(-((x-958-.37*(y-437))/59)**2-((y-449)/147)**2)
    if x<l+f:q=(l+f-x)/f
    elif x>r-b:q=(x-r+b)/b
    else:q=0
    return (w+relief)*sqrt(max(0,1-min(1,q*q)))
def edge(y):
    l,r,w,f,b=params(y);A=[]
    for x,rad,a in [(l+f,f,math.pi/2),(r-b,b,-math.pi/2)]:
        for t in np.linspace(a,a+math.pi,21):
            xx=x+rad*math.cos(t)
            A.append((xx,y,math.copysign(face(xx,y),math.sin(t))))
        # The underside of the thumb depression is formed by the shell itself.
        for i in range(1,18):
            xx=l+f+(r-l-b-f)*(i/18 if a>0 else 1-i/18)
            A.append((xx,y,(-1 if a>0 else 1)*face(xx,y)))
    return A
ys=sorted(set([p[0]for p in knots]+list(np.arange(222,615,4.5))))
stations=[(y,*bounds(y))for y in ys]
group('09_Grip')
swept('Palm contour',[edge(y) for y in ys],'graphite')
group('07_Frame')
guard=path((614,273),(697,277),(756,286),(803,303,807,319,810,345),
           (815,365,824,381,838,404),(838,405),(826,391,816,379,797,390),
           (783,399,772,401,760,401),(615,398))
opening=path((676,286),(725,290),(761,292,782,295,795,312),
             (815,338,800,379,767,383.6),(739,387.2,677,383.8,665,381.9),
             (640,376,637,356,637,334),(637,309,646,288,676,286))
part('Guard',guard-opening,-32.1,32.1,'graphite',3.2)
pair('Guard moulding',((opening.buffer(3.1)-opening.buffer(.3))&guard)&box(620,288,809,394),30,32.45,'steel',.61,2)
pair('Index recess',soft(P(565,232,653,232,661,264,569,264),6),52,59,'gasket',1.53)
pair('Index pad',soft(P(567,234,652,234,659,262,571,262),4.7),57,59.63,'elastomer',.74)
pair('Bolt shoulder',soft(P(653,225,703,225,720,275,671,275),6),54,61.8,'graphite',2.7)
for x,y,r in [(763,234,6.7),(752,264,10.3),(999,326.8,7.4)]:
    pair('Pin recess',C(x,y,r,36),49,59.9,'gasket',.64,2)
    pair('Flush pin',C(x,y,r*.74,36),56,60.45,'steel',.67,2)
    annulus('Seat edge',x,y,[(r*.73,60),(r*.8,60.45),(r*.89,60.35),(r*.85,59.4)],'gunmetal',seg=28,level=1)
ribbed('Release',687,251,34,10.6,5,72,62)
pair('Stop ledge',soft(P(827,247,897,247,892,264,838,264),5),55,62,'core',2.3)
part('Catch seat',R(841,220.4,45,33,8),53,65,'gasket',2.7,bone='WPN_SlideRelease')
part('Catch',R(842,222,42,25.6,5),63,69,'steel',1.7,bone='WPN_SlideRelease')
for i in range(4):part('Catch rib',slot(845,225.5+5.6*i,881,225.5+5.6*i,2.6),68,70.25,'machined',.72,level=2,bone='WPN_SlideRelease')
group('08_Trigger','WPN_Trigger')
blade=path((741,285),(783,289,792,301,801,314),(777,330),(771,347,753,369,734,375),
           (725,377,724,374,730,367),(746,348,748,321,741,285))
part('Signal blade',blade,-16.5,16.5,'signal',2.38)
part('Inner blade',path((748,300),(774,309),(747,350),(727,371),(715,366),(718,361),(744,336,746,315,748,300)),-6,6,'steel',1.54)
part('Trigger shadow',P(773,328,799,311,802,329,774,337),-7,7,'black',1.2)
for y in (308,331):pair('Pivot pin',C(764 if y==308 else 760,y,4 if y==308 else 3.4,24),14,17.3,'steel',.6,2)


def patch(name,shape,offset,h,m,step=6,detail=3):
    # The Delaunay cap follows the same nonlinear mould surface at the periphery AND inside.
    contour=sh.segmentize(shape.simplify(.12),step*.82)
    a,b,c,d=contour.bounds
    gx,gy=np.meshgrid(np.arange(a+step/2,c,step),np.arange(b+step/2,d,step*.825))
    gx[1::2]+=step/2
    good=sh.contains_xy(contour.buffer(-step*.36),gx,gy)
    pt=np.vstack([np.array(contour.exterior.coords[:-1]),np.c_[gx[good],gy[good]]])
    T=Delaunay(pt).simplices
    mid=pt[T].mean(axis=1)
    T=T[sh.contains_xy(contour,mid[:,0],mid[:,1])]
    n=len(pt);edges={}
    for t in T:
        for u,v in zip(t,np.roll(t,-1)):
            if (v,u) in edges:edges.pop((v,u))
            else:edges[(u,v)]=1
    F=T.tolist()+(T[:,::-1]+n).tolist()+[[int(a),int(b),int(b+n),int(a+n)]for a,b in edges]
    dist=sh.distance(sh.points(pt),shape.boundary)
    for s in [1,-1]:
        v=[(x,y,s*(face(x,y)+offset+h*ramp(-.2,min(2.2,step*.72),d))) for (x,y),d in zip(pt,dist)]
        v+=[(x,y,s*(face(x,y)+offset-1.8)) for x,y in pt]
        record(name,m,v,F,0,'side',rings(shape),[],detail)
        PARTS[-1]['silk']=True
group('10_GripInsets')
grips=[
 path((847,273),(964,273),(974,273,976,279,974,288),(971,297,971,308,974,320),
      (975,328,971,329,965,327),(945,322,944,337,919,338),(893,339),
      (882,339,884,326,879,324),(875,322,861,330,856,329),(851,328,842,299,839,285),
      (837,278,840,273,847,273)),
 path((885,375),(897,372),(893,363,899,360,910,361),(932,363,957,357,970,354),
      (978,352,982,354,984,362),(999,407),(1001,413,998,418,994,423),(934,495),
      (928,502,923,500,920,493),(881,386),(878,380,880,377,885,375)),
 path((938,509),(1001,435),(1008,426,1013,429,1017,438),(1071,548),
      (1076,561,1071,566,1061,566),(965,566),(955,566,951,565,948,557),(934,523),
      (932,517,933,514,938,509))]
for i,g in enumerate(grips):
    patch('Edge recess %d'%i,g,.35,.25,'gasket',4.8 if i==0 else 8.2)
    patch('Stipple %d'%i,g.buffer(-1.9),.86,1.05,'elastomer',3.7 if i==0 else 5.8)
group('09_Grip')
def wrap(n,y,angle,span,height,reach,front,lev=2):
    rs=[]
    for off,h in [(0,-1.7),(.14,.38),(.33,1),(.79,.83),(.93,.4),(1,-1.4)]:
        z=y+off*height;l,r,w,f,b=params(z);row=[]
        for t in np.linspace(angle-span,angle+span,8):
            x=(l+f-(f+reach*h)*math.cos(t)) if front else r-b+(b+reach*h)*math.cos(t)
            row.append((x,z,(w+h*reach)*math.sin(t)))
        rs.append(row)
    swept(n,rs,'steel' if not front else 'core',level=lev)
for k in range(19):
    y=410+k*8.2
    for ang in [-.788,-.394,0,.394,.788]:
        wrap('Knurled heel',y,ang,.178,5.85,2.15,False,1)
for j in range(4):
    for s in (1,-1):
        a=[]
        for t,h in [(0,-1.4),(.17,.25),(.41,.85),(.85,.76),(1,-1.35)]:
            a.append([(r-43+(43+h)*math.cos(s*(.22+j*.18+t*.126)),y,(w+h)*math.sin(s*(.22+j*.18+t*.126)))for y,l,r,w in stations if 349<=y<=407])
        swept('Vertical backstrap',a,'steel',level=1)
for y in (411,475,536):
    for row in range(4):
        for t in [-.91,-.46,0,.46,.91]:wrap('Finger grip',y+row*7.25,t*.86,.158,5.9,2.42,True,1)
    for side in [-1,1]:
        lip=[(params(t)[0],t)for t in np.arange(y,y+28,3)]
        slope=lip[-1][0]-lip[0][0]
        for j in range(4):
            z=y+j*7.25
            l=params(z)[0]
            panel=soft(P(l+15,z,l+25,z,l+25+slope*.21,z+5.4,l+15+slope*.21,z+5.4),.7)
            part('Thumb tread',panel,side*33,side*57,'black',.72,level=1)
ribbed('Magazine button',860,357,47,32,10,-17,65,1,'WPN_MagRelease')
group('11_Heel')
skirt=path((900,595),(1075,595),(1081,595,1086,609,1094,609),(1102,609,1119,593,1122,591),
           (1129,617),(1118,628),(1114,631,1107,631,1102,631),(908,631),(887,630,885,626,890,614))
cuff=soft(P(971,607,1049,607,1065,624,956,624),1.75)
part('Shoe body',skirt,-59.5,59.5,'black',3.4)
pair('Shoe lip',skirt-cuff,58,65,'steel',1.46,warp=lambda x,y,d:(x,y,d*(1-.0015*(625-y))))
pair('Cuff pocket',cuff,58,61.8,'shadow',.91)
pair('Cuff step',P(963,620,1060,620,1063,624,957,624),60.7,63.9,'machined',.61,2)
pair('Shoe witness',R(901,594.4,172,1.2,.55),55.7,62.4,'gunmetal',.55,1)
group('12_Magazine',MAG)
mag=soft(P(860,317,948,291,1085,663,947,708,925,615,898,511,874,420),5)
part('Magazine skin',mag,-43,43,'steel',4.5)
pair('Press line',P(916,610,1069,608,1084,657,956,698,944,696),40,45.7,'core',1.65)
pair('Heel bevel',P(1060,627,1072,628,1085,660,1075,663),38,46.3,'gunmetal',1.5)
foot=soft(P(937,696,1084,649,1095,674,943,723),5.3)
notch=soft(P(992,686,1068,662,1083,668,984,701),2.45)
part('Bumper',foot,-51,51,'black',2.8)
pair('Bumper bevel',foot-notch,49,55.4,'pillar',1.44)
pair('Bumper flare',soft(P(939,697,1083,650,1086,655,944,703),1.1),51,55.91,'gunmetal',.61,2)
pair('Bumper band',soft(P(947,715,1090,669,1094,673,946,722),1),51,55.84,'black',.63,2)
pair('Floor inset',notch,50,52,'gasket',.9)
pair('Bumper groove',slot(991,697,1074,670,3.1),51,54,'gunmetal',.78,2)
for i in range(6):
    pair('Mag tread',slot(929.4+2.32*i,649+i*7.1,940+2.32*i,646+i*7.1,3.6),32,45.9,'black',.8,1)


group('13_Sensor')
# A black blind pocket and bevelled perimeter, independent of the guard behind it.
pod=soft(P(232,285,349,285,359,282,615,282,631,295,631,356,645,373,644,388,634,398,
           553,398,536,425,526,425,505,401,236,401,226,392,223,384,223,301),3.3)
window=soft(P(537,314,555,296,601,296,616,311,616,370,606,382,572,382,537,347),9)
inner=soft(P(551,317,561,307,597,307,607,317,607,364,599,372,573,372,551,349),7.6)
teeth=sh.union_all([soft(P(x,408,x+3,391,x+17,391,x+20,408),2.3) for x in [382,422,463]])
pod=pod-teeth
part('Pod casting',pod,-43,43,'shadow',2.8)
pair('Lens return',window,41,47,'black',2.2)
pair('Lens recess',inner,46,48,'core',1.4)
pair('Lens rim',inner.buffer(1.6)-inner,45,49.3,'gunmetal',.55,2)
pair('Index recess',R(392,301,144,32,5),42,50,'core',2)
# Two steps around each transition. The chamfer band follows the full outline.
cheek=soft(P(307,286,347,286,386,328,525,328,533,322,533,301,548,283,615,283,629,295,
             629,355,643,372,643,387,633,397,557,397,558,385,522,349,389,349,369,370,308,370),3.2)
pair('Haunch',cheek-window,42,56.4,'slate',1.5)
pair('Sight chamfer',(window.buffer(4.5)-window)&cheek,48.8,56.95,'gunmetal',1.17)
pair('Casting shoulder',soft(P(344,296,355,296,390,329,529,329,537,337,386,337),1.66),43,57.2,'fog',.96)
pair('Shoulder lightbreak',slot(388,337,536,337,1.26),54,57.42,'machined',.32,1)
pair('Heel step',P(527,345,535,344,569,378,565,384),48,57.55,'gunmetal',.83)
pair('Bedding seam',slot(589,284,589,295,1.35),52,56.9,'black',.4,1)
pair('Rear registration',slot(589,383,589,396,1.45),52,57,'black',.4,1)
shoe=soft(P(360,386,394,350,518,350,556,386,555,400,535,425,527,425,504,401,360,401),4)-teeth
pair('Undershoe',shoe,42,55,'pillar',2)
undercut=soft(P(367,393,385,370,508,370,532,392,533,411,526,419,508,399,367,399),4)-teeth
pair('Stepped rail',undercut,53,56.2,'shadow',.92)
pair('Upper rib',slot(407,353,513,353,2),54,55.6,'steel',.48,2)
part('Mounting bridge',R(384,265,150,61,6),-52,52,'steel',2.1)
for i in range(7):
    pair('Clamp tooth',R(464+8*i,310,3,20,.96),46,54,'gunmetal',.7,2)
clamp=soft(P(375,280,395,260,518,260,541,281,541,296,524,313,390,313,375,299),3.3)
grooves=sh.union_all([slot(402+i*18,294,415+i*18,277,8.6,9) for i in range(3)])
pair('Clamp gasket',clamp.buffer(.45),51,57.8,'gasket',1.51)
pair('Clamp carrier',clamp-grooves,55,63,'gunmetal',1.4)
pair('Clamp face',clamp.buffer(-3.9)-grooves.buffer(.47),61,66,'slate',1.15)
pair('Clamp chamfer',P(378,280,396,260,517,260,525,267,398,267,378,286),58,64,'fog',1.07)
pair('Clamp toe',soft(P(378,296,392,305,522,305,537,294,537,298,523,312,391,312,378,301),1.9),62,64.5,'steel',.96)
pair('Groove burnish',grooves.buffer(1.3)-grooves.buffer(.44),64,66.2,'machined',.26,1)
for x,y,d,r in [(514,284,66,9.6),(626,381,56.5,9.1),(403,361,55,6.3)]:screw(x,y,d,r,'Pod')
nose=soft(P(226,305,234,286,313,286,313,400,233,400,226,385),2.3)
pair('Module facet',nose,42,55.8,'steel',1.7)
pair('Barrel covers',P(232,286,312,286,311,305,227,305),51,57.1,'gunmetal',.98)
pair('Lower lip',P(230,369,312,369,313,399,233,399),51,57,'black',1.07)
pair('Module waist',R(230,321,72,30,12),54,57.5,'gasket',1.52)
pair('Module lining',R(235,324,65,24,10),56,58.75,'steel',1.1)
pair('Band seal',R(248,286,10,113,3),54,58,'black',1.5)
pair('Band edge',R(251,287,4.1,111,2),56,58.4,'gunmetal',.9)
pair('Divider',R(310.8,286,3,110,.96),54,58,'black',.64,1)
pair('Side aperture',C(263,336,11.6,48),55,60,'gasket',1.3)
annulus('Sensor seat',263,336,[(6.8,59.1),(7.4,61.4),(9.1,61.5),(10,60.1),(10,59)],'gunmetal')
pair('Side glass',C(263,336,6.9,36),58,60.45,'prism',1.14)
pair('Sensor iris',C(263,336,4,28),60,60.9,'led',.31,2)
pair('Sensor pin',C(262.6,335.7,1.57,20),60,61.25,'light',.32)
pair('Secondary glint',C(265,333,1.1,16),60.21,61.09,'aqua',.27,1)
screw(288,336,58.75,7.1,'Lens')
bevelstep('Underside slot',R(284,382,58,11,5),49,57.1,58.2,'gasket',1.92)
for y,dy in [(311,10),(361,-10)]:
    pair('Witness bevel',slot(322,y,332,y+dy,4.4),55,56.92,'machined',.4,2)
    pair('Witness notch',slot(322,y,332,y+dy,2.9),56,57.27,'gasket',.32,2)
for z,r in [(315,27),(368,26)]:
    endcap('Baffle',221,240,z,r,18,'pillar')
    endcap('Focus',220,234,z,19,15,'machined')
    endcap('Retainer',219.8,230,z,16,13,'black')
    endcap('Optical disc',221.3,226,z,13.6,0,'prism')
    endcap('Pupil',221,224,z,6,0,'led')
    endcap('Return',220.8,223,z,2.3,0,'aqua' if z==315 else 'light')
for x in [249,283,321]:
    part('Module belly',R(x,-30,19,60,4),397,401.3,'steel',.8,'top',2)

if __name__=='__main__':
    WORK.mkdir(parents=True,exist_ok=True)
    (WORK/'solids.json').write_text(json.dumps(dict(materials=MAT,parts=PARTS),separators=(',',':')))
    print(len(PARTS),'authoring solids')
