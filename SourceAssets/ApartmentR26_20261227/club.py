"""Rolling seams, welded shoe frames, ribbed strap keepers, bearing contacts and pedal tread."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rework import *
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
quilt(0,-25.,55.5,43.,80.,.95)
quilt(0,38.,52.5,40.,42.,3.98,rise=1.28)
# Rib tape near the upholstery splits; contact patches correspond to the twin feet of the backrest.
for x in [-14.,14.]:
    pin((x,15.14,45.5),(x,16.92,45.5),.75,'NickelWorn')
    for y in [-21.,44.]:
        box((x,y,43.83),(2.41,12.1,.94),'Harness',.28)
start('Flywheel')
quilt(0.,40.,42.,36.,29.,.16,'Leather',3.5,1.3)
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
emit(base/'GymMaster','HandAndHeel.blend')
pack('Club','Touchpoints')
