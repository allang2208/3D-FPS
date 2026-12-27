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
def car(x,y,a,m):
    o=(x,y,land+.18)
    p=lambda i,j,z:turn(o,i,j,z,a)
    box(p(0,0,.22),4.61,1.89,.654,m,a,'graphite')
    for i in [-1,1]:
        for j in [-1,1]:
            box(p(i*1.39,j*.927,.017),.664,.166,.46,'coal',a)
    box(p(-.081,0,.875),2.879,1.748,.543,'glass',a,'ink')
    box(p(-.17,0,1.39),1.598,1.509,.112,m,a)
    box(p(-2.306,0,.659),.075,1.65,.125,'ember',a)
    box(p(2.306,0,.566),.089,1.46,.11,'salt',a)
begin('ArcadeWest',(-101.,6.,land),'District')
roadway((-133.17,20.312),(-72.,6.47),True)
block((-111.15,-8.97,land),-.183,26.,20.64,18.48,'teal',3,True,'seaglass')
block((-86.34,-8.97,land),-.163,16.89,12.46,10.62,'ivory',2,True,'bronzelight')
for x,y in [(-129.,7.),(-119.,27.),(-109.,24.),(-87.,20.),(-94.,20.)]:
    parkline(x,y);grove(x,y,seed.uniform(.95,1.68),seed.choice(['fern','olive','maple']))
for j in range(7):
    t=j/7.
    post(-130+57*t,25.-13.04*t,land,-1.56,4.4)
for i in range(3):car(-117+i*7.,9.66-i*1.599,-.21,['nickel','jade','ochre'][i])
export('Verge',92000.,False)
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
for j in range(3):car(104.42+j*7.11,1.99,pi+.023,['slate','fog','rose'][j])
median(99.,16.21,11.09);median(140.,16.43,13.18)
export('Verge',92000.,False)
# Dedicated path returns cross the raised turf lip without covering the grass twice.
begin('WestArcade',(-41,-12,land))
walk([(-52.,9.),(-41.,7.),(-24.1,29.),(-.32,35.2)],4.6,land+.313)
walk([(-50.,-63.),(-22.,-54.),(-50.,-7.),(-36.,16.8)],4.19,land+.294)
for j,(x,y) in enumerate([(-46,-37),(-31,-21),(-29,-10),(-46,-7),(-30,10),(-23,16),(-39,24)]):
    parkline(x,y);grove(x,y,seed.uniform(1.04,1.49),'maple'if j in [1,4]else 'fern')
for x,y in [(-43,-48),(-36,-30),(-48,-12),(-37,12),(-22,19)]:post(x,y,land,.24)
export('Verge',49700.,False)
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
export('Verge',52000.,False)
def backstreet(a,b,label):
    import district
    begin(label,frame((a+b)*.5,76.),'District')
    district.strip(a,b,41.3,78.,.069,'service')
    district.strip(a,b,78.,102.,.083,'slate')
    district.strip(a,b,102.,146.,.142,'basalt')
    n=int((b-a)/42.)
    gap=(b-a)/n
    for i in range(n):
        lx=a+i*gap;rx=lx+gap
        face([frame(lx,97.,land+.172),frame(rx,97.,land+.172),frame(rx,85.,land+.172),frame(lx,85.,land+.172)],'roadway',[(lx*.04,-38.),(rx*.04,-38.),(rx*.04,-26.),(lx*.04,-26.)])
        if i:
            district.strip(lx-1.92,lx+1.92,38.5,110.,.219,'stone')
        direction=math.radians(tangent(lx))
        for k in range(3):
            pt=frame(lx+gap*(.23+.276*k),80.48,land+.153)
            box(pt,6.53,2.68,.395,'planter',direction,'graphite')
            cylinder((pt[0],pt[1],land+.531),1.05,2.8,'pine',6,'fern',2.32)
            cylinder((pt[0],pt[1],land+3.331),2.32,2.7,'leaf',6,'olive',.81)
        if i%3!=1:
            c=frame(lx+gap*.47,104.,land+.22)
            box(c,17.44,6.35,5.21,'roof',direction,'retail')
            box(turn(c,0,3.41,4.66,direction),16.96,.92,.341,'bronzelight',direction)
            box(turn(c,2.19,0,5.26,direction),6.14,3.93,.464,'steel',direction,'graphite')
        p=frame(lx+.886*gap,84.,land+.08)
        cylinder(p,.157,6.768,'steel',6,'pearl')
        box((p[0],p[1],p[2]+6.689),.87,.683,.242,'gold',direction)
        if i%4==1:
            center=frame(lx+gap*.46,82.,land+9.58)
            box(center,4.98,65.,2.747,'steel',direction,'glass')
            box(turn(center,2.516,0,1.37,direction),.145,65.,.264,'seaglass',direction)
            box(turn(center,-2.516,0,1.37,direction),.145,65.,.264,'bronzelight',direction)
            for sign in [-1,1]:box(turn(center,0,sign*18.,-9.51,direction),1.331,1.398,9.51,'stone',direction)
    export('Verge',132000.,False)
backstreet(-557.,-133.,'LanewaysWest')
backstreet(163.,587.,'LanewaysEast')
save_assembly('Verge','ArrivalStrips.blend')
