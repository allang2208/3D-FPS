"""Tie the two road widths to the measured terminal cross sections and extend the cycle path."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
from civic import bed,post,land
def blend(west):
    x= -133. if west else 163.
    qx,qy=(-128.,19.146) if west else (156.,8.867)
    outer=frame(x+(-1. if west else 1.),32.4)
    w=5.82 if west else 5.9
    def p(k,v,z):
        edge=frame(x+(-1. if west else 1.),32.4-v)
        return (edge[0]*(1.-k)+qx*k,edge[1]*(1.-k)+(qy+v)*k,land+z)
    for lo,hi,z,mat in [(-8.91,8.91,.176,'stone'),(-w,w,.197,'asphalt'),(-5.51,-5.36,.222,'line'),(5.36,5.51,.222,'line')]:
        pts=[p(0,lo,z),p(1,lo,z),p(1,hi,z),p(0,hi,z)]
        face(pts if west else pts[::-1],mat)
    for i in range(11):
        v=-4.748+.917*i
        pts=[p(.16,v,.242),p(.617,v,.242),p(.617,v+.441,.242),p(.16,v+.441,.242)]
        face(pts if west else pts[::-1],'line')
    for sign in (-1,1):
        pos=p(.719,sign*6.24,.16)
        cylinder(pos,.146,3.867,'graphite',6)
        box((pos[0],pos[1],pos[2]+3.376),.35,.531,.733,'coal',0.,'steel')
        box((pos[0],pos[1],pos[2]+3.612),.365,.547,.177,'ember' if sign<0 else 'cyan')
def promenade(a,b):
    n=math.ceil((b-a)/7.)
    for j in range(n):
        x=a+(b-a)*j/n;y=a+(b-a)*(j+1)/n
        for lo,hi,z,m in [(4.84,6.96,.151,'lagoon'),(4.76,4.91,.168,'line'),(6.87,7.03,.168,'line')]:
            face([frame(x,hi,GROUND+z),frame(y,hi,GROUND+z),frame(y,lo,GROUND+z),frame(x,lo,GROUND+z)],m)
        if j%3!=2:continue
        pole=frame(x,7.83,GROUND+.121)
        cylinder(pole,.134,4.18,'steel',6,'gold')
        box((pole[0],pole[1]+.396,pole[2]+4.18),.391,1.164,.239,'gold')
for west in [True,False]:
    sign=-1 if west else 1
    begin('WestMerge' if west else 'EastMerge',(sign*123,16,land))
    blend(west)
    if west:promenade(-634.,-306.)
    else:promenade(331.,636.)
    for j in range(8):
        x=(-127 if west else 80)+j*7.77
        y=(20.312-.227*(x+133.)if west else 8.85)
        roof(x,y,land+.239,2.48,.159,'line',-.217 if west else 0.)
    # Curb-mounted guide lights also give the merging lanes a visible edge at night.
    for j in range(13):
        x=(-130. if west else 82.)+j*(4.14 if west else 6.37)
        v=(20.312-.227*(x+133.)+6.98*(1.-.031*j) if west else 15.466)
        box((x,v,land+.21),1.368,.153,.117,'seaglass' if j%4 else 'bronzelight',-.213 if west else 0.)
    export('Join',86500.,False)
begin('PocketWalk',(11,18,land))
for i in range(5):
    x=-3.+i*8.451
    box((x,18.31,land+.32),3.241,.419,.441,'reed',0,'slate')
    box((x,18.586,land+.695),3.05,.148,.149,'bronzelight')
for x,y in [(-11.,27.),(2.,26.),(28.,24.),(42.,23.)]:
    bed(x,y,4.321,1.371,-.31,land+.248,1)
for x in (-2.78,8.54,23.11,31.31):post(x,23.12,land,-1.44,3.876)
export('Join',39200.,False)
save_assembly('Join','StreetReturns.blend')
