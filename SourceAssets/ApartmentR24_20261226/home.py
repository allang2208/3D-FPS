"""Fixed household objects. UE world centimetres measured at the furniture contacts, no movement of interactive actors."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from home_forms import *
final='--fitted' in sys.argv
def reading(x,y,z,h,D):
    ratio=h/172.
    turn(x,y,z,[(D*.645,0),(D*.67,ratio*2),(D*.648,ratio*3.65),(.28*D,4*ratio),(.09*D,6.7*ratio)],'Black',24)
    cylinder(x,y,z+3.9*ratio,1.43*ratio,h*.91,'Bronze')
    cylinder(x,y,z+h*.82,3.*ratio,h*.071,'Black')
    turn(x,y,z+h*.74,[(D,0),(D*.736,h*.249),(D*.69,h*.25),(D*.622,h*.221),(D*.957,.13)],'RiceShade',48,flutes=.022)
    for radius,H in [(D,0),(.749*D,.245*h)]:
        cylinder(x,y,z+h*.74+H,radius+.06,1.13*ratio,'Bronze',30)
    cylinder(x,y,z+h*.735,D*.89,1.41*ratio,'RiceShade',24)
    cylinder(x,y,z+h*.987,D*.44,1.66*ratio,'Black',18)
    beam((x+D*.55,y,z+h*.75),(x+D*.55,y,z+h*.682),.33*ratio,.33*ratio,'Bronze',0)
    cylinder(x+D*.55,y,z+h*.662,.93*ratio,h*.022,'Black',8)
def cabinet(x,y,z):
    stone(x,y,z,28,34,1.4,5.,'Smoked',4)
    scent(x+4,y-6,z+1.4)
    cylinder(x-5,y+6,z+1.4,5.42,8.2,'Clay')
    cylinder(x-5,y+6,z+9.6,5.45,1.5,'Bronze')
def folded(x,y,z,w,d,h,m):
    stone(x,y,z,w,d,h,3,m,5,h*.29)
    for i in (-1,1):box((x+i*w*.412,y,z+h),(1.1,d-h*.54,.12),'Paper',.032)
def rolled(x,y,z,r,h):
    turn(x,y,z,[(.83*r,0),(r,.16*r),(r,h-r*.25),(.93*r,h),(.72*r,h),(.64*r,h-1)],'Sateen',18)
    turn(x,y,z+h-.91,[(r*.57,0),(r*.57,1.12),(.38*r,1.38),(.34*r,.03)],'Sateen',15)
    cylinder(x,y,z+h*.35,r*1.015,3.4,'Tan')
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
cylinder(1367,-455.,51.64,5.66,7.,'Celadon',22)
cylinder(1367,-455.,58.64,5.1,.38,'Paper')
beam((1367,-455.,59.02),(1367,-455.,59.56),.28,.28,'Black',0)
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
start('EntryTray')
cabinet(2071,-1817.,100.02)
herb(2072,-1680.,100.04,13.1 if final else 45.,37. if final else 14.1)
stone(2071.,-1741.,100.01,31,45,2.8,5.7,'Smoked',5,.97)
stone(2071.,-1741.,102.81,28,42,.14,5.7,'Black',5,.03)
ring((2068.,-1753.,103.23),(0,0,1),3.12,3.12,.54,'Bronze',16)
for s in (-1,1):
    beam((2068+s*1.61,-1750.1,103.16),(2068+s*3.93,-1744,103.16),1.54,.47,'Bronze',.18)
    box((2068+s*2.55,-1744.48,103.16),(2.76,1.67,.42),'Bronze')
stone(2072.,-1732.,102.98,11,8,1.8,1.4,'Tan',4,.53)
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
    turn(917,-1524,137.09+k*2.25,[(5.,0),(6.,.5),(10.5,5.29),(9.91,5.29),(4.9,1.)],'Celadon',16)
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
for i,(x,y,z) in enumerate([(0,0,4),(7,1,5),(-7,-.5,5),(2,7,5),(-5,6,6),(4,-6,5),(-3,-7,5),(-1,1,11)]):
    turn(1184+x,-1544+y,78.3+z-2,[(1.,0),(2.96,.94),(3.61,3.4),(3.12,5.86),(1.48,6.86),(.48,6.55)],'Ochre' if i%4 else 'Jade',11)
    beam((1184+x,-1544+y,82.91+z),(1184+x+.41,-1544+y,83.9+z),.22,.24,'Smoked',0)
flask(1328.,-1528.,78.29,5.95,26.,'Celadon','Bronze')
# Entrance bench top, laundry shelf and washstand.
start('Laundry')
for y,m,h in [(-1432,'Celadon',28),(-1412,'Clay',22),(-1396,'Indigo',22)]:flask(66,y,172,6.6,h,m)
for j in range(3):folded(66,-1355,172+j*5.58,31,46,5.56,'Baltic' if j==1 else 'Sateen')
start('Vanity')
box((558,-1979,134),(43.,34.,2.7),'Nero',.41)
box((539,-1979,128),(5,29,11.3),'Bronze',.62)
rolled(558,-1985,135.37,7.1,15)
rolled(562,-1970,135.37,5.1,15)
flask(578,-1868,84.53,2.9,12,'Clay','Bronze')
# Bottle with two grip rings and rolled foam on the gym equipment storage side, away from the bench.
start('Exercise')
stone(-230,-2237,5.54,132,49,7.8,6,'Black',5,1.25)
for j in range(3):
    x=-273+23*j
    cylinder(x,-2240,13.36,10,62.-j*5,'Baltic' if j==1 else 'Heather')
    for h in [21.,55.]:cylinder(x,-2240,h,10.21,3.4,'Black')
    ring((x,-2240,75.33-j*5),(0,0,1),7.56,7.56,.77,'Seam',15)
flask(-198,-2235,13.38,5.8,31,'Indigo','Bronze')
for i in range(2):folded(-194,-2251,13.38+5*i,32,15,5,'Sateen')
start('Triptych')
for i in [-1,0,1]:
    y=-1588+i*77
    box((1615.8,y,190.),(6.6,72.8,132.8),'Smoked',.82)
    box((1611.88,y,190.),(1.4,70.3,130.4),'Paper',.28)
    for s in [-1,1]:
        box((1611.7,y+s*35.82,190.),(3.63,1.02,131.34),'Bronze',.21)
        box((1611.7,y,190.+s*65.53),(3.64,72.5,1.1),'Bronze',.22)
    q=[(1611.09,y-31,131),(1611.09,y-31,249),(1611.09,y+31,249),(1611.09,y+31,131)]
    face(q,'Estuary',False,[((a+1700)/224.,(b-131.)/118.) for _,a,b in q])
box((1612.2,-1588.,268.),(10.8,226.,2.65),'Black',.23)
box((1606.3,-1588.,267.73),(.99,217.,.95),'RiceShade',.11)
if not final:
    emit(base/'Household','QuietEvening.blend')
else:
    # Only re-export the pieces that changed. The launch directory retains the first revision.
    keys=['Cooking','EntryTray','Studio','KitchenShelf']
    for key in list(groups):
        if key not in keys:del groups[key]
    start('KitchenShelf')
    for j in range(2):
        y=-1663.+j*12.
        cylinder(918,y,137.09,4.24,10.2,'Celadon')
        cylinder(918,y,147.29,4.43,.94,'Smoked')
    # Brushed-metal rack for rain umbrellas beside the entry, within the storage niche.
    start('EntryTray')
    turn(2079.,-1899.,1.8,[(12.6,0),(13.6,2.62),(12.6,5.64),(13.1,49.),(12.1,49.),(11.2,4.8)],'Black',24)
    for z in [5.6,47.7]:cylinder(2079,-1899,z,13.52,2.28,'Bronze',22)
    for x,y,h,m in [(2075.,-1903.,88.,'Indigo'),(2083.,-1895.,76.,'Tan')]:
        turn(x,y,27.,[(3.1,0),(4.64,h-50),(6.1,h-44),(4.39,h-41)],m,24,flutes=.096)
        cylinder(x,y,h-14.,1.,14.,'Black')
        for j in range(9):
            a=j*pi/9;b=(j+1)*pi/9
            beam((x,y+4.4-4.4*cos(a),h+4.4*sin(a)),(x,y+4.4-4.4*cos(b),h+4.4*sin(b)),2.19,2.19,'Smoked',.54)
        cylinder(x,y+8.8,h-4.,1.12,4.31,'Smoked',10)
    emit(base/'Fitted','QuietEvening_Fitted.blend')
