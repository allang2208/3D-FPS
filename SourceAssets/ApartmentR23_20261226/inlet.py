"""Tidal piers, waterfront transport and the inland ridge. Units are metres."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from city_forms import *
# Inland ridgeline. Low rises reveal the existing skyline, the second ridge recedes through haze.
for tier in range(2):
    start('Ridge'+str(tier))
    last=None
    for i in range(145):
        x=(i-72)*46.
        y=2440+390*tier+131*sin(x*.0029+tier*5)+42*cos(x*.0144)
        crest=351+tier*173+102*cos(x*.003+2.24*tier)+78*sin(x*.0062-.5)+27*cos(x*.0135)+12*sin(x*.0215+i)
        row=[]
        for j in range(7):
            t=j/6.
            v=35*sin(i*.27+t*4.34)+12*sin(i*.93-t*8.11)
            row.append(cm((x+v,y-360*(1.-t)+v*.58,(-140+(crest+140)*t+v*.42))))
        if last:
            for j in range(6):face([last[j],row[j],row[j+1],last[j+1]],'HillBack' if tier else 'HillFront',True)
        last=row
# Group inhabited perimeter buildings around the open middle of the view, to either side of the tall gateways.
for i,locations in enumerate([[(1308,1565,128,278),(1101,1600,116,236),(885,1531,73,284),(768,1565,90,241),(686,1711,105,329),(587,1792,94,182),(478,1608,94,244)],
                             [(355,1482,86,226),(266,1732,69,285),(142,1541,105,227),(4,1442,69,188),(-154,1741,89,220),(-277,1691,112,308),(-394,1752,86,256),(-810,1783,122,321)]]):
    start('Crescent'+str(i))
    for j,(x,y,w,h) in enumerate(locations):
        tube(x,y,-106.25,w,w*.71,h,'Inland',7.)
        for z in range(0,h,58):
            tube(x,y,z-105,w+1,w*.71+1,3.4,'Steelwork',7.)
        tube(x+6,y,h-106.3,w*.71,w*.65,13+(j%3)*11,'Inland',6.)
        for sx in [-1,1]:stick((x+sx*(w*.5-8),y-w*.355-1,-87),(x+sx*(w*.5-8),y-w*.355-1,h-106.),1.85,1.2,'Silver' if not j%3 else 'Steelwork')
        if j%3==1:
            for sx in [-8,9]:
                stick((x+sx,y,h-81),(x+sx,y,h-35),2.7,2.7)
                stick((x+sx,y,h-35),(x+sx,y,h-32),2.7,2.7,'Vermilion')
# Tide gauges, skirting and bollards on the 3 existing piers. Keep open water lanes under the ferry bows.
start('WharfEdge')
for x,y in [(962.5,581.25),(350,681.25),(-237.5,831.25)]:
    for s in (-1,1):
        strip=x+s*33.38
        stick((strip,y-165,-109.47),(strip,y-52,-109.47),1.42,2.94)
        stick((strip+s*.84,y-165,-108.71),(strip+s*.84,y-52,-108.71),.48,.94,'Honey')
        for j in range(8):
            yy=y-163+j*14.91
            tube(strip,yy,-112.2,2.58,2.58,5.23,'Steelwork',.89)
            if j%2:continue
            tube(strip,yy,-107.16,1.32,1.32,4.48,'Steelwork',.48)
            tube(strip,yy,-102.85,1.46,1.46,1.45,'Honey',.61)
            tube(strip,yy,-101.4,1.62,1.62,.34,'Steelwork',.69)
# Recessed lower gallery and maintenance piers under the arcade; no new light actors or ticks.
start('QuayEdge')
for i,(x,y,w,a) in enumerate([(1212,654,132,-.005),(986,665,156,-.079),(731,692,127,-.13),(508,726,108,-.169),(312,764,149,-.201),(163,795,132,-.225),(41,825,98,-.247),(-95,865,128,-.306),(-282,932,116,-.372),(-454,1006,145,-.412),(-660,1100,132,-.433)]):
    def p(u,v,z):return (x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z)
    def beamline(left,right,h,v,d,t,m):stick(p(left,v,h),p(right,v,h),d,t,m)
    for k in [-1,1]:
        u=k*w*.245
        beamline(u-w*.239,u+w*.239,-106.,-6.,11,1.9,'Steelwork')
        beamline(u-w*.239,u+w*.239,-105.86,-11.7,.8,.76,'Honey')
        for j in range(4):
            q=u+w*(j-1.5)*.115
            stick(p(q,-10.2,-113),p(q,-10.2,-106.92),1.8,2.2)
            stick(p(q,-9,-105.1),p(q,-9,-100.65),.63,.64)
            stick(p(q,-9,-100.7),p(q,-9,-99.6),1.02,1.02,'Silver' if i%3==0 else 'Honey')
emit(base/'Inlet','RidgeAndMarineWorks.blend')
