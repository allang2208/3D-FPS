"""Tower edge corrections registered against RefinementV11. All below the playable level."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
rng=random.Random(722)
def flowering(x,y,z,r):
    cylinder((x,y,z),r*.81,r*1.16,'slate',9,'umber',r)
    for i in range(5):
        a=i*2.39+x
        t=r*rng.uniform(1.26,2.53)
        pt=Vector((x,y,z+r*.94));tip=pt+Vector((r*cos(a),r*sin(a),t))
        mid=pt.lerp(tip,.7)+Vector((0,0,r*.48))
        d=Vector((-sin(a),cos(a),.06))*r*.43
        face([pt,mid-d,tip,mid+d],'fern' if i%2 else 'olive')
        face([pt,mid+d,tip,mid-d],'leaf')
def balconies():
    begin('BayWindow',(15,1.2,-53))
    for floor in [2,7,12,17]:
        z=-97.35+floor*4.4+.515
        for side,mid in enumerate([1.875,28.125]):
            f=floor//5+side
            s=1-2*side
            a=mid-s*1.08
            box((a,2.217,z),1.205,.566,.434,'cedar',0,'slate')
            for j in [-1,0,1]:flowering(a+j*.408,2.23,z+.419,.229)
            if f%3!=1:
                cylinder((mid+.876*s,1.942,z),.163,.671,'steel',8)
                cylinder((mid+.876*s,1.942,z+.67),.399,.094,'reed',12)
                cylinder((mid+.876*s,1.942,z+.76),.102,.138,'bronzelight',7)
                for i in [-1,1]:
                    box((mid+.876*s+.69*i,1.992,z),.411,.444,.411,'cedar',i*.08,'graphite')
            else:
                box((mid+.89*s,1.67,z),1.592,.737,.458,'indigo',0,'cedar')
                box((mid+.89*s,1.38,z+.431),1.611,.161,.52,'jade')
                flowering(mid+1.93*s,1.991,z,.294)
            if f%3==0:
                for j in range(5):
                    q=mid+(j-2)*.79;u=.396
                    face([(q-u,1.31,z+3.02),(q+u,1.31,z+3.02),(q+u,2.73,z+2.59),(q-u,2.73,z+2.59)],'storm' if j%2 else 'indigo')
                box((mid,2.704,z+2.523),3.941,.096,.122,'steel',0,'jade')
            box((mid,2.718,z-.153),4.493,.081,.066,'bronzelight'if f%2 else 'seaglass')
    for sign,x in [(-1,-5.86),(1,35.86)]:
        for i in range(8):
            z=-95.7+i*11.64
            box((x,1.845,z),.372,.36,10.46,'steel',0,'graphite')
            box((x,2.041,z+.32),.071,.063,3.61 if i%3 else 6.93,'seaglass')
            box((x,1.725,z+.434),.81,.598,.218,'copper')
    export('Porch',34500.,False)
def arc(cx,cy,rx,ry,ox,oy,h,color):
    for i in range(47):
        a=pi*2*i/47;b=(i+1)*2*pi/47
        def p(t,x,y):return cx+cos(t)*x,cy+sin(t)*y,h
        face([p(a,rx,ry),p(b,rx,ry),p(b,ox,oy),p(a,ox,oy)],color)
def court():
    begin('Landing',(15,10,-107.))
    z=GROUND
    h=z-.22
    # Entrance paving, gardens, service lay-by, and the porch roof.
    box((15,11.94,h-.03),54.,14.63,.281,'stone',0,'basalt')
    arc(15.,12.62,26.19,6.237,17.24,2.19,z+.128,'asphalt')
    arc(15.,12.62,26.18,6.236,25.69,6.043,z+.152,'slate')
    arc(15.,12.62,17.61,2.341,17.34,2.201,z+.151,'tile')
    box((15.,12.58,z),26.23,3.32,.441,'planter',0,'steel')
    for j in range(9):
        x=4.18+j*2.696
        cylinder((x,12.65,z+.406),1.01,.371,'slate',9,'leaf',.871)
        cylinder((x,12.65,z+.771),.886,.617+.207*cos(j*2.1),'fern' if j%3 else 'olive',9,'leaf',.604)
    for sign in (-1.,1.):
        c=15+sign*12.39
        box((c,20.513,h),22.24,2.88,.234,'tile',0,'slate')
        box((c,20.478,h+.255),21.84,.19,.078,'seaglass')
        for i in range(5):
            x=15.+sign*(3.68+4.42*i)
            cylinder((x,19.034,h),.147,1.227,'graphite',7,'gold')
    box((15,26.091,h-.036),5.33,15.693,.382,'slate',0,'steel')
    for i in [-1.,1.]:
        box((15+i*2.38,26.121,h+.346),.224,15.67,.066,'line')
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
        box((15,15.125+i*.72,z+.193),3.12,.317,.034,'line')
    export('Porch',40800.,False)
if __name__=='__main__':
    balconies();court()
    save_assembly('Porch','LowerBalconies.blend')
