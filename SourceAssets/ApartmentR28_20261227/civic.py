"""Shared road datum. No blockers on street splines. All props use previously empty pavement."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
from random import Random
rng=Random(8072)
road=GROUND
side=road+.15
land=GROUND-.22
def bed(x,y,length,depth,angle=0.,z=side,var=0):
    corner=(x,y,z)
    def local(dx,dy,h):return turn(corner,dx,dy,h,angle)
    box(local(0,0,-.057),length,depth,.45,'steel',angle,'basalt')
    box(local(0,0,.39),length+.068,depth+.068,.132,'chalk',angle,'stone')
    box(local(0,0,.52),length-.22,depth-.22,.023,'umber',angle)
    for i in range(max(2,int(length/1.03))):
        ox=length*((i+.49)/max(2,int(length/1.03))-.5)
        sign=rng.choice([1,-1])
        r=min(.74,depth*.46)*rng.uniform(.49,1.03);h=rng.uniform(.23,.88)
        base=local(ox,rng.uniform(-.118,.118),.539)
        bush(base,r,h,rng.choice(['leaf','pine','maple' if var else 'olive','fern']))
    if length>3:
        box(local(-length*.18,depth*.5,.39),length*.41,.074,.058,'bronzelight',angle)
def bush(o,r,h,shade):
    x,y,z=o
    rings=[]
    for i,(k,f)in enumerate([(.53,.0),(1.,.48),(.75,.85)]):
        points=[]
        for j in range(7):
            a=j*2*pi/7+.42*i
            points.append((x+cos(a)*k*r*rng.uniform(.8,1.17),y+sin(a)*k*r*rng.uniform(.81,1.15),z+f*h*rng.uniform(.79,1.14)))
        rings.append(points)
    for j in range(7):
        for a,b in zip(rings,rings[1:]):face([a[j-1],a[j],b[j],b[j-1]],shade if rng.random()<.69 else 'leaf')
        face([rings[2][j-1],rings[2][j],(x,y,z+h*1.04)],shade)
def grove(x,y,size,shade='fern'):
    o=(x,y,land-.1)
    cylinder(o,.173*size,2.91*size,'cedar',7,'cedar',.096*size)
    for j in range(4):
        a=pi*.5*j+x/9.7
        pos=(x+.89*size*cos(a),y+.829*size*sin(a),land+size*rng.uniform(2.33,3.83))
        beam((x,y,land+1.72*size),pos,.153*size,.138*size,'cedar')
        bush(pos,1.196*size,1.671*size,shade if j!=1 else 'leaf')
    bush((x,y,land+3.708*size),1.281*size,1.592*size,shade)
def shuttle_stop(o,a,length,main='jade'):
    def p(x,y,h):return turn(o,x,y,h,a)
    box(p(0,0,-.06),length,2.72,.272,'stone',a,'slate')
    for side0 in (-1,1):
        for j in [-.398,0,.398]:box(p(j*length,side0,0.),.198,.181,3.151,'graphite',a)
    for j in (-1,1):
        box(p(j*.206*length,-1.,.48),length*.337,.135,2.324,'glass',a,'mist')
        box(p(j*.23*length,-.57,.287),length*.235,.67,.496,'reed',a,'coal')
    box(p(.32*length,.906,.231),1.03,.245,2.654,'coal',a,'mist')
    for j in range(3):box(p(.335*length,1.05,1.81+.19*j),.638,.08,.077,'cyan',a)
    box(p(0,0,3.103),length+.453,3.417,.213,'nickel',a,main)
    box(p(0,0,3.314),length-.187,3.12,.063,'ink',a)
    for j in range(7):
        for k in (-1,1):
            box(p((j-3)*length*.136,k*.756,3.372),length*.125,1.323,.042,'glass',a)
        box(p((j-3.5)*length*.136,0,3.389),.064,2.99,.066,'steel',a)
    box(p(0,1.713,3.26),length+.416,.12,.103,'gold',a)
    box(p(-length*.346,0,3.44),length*.204,2.98,.14,main,a)
    for j in range(3):
        box(p(-length*.346+(j-1)*.36,.38,3.581),.16,1.483,.044,'line',a+.15)
def parkline(x,y,h=land):
    box((x,y,h-.023),3.613,3.613,.163,'basalt',pi*.25)
    cylinder((x,y,h+.141),1.464,.214,'steel',12,'umber')
    cylinder((x,y,h+.361),1.353,.095,'slate',12,'olive')
    for j in [0,2,4]:
        a=2*pi*j/5
        box((x+1.711*cos(a),y+1.711*sin(a),h+.13),1.99,.479,.436,'cedar',a+pi*.5,'slate')
def post(x,y,z,spin,high=5.3):
    o=(x,y,z)
    p=lambda dx,dy,dz:turn(o,dx,dy,dz,spin)
    box(p(0,0,-.094),.301,.316,high-.12,'steel',spin)
    box(p(0,0,high-.222),.256,.267,.204,'seaglass',spin)
    box(p(.65,0,high),1.65,.322,.182,'steel',spin,'pearl')
    box(p(1.011,0,high+.178),.912,.264,.053,'gold',spin)
def circuit(a,b,c,d,t):
    f=1.-t
    return tuple(f**3*i+3*f*f*t*j+3*f*t*t*k+t**3*l for i,j,k,l in zip(a,b,c,d))
def walk(points,width,z=land+.083):
    a,b,c,d=points
    bands=[(-1.,-.914,'chalk'),(-.914,-.854,'steel'),(-.854,.87,'slate'),(.87,1.,'stone')]
    def at(t,k):
        x,y=circuit(*points,t)
        i,j=circuit(*points,t+.001)
        angle=atan2(j-y,i-x)
        return x-sin(angle)*k*width*.5,y+cos(angle)*k*width*.5,z
    for j in range(31):
        s=j/31.;t=(j+1)/31.
        for k,l,m in bands:
            if j%8==3 and k==-.914:m='bronzelight'
            face([at(s,k),at(t,k),at(t,l),at(s,l)],m)
def bike(x,y,a,t):
    p=lambda i,j,k:turn((x,y,side+.02),i,j,k,a)
    for i in [-.658,.657]:
        for j in range(8):
            def wheel(g):return p(i+.344*cos(g*pi*.25),0,.344+.344*sin(g*pi*.25))
            u=wheel(j);v=wheel(j+1)
            delta=Vector((0,.047,.012))
            face([Vector(u)-delta,Vector(v)-delta,Vector(v)+delta,Vector(u)+delta],'coal')
    beam(p(-.658,0,.318),p(-.07,0,.657),.128,.117,t)
    beam(p(-.071,0,.66),p(.459,0,.727),.117,.134,t)
    beam(p(.647,0,.32),p(.381,0,1.053),.076,.089,'graphite')
    box(p(.39,0,1.016),.119,.631,.082,'steel',a)
    box(p(-.194,0,.791),.387,.182,.153,'coal',a)
def station():
    begin('Corner',(-65,-48,side))
    shuttle_stop((-73.7,-20.9,side),pi*.5,12.7)
    shuttle_stop((-108.,-94.1,side),0.,12.35,'ochre')
    for x,y in [(-74.3,-32.),(-74.3,-9.),(-58.13,-36.),(-58.4,-61.)]:
        bed(x,y,5.69,1.84,pi*.5)
    for i in range(7):
        y=-14.9-i*1.198
        box((-59.03,y,side),.534,.411,.97,'steel',0,'jade')
        if i not in [1,5]:bike(-58.22,y,rng.uniform(-.26,.39),rng.choice(['jade','ochre','nickel']))
    for i in (-9,-33,-53):post(-62.1,i,side,pi)
    for i in range(2):
        box((-40.19+i*8.21,-89.51,side),.547,.536,1.663,'graphite',0,'steel')
        box((-40.19+i*8.21,-89.51,side+1.62),.632,.621,.147,'cyan')
    for j in range(5):
        box((-75.51,-6.14+j*1.36,side),.326,.256,.89,'steel',0,'steel')
    for x in (-121,-87,-51,-16,24,60):
        if x not in (-87,24):bed(x,-94,5.1,1.4,0,side,1)
    export('Precinct',56700.,False)
if __name__=='__main__':
    station()
    begin('WestArcade',(-41,-12,land))
    walk([(-52.,9.),(-41.,7.),(-24.1,29.),(-.32,35.2)],4.6)
    walk([(-50.,-63.),(-22.,-54.),(-50.,-7.),(-36.,16.8)],4.19,land+.093)
    for j,(x,y) in enumerate([(-46,-37),(-31,-21),(-29,-10),(-46,-7),(-30,10),(-23,16),(-39,24)]):
        parkline(x,y);grove(x,y,rng.uniform(1.04,1.49),'maple'if j in [1,4]else 'fern')
    for x,y in [(-43,-48),(-36,-30),(-48,-12),(-37,12),(-22,19)]:post(x,y,land,.24)
    export('Precinct',49700.,False)
    begin('EastWalk',(106,-12,land))
    walk([(43.,33.2),(64.,18.),(96.,5.),(112.,-66.)],5.82)
    walk([(73.,-71.),(75.,-32.),(91.,11.),(161.,21.)],4.41,land+.12)
    for j,(x,y) in enumerate([(64,12),(70,8),(77,14),(96,-12),(115,-35),(109,-7),(130,8),(146,11),(156,16),(174,23)]):
        parkline(x,y);grove(x,y,rng.uniform(.81,1.58),'olive' if j%3 else 'maple')
    for x,y in [(59,28),(91,8),(103,-28),(118,13),(148,19)]:post(x,y,land,1.91)
    shuttle_stop((126.,4.,land),.23,15.96,'jade')
    export('Precinct',52000.,False)
    save_assembly('Precinct','Arrival.blend')
