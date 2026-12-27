"""Physical shuttle silhouettes. Four lanes, no per-car actor, tick, or light."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
import forms
from random import Random
rnd=Random(86)
h=GROUND-.22+.16
def vehicle(central,extent,t,way,body,long):
    x=central+extent*(2*t-1.)
    v=29.58 if way>0 else 35.27
    o=frame(x,v,h)
    yaw=math.radians(tangent(x))+(0 if way==1 else pi)
    length=7.69 if long else rnd.uniform(4.23,4.81)
    width=2.28 if long else 1.934
    height=2.824 if long else rnd.uniform(1.49,1.72)
    baseH=.94 if long else .873
    def p(i,j,z):return turn(o,i,j,z,yaw)
    def quad(points,m):
        faces=[p(*c)for c in points]
        face(faces,m,None,[(c[0],c[1],t*(1 if central>0 else -1),v*way)for c in points])
    def band(b,z1,z2,r1,r2,w1,w2,finish,roofMat=None):
        def rim(u,w,z):
            c=.25
            return [(b+i,j,z)for i,j in [(-u+c,-w),(u-c,-w),(u,-w+c),(u,w-c),(u-c,w),(-u+c,w),(-u,w-c),(-u,-w+c)]]
        aa=rim(r1,w1,z1);bb=rim(r2,w2,z2)
        for i in range(8):
            quad([aa[i-1],aa[i],bb[i],bb[i-1]],finish)
        if roofMat:quad(bb,roofMat)
    a=length*.5;w=width*.5
    band(0,.119,baseH,a-.109,a,w-.066,w,body,body)
    band(-.157,baseH-.011,height-.098,a-.312 if long else a-.711,a-.424 if long else a-1.398,w*.949,w*.794,'ink',body)
    band(-.157,height-.099,height,a-.424 if long else a-1.398,a-.457 if long else a-1.477,w*.794,w*.739,'nickel',body)
    if long:band(-.456,height,height+.199,a*.432,a*.429,.595,.584,'graphite','steel')
    for k in [-1.,1.]:
        for lamp in [-1.,1.]:
            i=(a+.006)*lamp
            m='pearl'if lamp>0 else 'ember'
            j=w*.625*k
            pts=[(i,j-.284,.51),(i,j+.284,.51),(i,j+.284,.714),(i,j-.284,.714)]
            quad(pts if lamp>0 else pts[::-1],m)
            x0=.704*a*lamp
            pts=[(x0-.323,k*(w+.021),.01),(x0+.323,k*(w+.021),.01),(x0+.362,k*(w+.021),.482),(x0-.362,k*(w+.021),.482)]
            quad(pts if k<0 else pts[::-1],'coal')
        pts=[(-.831*a,k*.953*w,baseH+.016),(.546*a,k*.953*w,baseH+.016),(.546*a,k*.953*w,baseH+.091),(-.831*a,k*.953*w,baseH+.091)]
        quad(pts if k<0 else pts[::-1],'seaglass' if long else 'nickel')
    if long:
        quad([(a-.538,-.73,height+.016),(a-.38,-.73,height+.016),(a-.38,.73,height+.016),(a-.538,.73,height+.016)],'cyan')
    else:
        quad([(-.657,-.558,height+.016),(.242,-.558,height+.016),(.242,.558,height+.016),(-.657,.558,height+.016)],'glass')
for central,extent,label in [(-343.,193.,'West'),(365.,195.,'East')]:
    begin(label+'Loop',frame(central,32.),'Drive')
    for sign in [-1,1]:
        for j,t in enumerate([.034,.156,.226,.339,.532,.793,.879]):
            vehicle(central,extent,t+rnd.uniform(-.025,.025),sign,rnd.choice(['steel','fog','jade','ochre','nickel','stone','rose']),j==1 or j==5)
    export('Routes',93600.,False)
    begin(label+'Arc',frame(central,32.))
    for endpoint in [central-extent,central+extent]:
        o=frame(endpoint,32.4,h);a=math.radians(tangent(endpoint))
        p=lambda i,j,z:turn(o,i,j,z,a)
        for i in [-4.4,4.4]:
            for j in [-6.09,6.09]:
                box(p(i,j,0.),.682,.58,5.264,'steel',a)
        box(p(0.,0.,4.837),12.19,14.9,.784,'graphite',a,'steel')
        for j in [-1,1]:
            box(p(0.,7.411*j,5.404),12.299,.212,.242,'seaglass',a)
            box(p(j*6.09,0.,5.043),.116,11.267,.247,'bronzelight',a)
        for i in range(6):box(p((i-2.5)*1.866,0.,5.613),1.623,13.649,.197,'glass',a)
    export('Routes',141000.,False)
save_assembly('Routes','ShoreTransit.blend')
