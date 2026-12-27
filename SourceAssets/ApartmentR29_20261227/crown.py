"""A single distant shell at the bare plots behind the three corner buildings. No interiors or per-module lights."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
from district import block
from civic import land
rng=random.Random(872)
begin('RailYard',(-72.,-225.,land),'District')
def crest(x,y,w,d,z,style,finish):
    # Narrow parapet returns with a set-back plant deck. No coplanar window covers.
    for side in [-1,1]:
        box((x+side*(w*.5-.37),y,z-.14),.714,d,.991,'steel',0,'graphite')
        box((x,y+side*d*.482,z+.036),w,.382,.589,'nickel',0,'steel')
    if style%3==0:
        box((x,y,z-.16),.62*w,.75*d,4.8,'service',0,'graphite')
        box((x,y+(.375*d),z+3.684),.55*w,.581,.481,'bronzelight')
        for ix in (-1,1):cylinder((x+.17*w*ix,y,z+4.726),2.44,1.634,'slate',9,'steel')
    elif style%3==1:
        box((x-.117*w,y,z-.171),.72*w,.693*d,2.493,'roof',0,'slate')
        for j in range(3):
            box((x+(j-1.56)*.21*w,y,z+2.371),.132*w,.577*d,1.341,'steel',0,'graphite')
        box((x+w*.322,y,z),2.0,.755*d,7.1,'steel',0,'graphite')
        box((x+w*.322,y+.383*d,z+3.117),.408,.28,3.818,'cyan')
    else:
        box((x+w*.148,y,z),w*.393,d*.591,2.947,'steel',0,'service')
        box((x-.244*w,y,z),w*.194,d*.61,7.09,'graphite',0,'slate')
        cylinder((x-.244*w,y,z+7.089),.337,10.867,'steel',6,'ember',.196)
        cylinder((x-.244*w,y,z+17.877),.283,.533,'ember',6)
# Low backing buildings behind the old shops. Respect the end of the SC09 streets at Y=-150.
for y,lo,hi,spacing,heights in [(-191.,-245.,159.,46.,[10.,16.,23.,15.]),(-262.,-357.,147.,65.,[27.,39.,48.,22.,64.,41.]),(-344.,-418.,76.,79.,[46.,78.,56.,90.])]:
    for i in range(int((hi-lo)/spacing)):
        x=lo+(i+.5)*spacing
        if y==-191. and -89.<x<-52.:continue
        depth=rng.uniform(21.,32.)
        w=spacing*rng.uniform(.57,.817)
        o=(x,y+rng.uniform(-3.21,3.12),land+.058)
        top=rng.choice(heights)
        finish=rng.choice(['facade','oyster','blue','brick'])
        st=rng.choice([0,2,4])
        if y==-191.:
            block(o,0.,w,depth,top,finish,st,False,'bronzelight')
        else:
            if y==-344.: top=[47,72,61,97,48,68][i]
            else: top=[42,28,54,32,39,32,58][i]
            height=top*.574
            block(o,0.,w,depth,height,finish,1 if i%3==1 else 3,False,'bronzelight')
            a=(1. if i%2 else -1.)
            nx=x+a*w*.133;ny=o[1]
            nw=w*(.69 if i%2 else .605);nd=depth*.791
            mid=land+height+.016
            box((nx,ny,mid-.218),nw,nd,top-height+.26,'roof',0.,finish if i%2 else 'facade')
            for side in [-1,1]:
                box((nx+side*(nw*.5-.707),ny+.50*nd,mid),.821,.581,top-height+.461,'steel',0,'graphite')
            box((nx,ny+nd*.5,mid+top-height-2.153),nw,.64,.464,'seaglass' if i%2 else 'bronzelight')
            if i%2:
                for j in range(2):
                    box((nx+a*(nw*.5+.12),ny+(j-.5)*nd*.439,mid+.14),.697,1.44,top-height+1.748,'graphite',0,'steel')
            crest(nx,ny,nw,nd,land+top,i,finish)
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
# Lower connecting row breaks up the empty terrain at the far street terminus.
for j in range(9):
    a=(-331.+j*54.,-419.+19.*sin(j*4.71),land)
    block(a,j*.036,41.4,37.1,22.+11.*cos(j*3.73),'blue' if j%2 else 'ivory',2,False,'seaglass')
export('Crown',65400.,False)
save_assembly('Crown','InlandRooflines.blend')
