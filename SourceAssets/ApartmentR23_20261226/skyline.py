from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from city_forms import *
# Retain the two original roof projector foundations, enclosing the lower floors in a setback envelope.
start('WestOffice')
cx,cy=862.5,1019
step(cx,cy,-106.25,121,109,39,'Honey','Gallery',7)
step(cx,cy,-67.25,104,98,250,'Azure','Glazing',6)
step(cx,cy,182.75,101,92,89,'Azure','Glazing',6)
step(894,1019,271.75,50,90,64.25,'Silver','Glazing',4)
for x in [877,912]:
    stick((x,973,278),(x,973,337),1.9,1.8,'Azure')
for z in (91.,156.,237.):
    slab((cx,968.4,z),(80,1.9,2.5),'Silver')
# Satellite wing has its own wide landing. The existing low tower to the south is clear of the connection.
step(635,1100,-106.25,117,105,44,'Honey','Gallery',7)
step(635,1100,-62.25,89,78,217,'Azure','Glazing')
step(635,1100,154.75,81,77,104,'Azure','Glazing')
step(635,1100,258.75,57,53,17,'Silver','Gallery')
for j in range(6):
    tube(635,1100,275.75+1.5*j,52.-j*2,47.-j*2,1.55,'Steelwork')
start('HighLink')
skywalk((836,1028,195),(658,1092,195),22.5)
# Stepped east podium. Silver blades wrap an illuminated elliptical atrium.
start('LanternBase')
for dx,y,width,depth,h in [(0,1333,175,114,57),(-1,1335,159,113,51),(-6,1337,145,111,42),(-13,1340,131,104,49),(-15,1342,119,99,46),(-17,1345,110,94,51),(-20,1346,105,91,56),(-22,1347,96,88,52)]:
    if dx==0:z=-106.25
    step(-480+dx,y,z,width,depth,h,'Honey','Gallery' if z<-45 else 'Dusk',9)
    z+=h
start('LanternCrown')
lantern(-502,1347,z,47,42)
for x in (-478,-474):
    stick((x,1274,-72),(x,1274,z+28),1.4,2.2,'Vermilion' if x==-478 else 'Steelwork')
for h in range(-66,310,17):
    stick((-476,1274,h),(-476,1309,h),1.7,1.54)
# Build three arrival halls with deep lintels, cut transoms and repeating pier profiles on their existing footprints.
for index,(cx,cy) in enumerate([(962.5,581.25),(350,681.25),(-237.5,831.25)]):
    start('Concourse'+str(index))
    x=cx;y=cy-91
    slab((x,y,-106.05),(47,63,2.5),'Steelwork')
    slab((x,y+4,-96.2),(39,49,16.6),'Gallery')
    slab((x,y,-86.65),(49,64,3.4),'Steelwork')
    slab((x,y,-87.55),(50,65,1.16),'Honey')
    for j in range(7):
        for s in (-1,1):
            slab((x+s*22.2,y-28+j*9,-96.5),(1.55,1.65,18.2),'Steelwork')
            slab((x+s*23.1,y-28+j*9,-96.9),(.37,1.09,15.7),'Silver')
            stick((x+s*22,y-28+j*9,-94.0),(x+s*23.9,y-24+j*9,-87.5),1.)
    for j in range(5):slab((x-18+j*9,y-25,-96.4),(1.18,3.8,17.8),'Steelwork')
    for j in range(9):
        slab((x,y-33.4-j*.48,-104.6-.19*j),(36,.54,.22),'Steelwork')
    for dx in [-20,20]:
        slab((x+dx,y+39,-103.25),(1.56,17.5,.8),'Honey')
    # Two-sided dock-edge status lines, integrated into the actual AP18 deck at z=-107.63.
    for dy in [-165.55,-109.7]:slab((x,y+91+dy,-107.39),(63,.53,.49),'Honey')
    for dx in (-32.8,32.8):
        for dy in (-156,-121):slab((x+dx,y+91+dy,-107.42),(.52,17.8,.42),'Azure')
# Porticos on the actual AP15 bank datum, with an open lane on the landward side.
shore=[(-3600,1850),(-2600,1430),(-1800,1160),(-900,1090),(0,1230),(650,1490),(1120,1900)]
for j in [2,3,4]:
    start('Promenade'+str(j))
    a=Vector((1.25*(10-shore[j][0]),1.25*(shore[j][1]-615)))
    b=Vector((1.25*(10-shore[j+1][0]),1.25*(shore[j+1][1]-615)))
    d=b-a;span=d.length;t=d.normalized();across=Vector((t.y,-t.x))
    def p(u,v,h):return (*(a+t*u+across*v),h)
    for k in range(int(span/87)):
        u=22+k*87
        if min(abs(p(u,0,0)[0]-port)for port in [962.5,350,-237.5])<75:continue
        stick(p(u,6,-105.61),p(u+62,6,-105.61),12.8,1.4)
        stick(p(u,7,-95.8),p(u+62,7,-95.8),13.6,1.7)
        stick(p(u,.16,-96.18),p(u+62,.16,-96.18),.68,.61,'Honey')
        stick(p(u,11,-100.7),p(u+62,11,-100.7),1.15,8.62,'Gallery')
        for k2 in range(7):
            pos=u+k2*10.22
            stick(p(pos,1.06,-105.67),p(pos,1.06,-95.33),1.02,1.5)
            stick(p(pos,.37,-104.6),p(pos,.37,-97.15),.42,.5,'Honey')
            stick(p(pos,1.,-99.75),p(pos+1.7,1.,-96.24),.73,.88)
    stick(p(0,-.5,-106.93),p(span,-.5,-106.93),.85,.67,'Silver')
emit(base/'Skyline','HarborWestAndLantern.blend')
