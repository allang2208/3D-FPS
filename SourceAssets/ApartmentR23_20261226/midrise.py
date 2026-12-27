"""Set-back harbor galleries & transfer-level bands. Clear the service road and retain the water channel."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from city_forms import *
# Infill on the wide second row between existing B-blocks. Middle of the skyline stays below both beacons.
for g,specs in [('HarborWest',[(1456,1056,114,207),(1264,1154,75,269),(1000,1171,92,207),(781,1218,106,236),(562,963,63,174)]),
                ('HarborCentre',[(321,1243,119,221),(232,1022,61,146),(82,1288,78,271),(-72,1151,68,217),(-331,1436,72,258)]),
                ('HarborEast',[(-705,1487,86,354),(-840,1501,114,289),(-1017,1797,89,186)])]:
    start(g)
    for j,(x,y,w,h) in enumerate(specs):
        if (x,y)==(562,963):x=527
        step(x,y,-106.25,w,w*.74,41,'Honey','Gallery',6)
        step(x,y,-65.25,w*.83,w*.62,h-77.,'Silver' if j%2 else 'Azure','Haze',5)
        step(x,y,h-142.25,w*.65,w*.55,35.96,'Honey','Haze',6)
        tube(x,y,h-106.3,w*.44,w*.34,5,'Steelwork',4.)
# Cut-stone bay frames over glass lobbies with high transom strips, pilasters, street-level canopies.
for j,(x,y,span) in enumerate([(1212,640,132),(986,658,156),(731,708,127),(508,735,108),(312,777,149),(163,797,132),
                              (41,826,98),(-95,865,128),(-282,919,116),(-454,993,145),(-660,1080,132)]):
    start('Portico'+str(j//4))
    y=[654,665,692,726,764,795,825,865,932,1006,1100][j]
    angle=[-.005,-.079,-.13,-.169,-.201,-.225,-.247,-.306,-.372,-.412,-.433][j]
    def p(u,v,z):return (x+u*cos(angle)-v*sin(angle),y+v*cos(angle)+u*sin(angle),z)
    for z,h,d,v,m in [(-104.92,3.2,18,5,'Steelwork'),(-95.8,15.8,13,6,'Gallery'),(-87.3,2.16,20,6,'Steelwork'),(-88.34,.69,20.5,6,'Honey'),(-83.,7,11,6,'Dusk'),(-79.27,1.65,14,6,'Steelwork'),(-79.22,.53,14.64,6,'Silver')]:
        stick(p(-span*.5,v,z),p(span*.5,v,z),d,h,m)
    n=max(6,int(span/12))
    for i in range(n+1):
        u=span*(i/n-.5)
        stick(p(u,-2.7,-105.5),p(u,-2.7,-86.7),1.47,1.97)
        stick(p(u,-3.72,-102.9),p(u,-3.72,-90.5),.46,.4,'Honey')
        if i<n:
            half=span/n/2
            for l in range(8):
                def arch(n):
                    a=pi*n/8
                    return p(u+half-half*cos(a),-2.7,-94.75+half*.89*sin(a))
                stick(arch(l),arch(l+1),1.2,.87)
# Tall narrow channels under each structural bridge chord.
start('LinkTrims')
a=Vector((836.,1028.));b=Vector((658.,1092.));d=(b-a).normalized();side=Vector((-d.y,d.x))
for sign in [-1,1]:
    for z in [194,219]:
        off=side*11.85*sign
        stick((*(a+off),z),(*(b+off),z),1.74,1.17,'Azure' if z>200 else 'Honey')
    for dx,dy,upper,width in [(862.5,1019,270,104),(635,1100,257,81)]:
        for dz in [44,129,189,upper-5]:
            if sign==1:tube(dx,dy,dz,width+4,102 if dx>800 else 81,1.72,'Azure',7)
# Bright perforated, warm reveals below the crown, with four stepped fins on its street face.
start('CrownReveal')
for i,(xx,yy,w,d,z) in enumerate([(-480,1333,175,114,-49),(-481,1335,159,113,2),(-486,1337,145,111,44),(-493,1340,131,104,93),(-495,1342,119,99,139),(-497,1345,110,94,190),(-500,1346,105,91,246),(-502,1347,96,88,298)]):
    tube(xx,yy,z-7.7,w+1.82,d+1.82,2.6,'Honey',9)
    for side in (-1,1):
        x=xx+side*(w/2-6)
        stick((x,yy-d/2-1.4,z-13),(x,yy-d/2-1.4,z),.85,.85,'Silver')
for n in range(51):
    a=pi*2*n/51
    tx=-502+47.1*cos(a);ty=1347+42.2*sin(a)
    top=352.75+16*cos(a-.25)+7*sin(2*a-.25)
    if n<31 or n>41:stick((tx,ty,299),(tx,ty,top),.96,.95,'Honey' if n%3==0 else 'Silver')
emit(base/'Midrise','PorticoAndSpandrels.blend')
