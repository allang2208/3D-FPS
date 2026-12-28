"""Distinct support equipment for secondary bays. Hard-surface wayfinding and emergency pulls."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author_kit import *
lib.update(read(BATCH/'kit.json'))
def station(zone):
    g=unit(2)
    if zone=='medical':
        for x in (-102,0,102):
            g.pipe([(x,-46,30),(x,-46,174),(x,42,174),(x,42,30)],3,'trim')
        for z in (40,89,138):
            g.box(0,-2,z,251,86,5,'steel')
            for x in (-76,0,76):
                g.box(x,0,z+18,68,68,30,'accent')
                g.box(x,0,z+34,70,70,3,'trim')
                for a in (-26,26):g.box(x+a,35,z+28,5,4,15,'iron')
                g.pipe([(x-13,35,z+18),(x-13,42,z+18),(x+13,42,z+18),(x+13,35,z+18)],1.2,'trim')
    if zone=='freight':
        for x in [-123,123]:
            g.box(x,0,124,13,98,188,'accent')
            for i in range(8):g.box(x,49,50+i*21,7,2,13,'yellow')
        for y in [-46,42]:g.box(0,y,206,238,11,23,'steel')
        g.box(0,-5,197,108,89,8,'iron')
        for x in [-39,39]:
            g.turned((x,0,192),(0,0,-1),[(0,17),(10,17),(10,13),(64,13),(69,17),(78,17)],'accent',24)
            g.rod((x,0,125),(x,0,80),6,'trim',20)
            g.rod((x,0,97),(x,0,77),9,'steel',20)
        g.box(0,0,75,188,82,14,'iron')
        for j in range(7):g.box(-84+28*j,42,75,11,2,10,'yellow')
        g.box(0,-3,36,204,86,12,'trim')
    if zone=='treatment':
        for x in (-87,0,87):
            g.turned((x,-3,30),(0,0,1),[(0,40),(4,40),(6,37),(101,37),(104,40),(108,40),(109,32),(111,3)],'steel',32)
            for z in (58,108):g.rod((x,-3,z),(x,-3,z+5),39,'yellow',32)
            g.box(x,34,84,36,2,31,'iron');g.label(x,35.2,84,'ASH',11)
            g.rod((x+14,0,138),(x+14,0,148),8,'iron',8)
        g.pipe([(-124,-48,30),(-124,-48,205),(124,-48,205),(124,-48,30)],5,'accent')
        for x in (-87,0,87):g.pipe([(x,-48,199),(x,0,199),(x,0,158)],14,'iron',20)
    if zone=='staff_living':
        for x in (-68,68):
            vessel(g,x,49,172,'trim')
            g.dial(x,51,141,11)
            g.pipe([(x,-3,211),(x,-3,239),(x-52,-3,239),(x-52,-3,58),(x-52,43,58)],4,'accent',18)
            valve(g,x-52,46,58)
            g.box(x,45,100,56,3,18,'iron');g.label(x,47,100,'HW  60',11)
    if zone=='ecology':
        for x in (-122,122):
            for y in (-40,40):g.box(x,y,126,7,7,200,'steel')
        for h in [42,102,162,222]:
            g.box(0,0,h,261,89,6,'iron')
            if h>42:
                for y in (-20,20):g.rod((-105,y,h-6),(105,y,h-6),3,'cool',10)
            if h==222:break
            for x in (-75,0,75):
                g.box(x,0,h+10,68,76,13,'accent')
                for i in range(-2,3):
                    for j in range(-2,3):
                        g.turned((x+i*12,j*13,h+16),(0,0,1),[(0,4),(7,5.4),(9,5.4),(9,4),(7,4),(1,3)],'seal',10,True)
        g.pipe([(-108,-40,32),(-108,-40,248),(108,-40,248),(108,-40,32)],4,'trim')
    if zone=='power':
        g.box(0,-43,138,245,13,216,'iron')
        for z in [62,131,200]:
            for x in (-95,0,95):
                g.turned((x,-40,z),(0,1,0),[(0,19),(12,17)]+[(16+i*5,21 if i%2==0 else 11) for i in range(11)]+[(70,9)],'trim',22)
                g.flange(x,30,z,20)
                g.rod((x,31,z),(x,50,z),8,'iron',8)
            g.box(0,47,z,238,7,21,'accent')
            for x in (-95,0,95):g.rod((x,49,z),(x,57,z),6,'yellow',6)
        for y in (-41,38):g.box(0,y,243,258,12,9,'steel')
    save(g,ZONES[zone][0]+'_Plant2',True,.125,2)
def station_id(zone,k):
    code=ZONES[zone][0]
    g=Kit()
    # Left-wall interlock: stamped enclosure, conduit, lamp lens, twist pull, stencil.
    g.box(0,0,0,74,4,112,'iron')
    g.box(0,2,0,70,2,108,'accent')
    g.box(0,4,6,62,2,82,'seal')
    g.box(0,5.3,6,61,1.4,81,'steel')
    for x in (-27,27):
        for z in (-30,42):g.rod((x,6,z),(x,7,z),1.25,'iron',6)
    g.box(0,6.4,25,44,1,30,'iron')
    g.label(0,7.0,33,code,10,'trim')
    g.label(0,7.0,18,'0'+str(k+1),16,'yellow')
    for x in (-16,16):
        g.rod((x,6,-9),(x,10,-9),10,'iron',24)
        g.turned((x,10,-9),(0,1,0),[(0,8),(2,8),(4,6),(5,2)],'signal' if x==16 and k==2 else 'red' if x<0 else 'cool',24)
    for z in (-49,-45,-41):g.box(0,4,z,46,2,2,'seal')
    for x in (-21,21):
        g.rod((x,0,-56),(x,0,-69),3.1,'trim',8)
        g.pipe([(x,0,-69),(x,0,-106),(x,-4,-111)],2.4,'iron')
    save(g,code+'_Access'+str(k+1),False,.11)
for zone in ZONES:
    station(zone)
    for k in range(3):station_id(zone,k)
