"""Household fittings in centimetres. Fixed, non-interactive assemblies."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from architecture import *
from math import exp
def rounded(w,d,r,n=6):
    r=min(r,w*.498,d*.498)
    return [(cx+r*cos((i+j/n)*pi*.5),cy+r*sin((i+j/n)*pi*.5))
        for i,(cx,cy) in enumerate([(w/2-r,d/2-r),(-w/2+r,d/2-r),(-w/2+r,-d/2+r),(w/2-r,-d/2+r)]) for j in range(n+1)]
def loft(x,y,rings,m,n=6,tilt=0,fold=0):
    prev=None
    for z,w,d,r in rings:
        shape=rounded(w,d,r,n)
        def pt(p):
            u,v=p
            pinch=fold*(sin(3.2*v+z*.087)*sin(.64*z+u*.36)+.67*sin(1.7*u+.29*z)*sin(.71*v))
            return (x+u+pinch*u/w,y+v+tilt*(z-rings[0][0])+pinch*v/d,z)
        vs=[pt(p) for p in shape]
        if prev:
            for i in range(len(vs)):
                face([prev[i-1],prev[i],vs[i],vs[i-1]],m,True)
        else:face(vs[::-1],m)
        prev=vs
    face(prev,m)
def stone(x,y,z,w,d,h,r,m,n=7,edge=.7):
    e=min(edge,h*.28,r*.42)
    loft(x,y,[(z,w-2*e,d-2*e,r-e),(z+.35*e,w-.52*e,d-.52*e,r-.26*e),(z+e,w,d,r),
             (z+h-e,w,d,r),(z+h-.35*e,w-.52*e,d-.52*e,r-.26*e),(z+h,w-2*e,d-2*e,r-e)],m,n)

from random import Random
random=Random(24063)
def turn(x,y,z,profile,material_name,seg=18,scale_y=1.,flutes=0.,bend=0.):
    prev=None
    distance=0.
    for i,(r,h) in enumerate(profile):
        points=[]
        for j in range(seg):
            t=j*2*pi/seg;R=r*(1.+flutes*((j%2)*2-1.))
            points.append((x+cos(t)*R+bend*h,y+scale_y*sin(t)*R,z+h))
        if not i:face(points[::-1],material_name)
        else:
            ds=math.dist(profile[i],profile[i-1])
            for j in range(seg):
                b=(j+1)%seg
                aa=2*pi*max(.1,r,profile[i-1][0])/seg
                uv=[(u*.01,v*.01)for u,v in [(aa*j,distance),(aa*(j+1),distance),(aa*(j+1),distance+ds),(aa*j,distance+ds)]]
                face([prev[j],prev[b],points[b],points[j]],material_name,not flutes,uv)
            distance+=ds
        prev=points
    face(prev,material_name)
def cylinder(x,y,z,r,h,m,n=14):
    turn(x,y,z,[(r,0),(r,h)],m,n)
def ring(p,axis,ru,rv,th,m,n=20):
    a=Vector(axis).normalized()
    ax=Vector((0,0,1)).cross(a)
    if ax.length<.1:ax=Vector((1,0,0))
    ax.normalize();ay=a.cross(ax)
    def point(t):return Vector(p)+ru*ax*cos(t)+rv*ay*sin(t)
    for j in range(n):beam(point(j*2*pi/n),point((j+1)*2*pi/n),th,th,m,0)
def stack(x,y,z,w,d,colors,angle=0,vertical=False):
    for i,m in enumerate(colors):
        t=angle+i*.073;u=Vector((cos(t),sin(t),0));v=Vector((-sin(t),cos(t),0))
        span=w*(1.-i*.045);H=2.64+i*.38
        if vertical:
            p=Vector((x+i*3.71,y,z+d*.5))
            box(p,(3.38,w,d),m,.24)
            for dz in [-d*.36,d*.18,d*.32]:box(p+Vector((0,w*.502,dz)),(2.7,.15,.66),'Paper',0)
        else:
            p=Vector((x,y,z+H/2))
            beam(p-u*span*.5,p+u*span*.5,d,H-.47,'Paper',.18)
            for dz in [-1,1]:
                f=p+Vector((0,0,dz*(H/2-.137)))
                beam(f-u*(span*.5+.22),f+u*(span*.5+.22),d+.59,.273,m,.09)
            q=p-v*d*.5
            beam(q-u*(span*.5+.15),q+u*(span*.5+.15),.65,H,m,.28)
            for a in [-.37,-.33,.32]:beam(q+u*span*a-v*.34-Vector((0,0,H*.39)),q+u*span*a-v*.34+Vector((0,0,H*.39)),.16,.35,'Bronze',0)
            z+=H
    return z
def flask(x,y,z,r,h,m='Celadon',cap='Black',n=20):
    turn(x,y,z,[(r*.86,0),(r,.045*h),(r,h*.71),(r*.94,.76*h),(.51*r,h*.824),(.38*r,h*.85),(.38*r,h*.95)],m,n)
    cylinder(x,y,z+h*.92,r*.47,h*.08,cap,n)
    cylinder(x,y,z+h*.88,r*.4,.041*h,'Bronze',n)
def ceramic(x,y,z,r,h,m='Celadon',flute=False):
    turn(x,y,z,[(r*.65,0),(r*.71,.06*h),(.883*r,h*.14),(r,h*.34),(.973*r,.53*h),(.74*r,h*.69),(.43*r,h*.78),(.36*r,h*.84),(.36*r,h),(.29*r,h),(.28*r,.81*h)],m,28 if flute else 18,flutes=.045 if flute else 0.)
    cylinder(x,y,z+h*.966,r*.372,h*.034,'Bronze',18)
def sprig(x,y,z,H,width,count,axis=.12):
    origin=Vector((x,y,z));pts=[]
    for j in range(6):
        f=j/5.
        pts.append(origin+Vector((axis*f*H+width*.12*sin(5*f),.088*width*sin(7*f),f*H)))
        if j:beam(pts[-2],pts[-1],(.014-.0016*j)*H,(.014-.0016*j)*H,'Smoked',0)
    for i in range(count):
        t=i*2.3999632+.6
        n=1+i%4;v=Vector((cos(t),sin(t),0))
        a=pts[n].lerp(pts[n+1],random.random())
        b=a+v*width*random.uniform(.28,.85)+Vector((0,0,H*random.uniform(.05,.285)))
        beam(a,b,.005*H,.005*H,'Smoked',0)
        for j in range(4):
            u=t+(-1)**j*random.uniform(.37,1.34)
            start_leaf=a.lerp(b,.41+.19*j)
            L=width*random.uniform(.255,.56)
            forward=Vector((cos(u),sin(u),random.uniform(-.5,.8)))*L
            transverse=Vector((-sin(u),cos(u),random.uniform(-.42,.42)))*.238*L
            last=None
            role='Jade' if random.random()<.38 else 'Forest'
            for g,sh in [(0,.015),(.26,.74),(.55,1.),(.83,.69),(1.,.016)]:
                mid=start_leaf+g*forward+Vector((0,0,L*.193*sin(g*pi)))
                line=[mid+side*transverse*sh-Vector((0,0,abs(side)*L*.062*sh))for side in [-1,0,1]]
                if last:
                    for s in range(2):face([last[s],line[s],line[s+1],last[s+1]],role,True)
                last=line
def herb(x,y,z,r,h,n=7):
    turn(x,y,z,[(r*.69,0),(r,.90*r),(r,1.15*r),(.94*r,r*1.16),(.88*r,r*.97)],'Clay',18)
    cylinder(x,y,z+r,.88*r,.033*r,'Smoked',16)
    sprig(x,y,z+r,h,r*1.52,n)
def tumbler(x,y,z,r,h,m):
    turn(x,y,z,[(r*.74,0),(r*.88,.78),(r,h-.22),(r*.94,h),(r*.87,h-.15),(.77*r,1.2)],m,20)
    cylinder(x,y,z+h*.786,r*.87,.12,'Smoked')
    ring((x+r,y,z+h*.55),(0,1,0),.6*r,h*.259,r*.17,m,12)
def scent(x,y,z):
    flask(x,y,z,3.85,13.4,'Indigo','Bronze')
    for i in range(6):
        a=i*2.36
        beam((x,y,z+13.1),(x+cos(a)*8,y+sin(a)*8,z+30+i*1.47),.22,.22,'Smoked',0)
def handset(x,y,z):
    stone(x,y,z,6.65,18.4,1.35,2.,'Black',4,.42)
    for i in range(4):
        for j in range(3):
            cylinder(x+(j-1)*1.75,y+4.9-i*2.25,z+1.31,.52,.22,'Champagne' if i==0 else 'Slate',7)
    cylinder(x,y-4.7,z+1.33,1.73,.2,'Bronze',14)
    cylinder(x,y-4.7,z+1.51,1.18,.16,'Black',14)
