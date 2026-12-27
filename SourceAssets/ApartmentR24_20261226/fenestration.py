"""Bay-facing assemblies in metres. Recessed glazing, cap plates, ventilated cores and pier galleries."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from city_forms import *
# Local coordinates on the visible tower faces.
def facade(x,y,z0,z1,w,s,dx,dy,count):
    def p(u,v,z):return (x+u*dy+v*dx,y-u*dx+v*dy,z)
    for i in range(count+1):
        u=w*(i/count-.5);frame= i%5==0 or i==count
        stick(p(u,.59,z0),p(u,.59,z1),1.42 if frame else .51,1.61 if frame else .59,'Frame')
        if frame:stick(p(u,1.41,z0+.9),p(u,1.41,z1-.35),.26,.31,'Champagne')
    for j in range(int((z1-z0)/17.)):
        z=z0+17.*(j+1)
        stick(p(-w*.50,.45,z),p(w*.50,.45,z),1.36,.54,'Frame')
        if (j+s)%3==0 and z+3.8<z1:
            stick(p(-w*.51,.97,z+1.8),p(w*.51,.97,z+1.8),2.1,3.57,'Frame')
            for k in range(4):stick(p(-w*.50,2.12,z+.55+k*.78),p(w*.50,2.12,z+.55+k*.78),.46,.25,'Champagne')
            stick(p(-w*.44,2.13,z+.18),p(w*.44,2.13,z+.18),.34,.33,'Quartz')
# Mullions follow the original tower setbacks. Avoid filling the skybridge opening.
for i,(x,y,wx,d,z,top) in enumerate([(862.5,1019,104,98,48,182.7),(862.5,1019,101,92,183,271.5),(894,1019,50,90,272,335.6),(635,1100,89,78,42,154.6),(635,1100,81,77,155,258.4)]):
    start('WestSpine' if i<3 else 'AnnexSpine')
    # Outer tower has the old roof projector's wider base within its shell.
    ext=5.5 if i<2 else .5
    facade(x,y-d*.5-ext,z,top,wx-10,i,0,-1,round((wx-10)/4.6))
    facade(x-wx*.5-ext,y,z,top,d-10,i,-1,0,round((d-10)/5.6))
    if i in (0,1,3,4):
        u=x+wx*.5-18
        slab((u,y-d*.5-ext-1.83,(z+top)*.5),(9.52,4.7,top-z),'Frame')
        for j in range(5):slab((u-3.8+j*1.9,y-d*.5-ext-4.4,(z+top)*.5),(.42,.85,top-z-.6),'Champagne' if j else 'Beacon')
        for k in range(int((top-z-5)/17)):
            slab((u,y-d*.5-ext-5.,z+4.6+17*k),(8.7,1.08,.6),'Quartz')
start('LinkLanding')
a=Vector((836.,1028.));b=Vector((658.,1092.));d=(b-a).normalized();cross=Vector((-d.y,d.x));length=(b-a).length
def pt(u,v,z):return (*(a+d*u+cross*v),z)
for u in [29.,length-26]:
    # Enclosed transfer floors where the truss enters the lift core.
    for z in [191.1,220.6]:
        stick(pt(u-11,0,z),pt(u+11,0,z),32,2.3,'Frame')
        stick(pt(u-11,16.13,z+.26),pt(u+11,16.13,z+.26),.44,.58,'Quartz')
    stick(pt(u-10,0,206.),pt(u+10,0,206.),28.,27.,'WinterGarden')
    for j in range(6):
        x=u+(j-2.5)*4.
        stick(pt(x,14.4,191),pt(x,14.4,221),1.1,1.13,'Frame')
        stick(pt(x,15.,192),pt(x,15.,220),.31,.3,'Champagne')
for z in (198.,213.9):
    stick(pt(10,11.1,z),pt(length-10,11.1,z),.75,.53,'Frame')
for j in range(2,11):
    u=j*length/12
    for z in [195.1,217.5]:
        stick(pt(u-1.94,11.25,z),pt(u+1.94,11.25,z),.56,2.6,'Frame')
        for k in [-1,1]:stick(pt(u+k,11.68,z-.74),pt(u+k,11.68,z+.78),.27,.27,'Champagne')
# Spandrels and slim maintenance galleries on the Lantern tower's stepped profile.
start('LanternRibs')
for m,(x,y,z,w,d,h) in enumerate([(-486,1337,2,145,111,42),(-493,1340,44,131,104,49),(-495,1342,93,119,99,46),(-497,1345,139,110,94,51),(-500,1346,190,105,91,56),(-502,1347,246,96,88,52)]):
    facade(x,y-d*.5-.56,z+1,z+h-.8,w-17,m,0,-1,round(w/4.51))
    facade(x+w*.5+.54,y,z+1,z+h-.8,d-16,m,1,0,round(d/5.5))
    for k in [0,1]:
        tube(x,y,z+h-4.68+k*1.49,w+5.31,d+5.26,.52,'Champagne' if k else 'Frame',9.)
# Projecting floor edges follow the ellipse and split crest, leaving a view through the atrium.
start('CrownDeck')
for j in range(42):
    a=2*pi*j/42;b=2*pi*(j+1)/42
    def rim(t,delta,h):return (-502+(47+delta)*cos(t),1347+(42+delta)*sin(t),h)
    for z in (305.,317.,328.):
        stick(rim(a,-4,z),rim(b,-4,z),3.55,1.1,'Frame')
        stick(rim(a,-2,z-.35),rim(b,-2,z-.35),.54,.61,'Quartz')
    if sin(a)<.52:
        z=298+55+16*cos(a-.25)+7*sin(2*a-.25)
        stick(rim(a,1.74,301),rim(a,1.74,z+2),.54,1.15,'Champagne')
        if j%3==0:stick(rim(a,1.74,z+1),rim(a,1.74,z+3),.83,.85,'Beacon')
# Public terminal rooftop pavilions, exterior catwalks, louvres, fenders and dock side identification lights.
for k,(cx,cy) in enumerate([(962.5,581.25),(350,681.25),(-237.5,831.25)]):
    start('Terminal'+str(k))
    y=cy-91
    tube(cx,y,-85,35,50,5.45,'WinterGarden',3.0)
    tube(cx,y,-79.64,40,52,.86,'Frame',3.4)
    for j in range(5):
        slab((cx,y-25.6,-84.+j),(32,.78,.34),'Champagne')
    for s in (-1,1):
        for i in range(8):
            a=y-26+i*7.25
            slab((cx+s*18.25,a,-82.),(.69,.69,6.4),'Frame')
            slab((cx+s*19,a,-82.17),(.34,.31,4.87),'Quartz')
        for h in [-102.5,-94.3]:
            slab((cx+s*24,y,h),(3.91,59.,.73),'Frame')
            slab((cx+s*26,y,h-.18),(.34,58.,.41),'Quartz')
        for i in range(5):
            zz=-104+i*2.55
            slab((cx+s*22.98,y-30,zz),(4,1.1,.83),'Frame')
        for j in range(7):
            t=cy-163+j*7.34
            slab((cx+s*33.75,t,-109.91),(.98,2.2,3.46),'Frame')
            slab((cx+s*34.34,t,-108.33),(.3,2.22,.54),'Quartz')
    # Fine canopy ribs terminate at the existing deck and allow boarding across the western gangway.
    for j in range(10):
        xx=cx-22.5+5*j
        slab((xx,cy-139,-100.37),(.37,40.,.46),'Frame')
    for i in (-1,1):
        xx=cx+i*22.5
        for j in range(6):
            zz=cy-158.+7*j
            slab((xx,zz,-104.),(.62,.62,7.32),'Frame')
            stick((xx,zz,-103.1),(xx-3*i,zz,-100.58),.34,.35,'Champagne')
        slab((xx,cy-140,-100.35),(1.12,39.36,.86),'Frame')
        slab((xx+.55*i,cy-140,-100.42),(.31,38.68,.42),'Beacon')
    slab((cx,cy-159.2,-100.43),(46.7,.89,1.27),'Frame')
    slab((cx,cy-159.7,-100.52),(44.21,.22,.34),'Quartz')
    # Three rooflight monitors with louvered blade sections.
    for t in [-12,0,12]:
        slab((cx+t,cy-138,-100.21),(9.4,35.11,.8),'Frame')
        for j in range(5):
            slab((cx+t-4+j*2,cy-138,-99.72),(1.51,34.61,.31),'WinterGarden')
    for t in [-1,1]:
        slab((cx+t*29.,cy-163.2,-102.88),(.68,.69,9.7),'Frame')
        slab((cx+t*29.,cy-163.2,-98.09),(.82,.81,1.1),'Beacon')
emit(base/'Promenade','MullionsAndFerryHalls.blend')
