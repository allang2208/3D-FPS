"""Walkable-width ribbon alignment uses the original near bank knots. Metres, +Y to water."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
from random import Random
rnd=Random(28023)
Z=GROUND+.12
def site(x,u,z=0.):return frame(x,u,Z+z)
def shelf(a,b,start,end,offset,finish,step=2.8):
    n=max(1,math.ceil((b-a)/step))
    for k in range(n):
        s=a+(b-a)*k/n;t=a+(b-a)*(k+1)/n
        face([site(s,end,offset),site(t,end,offset),site(t,start,offset),site(s,start,offset)],finish)
def route(a,b):
    # Freestanding dual-use waterfront strip stays over the paving and leaves the railing clear.
    shelf(a,b,4.84,6.96,.031,'lagoon')
    for side in (4.8,6.94):shelf(a,b,side,side+.092,.048,'line')
    for j in range(math.ceil(a/6),math.floor(b/6)):
        x=j*6+.63
        shelf(x,x+2.14,5.84,5.923,.057,'line')
    for j in range(math.ceil(a/32),math.floor(b/32)):
        x=j*32+1.34
        for i in [0,1]:
            y=5.358+i*1.05;s=(-1.)**i
            for k in [0.,.62]:
                m=x+s*k
                for d in (-1.,1.):
                    A=site(m-.53*s,y+.281*d,.067);B=site(m,y,.067)
                    beam(A,B,.113,.032,'line')
    # Expansion bands and recessed strips on the water side.
    for i in range(math.ceil(a/10),math.floor(b/10)):
        x=i*10
        if x+8.6>b:continue
        shelf(x,x+.134,1.,4.69,.042,'slate')
        shelf(x,x+8.42,1.12,1.39,.043,'basalt')
        if i%3==1:shelf(x+.36,x+2.78,1.154,1.251,.067,'seaglass')
        if i%5==2:shelf(x+.15,x+.51,1.15,4.25,.057,'tile')
def kiosk(x,u,w,d,palette,high):
    a=math.radians(tangent(x));o=site(x,u,.065)
    def p(i,j,h):return turn(o,i,j,h,a)
    box(p(0,0,0),w+.44,d+.43,.21,'steel',a,'coal')
    box(p(0,0,.19),w-.13,d-.18,2.29,'graphite',a,'ink')
    box(p(0,d*.5-.04,.23),w,.085,.73,'cedar',a)
    for i in range(3):
        mid=w*(i-1)/3
        box(p(mid,d*.5,.98),w*.32,.105,1.13,'glass',a,'window' if i!=2 else 'mist')
        box(p(mid-w*.157,d*.5,.96),.112,.16,1.35,'coal',a)
    box(p(0,d*.5+.13,.98),w+.03,.54,.135,'reed',a)
    box(p(0,d*.5,2.19),w+.25,.19,.237,'coal',a,'bronzelight')
    box(p(0,0,2.48),w+.791,d+.705,.167,palette,a,'graphite')
    for j in (-1,1):
        box(p(0,j*(d*.5+.329),2.632),w+.76,.096,.093,'nickel',a)
        box(p(0,j*(d*.5+.38),2.589),w+.7,.067,.069,'gold'if high else 'cyan',a)
    for side in [-1,1]:box(p((w/2+.34)*side,0,2.639),.084,d+.74,.093,'steel',a)
    box(p(.17*w,-.131*d,2.642),1.32,.934,.379,'slate',a,'steel')
    cylinder(p(.17*w,-.131*d,3.019),.375,.087,'coal',9,'graphite')
    for j in range(3):
        box(p(.17*w,-.131*d+.137*(j-1),3.112),.543,.037,.02,'nickel',a)
    for j in range(4):
        box(p(-.31*w+j*.26,0,2.655),.085,d-.09,.056,'copper' if high else 'jade',a)
    for i in [-1,1]:
        box(p(i*(w*.5-.18),d*.5+.62,.16),.113,.113,2.38,'steel',a)
    for j in range(6):
        m=(j-2.5)*w/6.
        face([p(m-w/12,d*.5+.26,2.561),p(m+w/12,d*.5+.26,2.561),p(m+w/12,d*.5+1.53,2.19),p(m-w/12,d*.5+1.53,2.19)],'canopy' if (j%2 or high)else 'clay')
    box(p(0,d*.5+1.49,2.117),w,.07,.097,'bronzelight',a)
def canopy(x,u,r,mat,spin=0):
    o=site(x,u,.05)
    def p(t,h,f=1.):return turn(o,f*r*cos(t+spin),f*r*sin(t+spin),h,0)
    cylinder(o,.57,.71,'coal',8,'reed',.377)
    cylinder((o[0],o[1],Z+.76),.068,1.89,'steel',7)
    for j in range(8):
        a=j*pi*.25;b=a+pi*.25
        color='sail' if j%4==1 else mat
        face([p(a,2.612,.11),p(a,2.141),p(b,2.141),p(b,2.612,.11)],color)
        face([p(a,2.01),p(b,2.01),p(b,2.141),p(a,2.141)],mat)
        if j%2:beam(p(a,2.159),p(a,2.64,.103),.062,.047,'canopy')
    cylinder((o[0],o[1],Z+2.605),.176,.147,'copper',8,'bronzelight')
    for i in range(3):
        pos=p(i*2.11,.0,.735)
        box(pos,.433,.426,.436,'reed',spin+i*2.11,'copper')
def pavilion(x,u,width,style=0):
    o=site(x,u,.04);a=math.radians(tangent(x))
    def p(i,j,h):return turn(o,i,j,h,a)
    box(p(0,0,0),width,2.85,.16,'cedar',a,'basalt')
    for y in (-.96,.96):
        for i in (-1,1):box(p(i*(width*.5-.37),y,.16),.141,.172,2.74,'graphite',a)
        box(p(0,y,2.84),width+.35,.203,.2,'reed',a,'coal')
        box(p(0,y,3.047),width+.16,.073,.075,'bronzelight',a)
    box(p(0,-.85,.19),width-.94,.51,.46,'reed',a,'graphite')
    n=int(width/.45)
    for i in range(n):
        if i not in [3,4] or style==1:box(p((i-(n-1)*.5)*width/n,0,3.04),.292,3.19,.116,'reed' if style==1 else 'steel',a)
    box(p(width*.19,0,3.172),width*.49,2.87,.083,'glass',a,'jade')
    box(p(width*.19,1.468,3.161),width*.49,.061,.072,'seaglass',a)
    if style:box(p(-.5*width,.85,.32),.266,.324,3.78,'steel',a,'cyan')
def plant(x,u,r,h,seed):
    q=site(x,u,.063);spin=rnd.uniform(0,6)
    cylinder(q,r,.454,'basalt',9,'umber',r*.94)
    for c in range(3):
        t=spin+c*2.39
        p=(q[0]+.382*r*cos(t),q[1]+.34*r*sin(t),q[2]+.423)
        kind=['leaf','olive','pine','fern'][(seed+c)%4]
        shape=[]
        for k in range(7):
            a=t+k*2*pi/7;R=r*rnd.uniform(.37,.71)
            shape.append((p[0]+R*cos(a),p[1]+R*sin(a),p[2]+h*rnd.uniform(.18,.57)))
        for i,l in enumerate(shape):face([shape[i-1],l,(p[0],p[1],p[2]+h*(.72+.13*c))],kind if i%3 else 'leaf')
def mast(x,u,hi=3.64,side=1):
    o=site(x,u,.06)
    cylinder(o,.179,.51,'coal',6)
    cylinder(o,.084,hi,'steel',6,'nickel',.063)
    v=turn(o,.036,.856*side,hi,0)
    beam(turn(o,0,0,hi-.159,0),v,.166,.117,'steel')
    box((v[0],v[1],v[2]-.08),.325,.835,.157,'pearl',0.,'gold')
    cylinder((o[0],o[1],o[2]+1.17),.101,.319,'cyan',6)
def block(name,left,right,facilities):
    begin(name,site((left+right)*.5,5.))
    route(left,right)
    for x in range(math.ceil((left+4)/23)*23,int(right)-3,23):
        pos=x+rnd.uniform(-1.45,1.85)
        mast(pos,7.772,rnd.uniform(3.37,4.12))
        if x%3==0:
            for j in range(2):plant(pos-2.0+j*3.8,8.138,.581,.641,j+1)
    for j,k in enumerate(facilities):
        if k[0]=='counter':kiosk(*k[1:])
        elif k[0]=='shade':canopy(*k[1:])
        elif k[0]=='deck':pavilion(*k[1:])
        else:plant(*k[1:])
    export('Quay',57000.,False)
block('WestPier',-306,-146,[('deck',-259,11.,10.,1),('counter',-201,10.74,6.,3.3,'graphite',1)])
block('Steps',-146,-48,[('deck',-99,10.72,9.3,0),('counter',-61,10.64,6.4,3.,'jade',1),('shade',-67.,10.,1.64,'clay',.71)])
block('Market',-48,57,[('counter',-30,10.85,7.65,3.06,'jade',1),('shade',-24.5,10.21,1.55,'storm',.39),('shade',-20.73,10.38,1.73,'clay',1.29),('deck',-2.8,10.48,10.7,1),('plant',7.1,8.071,.719,1.,1),('plant',8.6,8.06,.602,.746,3),('counter',18.55,10.981,6.8,3.31,'graphite',0),('shade',24.52,10.3,1.82,'sail',2.33),('deck',42.,10.3,7.11,0)])
block('Transit',57,154,[('counter',66.7,10.41,8.103,3.14,'ochre',1),('shade',72.14,10.06,1.48,'storm',.23),('deck',91,10.4,8.16,1),('deck',124.,10.92,14.,0),('plant',136.,8.17,.786,.87,1)])
block('EastPier',154,331,[('deck',175,10.196,11.21,1),('counter',220,10.5,7.63,3.16,'jade',1),('deck',267,10.54,11.,0),('deck',288,11.2,9.51,1)])
save_assembly('Quay','Quayside.blend')
