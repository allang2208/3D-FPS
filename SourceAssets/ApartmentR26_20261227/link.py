"""Small-format surface details in the occupied apartment. Original actors, contacts, shelf heights and dish centres are fixed."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rework import *
from math import atan2,hypot
def skip(k,role,p):
    x,y,z=p
    if k=="HallTable" and -1757.<y<-1740. and 2060.<x<2076. and z>101.64 and role in ("Chrome","Champagne","Nickel"):return True
    if k=='Laundry' and y>-1381.1:return True
    if k=='HallTable' and 2070.3<x<2071.00 and abs(y+1823.)<3.5 and 103.8<z<110.1 and role in ('Bone','Ink') and x<2070.887:return True
    if k=='PlaceSettings' and abs(x+2.)<6.23 and abs(y)<9.95 and role in ('Sateen','Paper'):return True
    if k=='Tea' and role=='Paper' and 58.5<z<59.0:return True
    return False
def adjust(k,role,p):
    x,y,z=p
    if k=='HallTable':
        # Rounded thumb dents in a folded wallet and a deliberately splayed key.
        if abs(y+1732.)<4.9 and 2065.<x<2079. and z>101.82:
            t=min(1.,(z-101.82)/1.24)
            z+=t*(.20-.145*cos((x-2071.)*.52)*cos((y+1732.)*.41)+.046*sin(x*1.41+y*.721))
            y+=.111*t*cos(1.45*x+.74*y)
        if role in ('Jade','Forest','Fern') and z>123.:
            x+=.32*cos(z/3.11+y*.82)
    if k in ['Studio','ConsoleLife','BenchLife','Bside','KitchenShelf'] and role in ('Paper','Ochre','Indigo','Tan'):
        if k in ('Studio','KitchenShelf'):
            # Forward-leaning book spines, leaving the retaining supports square.
            begin=209.5 if k=='Studio' else 205.10
            if z>begin and (k=='Studio' and y<-512. or k=='KitchenShelf' and -1550<y<-1518):
                y+=min(1.,(z-begin)/28.)*.56
        else:
            if k=='ConsoleLife' and abs(y+595.)<24.:z+=.061*sin(.581*x+1.71*z)+.041*sin(.514*y+z)
            if k=='BenchLife' and x<2696.:z+=.119*sin(.211*x+1.1*z)+.043*cos(.2*y+z)
    if k=='Season' and role in ('Pear','Ochre'):
        x+=.062*sin(y*.78+z*.65)+.035*sin(2*x+.3*y)
        z+=.08*sin(1.1*x+.8*y)
    if k in ['Vanity','LoungeTree','Planter','Studio','KitchenShelf','ConsoleLife','HallTable']:
        if role in ['Jade','Fern','Forest']:
            z+=.113*sin(1.14*x+.26*y)+.105*sin(.61*y-1.33*x)
        if k=='Vanity' and role in ('Terry','Sateen'):
            x+=.169*cos(z*1.66+y*.22);z+=.224*sin(.679*y+.411*x)
    if k=='Reading' and role=='RiceShade' and z>141.:
        r=hypot(x-1830,y+156)
        if r>15.:
            a=atan2(y+156,x-1830)
            dr=(.109*sin(a*11.+.08*z)+.152*cos(a*3.18))*(.35+.62*sin((z-140)*.07))
            x+=dr*cos(a);y+=dr*sin(a)
    return (x,y,z)
bring('Tailored',['HallTable'],skip,adjust)
# UV0 for the decal atlas is a dedicated rectangular unwrap; the A26 surface wraps only adjacent opaque surfaces.
def imprint(x,y,z,r,h,yaw,span,index,wear=.08):
    n=16
    def textuv(t,g):
        return (((index%4)+.027+.946*(1.-t))/4.,1.-((index//4)+.027+.946*(1.-g))/4.)
    def panel(t,g):
        a=yaw+(t-.5)*span
        peel=max(0.,1.-8.*abs(t-.99))*g**4
        R=r+.048+wear*peel
        return (x+cos(a)*R,y+sin(a)*R,z+g*h+.039*t+.05*sin(8*t)*peel)
    for j in range(n):
        for lo,hi in [(0.,.34),(.34,.84),(.84,1.)]:
            c=[(j/n,lo),((j+1)/n,lo),((j+1)/n,hi),(j/n,hi)]
            face([panel(*v)for v in c],'Imprint',True,[textuv(*v)for v in c])
start('HallTable')
imprint(2075.,-1823.,103.47,4.24,6.16,3.09,1.78,0)
for j in range(15):
    x=2066.97+.72*j
    beam((x,-1735.,103.81),(x+.318,-1735.,103.83),.067,.062,'Stitch',0)
# Split ring with a polished free end. Two different key blanks, a recessed channel and five independent cuts.
for j in range(2):
    curve=[]
    for i in range(37):
        a=i*pi/18.+.81
        curve.append((2068.+2.48*cos(a),-1753.+2.48*sin(a),101.979+.189*(j+i/36.)+.075*cos(a)))
    sweep(curve,.122,'Chrome',7)
for sign in [-1,1]:
    mat='Champagne' if sign<0 else 'Chrome'
    axis=Vector((sign*(.52 if sign<0 else .32),.89,0)).normalized()
    side=Vector((axis.y,-axis.x,0))
    org=Vector((2068+sign*1.64,-1750.36,102.167))
    def p(h,s,z):return org+axis*h+side*s+Vector((0.,0.,z-.029*h))
    loop(org,(0,0,1),1.08,.334,mat,22,8)
    loop(org+Vector((0,0,.248)),(0,0,1),1.02,.085,'NickelWorn',24,6)
    beam(p(.89,0,0),p(6.52,0,0),1.09,.326,mat,.079)
    beam(p(1.1,0,0),p(1.94,0,0),1.68,.393,mat,.082)
    for w,h in [(-.21,.082),(.169,.066)]:
        beam(p(1.91,w,.163),p(6.47,w,.163),h,.053,'Graphite' if w<0 else 'Titanium',0)
    for j in range(5):
        h=2.55+.768*j
        d=sign*(.639+.45*abs(sin(j*2.39+sign)))
        beam(p(h,.31*sign,0),p(h+.11,d,0),.529,.315,mat,.044)
    for j in range(12):
        h=2.34+.279*j
        beam(p(h,.237,.17),p(h+.1,.458,.172),.031,.025,'NickelWorn',0)
    if sign>0:
        # Worn injection-moulded short key sleeve.
        beam(p(1.02,0,.084),p(2.05,0,.084),2.12,.584,'Ink',.178)
        for i in range(3):beam(p(1.3+.218*i,-.67,.38),p(1.3+.218*i,.67,.38),.073,.041,'Ocean',0)
# Short leather NFC tag on a separate riveted link, using the same atlas.
loop((2070.52,-1753.,102.14),(0.,0.,1.),.758,.098,'Champagne',17,6)
stone(2073.94,-1753.,101.84,6.24,3.17,.54,1.47,'Saddle',6,.145)
jog(2073.94,-1753.,102.39,5.53,2.63,1.19,'Seam',.071)
cylinder(2071.68,-1753.,102.35,.369,.173,'Bronze',16)
cylinder(2071.68,-1753.,102.521,.166,.021,'Onyx',12)
for j in range(3):
    sweep([(2074.+(.61+j*.405)*cos(t*.152),-1753.+(.61+j*.405)*sin(t*.152),102.412) for t in range(-5,6)],.066,'Champagne',5)
emit(base/'LinkSource','Fob.blend')
pack('Link','SplitRing')
