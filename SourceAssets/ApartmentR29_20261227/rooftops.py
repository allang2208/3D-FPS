"""Shore-following terraces. Compute each block against the real bank, keeping the canal and the existing promenade clear."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forms import *
from random import Random
rng=Random(22184)
z0=GROUND-.22
def at(x,v,z=0.):return frame(x,v,z0+z)
def strip(a,b,v,w,h,mat,step=11):
    n=math.ceil((b-a)/step)
    for j in range(n):
        i=a+(b-a)*j/n;k=a+(b-a)*(j+1)/n
        face([at(i,w,h),at(k,w,h),at(k,v,h),at(i,v,h)],mat,[(i*.04,w),(k*.04,w),(k*.04,v),(i*.04,v)])
def boulevard(a,b):
    strip(a,b,23.,41.2,.083,'stone')
    strip(a,b,26.5,38.3,.148,'roadway')
    strip(a,b,26.0,26.52,.17,'chalk')
    strip(a,b,38.35,38.94,.17,'slate')
    for j in range(math.ceil(a/38.),math.floor(b/38.)):
        station=38.*j
        for side in ([26.,38.8]if (j%2==0 and abs(station)<470.)else [26.]):
            pos=at(station,side,.04);ang=math.radians(tangent(station))
            box(pos,.245,.245,6.566,'graphite',ang)
            r=turn(pos,0,-.88 if side<30 else .88,6.519,ang)
            box(r,.489,2.13,.214,'gold'if j%4 else 'salt',ang)
        if abs(station)<605. and j%4:
            # staggered islands with staggered crown heights, deliberately below the line of the upper roofs
            for i in range(2):
                pos=at(station+5.9*i+3.,21.5,.03)
                cylinder(pos,.215,2.68,'cedar',5)
                x,y,z=pos;rad=rng.uniform(1.82,3.5);high=rng.uniform(2.6,4.5)
                cylinder((x,y,z+2.5),rad*.46,high*.54,'pine',7,'leaf',rad)
                cylinder((x,y,z+2.5+high*.54),rad,high*.46,rng.choice(['leaf','olive','fern']),7,'leaf',rad*.54)
        if j%4==2:
            strip(station+5.,station+13.,12.5,26.,.23,'slate')
            strip(station+6.,station+12.,38.4,56.,.231,'basalt')
def block(o,a,w,d,h,finish,style,near,lit):
    def p(i,j,k):return turn(o,i,j,k,a)
    def plate(x,y,z,u,v,t,top,side=None):box(p(x,y,z),u,v,t,top,a,side)
    def mass(x,y,z,wx,dy,height,coat,corn=1.75,top='roof'):
        u=wx*.5;v=dy*.5;c=min(corn,u*.32,v*.32)
        xy=[(-u+c,-v),(u-c,-v),(u,-v+c),(u,v-c),(u-c,v),(-u+c,v),(-u,v-c),(-u,-v+c)]
        r1=[p(x+i,y+j,z)for i,j in xy]
        r2=[p(x+i,y+j,z+height)for i,j in xy]
        for j in range(8):face([r1[j-1],r1[j],r2[j],r2[j-1]],coat)
        face(r2,top)
    plinth=5.45 if near else 6.8
    if near:plate(0,0,-.15,w+3.43,d+4.738,.37,'slate','basalt')
    mass(0,0,.18 if near else -.31,w,d,plinth,'retail',2.3)
    h0=plinth+(.18 if near else -.31)
    if near:
        plate(.0,d*.50,h0-.965,w*.85,2.797,.323,'graphite','bronzelight')
        for j in range(4):plate((j-1.5)*w*.224,d*.5+.854,.203,.291,.301,h0-1.11,'steel')
        plate(-w*.223,d*.5+1.445,h0-.645,w*.385,.368,.514,lit)
    step=1.234 if style!=2 else 2.97
    cx=0;cy=0
    rw=w-step;rd=d-step
    if style in (0,2,4)and h>17:
        split=max(h0+4.86,h*.515)
        mass(0,0,h0,rw,rd,split-h0,finish,1.8,'slate')
        if near:plate(0,rd*.5-.069,split-.606,rw-.52,.391,.47,'steel')
        h0=split;cx=.098*w;cy=-.113*d
        rw*=.738;rd*=.675
    mass(cx,cy,h0,rw,rd,h-h0,finish,2.08,'roof' if style%2 else 'service')
    if near or style==1:
        plate(cx,cy,h-.073,rw+.26,rd+.26,.406,'slate','steel')
        plate(cx-.067*rw,cy+.5*rd+.154,h-.133,rw*.71,.286,.264,lit)
        if near:
            for side0 in (-1,1):
                # Offset pressure caps at the service core on each street frontage.
                plate(cx+side0*(rw*.5+.071),cy+rd*.321,h0,.232,.46,h-h0+.25,'graphite')
                if style in (1,3):
                    plate(cx+side0*(rw*.5+.215),cy+rd*.321,h0+.68,.088,.262,max(.46,h-h0-1.4),'bronzelight')
        for s in [-1,1]:
            plate(cx+s*rw*.482,cy,h+.256,.263,rd*.95,.536,'nickel','graphite')
            if near:plate(cx+s*rw*.28,cy+rd*.48,h0,.641,.932,h-h0+.846,'steel','graphite')
        if style==3 and near:
            for z in range(int(h0)+5,int(h),5):plate(cx,cy+rd*.5,z,rw*.79,1.943,.257,'stone','steel')
        if style==4:
            plate(cx-rw*.443,cy+rd*.483,h0,1.67,1.61,h-h0+2.2,'graphite',lit)
        if near:
            plate(cx,cy,h+.435,rw*.465,rd*.49,1.754,'service','graphite')
            for j in [-1,1]:
                xpos=cx+j*.115*rw
                if style%3:
                    cylinder(p(xpos,cy, h+2.192),1.48,.77,'steel',10,'coal')
                    cylinder(p(xpos,cy,h+2.97),.585,.095,'graphite',8)
                else:
                    plate(xpos,cy,h+2.15,rw*.15,rd*.34,.861,'nickel','slate')
                    for k in range(4):plate(xpos,cy+(k-1.5)*.071*rd,h+3.02,rw*.114,.19,.067,'coal')
            for i in range(4):plate(cx+rw*.342,cy+rd*(i-1.5)*.183,h+.425,rw*.119,rd*.144,.208,'glass')
            # Different maintenance layouts on the visible roofs. Curb, return pipe,
            # inspection pads, inlet baffles and protected glazed cell dividers.
            plate(cx+rw*.383,cy,h+.43,.16,rd*.79,.195,'steel')
            for j in range(3):
                plate(cx+rw*.343,cy+(j-1)*rd*.182,h+.646,rw*.146,.105,.062,'steel')
            plate(cx+rw*.266,cy+.267*rd,h+.431,.445,rd*.209,.33,'steel','graphite')
            plate(cx+rw*.201,cy+.371*rd,h+.432,rw*.149,.519,.328,'steel','graphite')
            plate(cx-.268*rw,cy+.326*rd,h+.433,.985,1.591,.197,'nickel','graphite')
            plate(cx-.268*rw,cy+.326*rd,h+.631,.731,1.223,.088,'steel')
            if style%3:
                for sign in [-1,1]:
                    for bar in [-1,0,1]:
                        plate(cx+sign*.115*rw,cy+bar*.557,h+3.091,2.29-.362*abs(bar),.132,.093,'nickel')
            if style in (2,4):
                plate(cx-rw*.346,cy-rd*.341,h+.41,.218,.218,6.55,'nickel')
                plate(cx-rw*.346,cy-rd*.341,h+6.93,.341,.311,.41,'ember')
        else:plate(cx,cy,h+.337,rw*.51,rd*.635,2.4,'service','graphite')
def row(name,a,b,step,near,limit):
    begin(name,at((a+b)*.5,55.),'District')
    boulevard(a,b)
    n=int((b-a)/step)
    for i in range(n):
        station=a+(i+.5)*(b-a)/n+rng.uniform(-1.6,1.6)
        if i%6==2 and not near:continue
        angle=math.radians(tangent(station));depth=rng.uniform(20.,27.) if near else rng.uniform(27.,44.)
        width=rng.uniform(.55,.824)*step
        origin=at(station,45.1+depth*.5+rng.uniform(0,6.73),0)
        style=rng.randrange(5)
        floor_count=rng.choice([3,4,5,7,9,11] if near else [5,8,9,13,15,19])
        height=3.51*floor_count+3.48
        accent=rng.choice(['seaglass','bronzelight','bronzelight','seaglass','lilac'])
        if near and i%5==2:height*=1.32
        block(origin,angle,width,depth,height,rng.choice(['ivory','oyster','teal','brick','blue','facade']),style,near,accent)
        if i%3!=2:
            x=station+step*.071
            tier=rng.choice([34,49,68,76,83,93,111,118])
            if i%4==0:tier*=1.21
            block(at(x,124+rng.uniform(-8.,11.)),angle,min(39.,.776*step),31.,tier,rng.choice(['teal','facade','blue','oyster']),rng.choice([0,1,2,4]),False,'seaglass' if i%3 else 'bronzelight')
    export('Terraces',limit,False)
if __name__=='__main__':
    row('WestBlocks',-557,-133,42.,True,143000)
    row('EastBlocks',163,587,42.,True,143000)
    save_assembly('Terraces','UtilityRoofs.blend')
