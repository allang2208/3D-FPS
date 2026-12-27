"""Build the hotel forecourt around the existing door axis. Bring the crossing through the planted traffic island."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
from forecourt import car
from lobby import arc
rng=random.Random(2931)
plants=[]
def island(cx,cy,z):
    def p(t,r,s,h):return (cx+r*cos(t),cy+s*sin(t),z+h)
    for direction in (-1,1):
        def edge(t,w,h):
            v=direction*1.982
            return (cx+v+direction*(14.927-w)*cos(t),cy+(2.014-w)*sin(t),z+h)
        sections=[(.0,.096),(.0,.254),(.022,.314),(.181,.364),(.251,.317),(.251,.249)]
        for j in range(24):
            a=(j/24.-.5)*pi;b=((j+1)/24.-.5)*pi
            for i,((x,y),(u,v)) in enumerate(zip(sections,sections[1:])):
                q=[edge(a,x,y),edge(b,x,y),edge(b,u,v),edge(a,u,v)]
                face(q if direction>0 else q[::-1],['basalt','steel','stone','slate','basalt'][i])
            q=[(cx+direction*1.982,cy,z+.247),edge(a,.25,.247),edge(b,.25,.247)]
            face(q if direction>0 else q[::-1],'moss')
        box((cx+direction*1.964,cy,z+.12),.201,4.133,.237,'stone',0,'steel')
        for ring in [-1,1]:
            for i in range(16):
                f=(i+.36)/16
                x=cx+direction*(2.476+13.84*f)
                y=cy+ring*(.19+.738*math.sqrt(1.-f*f))+rng.uniform(-.143,.143)
                plants.append([x,y,z+.216,'GroundA',rng.uniform(8.3,11.7),rng.uniform(0.,360.)])
        for i in (.16,.415,.705,.893):
            x=cx+direction*(2.28+13.98*i)
            cylinder((x,cy,z+.217),.236,.282,'graphite',8,'seaglass')
            cylinder((x,cy,z+.487),.143,.101,'pearl',8)
def court():
    begin('Landing',(15.,10.,-107.))
    z=GROUND;h=z-.22
    box((15,11.94,h-.03),54.,14.63,.281,'stone',0,'basalt')
    arc(15.,12.62,26.19,6.237,17.24,2.19,z+.128,'asphalt')
    arc(15.,12.62,26.18,6.236,25.69,6.043,z+.152,'slate')
    arc(15.,12.62,17.61,2.341,17.34,2.201,z+.151,'tile')
    island(15.,12.62,z)
    roof(15,12.62,z+.173,3.617,4.711,'slate')
    for i in range(5):roof(15.,7.142+.732*i,z+.177,3.11,.294,'line')
    for i in [-1,1]:
        for j in (7.52,17.401):
            d=i*(-1 if j<10. else 1)
            x=15+i*10.41
            for s in [-1,1]:
                beam((x-.75*d,j+s*.484,z+.201),(x+.188*d,j,z+.201),.178,.045,'line')
            roof(x-.872*d,j,z+.201,1.921,.148,'line')
    for x in (6.552,23.448):
        box((x,5.73,z+.082),4.37,.741,.473,'reed',0,'steel')
    # Two curbside EVs leave the centre line and both crosswalks clear.
    car(9.1,8.612,.058,'jade',z+.169)
    car(23.52,16.285,pi+.108,'nickel',z+.17)
    for sign in [-1.,1.]:
        # Recessed lobby bays below the occupied floor.
        for j in range(4):
            x=15.+sign*(5.334+j*5.333)
            for k in [-1.,1.]:
                xx=x+k*1.035
                box((xx,4.806,z+2.987),1.814,.09,4.252,'ink',0,'mist' if (j+k)%3 else 'window')
                box((xx,4.907,z+3.017),1.823,.115,.161,'steel')
                box((xx,4.947,z+6.784),1.816,.123,.189,'bronzelight')
        box((15+sign*1.059,4.921,z+.124),1.963,.144,3.885,'glass',0,'window')
        box((15+sign*.19,5.038,z+1.089),.083,.134,1.27,'nickel')
    # The recessed canopy roof is visible from above, so add continuous ridge caps and lights.
    for x in (7,23):
        box((x,7.1,-101.913),.168,4.624,.141,'copper')
    for y in (5.14,7.25,9.04):
        box((15.,y,-101.887),16.147,.121,.108,'steel')
    for sign in (-1.,1.):
        c=15+sign*12.39
        box((c,20.513,h),22.24,2.88,.234,'tile',0,'slate')
        box((c,20.478,h+.255),21.84,.19,.078,'seaglass')
        for i in range(5):
            x=15.+sign*(3.68+4.42*i)
            cylinder((x,19.034,h),.147,1.227,'graphite',7,'gold')
    box((15,26.091,h-.036),5.33,15.693,.46,'slate',0,'steel')
    for i in [-1.,1.]:
        box((15+i*2.38,26.121,h+.431),.224,15.67,.066,'line')
    for x in [8.41,21.59]:
        box((x,8.93,z),.43,.43,6.31,'nickel',0,'graphite')
        box((x,9.169,z+.57),.121,.081,4.971,'gold')
    for i in range(10):
        x=7.651+i*1.636
        box((x,7.06,-102.068),1.55,4.32,.167,'glass',0,'steel')
        box((x-.771,7.06,-101.982),.081,4.39,.147,'nickel')
    box((15,9.479,-102.043),17.58,.143,.087,'gold')
    box((15,4.129,-97.307),43.6,.89,.24,'planter',0,'steel')
    for i in range(5):
        box((15,15.125+i*.72,z+.212),3.12,.317,.034,'line')

    export('Entrance',40800.,False)
court()
write(base/'Entrance/pocket.json',plants)
save_assembly('Entrance','DropOff.blend')
