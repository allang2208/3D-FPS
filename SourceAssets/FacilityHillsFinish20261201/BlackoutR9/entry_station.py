"""Entry air pressure station on the clear wall between portal ribs 2 and 3."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author_kit import *
lib.update(read(BATCH/'kit.json'))
g=Kit()
# Local +Y faces downstage. Local X matches the negative world Y of the corridor.
# 3.33..5.27 m wall segment. Leave the existing 2.25 m clamp and 1.125 m bumper clear.
g.box(0,1.5,0,148,4,85,'iron')
g.box(0,4.3,0,145,2,82,'accent')
g.box(0,5.5,0,141,1.6,78,'seal')
g.box(0,6.7,0,139,1.3,76,'steel')
for x in (-65,-22,22,65):
    for z in (-33,33):g.rod((x,7,z),(x,9,z),1.3,'trim',6)
for x in (-41,0):
    g.rod((x,7,6),(x,12,6),18,'iron',32)
    g.dial(x,18,6,16)
    g.box(x,8,-20,34,2,10,'iron')
    g.label(x,9.2,-20,'INTAKE' if x<0 else 'RETURN',6,'trim')
for z in (-24,-15,-6):
    g.box(44,8,z,29,2,6,'seal')
    for x in range(33,58,5):
        g.box(x,9.4,z,3,1.2,3,'signal' if x<42 and z==-24 else 'iron')
g.box(44,8,16,41,2,26,'iron')
g.label(44,9.2,21,'AIR',10,'trim')
g.label(44,9.2,11,'LOCK  01',6,'yellow')
for x in (-75,75):
    g.pipe([(x,0,-24),(x,16,-24),(x,16,24),(x,0,24)],1.6,'iron',10)
for x in (-55,-35,32,52):
    g.rod((x,1,-43),(x,1,-48),3.1,'trim',8)
    g.pipe([(x,1,-48),(x,1,-52),(x,-2,-52)],1.55,'seal')
save(g,'EntryAir',False,.115)
