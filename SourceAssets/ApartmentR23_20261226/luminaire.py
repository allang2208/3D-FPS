from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from architecture import *
def bezel(x,y,z):
    levels=[(0.,8.6),(-.44,8.7),(-.77,8.43),(-.77,7.96),(-.52,7.83),(-.51,6.4),(-1.36,6.1),(-1.18,5.78),(-.36,4.55)]
    previous=None
    for j,(height,rad) in enumerate(levels):
        rim=[(x+rad*cos(a*pi/14),y+rad*sin(a*pi/14),z+height)for a in range(28)]
        if previous:
            for i in range(28):face([previous[i-1],rim[i-1],rim[i],previous[i]],'Bronze' if j in (2,3,6) else 'Black',True)
        previous=rim
    face(previous[::-1],'PearlBeam')
# Precisely inset trims, restrained emitter cores and recessed service tracks. No new light components.
for k,xs,ys,z in [
    ('Salon',[853,1858],[-225,-413,-601,-789],435),
    ('Retreat',[2235,2875],[-201,-483,-765],411),
    ('Second',[2240,2865],[-1226,-1526,-1826],411),
    ('Office',[135,610],[-202,-493,-792],410),
    ('Kitchen',[1020,1501],[-1405,-1649,-1893],359)]:
    start('Inset'+k)
    for x in xs:
        box((x,(ys[0]+ys[-1])*.5,z-.97),(21,ys[0]-ys[-1]+102,2.46),'Black',.41)
        for dx in [-12.,12.]:
            box((x+dx,(ys[0]+ys[-1])*.5,z-.6),(1.24,ys[0]-ys[-1]+102,1.5),'Bronze',.13)
        for y in ys:bezel(x,y,z-2.15)
# Thin shelf extrusions sit under the installed pantry crown and carry the side returns.
start('ServiceStack')
for y in (-1317,-1454):
    box((547,y,85),(27,3,119),'Smoked',.4)
box((552,-1384,121),(40,169,4),'Nero',.47)
box((572,-1384,121),(1.34,168,.67),'Bronze')
box((551,-1384,29),(27,134,4),'Smoked',.36)
box((60,-1388,170),(63,135,4),'Smoked',.47)
box((91,-1388,167),(1.2,129,1),'Amber')
for y in (-1450,-1327):
    box((40,y,189),(21,3,39),'Black')
    beam((30,y,200),(83,y,172),2.2,2.2,'Bronze')
start('KitchenBridge')
# Flush slatted ventilation filler in the 60 cm break over the oven.
box((1424.8,-2004,218),(57.8,33.8,84),'Black',.71)
for a in range(15):box((1424.8,-1986.5,183+a*4.61),(56,2.8,1.68),'Titanium',.34)
box((1424.8,-1995.5,174),(57.8,54,4.31),'Black',.65)
box((1424.8,-1968,174),(55,.95,.67),'Amber')
start('TransitAccents')
# Vent panel on foyer wall opposite the entry storage.
lining(1645,-1667,205,265,8,(1,0),'Slate',51)
for x in [1702,1840,1980]:
    box((x,-2473,169),(2.3,2.7,312),'Bronze',.35)
start('StoneBase')
# Slot-by-slot reveals, anchored to cabinet face edges, never across the opening radius.
for x in [-1,1]:
    box((2048,-405+x*264,30),(1.6,1,44),'Bronze')
for y in [-737,-79]:
    box((2098,y,178),(4,4,323),'Bronze',.38)
emit(base/'Fixtures','PrecisionProfiles.blend')
