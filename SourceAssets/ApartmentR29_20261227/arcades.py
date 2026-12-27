"""Terminate the long quayside streets in the existing corner and a small eastbound transit loop."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
from civic import bed,parkline,grove,post,land,walk,shuttle_stop
from district import block
from lobby import arc
seed=random.Random(2809)
def roadway(A,B,taper):
    def at(t,k,z):
        (ax,ay),(bx,by)=A,B
        w=.5+(1.-t)*.5 if taper else 1.
        return ax+(bx-ax)*t,ay+(by-ay)*t+k*w,land+z
    for i in range(19):
        a=i/19.;b=(i+1)/19.
        for lo,hi,h,role in [(-8.55,8.55,.113,'stone'),(-5.9,5.9,.164,'asphalt'),(-5.61,-5.462,.189,'line'),(5.462,5.61,.189,'line'),(-.091,.091,.189,'line')]:
            if role=='line' and abs(lo)<1 and i%2:continue
            face([at(a,lo,h),at(b,lo,h),at(b,hi,h),at(a,hi,h)],role)
def median(x,y,length):
    box((x,y,land+.053),length,1.18,.436,'planter',0.,'steel')
    count=int(length*.417)
    for i in range(count):
        q=x+(i+.5)/count*length-length*.5
        cylinder((q,y,land+.48),.561,.749,seed.choice(['fern','olive','leaf']),6,'leaf',.39)
        if not i%3:box((q,y+.588,land+.211),1.88,.075,.132,'bronzelight')
from forecourt import car,grove,west,east,plantings,parkline
begin('ArcadeWest',(-101.,6.,land),'District')
roadway((-133.17,20.312),(-72.,6.47),True)
block((-111.15,-8.97,land),-.183,26.,20.64,18.48,'teal',3,True,'seaglass')
block((-86.34,-8.97,land),-.163,16.89,12.46,10.62,'ivory',2,True,'bronzelight')
for x,y in [(-129.,7.),(-119.,27.),(-109.,24.),(-87.,20.),(-94.,20.)]:
    parkline(x,y);grove(x,y,seed.uniform(.95,1.68),seed.choice(['fern','olive','maple']))
for j in range(7):
    t=j/7.
    post(-130+57*t,25.-13.04*t,land,-1.56,4.4)
west()
export('Arrival',92000.,False)
begin('ArcadeEast',(116.,7.,land),'District')
roadway((76.,8.92),(163.32,8.853),False)
arc(76.,8.93,12.8,8.45,5.28,3.635,land+.257,'asphalt')
arc(76.,8.93,13.74,8.861,12.82,8.475,land+.244,'slate')
arc(76.,8.93,5.448,3.788,.57,.37,land+.27,'planter')
block((141.,-13.56,land),-.021,27.,18.9,12.34,'brick',0,True,'bronzelight')
block((111.4,-13.62,land),.07,21.74,18.4,22.36,'teal',1,True,'seaglass')
for x,y in [(78,8.76),(114.,17.96),(135.,18.22),(155.,19.44)]:
    grove(x,y,seed.uniform(.95,1.31),'olive')
for i in range(5):
    post(90+16.42*i,15.69,land,-1.57)
    post(92+15.33*i,.93,land,1.57)
east()
median(99.,16.21,11.09);median(140.,16.43,13.18)
export('Arrival',92000.,False)
# Dedicated path returns cross the raised turf lip without covering the grass twice.
begin('WestArcade',(-41,-12,land))
walk([(-52.,9.),(-41.,7.),(-24.1,29.),(-.32,35.2)],4.6,land+.313)
walk([(-50.,-63.),(-22.,-54.),(-50.,-7.),(-36.,16.8)],4.19,land+.294)
for j,(x,y) in enumerate([(-46,-37),(-31,-21),(-29,-10),(-46,-7),(-30,10),(-23,16),(-39,24)]):
    parkline(x,y);grove(x,y,seed.uniform(1.04,1.49),'maple'if j in [1,4]else 'fern')
for x,y in [(-43,-48),(-36,-30),(-48,-12),(-37,12),(-22,19)]:post(x,y,land,.24)
export('Arrival',49700.,False)
begin('EastWalk',(106,-12,land))
walk([(43.,33.2),(55.,18.),(87.,22.),(94.,14.8)],5.21,land+.304)
walk([(96.,3.),(92.,-10.),(88.,-18.),(102.,-66.)],4.17,land+.242)
walk([(73.,-71.),(75.,-32.),(91.,11.),(95.,3.)],4.41,land+.271)
for j,(x,y) in enumerate([(64,21),(70,-8),(85,22),(96,-12),(115,-35),(101,-26),(130,21),(146,22),(156,22),(174,23)]):
    parkline(x,y);grove(x,y,seed.uniform(.81,1.58),'olive' if j%3 else 'maple')
for x,y in [(59,28),(91,19),(103,-28),(118,19),(148,19)]:post(x,y,land,1.91)
for x,y in [(-15.9,22.4),(-8.1,24.81),(35.45,20.81),(51.15,18.02)]:bed(x,y,5.76,1.94,.21,land+.05)
for i in range(7):post(-8.41+i*7.84,21.857,land,1.71,3.66)
for j in range(9):roof(95.7,4.168+j*1.19,land+.336,3.28,.524,'line')
export('Arrival',52000.,False)

write(base/'Arrival/plantings.json',plantings)
save_assembly('Arrival','Arcades.blend')
