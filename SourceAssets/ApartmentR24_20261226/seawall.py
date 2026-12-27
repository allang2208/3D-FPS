"""Ferry apron returns and urban façades. All length measurements in metres."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from city_forms import *
# The original 92 x 95 m apron inherited a 1.25 level transform.
for k,(x,y) in enumerate([(962.5,581.25),(350.,681.25),(-237.5,831.25)]):
    start('QuayReturn'+str(k))
    for s in (-1,1):
        X=x+s*57.5
        for z,w,m in [(-106.1,.92,'Frame'),(-105.35,.28,'Quartz'),(-110.1,.46,'Frame')]:
            stick((X,y-107,z),(X,y+9,z),1.65,w,m)
            stick((X,y-107,z),(x+s*34,y-107,z),1.16,w,m)
        for j in range(12):
            Y=y-104.7+9.62*j
            slab((X+s*.82,Y,-108.85),(1.02,1.72,7.91),'Frame')
            slab((X+s*1.35,Y,-107.2),(.28,1.58,.51),'Champagne')
            slab((X-s*.6,Y,-104.21),(.35,.35,1.75),'Frame')
            if j%2==0:
                slab((X-s*.8,Y,-102.64),(.47,.47,4.86),'Frame')
                slab((X-s*.8,Y,-99.71),(.63,.63,1.05),'Quartz')
        stick((X-s*.65,y-105,-103.49),(X-s*.65,y+8.,-103.49),.22,.28,'Champagne')
        Y=y-56
        # Roof rests on a row of inclined V-columns, with a clear public concourse on the waterside.
        slab((x+s*45,Y,-97.12),(14.6,85.1,.81),'Frame')
        slab((x+s*52.28,Y,-97.11),(.49,85.68,.51),'Quartz')
        for j in range(8):
            yy=Y-36.+10.2*j
            foot=(x+s*50.,yy,-105.2)
            for d in (-1,1):stick(foot,(x+s*51.,yy+d*3,-97.45),.53,.63,'Champagne')
            slab((x+s*40,yy,-101.4),(.85,.84,7.81),'Frame')
        for j in range(4):
            yy=Y-32+21*j
            slab((x+s*41.,yy,-101.45),(6.6,13.3,7.4),'WinterGarden')
            slab((x+s*43.,yy,-97.84),(10.1,14.1,.43),'Frame')
        for j in range(11):
            slab((x+s*45.,Y-39+j*7.87,-96.61),(14.8,.39,.42),'Champagne')
        # Reflecting pavilion skylights; clear of the ferry lane and ramps.
        for j in range(3):
            slab((x+s*(41+j*3.6),Y,-96.67),(2.92,81.8,.21),'Evening')
        for j in range(4):
            xx=x+s*(38+j*5.)
            slab((xx,y-107.36,-108.6),(.96,1.25,7.),'Frame')
            slab((xx,y-107.91,-105.63),(1.04,.28,.61),'Quartz')
    for s in [-1,1]:
        for i in range(6):
            xx=x+s*(6+i*5.)
            slab((xx,y-37.2,-83.84),(3.25,36,3.8),'Frame')
            for z in [-82.44,-83.42]:slab((xx,y-55.5,z),(2.87,.36,.42),'Champagne')
# Visually separate the middle tier from the old uniformly bright square blocks.
start('CentralArcades')
for i,(x,y,a,w,bays) in enumerate([(849,705,-.14,110,4),(570,718,-.135,145,5),(120,801,-.227,136,5),(-216,911,-.31,109,4),(-418,999,-.37,176,7)]):
    def p(u,v,z):return (x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z)
    for j in range(bays):
        i0=w/bays
        u=i0*(j-(bays-1)*.5)
        h=37.5+8.5*((j+2*i)%3)
        stick(p(u-i0*.49,39,-105.+h*.5),p(u+i0*.49,39,-105.+h*.5),28,h,'Evening' if j%2 else 'Observatory')
        for f in range(int(h/9.)):
            z=-105.+f*9.
            stick(p(u-i0*.5,37,z),p(u+i0*.5,37,z),32.4,1.15,'Frame')
            stick(p(u-i0*.475,20.5,z),p(u+i0*.475,20.5,z),.46,.6,'Champagne' if f%3 else 'Quartz')
        stick(p(u-i0*.5,39,h-105.),p(u+i0*.5,39,h-105.),30.,1.47,'Frame')
        stick(p(u-i0*.5,24,h-105.),p(u+i0*.5,24,h-105.),.55,.72,'Quartz')
        stick(p(u,40,h-102.),p(u+i0*.31,40,h-102.),15.,5.35,'Frame')
        for t in [-.473,.473]:stick(p(u+t*i0,24,-104),p(u+t*i0,24,h-105.),1.1,.88,'Frame')
emit(base/'Seawall','TideLineGalleries.blend')
