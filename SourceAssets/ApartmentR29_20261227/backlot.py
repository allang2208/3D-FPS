"""A single distant shell at the bare plots behind the three corner buildings. No interiors or per-module lights."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
from district import block
from civic import land
rng=random.Random(872)
begin('RailYard',(-72.,-225.,land),'District')
# Low backing buildings behind the old shops. Respect the end of the SC09 streets at Y=-150.
for y,lo,hi,spacing,heights in [(-191.,-245.,159.,46.,[10.,16.,23.,15.]),(-262.,-357.,147.,65.,[27.,39.,48.,22.,64.,41.]),(-344.,-418.,76.,79.,[46.,78.,56.,90.])]:
    for i in range(int((hi-lo)/spacing)):
        x=lo+(i+.5)*spacing
        if y==-191. and -89.<x<-52.:continue
        depth=rng.uniform(21.,32.)
        w=spacing*rng.uniform(.57,.817)
        o=(x,y+rng.uniform(-3.21,3.12),land+.058)
        top=rng.choice(heights)
        block(o,0.,w,depth,top,rng.choice(['facade','oyster','blue','brick']),rng.choice([0,2,4]),False,'bronzelight')
        if y==-191.:
            box((o[0],o[1]+2.,land+top+.05),w*.408,depth*.298,1.83,'service',0.,'graphite')
            for j in (-1,1):
                box((o[0]+j*3.197,o[1]+2.,land+top+1.868),3.427,4.37,.682,'steel')
            box((o[0],o[1]+depth*.5+.205,land+4.14),w*.791,.463,.284,'bronzelight')
# The collector road joins the short existing side street, without crossing the corner building foundations.
box((-59.,-158.4,land-.13),356.,14.9,.219,'slate')
box((-59.,-158.4,land+.087),355.,10.74,.035,'asphalt')
box((-66.,-152.2,land-.079),6.,4.57,.34,'asphalt')
for i in range(22):
    x=-212.+i*14.
    roof(x,-158.4,land+.152,4.,.16,'line')
    if i%2:
        box((x,-151.91,land),.356,.356,6.7,'graphite')
        box((x,-152.77,land+6.564),.44,2.47,.28,'bronzelight')
export('Inland',65400.,False)
save_assembly('Inland','CornerBacking.blend')
