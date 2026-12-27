"""Rebuild the two parking aprons, round the car silhouettes and replace the polygon crowns with foliage instances."""
from forms import *
from civic import land
prng=random.Random(177)
plantings=[]
def parkline(x,y):
    cylinder((x,y,land-.08),1.62,.401,'slate',14,'steel')
    cylinder((x,y,land+.323),1.481,.099,'nickel',14,'umber')
    for j in [0,1,3]:
        a=(j+.2)*pi*.5+.26*math.sin(2.*x)
        box((x+1.663*cos(a),y+1.663*sin(a),land+.27),1.514,.432,.364,'reed',a+pi*.5,'graphite')
def grove(x,y,size,shade):
    # Keep crowns off the travel lanes, using the existing split banks' HISM materials.
    base_z=land+.31 if x in (-129.,-119.,-109.,-87.,-94.) or x<64 and x>-65 or x in (64.,70.,85.,96.,115.,101.,130.,146.,156.,174.) else land+.17
    kind='TreeA' if shade=='maple' or (x,y)in [(78,8.76),(135.,18.22),(-119.,27.),(114.,17.96)] else 'TreeB'
    scale=size*(.386 if kind=='TreeA' else .871)
    if x<0 and -129.<=x<=-85.:scale*=.9
    plantings.append([x,y,base_z,kind,scale,prng.uniform(-180,180)])
    if abs(x+129.)>.1:
        for j in range(3):
            a=2.094*j+.93
            r=prng.uniform(.49,.826)
            cylinder((x+.73*cos(a),y+.73*sin(a),base_z-.12),r,.36,'leaf',6,['pine','olive','fern'][j],r*.79)
def car(x,y,a,m,surface_z=land+.218):
    o=(x,y,surface_z)
    def p(i,j,k):return turn(o,i,j,k,a)
    def ring(mid,l,w,z,b):
        return [p(mid+i,j,z)for i,j in [(-l+b,-w),(l-b,-w),(l,-w+b),(l,w-b),(l-b,w),(-l+b,w),(-l,w-b),(-l,-w+b)]]
    def skin(rings,body):
        for low,up in zip(rings,rings[1:]):
            for j in range(8):face([low[j-1],low[j],up[j],up[j-1]],body)
    low=ring(0,2.27,.887,.167,.233);body=ring(0,2.346,.976,.58,.281);hood=ring(-.036,2.252,.934,.844,.318)
    skin([low,body,hood],m);face(hood,m)
    rim=ring(-.166,1.665,.911,.852,.18)
    shade=ring(-.275,1.058,.776,1.417,.213)
    crown=ring(-.271,.978,.745,1.503,.24)
    skin([rim,shade],'ink');skin([shade,crown],m);face(crown,m)
    for s in (-1,1):
        for i in (-1,1):
            x0=1.456*i
            q=[p(x0+.345*cos(j*.7854),s*.988,.349+.345*sin(j*.7854))for j in range(8)]
            face(q if s<0 else q[::-1],'coal')
            hub=[p(x0+.196*cos(j*.7854),s*.995,.349+.196*sin(j*.7854))for j in range(8)]
            face(hub if s<0 else hub[::-1],'nickel')
            for j in range(5):
                def lip(t,r):return p(x0+r*cos(t*pi*.2),s*.999,.349+r*sin(t*pi*.2))
                arc=[lip(j,.347),lip(j,.398),lip(j+1,.398),lip(j+1,.347)]
                face(arc if s<0 else arc[::-1],'steel')
        beam(p(-.42,s*.91,.87),p(-.46,s*.775,1.423),.095,.108,m)
        beam(p(2.322,s*.253,.652),p(2.246,s*.817,.682),.157,.123,'salt')
        beam(p(-2.315,s*.24,.61),p(-2.206,s*.808,.636),.158,.097,'ember')
    if m!='ochre':roof(*p(-.294,0,1.517),1.298,1.071,'glass',a)
    roof(*p(0.,0.,-.012),4.338,1.928,'shadow',a)
def fore(x,y,a,paints):
    def p(i,j,z):return turn((x,y,land),i,j,z,a)
    box(p(0,0,-.019),24.2,4.502,.177,'slate',a,'basalt')
    box(p(0,0,.158),23.757,3.72,.031,'asphalt',a)
    for j in range(4):
        pos=-10.41+j*6.94
        roof(*p(pos,0,.207),.094,2.93,'line',a)
        for s in [-1,1]:roof(*p(pos,s*1.471,.21),.833,.085,'line',a)
    for i,m in enumerate(paints):
        u=(i-1)*6.94
        xx,yy,z=p(u+.168*sin(i*3.7+x),.18*math.sin(y+i),.0)
        car(xx,yy,a+.029*math.sin(x+i),m)
        box(p(u,-1.744,.185),3.427,.188,.175,'stone',a)
        box(p(u+2.093,-1.715,.174),.454,.376,1.467,'steel',a,'graphite')
        box(p(u+2.093,-1.715,1.494),.477,.399,.119,'cyan' if i%2 else 'bronzelight',a)
    for i in [-1,1]:
        box(p(i*11.535,0,.164),.796,3.005,.474,'planter',a,'stone')
        box(p(i*11.553,0,.64),.69,2.607,.245,'leaf',a)
def west():
    fore(-109.976,8.09,-.225,['nickel','jade','ochre'])
    # Pedestrian paving meets the shops without an exposed grass gap at their threshold.
    box((-105,4.113,land-.015),40.,5.55,.143,'basalt',-.203)
    for i in range(7):
        x=-124.+5.924*i;y=7.249-i*1.209
        roof(x,y,land+.14,5.713,3.78,'slate',-.203)
def east():
    fore(111.36,1.166,.0,['slate','fog','rose'])
    box((123.6,-2.423,land-.071),59.,4.33,.197,'basalt')
    for j in range(10):roof(97.45+5.84*j,-2.493,land+.146,5.778,3.819,'slate')
