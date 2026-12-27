"""Terminate the long quayside streets in the existing corner and a small eastbound transit loop."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
from civic import bed,parkline,grove,post,land,walk,shuttle_stop
from district import block
from lobby import arc
seed=random.Random(2809)
# Keep the eastern strip in the same coordinate frame as R28.
seed=random.Random(514)
plantings=[]
begin('EastWalk',(106,-12,land))
walk([(43.,33.2),(55.,18.),(87.,22.),(94.,14.8)],5.21,land+.304)
walk([(96.,3.),(92.,-10.),(88.,-18.),(102.,-66.)],4.17,land+.242)
walk([(73.,-71.),(75.,-32.),(91.,11.),(95.,3.)],4.41,land+.271)
for j,(x,y) in enumerate([(64,21),(70,-8),(85,22),(96,-12),(115,-35),(101,-26),(130,21),(146,22),(156,22),(174,23)]):
    parkline(x,y)
for x,y in [(59,28),(91,19),(103,-28),(118,19),(148,19)]:post(x,y,land,1.91)
# Three shallow cut-stone beds, with live ground cover. Avoid the new crossing.
for i,(x,y) in enumerate([(-15.9,22.4),(-8.1,24.81),(35.45,20.81),(51.15,18.02)]):
    box((x,y,land-.19),5.76,1.94,.78,'slate',.21,'basalt')
    box((x,y,land+.588),5.83,2.,.154,'tile',.21)
    box((x,y,land+.739),5.45,1.686,.042,'umber',.21)
    for j in range(5):
        u,v,z=turn((x,y,land+.741),(j-2)*1.005,.22*math.sin(j*3.061+i),0,.21)
        plantings.append([u,v,z,'GroundA',seed.uniform(8.62,11.4),seed.uniform(0.,360.)])
    box((x,y+.967,land+.586),4.92,.098,.104,'seaglass',.21)
for x in [-8.41,-.57,7.27,18.73,25.51,32.13,38.67]:post(x,21.857,land,1.71,3.66)
for j in range(9):roof(95.7,4.168+j*1.19,land+.336,3.28,.524,'line')
export('Access',52000.,False)
begin('PocketWalk',(11,18,land))
for x in (-3.,4.51,9.47,21.58,29.97,34.91):
    y=20.51
    for j in (-1.,1.):box((x+j*1.147,y,land+.131),.212,.534,.485,'steel')
    for i in range(3):box((x,y+i*.187-.193,land+.609),3.119,.136,.072,'reed' if i%2==0 else 'cedar')
    for j in (-1,1):box((x+j*1.124,y-.246,land+.559),.145,.073,.536,'steel')
    box((x,y-.214,land+.883),3.161,.117,.216,'cedar')
    for j in (-1,1):box((x+j*1.541,y,land+.657),.063,.51,.073,'copper')
# Path returns. Bay 06 is behind the right edge of the landing rather than facing the path.
box((14.971,35.31,land+.091),5.18,3.32,.316,'stone',0,'slate')
for x in (12.652,17.29):
    roof(x,35.155,land+.436,.197,3.37,'line')
for i in [-1,1]:
    for y in (23.435,28.411,33.04):
        x=14.98+i*2.836
        cylinder((x,y,land-.141),.143,1.121,'graphite',8,'bronzelight')
        cylinder((x,y,land+.899),.145,.157,'gold',8,'copper')
for i in range(6):
    roof(13.21+i*.703,36.535,land+.476,.413,.464,'ochre')
for y in [19.752,32.91]:
    for j in range(18):roof(12.929+j*.243,y,land+.445,.084,.241,'basalt')
# Planted drainage transition where the original raised lawn meets the low civil surface.
for a,b in [(-37.,-28.),(-27.,-11.),(-8.,6.),(20.5,25.),(27.,39.)]:
    n=int((b-a)/2.74)+1
    for j in range(n):
        xx=a+(b-a)*(j+.5)/n
        xx,yy,z=frame(xx,walk_width(xx)+11.928,land+.018)
        ang=math.radians(tangent(xx))
        box((xx,yy,z),(b-a)/n-.045,.545,.245,'slate',ang,'basalt')
        if j%3==1:roof(xx,yy,z+.27,1.52,.113,'seaglass',ang)
export('Access',39200.,False)
write(base/'Access/flowerbeds.json',plantings)
save_assembly('Access','Access.blend')
