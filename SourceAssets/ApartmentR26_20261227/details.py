"""Rolling seams, welded shoe frames, ribbed strap keepers, bearing contacts and pedal tread."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from second_fit import *
X=(1,0,0);Y=(0,1,0);Z=(0,0,1)
def skip(k,mat,v):
    if k=='BenchWorks' and mat in ['Trim','Seam','Saddle'] and v.z>41:return True
    if k=='Exercise' and v.y<-2234 and -216.<v.x<-181 and v.z>13.35 and mat in ['Terry','Indigo']:return True
    if k=='Flywheel' and mat=='Seam':return True
    return False
def adjust(k,tag,v):
    a,b,c=v
    if k=='Exercise' and tag in ['GraphiteGrip','Foam'] and a<-218:
        # Deflection from the two mat compression bands.
        core=min([-273,-250,-227],key=lambda d:abs(d-a))
        f=1.-.028*(exp(-((c-24.8)/3.6)**2)+exp(-((c-63.98+5*(core+273)/23)/3.6)**2))
        return (core+(a-core)*f,-2240+(b+2240)*f,c)
    return v
for group,names in [('Brackets',['Selector','BenchWorks']),('Club',['Flywheel','Exercise']),('GymRevision',['Stride','Weights'])]:
    bring(group,names,skip,adjust)
start('BenchWorks')
quilt(0,-25.,55.5,43.,79.64,.95,'Seat',rise=1.29)
quilt(0,38.,52.5,40.,41.5,3.98,'Seat',rise=1.28)
# Rib tape near the upholstery splits; contact patches correspond to the twin feet of the backrest.
for x in [-14.,14.]:
    pin((x,15.14,45.5),(x,16.92,45.5),.75,'NickelWorn')
    for y in [-21.,44.]:
        box((x,y,43.83),(2.41,12.1,.94),'Harness',.28)
start('Flywheel')
quilt(0.,40.,42.,36.,29.,.16,'Leather',3.5,1.39)
for s in [-1,1]:
    # Foot strap clearance remains above the original plates. The shorter loose end bows away from its keeper.
    center=22*s
    for j in range(12):
        def tab(t,h):
            return (center+s*(-5.+t*12.1),-18.+h,33.5+.94*sin(t*pi)+.29*cos(t*pi*1.7))
        t=j/12.;q=(j+1)/12.
        for dz in [-1,1]:
            path=[tab(t,-1.63),tab(q,-1.63),tab(q,1.63),tab(t,1.63)]
            pts=[(x,y,z+dz*.13) for x,y,z in path]
            face(pts if s==dz else pts[::-1],'Harness',True)
        for edge in [-1.61,1.61]:
            beam(tab(t,edge),tab(q,edge),.22,.27,'Indigo',.035)
    for j in [-1,1]:
        box((center+s*2.14,-18.+j*2.13,34.41),(3.8,.45,.57),'NickelWorn',.145)
    box((center+3.97*s,-18,34.4),(.58,4.57,.56),'Titanium',.16)
    # Creases and an embossed tongue at the heel.
    for a in [-1.,1.]:
        pin((center+a*5.12,-4.81,26.02),(center+a*5.12,-4.81,26.61),.48,'Steel',8)
    spindle((20.28*s,-67.,45.),(s,0.,0.),[(2.21,1.72),(2.59,1.62),(2.94,1.39),(3.04,.87)],'NickelWorn',16)
    for j in range(6):
        angle=pi*j/3.
        hexhead((s*20.83,-67+4.03*cos(angle),45+4.03*sin(angle)),(s,0,0),.46)
start('Selector')
# Friction rings are biased slightly around the frequently selected centre of the stack.
for j in [2,4,6,7,8,9,11]:
    z=15.+j*4.5
    loop((0.,-13.15,z),Y,1.083,.084,'NickelWorn',19,4)
for s in [-1,1]:
    for z in [16.,83.6,89.6,115.5,171.1]:
        loop((18.*s,-28.,z),Z,1.246,.073,'NickelWorn',16,4)
    for i in range(6):
        xx=s*54.-7.65+3.1*i
        loop((xx,35.,130.),X,1.979,.057,'GraphiteGrip',16,4)
    # Spring gate, swivel bolt and the cable end bushing instead of a surface-only joint.
    pin((s*54.-2.6,34.,142.8),(s*54.+2.6,34.,142.8),.48,'Chrome')
    pin((s*54.,33.62,147.2),(s*54.,30.81,153.12),.88,'Knurl',16)
start('Weights')
# Machined collar and indexing marks are real geometry only at the nearest LOD.
for k,z in enumerate([32.,66.]):
    for j in range(3):
        x=(j-1)*33.;R=6.34+j*.41+k*.54
        h=z+1.9+R
        for side in (-1,1):
            loop((x,side*5.64,h),Y,1.437,.081,'NickelWorn',18,4)
        for i in range(7):
            t=pi*(.23+.089*i)
            def tip(d):return (x+d*R*cos(t),16.136,h+d*R*sin(t))
            beam(tip(.673),tip(.713),.081,.092,'NickelWorn',0)
start('Stride')
for s in (-1,1):
    x=41.4*s
    for y in [-39.1,-28.32,-17.32,-7.1]:
        loop((x,y,112.58),Y,3.32,.104,'Black',24,5)
    for i in range(5):
        # Ribbed grips, with their upper thumb landing left smooth.
        y=-34.7+i*.84
        loop((x,y,112.56),Y,3.363,.122,'Sole',20,5)
    for j in range(3):
        box((x,76.+j*2.09,30.52),(7.7,.673,.151),'NickelWorn',.042)
    for z in [117.,121.]:hexhead((s*35.89,-50.,z),(s,0,0),.66)
start('Exercise')
for i in range(3):
    terry(-199.+.64*sin(i+.36),-2246.+.76*cos(3.1*i),13.35+i*4.81,30.63-i*.71,21.8,4.86,'Terry' if i!=1 else 'Sateen',i*1.78)
# Shoulder knurl, graduation strip, and reinforced carrying tab.
for n in range(6):box((-176.2,-2223.41,18.1+n*1.92),(1.78 if n%2 else 3.1,.105,.147),'Bone',0)
loop((-176.-2.3,-2232.7,37.2),Y,2.61,.44,'Onyx',17,6,3.9)
# Broken highlights cut across the swept bands at the metal-to-metal interfaces. Arc endpoints taper.
rng=Random(83)
def polish(x,y,z,rad,a,L,W,axis='Y',mat='NickelWorn'):
    n=max(4,int(abs(L)*rad*1.3))
    def pt(t,edge):
        b=a+t*L;r=rad+edge*W*max(.064,sin(pi*t)**.56)+.021*sin(t*8.7)
        if axis=='Y':return (x+r*cos(b),y,z+r*sin(b))
        if axis=='X':return (x,y+r*cos(b),z+r*sin(b))
        return (x+r*cos(b),y+r*sin(b),z)
    for i in range(n):
        t=i/n;b=(i+1)/n
        q=[pt(t,-1),pt(t,1),pt(b,1),pt(b,-1)]
        face(q[::-1] if axis=='Y' else q,mat,False)
start('Weights')
for j in range(3):
    for k,z in enumerate([32.,66.]):
        x=(j-1)*33.;R=6.34+j*.41+k*.54;h=z+1.9+R
        for n in range(6):
            a=rng.uniform(0,6.283)
            polish(x,16.171,h,R*.572+rng.random()*.177,a,rng.uniform(.29,.96),.034+rng.random()*.041)
        for s in [-1,1]:
            # Chipped edge on the upper lips where the dumbbells land.
            for i in range(5):
                at=x+rng.uniform(-9.5,7.5)
                beam((at,16.521,z-1.33),(at+.49+rng.random()*2.23,16.521,z-1.22),.074,.06,'NickelWorn',0)
start('Selector')
for j in range(15):
    h=15.+j*4.5
    for n in range(3):
        polish(0.,-13.05,h,.976+n*.126,.31+j*1.6+n*.631,.677+.17*j*.21,.043,'Y','Steel')
    for i in range(2 if 4<=j<=10 else 1):
        x=rng.uniform(-14.,-4.)
        beam((x,-13.35,h+1.18),(x+1.98,-13.35,h+1.32),.062,.074,'NickelWorn',0)
start('Flywheel')
for s in [-1,1]:
    # Pressed tabs on the outer rim. The rotor behind them is still the active equipment.
    for j in range(18):
        a=j*pi/9.
        c=cos(a);si=sin(a)
        beam((s*20.98,-67+21.7*c,45+21.7*si),(s*20.98,-67+22.5*c,45+22.5*si),.46,.41,'NickelWorn',.06)
    for j in range(12):
        a=rng.uniform(0,6.28)
        polish(s*21.04,-67,45.,21.9+rng.random()*.35,a,.15+rng.random()*.4,.051,'X','NickelWorn')
start('Stride')
for s in [-1,1]:
    for j in range(9):
        a=.41+j*.26
        b=s*41.4+3.58*cos(a);z=112.6+3.58*sin(a)
        y=-26.2+rng.random()*4.11
        beam((b,y,z),(b+.07,y+rng.uniform(.56,1.8),z+.065),.042,.052,'Chrome',0)
    for j in range(5):
        a=rng.uniform(-1.45,1.42)
        polish(s*41.4,-5.17,112.65,1.95+j*.117,a,.34+rng.random()*.63,.051)
    # Inset diamond hatch on side steps, avoiding the moving belt.
    for j in range(28):
        y=-76+5.41*j
        for k in (-1,1):
            c=s*41.4
            beam((c,y,30.66),(c+k*3.46,y+1.17,30.66),.34,.28,'Rubber',.068)
start('Exercise')
# The flip-top bottle has a small vacuum break and a short carrying strap.
pin((-176.,-2231.1,39.12),(-176.,-2231.1,39.91),.91,'Black',12)
loop((-176.,-2231.1,39.78),Z,.91,.106,'Titanium',12,4)
emit(base/'ClubDetailSource','WornIn.blend')
pack('Revised','Strength')
