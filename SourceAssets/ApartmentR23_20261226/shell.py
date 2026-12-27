from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from architecture import *
areas=dict(Living=(742,2115,-1013,-22,435),Master=(22,720,-1013,-22,410),Bed2=(2137,2978,-1013,-22,411),Bed3=(2137,2978,-2040,-1034,411),
 Kitchen=(900,1620,-2041,-1282,359),Foyer=(1642,2116,-2040,-1282,433),Corridor=(22,2116,-1261,-1035,411),
 Laundry=(22,510,-1515,-1282,409),Service=(533,878,-1516,-1282,409),Gym=(-465,510,-2291,-1537,404),Bath=(532,878,-2291,-1537,406),Landing=(1605,2114,-2490,-2065,433))
for name,rect in areas.items():
    start('Cove_'+name);fascia(*rect)
    x0,x1,y0,y1,z=rect
    for side in [-1,1]:
        x=(x0+x1)*.5+side*(x1-x0)*.327
        box((x,(y0+y1)/2,z-.35),(6.2,y1-y0-93,1.6),'Lava')
        box((x,(y0+y1)/2,z-1.24),(1.32,y1-y0-107,.24),'Ice')
# Fill the high blank band between lounge display, glass and ceiling with a real air-return plenum.
start('LivingReveal')
box((1430,-54,399),(1330,60,53),'Black',.64)
for z in range(375,417,5):box((1430,-85,z),(1320,4.4,2.15),'Titanium',.24)
for x in range(801,2081,105):box((x,-86.35,396),(1.8,3.3,47),'Bronze')
box((1430,-82.5,372.4),(1315,1.6,1.82),'Amber')
for y in [-701,-116]:
    lining(2102,y,57,340,51,(-1,0),'Oak',27,17)
for z in [64.2,353]:
    box((2098,-408,z),(9.4,548,4.1),'Black',.41)
    box((2092.7,-408,z),(1.8,544,1.46),'Amber')
lining(745,-342,457,259,19,(1,0),'Oak',73)
# Dining space and work niche receive real head jambs and a suspended graphite lintel.
start('KitchenReveal')
lining(1259,-2035,643,94,262,(0,1),'Lava',72)
box((1292,-1984,264.6),(478,96,8.4),'Black',.53)
for x in (1202,1320,1438):
    box((x,-1940,260.15),(115,2.2,1.24),'Amber')
box((1334,-1980,165.3),(356,2,1.1),'Amber')
lining(903,-1678,553,298,6,(1,0),'Oak',78)
start('OfficeReveal')
lining(26,-458,465,270,9,(1,0),'Lava',63)
for y in [-633,-282]:lining(29,y,78,266,10,(1,0),'Oak',50,22)
box((48,-457,207),(38,268,5),'Oak',.55)
box((66.35,-457,204.24),(1.45,255,1.1),'Ice')
lining(712,-685,188,301,5,(-1,0),'Oak',61)
start('BedroomSouth')
lining(2620,-2037,569,263,6,(0,1),'Oak',62)
for x in [2408,2832]:lining(x,-2033,108,254,12,(0,1),'Black',27,24)
box((2620,-2026,271),(575,25,6),'Black',.48)
box((2620,-2014,267.6),(566,2.0,1.45),'Amber')
start('BedroomNorth')
for x in [2250,2850]:lining(x,-1009,115,282,4,(0,1),'Oak',41,28)
box((2550,-996,328),(687,26,7),'Black',.4)
box((2550,-982.7,324.6),(678,1.94,1.3),'Amber')
start('GymReveal')
lining(-60,-2287,717,314,8,(0,1),'Lava',72)
lining(-461,-1953,544,299,9,(1,0),'Lava',65)
for x in range(-378,247,104):
    box((x,-2283,158),(1.92,2.52,284),'Ice')
for z in (64,261):box((-58,-2281.4,z),(711,1.65,1.15),'Bronze')
start('FoyerReveal')
lining(2110,-1724,506,244,3,(-1,0),'Lava',63)
lining(20,-1147,209,302,8,(1,0),'Oak',41,48)
lining(2088,-1147,208,302,8,(-1,0),'Oak',41,48)
lining(1861,-2480,447,365,3,(0,1),'Lava',64)
start('SanitaryReveal')
for y in (-1965,-1845):box((542,y,170),(6,3.4,121),'Amber',.36)
box((542,-1905,230),(6,123,4),'Amber',.31)
box((542,-1905,111.5),(6,123,2.6),'Amber',.31)
box((557,-1905,28),(22,94,2.1),'Amber')
lining(874,-2137,224,312,10,(-1,0),'Lava',54)
lining(535,-1400,208,257,5,(1,0),'Oak',70)
lining(25,-1400,210,247,5,(1,0),'Lava',70)
emit(base/'ShellB','CeilingAndLinings.blend')
