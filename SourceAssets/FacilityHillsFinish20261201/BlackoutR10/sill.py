"""One fitted walkable cover per live portal, with recessed seat and rolled edges."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths10 import *
redirect()
from meshkit import Kit
g=Kit()
# Continuous section, 16 mm crown clears the isolation ward's 12 mm tile.
profile=[(-13,-3),(13,-3),(13,-.10),(7,1.6),(-7,1.6),(-13,-.10)]
g.loft([[(x,y,z) for x,z in profile] for y in (148,-148)],'plate')
for y in (-135,-107,-59,-22,22,59,107,135):
    for x in (-4.5,4.5):
        g.turned((x,y,1.56),(0,0,1),[(0,.96),(.12,.87),(.19,.72)],'plate',8)
key='SM_B9_ExpansionSill'
kit=read(BATCH/'kit.json')
kit[key]=dict(slots=g.save(key,.055,1),solid=True)
# Freight trolley ramp. The underside follows the four original steps,
# leaving the outer stair margins and angled wall structure undisturbed.
g=Kit()
profile=[(-22.5,-2.8),(0,-.18),(30,-.18),(30,14.82),(60,14.82),(60,29.82),(90,29.82),
         (90,44.82),(120,44.82),(120,59.82),(138,59.82),(138,60.10),(120,61.15),(-22.5,-1.5)]
g.loft([[(x,y,z) for x,z in profile] for y in (144,-144)],'plate')
for s in (-1,1):
    for x in range(8,120,14):
        g.turned((x,136*s,-1.54+(x+22.5)*62.65/142.5),(-62.65/142.5,0,1),[(0,1.4),(.15,1.4),(.23,1.0)],'plate',8)
key='SM_B9_FreightRamp'
kit[key]=dict(slots=g.save(key,.04,1),solid=True)
write(BATCH/'kit.json',kit)
