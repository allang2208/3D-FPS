"""Preserve close silhouettes. No back faces under stitching or buried tread bevels."""
from pathlib import Path
import runpy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
runpy.run_path(str(Path(__file__).with_name('sewn.py')),run_name='compact')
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
for group,names in [('Brackets',['BenchWorks']),('Club',['Flywheel']),('GymRevision',['Stride'])]:
    bring(group,names,skip,adjust)
start('BenchWorks')
quilt(0,-25.,55.5,43.,79.64,.95,'Seat',rise=1.29,compact=True)
quilt(0,38.,52.5,40.,41.5,3.98,'Seat',rise=1.28,compact=True)
# Rib tape near the upholstery splits; contact patches correspond to the twin feet of the backrest.
for x in [-14.,14.]:
    pin((x,15.14,45.5),(x,16.92,45.5),.75,'NickelWorn')
    for y in [-21.,44.]:
        box((x,y,43.83),(2.41,12.1,.94),'Harness',.28)
start('Flywheel')
quilt(0.,40.,42.,36.,29.,.16,'Leather',3.5,1.39,compact=True)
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
            beam(tab(t,edge),tab(q,edge),.22,.27,'Indigo',0)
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
start('Flywheel')
for s in [-1,1]:
    # Pressed tabs on the outer rim. The rotor behind them is still the active equipment.
    for j in range(18):
        a=j*pi/9.
        c=cos(a);si=sin(a)
        beam((s*20.98,-67+21.7*c,45+21.7*si),(s*20.98,-67+22.5*c,45+22.5*si),.46,.41,'NickelWorn',0)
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
            beam((c,y,30.66),(c+k*3.46,y+1.17,30.66),.34,.28,'Rubber',0)
emit(base/'WeltSource','TailoredEdges.blend')
pack('Welt','Needlework')
