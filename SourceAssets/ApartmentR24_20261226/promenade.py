"""Silhouette detail for low coastal gardens, truss bearings and lightboxes. m in UE world space."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from city_forms import *
from random import Random
rng=Random(1247)
def crown(x,y,z,r,role):
    # Three irregular latitudes, tapered base and closed crown. No masking or cards.
    last=None
    phase=rng.random()
    for h,u in [(-.69,.32),(-.34,.91),(.28,.93),(.8,.37)]:
        row=[]
        for j in range(6):
            t=phase+j*pi/3.+h*.42
            a=rng.uniform(.82,1.15)*r
            row.append(cm((x+cos(t)*u*a,y+sin(t)*u*a,z+h*a)))
        if last:
            for j in range(6):face([last[j-1],last[j],row[j],row[j-1]],role,True)
        else:face(row[::-1],role)
        last=row
    face(last,role)
def tree(x,y,z,s):
    stick((x,y,z),(x+.24*s,y,z+6.4*s),.46*s,.48*s,'Frame')
    crown(x,y,z+7.2*s,3.34*s,'Arbor')
    crown(x-1.34*s,y-.59*s,z+5.77*s,2.47*s,'Arbor')
    crown(x+1.55*s,y-.68*s,z+6.12*s,2.22*s,'Arbor')
for i,(x,y,w,a) in enumerate([(1212,654,132,-.005),(986,665,156,-.079),(731,692,127,-.13),(508,726,108,-.169),(312,764,149,-.201),(163,795,132,-.225),(41,825,98,-.247),(-95,865,128,-.306),(-282,932,116,-.372),(-454,1006,145,-.412),(-660,1100,132,-.433)]):
    start('Park'+str(i//4))
    def p(u,v,z):return (x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z)
    for j in range(5):
        u=(j-2)*w*.185
        if min(abs(p(u,0,0)[0]-v) for v in (962.5,350.,-237.5))<61.:continue
        stick(p(u-7,-7.4,-104.62),p(u+7,-7.4,-104.62),5.6,1.55,'Frame')
        stick(p(u-7,-10.32,-104.73),p(u+7,-10.32,-104.73),.41,.56,'Quartz')
        tree(*p(u-2.1,-7.3,-104.1),rng.uniform(.92,1.45))
        v=u+5.8
        stick(p(v,-9.,-104),p(v,-9.,-97.43),.43,.44,'Frame')
        stick(p(v,-9.,-97.43),p(v,-11.,-97.43),.61,.51,'Quartz')
        if j%2==0:
            tree(*p(u+3.92,-7.31,-104.1),rng.uniform(.79,1.04))
    if i%2:
        # Upper planted gallery behind a lit parapet.
        stick(p(-w*.42,6,-78.06),p(w*.42,6,-78.06),6.7,1.2,'Frame')
        for j in range(4):tree(*p((j-1.5)*w*.23,6,-77.55),rng.uniform(.61,.88))
start('StationMark')
for i,(x,y) in enumerate([(962.5,581.25),(350.,681.25),(-237.5,831.25)]):
    for sign in [-1,1]:
        X=x+sign*52.2
        for t in range(1):
            Y=y-100+t*8
            slab((X,Y,-104.64),(7.6,6.4,1.28),'Frame')
            tree(X,Y,-104.1,.79+sign*.07+t*.13)
        Y=y-102
        slab((X,Y,-94.1),(5.55,3.41,22.1),'Frame')
        slab((X,Y-1.78,-94.1),(4.67,.19,21.3),'Beacon')
        for j in range(3):
            slab((X,Y-1.98,-87-j*2.),(4.7,.23,.77),'Quartz' if j<=i else 'Frame')
# Lift core signs and recessed glass screens use the actual stepped faces as attachment points.
start('SignalFins')
for x,y,z,h,w in [(591.,1089.,62,78,13),(803.1,983,88,76,13),(-443,1320,104,64,9)]:
    s=1 if x<0 else -1
    slab((x,y,z+h/2.),(3.35,w,h),'Frame')
    slab((x+s*1.8,y,z+h/2.),(.44,w-1.21,h-1.13),'Signal')
    for j in range(8):
        slab((x+s*2.21,y,z+(j+1)*h/9.),(.37,w-.83,.36),'Frame')
    for j in range(3):
        slab((x-4*s,y,z+(j+.5)*h/3.),(9.,w*.66,1.2),'Frame')
# Roof access stair enclosure and aerial arrays.
for x,y,z in [(634.,1100.,284.5),(898,1019,336),(-500,1347,332)]:
    for j in range(2):
        X=x+j*7.
        h=22+10*j
        tube(X,y,z-1,5.1,5.1,5.3,'Frame',1.)
        stick((X,y,z+3.),(X,y,z+h),.92,.88,'Frame')
        stick((X,y,z+h-.66),(X,y,z+h+1.37),1.28,1.18,'Vermilion')
        for a in [-1,1]:
            slab((X+a*1.15,y,z+h-7.-j),(1.21,1.1,6.52),'Champagne')
emit(base/'Garden','EmbankmentAndSignals.blend')
