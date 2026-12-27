"""Fixed household objects. UE world centimetres measured at the furniture contacts, no movement of interactive actors."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jeweller import *
final=True
def herb(x,y,z,r,h,n=7):
    vase(x,y,z,r,1.36*r,'Celadon' if x>500 else 'Indigo')
    twig(x,y,z+1.2*r,h,r*1.25,int(x/2),n+2)
def sprig(x,y,z,H,width,count,axis=.12):
    twig(x,y,z,H,width,int(H*11),min(17,count))
ceramic=ceramic2;flask=jar;tumbler=cup
def folded2(x,y,z,w,d,h,m):
    rings=[(z+a*h,w-2*b,d-2*b,2.9-b*.6) for a,b in [(0,1.46),(.07,.66),(.19,.21),(.42,0),(.55,.13),(.78,.27),(.88,.48),(.96,.88),(1.,1.48)]]
    loft(x,y,rings,m,6,fold=.3)
    jog(x,y,z+h*.44,w+.17,d+.02,3.,'Seam',.1)
    for i in [-1,1]:
        for j in range(2):box((x+i*(w*.402-j*1.57),y,z+h),(1.02 if j==0 else .41,d-3.04,.12),'Paper',.042)
def roll2(x,y,z,r,h):
    turn(x,y,z,[(.83*r,0),(r,.135*r),(r,h-r*.26),(.94*r,h-.14),(.79*r,h),(.23*r,h),(.22*r,h-2.37)],'Terry',28)
    sweep([(x+(.21+.69*k/112)*r*cos(k*pi/11),y+(.21+.69*k/112)*r*sin(k*pi/11),z+h+.017)for k in range(113)],.097,'Seam',5)
    turn(x,y,z+h*.32,[(.981*r,0),(1.017*r,.164),(1.017*r,3.2),(.991*r,3.34)],'Tan',28)
    for a in [.32,.485]:loop((x,y,z+h*a+.29), (0,0,1),r*1.024,.062,'Bone',25,4)
def reading(x,y,z,h,D):
    ratio=h/172.
    turn(x,y,z,[(D*.645,0),(D*.67,ratio*2),(D*.648,ratio*3.65),(.28*D,4*ratio),(.09*D,6.7*ratio)],'Black',24)
    cylinder(x,y,z+3.9*ratio,1.43*ratio,h*.91,'Bronze')
    cylinder(x,y,z+h*.82,3.*ratio,h*.071,'Black')
    turn(x,y,z+h*.74,[(D,0),(D*.736,h*.249),(D*.69,h*.25),(D*.622,h*.221),(D*.957,.13)],'RiceShade',112,flutes=.018)
    for radius,H in [(D,0),(.749*D,.245*h)]:
        cylinder(x,y,z+h*.74+H,radius+.06,1.13*ratio,'Bronze',30)
    cylinder(x,y,z+h*.735,D*.89,1.41*ratio,'RiceShade',24)
    for sign in [-1,1]:
        beam((x,y,z+h*.878),(x+sign*D*.796,y,z+h*.784),.46*ratio,.47*ratio,'Bronze')
    for a in [.045,.062,.67,.688]:
        loop((x,y,z+h*a),(0,0,1),1.52*ratio,.18*ratio,'Black',22,5)
    for dz,f in [(.736,.951),(.745,.989),(.983,.748)]:
        loop((x,y,z+h*dz),(0,0,1),D*f,.34*ratio,'Trim',54,6)
    cylinder(x,y,z+h*.987,D*.44,1.66*ratio,'Black',18)
    beam((x+D*.55,y,z+h*.75),(x+D*.55,y,z+h*.682),.33*ratio,.33*ratio,'Bronze',0)
    cylinder(x+D*.55,y,z+h*.662,.93*ratio,h*.022,'Black',8)
def garland(x,y,z):
    ceramic(x,y,z,9.4,29,'Celadon',True)
    sprig(x,y,z+27.7,43,29,8)
def bookends(x,y,z):
    for j in range(6):
        dz=28+sin(j*4)*4
        m=['Tan','Indigo','Paper','Smoked','Ochre','Black'][j]
        box((x,y+j*4,z+dz*.5),(19.5,3.76,dz),m,.36)
        for h in [3,4.15,20.2]:box((x+9.86,y+j*4,z+h),(.22,3.14,.36),'Bronze',.05)
    for sign in [-1,1]:box((x,y+10+sign*12.45,z+8.6),(14.,.72,17.2),'Black',.22)
# Reading lamp is outside the moving panel, located in the unused strip between the existing club chair and pot.
start('Reading');reading(1830,-156,1.8,188.,24.1)
start('LoungeTree')
sprig(1935,-127.5,40.8,176.,55.,19,.091)
sprig(1936,-127.,51.2,131.,46.,12,-.231)
start('ConsoleLife')
stack(2065.6,-595.,62.6,27,33,['Indigo','Paper','Smoked'],.122)
ceramic(2066,-640,62.6,12,48,'Celadon',True)
ceramic(2060,-551,62.6,9,24,'Clay')
garland(2066,-123,62.6)
# Books and a small wireless remote next to the existing tea tray; do not cover the old magazine.
start('Tea')
handset(1361,-527,50.76)
cylinder(1367,-455.,50.76,6.2,.84,'Smoked',22)
turn(1367,-455,51.61,[(4.73,0),(5.31,.14),(5.66,1.01),(5.66,6.81),(5.45,7.12),(5.06,7.07),(5.04,5.77)],'Ink',34)
loop((1367,-455,58.42),(0,0,1),5.73,.09,'Bronze',35,6)
cylinder(1367,-455.,58.64,5.02,.104,'Paper')
beam((1367,-455.,58.732),(1367,-455.,59.13),.28,.28,'Black',0)
# Bed B alarm, books and a fluted reading shade. All nightstand doors remain operable.
start('Bside')
stack(2420.,-1986.,49.84,25,18,['Tan','Indigo'],.088)
stone(2429.,-1978.,55.51,14.5,6.32,8.3,2.5,'Black',4,.9)
for j,mask in enumerate([36,119,91,93]):
    for i,(x,z,w,h) in enumerate([(-.91,1.16,.31,2),(.91,1.16,.31,2),(-.91,-1.14,.31,2),(.91,-1.14,.31,2),(0,2.36,1.8,.3),(0,0,1.8,.3),(0,-2.36,1.8,.3)]):
        if [0b0001010,0b1111111,0b1110110,0b1111010][j]&(1<<i):
            box((2424.3+j*2.94+.71*(j>1)+x,-1974.77,59.99+z),(w,.31,h),'RiceShade',0)
for z in [58.87,61.1]:box((2429,-1974.77,z),(.42,.3,.42),'RiceShade',0)
reading(2820.,-1990.,49.82,62.,14.7)
start('BenchLife')
stack(2678.,-78.,59.88,22,18,['Black','Paper','Indigo'],.063)
tumbler(2711.,-84.,59.91,4.55,10.21,'Celadon')
# Working studio: retain existing monitor and chair envelope. The contents sit on the shelf overhead.
start('Studio')
bookends(47,-542,209.5)
stack(49,-406,209.5,24,31,['Ochre','Indigo','Smoked','Paper'],.011)
herb(48,-361,209.5,10.3 if final else 34,26 if final else 11.3)
ceramic(47,-491,209.5,9.5,27,'Clay',True)
# Two dining shelves opposite the art, with crocks and a stack of bowls.
start('KitchenShelf')
for z in [135,203]:
    box((918,-1592,z),(28.,194,4.15),'Smoked',.76)
    for y in [-1517,-1667]:
        box((907.6,y,z-12),(3,3,23),'Bronze')
        beam((909,y,z-21),(928,y,z-2.2),2.4,1.5,'Black')
herb(918,-1666,205.1,10.5 if final else 35.,31. if final else 11.8)
bookends(916,-1546,205.1)
for y,h in [(-1614,32),(-1584,24)]:ceramic(917,y,205.1,10.,h,'Clay',True)
for k in range(5):
    turn(917,-1524,137.09+k*2.25,[(5.,0),(6.,.5),(10.5,5.29),(9.91,5.29),(4.9,1.)],'Celadon',32)
for j,y in enumerate([-1617.,-1594.,-1572.]):
    flask(918,y,137.09,7.,24-3*j,'Indigo' if j!=1 else 'Clay','Bronze')
# Condiments on the counter between the preparation board and hotplate, never on the induction ring.
start('Cooking')
for x,h,m in [(1374.,21.,'Celadon'),(1363.1,26.53,'Indigo'),(1353.,22,'Clay')]:flask(x,-2006.,94.7,4.05,h,m,'Black',14)
for j in range(0 if final else 2):
    x=1453.5+j*10.
    cylinder(x,-1960,94.7,4.24,10.2,'Celadon')
    cylinder(x,-1960,104.9,4.43,.94,'Smoked')
# The existing place settings occupy the central 104 cm. Outer strip gets a low hand-thrown fruit bowl.
start('Fruit')
turn(1184,-1544,78.29,[(6,0),(7,.57),(9.,1.24),(15.4,6.25),(15.73,7.44),(14.99,7.58),(14.37,6.51),(8.6,2.15),(7.3,1.53)],'Indigo',26)
loop((1184,-1544,85.72),(0,0,1),15.37,.171,'Champagne',42,6)
for i,(x,y,z) in enumerate([(0,0,4),(7,1,5),(-7,-.5,5),(2,7,5),(-5,6,6),(4,-6,5),(-3,-7,5),(-1,1,11)]):
    turn(1184+x,-1544+y,78.3+z-2,[(1.,0),(2.96,.94),(3.61,3.4),(3.12,5.86),(1.48,6.86),(.48,6.55)],'Ochre' if i%4 else 'Pear',24)
    beam((1184+x,-1544+y,82.91+z),(1184+x+.41,-1544+y,83.9+z),.22,.24,'Smoked',0)
flask(1328.,-1528.,78.29,5.95,26.,'Celadon','Bronze')
# Entrance bench top, laundry shelf and washstand.
start('Laundry')
for y,m,h in [(-1432,'Celadon',28),(-1412,'Clay',22),(-1396,'Indigo',22)]:flask(66,y,172,6.6,h,m)
for j in range(3):folded2(66,-1355,172+j*5.58,31,46,5.56,'Baltic' if j==1 else 'Sateen')
start('Vanity')
box((558,-1979,134),(43.,34.,2.7),'Charcoal',.41)
box((539,-1979,128),(5,29,11.3),'Bronze',.62)
roll2(558,-1985,135.37,7.1,15)
roll2(562,-1970,135.37,5.1,15)
flask(578,-1868,84.53,2.9,12,'Clay','Bronze')
start('Triptych')
for i in [-1,0,1]:
    y=-1588+i*77
    box((1615.8,y,190.),(6.6,72.8,132.8),'Smoked',.82)
    box((1611.88,y,190.),(1.4,70.3,130.4),'Paper',.28)
    for s in [-1,1]:
        box((1611.7,y+s*35.82,190.),(3.63,1.02,131.34),'Bronze',.21)
        box((1611.7,y,190.+s*65.53),(3.64,72.5,1.1),'Bronze',.22)
    q=[(1611.09,y-31,131),(1611.09,y-31,249),(1611.09,y+31,249),(1611.09,y+31,131)]
    face(q,'Print',False,[((a+1700)/224.,(b-131.)/118.) for _,a,b in q])
box((1612.2,-1588.,268.),(10.8,226.,2.65),'Black',.23)
box((1606.3,-1588.,267.73),(.99,217.,.95),'RiceShade',.11)

start('KitchenShelf')
for j in range(2):
    y=-1663.+j*12.
    turn(918,y,137.09,[(3.86,0),(4.14,.21),(4.24,1.19),(4.24,9.89),(4.11,10.21)],'Celadon',26)
    cylinder(918,y,147.29,4.43,.94,'Smoked',24)
    loop((918,y,147.3),(0,0,1),4.33,.124,'Bronze')
start('Bside')
# Alarm clock top switches, perimeter gasket, speaker grille and lower supports.
for j in [-1,0,1]:
    stone(2429.+3.6*j,-1978.,63.81,2.78,1.96,.44,.41,'Nickel',3,.15)
for j in range(10):box((2421.73,-1979.67+j*.365,59.61),(.102,.163,3.92),'GraphiteGrip',0)
start('Studio')
for i in range(6):
    h=28+sin(i*4)*4
    box((56.87,-542+i*4,209.51+h*.72),(.16,2.07,3.2),'Bone',.07)
    for j in range(3):box((56.98,-542+i*4,209.41+h*.72+j*.49),(.051,1.43,.13),'Black',0)
start('Triptych')
for i in [-1,0,1]:
    y=-1588+i*77
    for z in [127.,253.]:
        for dy in [-33.,33.]:hexhead((1610.,y+dy,z),(-1.,0.,0.),.32)
start('CoffeeService')
stone(0,0,0,47,31,2.43,3.1,'Walnut',8,.77)
jog(0,0,2.38,45.83,29.94,3.,'Bronze',.21)
for x in [-12.,10.]:
    turn(x,0,2.41,[(5.26,0),(6.17,.21),(6.76,.59),(6.8,.87),(6.42,.96),(4.87,.51),(4.14,.44)],'Clay',28)
    cup(x,0,2.86,4.3,8.41,'Chalk')
    box((x,-10.,2.54),(9,5,.22),'Paper',.062)
    beam((x-3.36,-10.,2.93),(x+3.34,-10,2.98),.42,.31,'Nickel',.13)
    turn(x-3.27,-10.,2.99,[(.57,-.23),(.99,0),(.89,.14),(.49,.035)],'Steel',18,scale_y=.61)
start('PlaceSettings')
for x in [-37.,36.]:
    stone(x,0,.04,31,34,.54,1.4,'Herring',4,.13)
    jog(x,0,.58,30.1,33.1,1.1,'Seam',.041)
    turn(x,0,.59,[(6.,0),(6.37,.27),(8.9,.48),(11.34,1.39),(11.55,1.71),(11.5,1.91),(11.09,1.97),(8.66,.97),(6.5,.83)],'Chalk',40)
    loop((x,0,2.54),(0,0,1),11.23,.083,'Bronze',37,5)
    turn(x,-13.16,.63,[(2.21,0),(2.54,.32),(2.93,8.54),(2.87,8.76),(2.62,8.71),(2.18,1.51)],'Ink',23)
    cylinder(x,-13.16,6.95,2.59,.13,'Walnut',22)
    for side in [-1,1]:
        x1=x+side*13.03
        beam((x1,-8,.84),(x1,4.1,.85),1.06,.38,'Nickel',.169)
        if side==-1:
            for j in range(4):beam((x1-.55+.37*j,4,.84),(x1-.55+.37*j,8.91,1.14),.188,.22,'Chrome',.047)
        else:
            turn(x1,6.7,.83,[(.45,-.22),(1.54,-.07),(1.76,.191),(1.56,.224),(.74,-.096)],'Steel',18,scale_y=1.61)
folded2(-2,0,0,11.63,18.,3.68,'Sateen')
jar(9,8,.02,4.2,20.,'Celadon','Walnut')
start('Planter')
vase(0,0,0,28.14,44.11,'Clay')
# R24 trees have roots at z=37 to 42. Raise the soil to meet the stem rather than moving the actors.
for i in range(9):
    angle=i*2.3999632
    rr=11.4+4*sin(angle)
    turn(cos(angle)*rr,sin(angle)*rr,40.2,[(2.,0),(2.11,.85),(1.34,1.59),(.56,1.62)],'Soil',10)
emit(base/'DecorSource','ObjectsInUse.blend')
pack('Decor','ObjectsInUse_LOD0')
