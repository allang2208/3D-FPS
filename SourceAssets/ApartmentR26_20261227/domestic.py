"""Small-format surface details in the occupied apartment. Original actors, contacts, shelf heights and dish centres are fixed."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rework import *
from math import atan2,hypot
def skip(k,role,p):
    x,y,z=p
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
bring('Decor',['Reading','LoungeTree','ConsoleLife','Tea','Bside','BenchLife','Studio','KitchenShelf','Cooking','Laundry','Vanity','Triptych','CoffeeService','PlaceSettings','Planter'],skip,adjust)
bring('Tailored',['HallTable'],skip,adjust)
bring('Final',['Season','VanityInsert'],skip,adjust)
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
def tea_stain(x,y,z,r,phase,m,segments=34):
    # Broken dried ring on the support plane.
    for j in range(segments):
        if sin(.53*j+phase)<-.35:continue
        a=phase+j*2*pi/segments;b=a+2*pi/segments
        d=.032+.074*(.6+.4*cos(j*.54+phase))
        def p(t,v):return (x+(r+v+.034*sin(9*t))*cos(t),y+(r+v+.034*sin(9*t))*sin(t),z)
        face([p(a,-d),p(a,d),p(b,d),p(b,-d)],m)
def binding(x,y,z,w,d,a):
    x0=Vector((x,y,z));u=Vector((cos(a),sin(a),0));v=Vector((-sin(a),cos(a),0))
    # Ribbon vent, a loose turned page, and a thin fore-edge on the top book.
    p=x0+u*w*.33+v*d*.5
    for q in range(7):
        def cr(t):return p+v*(3.2*t)+Vector((0.,0.,-.81*t*t))
        aa=cr(q/7.);bb=cr((q+1)/7.)
        face([aa-u*.47,aa+u*.47,bb+u*.47,bb-u*.47],'Rust',True)
    for h in [-.6,-.39,-.19]:
        a0=x0+v*(d*.5+.037)+Vector((0,0,h))
        beam(a0-u*(w*.438),a0+u*(w*.43),.083,.056,'Bone',0)
    # Page held between the cover and the block, tip curls under gravity.
    for j in range(8):
        def pp(t,k):
            return x0+u*(w*.5+.95*t)+v*(d*.34-5.1*k+1.51*t)+Vector((0,0,-.29+.83*t*t+.031*k))
        face([pp(j/8,1),pp((j+1)/8,1),pp((j+1)/8,0),pp(j/8,0)],'Paper',True)
start('HallTable')
imprint(2075.,-1823.,103.47,4.24,6.16,3.09,1.78,0)
for j in range(15):
    x=2066.97+.72*j
    beam((x,-1735.,103.81),(x+.318,-1735.,103.83),.067,.062,'Stitch',0)
pin((2066.2,-1751.3,102.51),(2065.3,-1750.,102.35),.13,'NickelWorn',8)
start('Laundry')
for j in range(3):
    terry(66.+.54*sin(j+1),-1355.+1.52*sin(4.6*j),172.04+j*5.63,31.-j*.67,45.88-j*.49,5.67,'Baltic' if j==1 else 'Terry',j*1.9+.31)
for i,(y,h) in enumerate([(-1432.,28.),(-1412.,22.),(-1396.,22.)]):
    imprint(66.,y,172+h*.173,6.65,.445*h,(-.091,.063,.17)[i],1.78,1+i)
    for j in range(3):
        angle=j*2.4
        cylinder(66.+cos(angle)*3.,y+sin(angle)*3.,172.+h*.92,.144,.124,'NickelWorn',7)
start('KitchenShelf')
for j,(y,h) in enumerate([(-1617.,24),(-1594.,21),(-1572.,18)]):
    imprint(918.,y,137.09+h*.159,7.05,h*.461,(-.03,.072,-.18)[j],1.72,4+j)
for i,(y,h) in enumerate([(-1614,32),(-1584,24)]):
    loop((917.,y,205.1+.973*h),(0,0,1),4.56,.081,'Champagne',32,5)
start('Cooking')
for i,(x,h) in enumerate([(1374.,21.),(1363.1,26.53),(1353.,22.)]):
    imprint(x,-2006.,94.7+h*.205,4.14,h*.375,pi*.5+.07*i,1.92,7+i)
start('Vanity');imprint(578.,-1868.,86.84,2.968,5.1,-.017,1.791,11)
start('Tea')
# Hollowed, partly used wax and an off-centre wick on the front table.
turn(1367.,-455.,57.7,[(4.96,.04),(5.04,1.04),(4.41,.86),(2.91,.65),(1.53,.331),(.81,.225)],'Bone',36)
sweep([(1367,-455,57.81),(1367,-455,58.4),(1367.27,-455.1,59.13)],.137,'Black',7)
imprint(1367.,-455.,52.99,5.75,4.71,2.65,1.35,10)
tea_stain(1379.,-430.,50.792,3.7,.57,'Tan')
for i in range(4):
    cylinder(1361.,-531.7+cos(i*1.57)*.74,52.45,.096,.057,'NickelWorn',7)
start('CoffeeService')
for x in (-12.,10.):
    loop((x,0,9.781),(0,0,1),3.58,.083,'Tan',27,5)
    for j in range(11):
        a=j*.31+x*.128
        d=.068+.034*sin(j*.51+x)
        cylinder(x+3.38*cos(a),3.38*sin(a),9.924,d,.05,'Cork',7)
    tea_stain(x+.16,.11,2.942,4.36,.26*x,'Tan')
    # Partial blue-glaze line, thickness recovered in the actual silhouette.
    loop((x,0,10.92),(0,0,1),4.255,.052,'Ocean',36,5)
    for j in range(3):beam((x+3.5,-11.86+j*.23,2.676),(x-3.5,-11.86+j*.23,2.676),.067,.09,'Indigo',0)
start('PlaceSettings')
terry(-2.,0.,.062,11.62,17.73,3.51,'Sateen',.94)
for x in [-37.,36.]:
    for j in range(17):
        a=j*.39;r=9.65
        beam((x+r*cos(a),r*sin(a),2.34),(x+(r+.39)*cos(a),(r+.39)*sin(a),2.36),.088,.073,'Ocean',0)
    ring0=Vector((x+14.65,3.2,.8))
    for j in range(3):
        cylinder(x-9.1+j*1.05,11.1+j*.55,.64,.18,.16,'Cork',7)
start('ConsoleLife');binding(2065.6,-595.,71.62,24.57,33,.268)
start('BenchLife');binding(2678.,-78.,68.94,20.,18.,.209)
start('Studio');binding(49.,-406.,222.41,21.,31.,.231)
start('Bside');binding(2420.,-1986.,55.49,23.92,18.,.161)
for i in range(6):box((2436.24,-1979.91+i*.55,59.72),(.14,.122,3.27),'GraphiteGrip',0)
start('Triptych')
for j in range(3):
    y=-1665.+77*j
    for t in [-1,1]:box((1610.76,y+32.47*t,190.),(.22,.36,120.3),'Champagne',.09)
start('Planter')
for j in range(3):
    loop((0,0,6.+j*1.3),(0,0,1),22.5+.14*j,.091,'NickelWorn',34,5)
emit(base/'HomeMaster','QuietUse.blend')
pack('Daily','Patina')
