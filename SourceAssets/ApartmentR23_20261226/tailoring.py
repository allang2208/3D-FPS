"""Tailored cushions, throws and dining furniture fitted to the original contacts in centimetres."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from upholstery import *
from math import hypot
# Each welt follows its own sampled fabric surface, including the curved front of the backrest.
def welt(path,rad,role='Cord'):
    rings=[]
    for i,p in enumerate(path):
        v=Vector(p)
        t=(Vector(path[(i+1)%len(path)])-Vector(path[i-1])).normalized()
        ext=t.cross(Vector((0,0,1))).normalized()
        up=ext.cross(t)
        rings.append([v+rad*(ext*cos(j*pi/3)+up*sin(j*pi/3)) for j in range(6)])
    for i,b in enumerate(rings):
        a=rings[i-1]
        for j in range(6):face([a[j-1],b[j-1],b[j],a[j]],role,True)
def pad(x,y,z,w,d,h,r,mat,tilt=0,bow=0,back=False):
    prev=None
    rs=[(0,1.15),(.05,.61),(.14,.24),(.24,.075),(.43,0),(.64,.03),(.78,.132),(.88,.327),(.96,.724),(1,1.36)]
    e=min(w*.119,d*.118,h*.275)
    for f,k in rs:
        l=w-2*k*e;a=d-2*k*e
        path=rounded(l,a,max(1.,r-k*e*.8),5)
        ring=[]
        for i,p in enumerate(path):
            q=path[(i+1)%len(path)]
            n=(8 if i%6==5 else 1)
            for j in range(n):
                u,v=[p[o]+(q[o]-p[o])*j/n for o in range(2)]
                A,B=u/(l*.5),v/(a*.5)
                fullness=(1.-A*A)*(1.-abs(2*f-1)**2)
                ripple=(.23*sin(u*.411+f*6)+.09*sin(f*10.3+u*.82))*abs(2*f-1)
                tufts=0.
                if back:
                    for sx in [-.54,.54]:
                        tufts+=1.6*exp(-((A-sx)**2*62+(f-.56)**2*124))+.49*exp(-(A-sx)**2*750)*sin(f*pi)
                s=v+tilt*f*h+B*(bow*fullness+ripple-(tufts if v>0 else 0))
                ring.append((x+u,y+s,z+h*f))
        if prev:
            assert len(prev)==len(ring)
            for j in range(len(ring)):face([prev[j-1],prev[j],ring[j],ring[j-1]],mat,True)
        else:face(ring[::-1],mat)
        if f==.78:welt(ring,min(.46,h*.056))
        prev=ring
    face(prev,mat)
def bench(single):
    start('BayChair' if single else 'DaySofa')
    w=107 if single else 250
    for sign in (-1,1):
        for side in [-1,1]:
            stone(sign*(w*.5-12),side*36,0,8,7,10.3,2.4,'Black',3)
            stone(sign*(w*.5-12),side*36,1,8.55,7.55,1.2,2.4,'Bronze',3,.19)
    stone(0,0,7.4,w-10,84,7.9,7,'Black')
    stone(0,0,13.35,w-5,89,1.95,6.6,'Bronze',6,.31)
    stone(0,0,15.3,w,94,21.2,8.5,'Heather',9,4)
    piping(0,0,31.3,w,94,8.5,'Cord',.425)
    pad(0,-39.4,32.85,w-11,17.2,66,7.9,'Heather',-.05)
    for side in [-1,1]:pad(side*(w*.5-9.8),.5,26.5,19.6,95,57.3,8.6,'Heather')
    for i in ([0] if single else [-1,0,1]):
        m='Canvas' if single else 'Heather'
        pad(i*70,8.35,35.5,67 if single else 69.86,77,29.5,9.,m,0,.31)
        pad(i*70,-18.,54,68 if single else 69.98,28,63,9.15,m,-.18,2.56,True)
bench(False);bench(True)
# Shell chair, rake and seat crown follow SM_Staff_Chair. Keep the original seat contact at z=49.
start('DiningShell')
for x in [-1,1]:
    for y in [-1,1]:
        leg=(x*21,y*20,1.3)
        beam(leg,(x*16.5,y*14,41),3.1,2.55,'Black',.75)
        stone(x*21,y*20,0,3.7,3.7,1.65,1.76,'Bronze',3,.17)
    beam((x*19,-15,39),(x*18.5,-20,76),2.2,2.2,'Bronze',.52)
    beam((x*19,-14,39),(x*18.5,-19,76),3.,2.,'Black',.49)
stone(0,.1,39.75,49,44.8,2.9,11,'Smoked',6,.84)
pad(0,.25,42.1,48,44.8,6.9,11,'Canvas',0,.22)
pad(0,-18.9,59,46,8.9,33,4.3,'Canvas',-.072,1.18,True)
for z in [60.,88.4]:
    beam((-18,-23.5,z),(18,-23.5,z),1.8,1.4,'Smoked',.51)
stone(0,-18,40.8,43,6,3,2,'Black',4,.36)
# Dining top, apron and twin sleds. Keep the original place settings on z=78.25.
start('DiningOak')
stone(0,0,73,180,75,2.,12,'Black',9,.5)
stone(0,0,74.75,184,79,1.1,13,'Bronze',9,.29)
stone(0,0,75.75,185,80,2.5,13,'Smoked',9,.51)
for x in [-73,73]:
    stone(x,0,.2,13,65,2.35,6.3,'Black',5,.54)
    for s in [-1,1]:
        beam((x,s*29,1.85),(x*.93,s*20,73),8.,4.5,'Black',.85)
        beam((x,s*31,1.85),(x*.93,s*22,73),1.8,.81,'Bronze',.23)
    stone(x*.93,0,69,13,61,4.1,4,'Black',4,.38)
# The old cover was planar. Fit the actual duvet and wrap the hem over the physical sides.
def blanket(name,m,phase):
    start(name)
    last=None
    n=24
    for i in range(91):
        t=(i-45)/45.
        a=abs(t);g=max(0.,(a-.713)/.287)
        x=(1 if t>0 else -1)*(min(.713,a)*101+17.3*sin(g*pi*.5)+g*g*1.8)
        row=[]
        for j in range(n+1):
            v=j/n
            y=27+v*55+1.2*sin(t*5+phase)+2.2*t
            drape=30*(1.-cos(g*1.57))
            ripple=sin(.338*x+.12*y+phase)+.35*sin(.866*x-.73*y)+.6*cos(x*.117+y*.324)
            billow=2.2*exp(-((v-.18-.04*sin(x*.084))/.11)**2)
            z=68.35-drape+.43*ripple+billow+.65*cos(.18*x+.14*y)*sin(pi*v)
            p=(x+g*ripple*.76,y,z)
            row.append(p)
        if last:
            for j in range(n):
                a,b,c,d=last[j],row[j],row[j+1],last[j+1]
                role='Cord' if j in (1,4,20,22) else m
                uv=[((k-45)*.023,l*.0229) for k,l in [(i-1,j),(i,j),(i,j+1),(i-1,j+1)]]
                face([a,b,c,d],role,True,uv)
                if j in (0,n-1):
                    p,q=(a,b) if not j else (c,d)
                    face([p,(*p[:2],p[2]-.95),(*q[:2],q[2]-.95),q],m)
                if i in [1,90]:
                    p,q=(d,a) if i==1 else (b,c)
                    face([p,(*p[:2],p[2]-.95),(*q[:2],q[2]-.95),q],m)
        last=row
blanket('WinterLinen','Cashmere',0.)
blanket('SummerLinen','Baltic',1.85)
def lamp():
    # Section of spun bronze reflector and incandescent opal glass. Origin at the bottom lens.
    start('Saucer')
    stone(0,0,143,12,12,3,5.96,'Black',5,.42)
    stone(0,0,12,.88,.88,132,.439,'Black',2,.12)
    stone(0,0,13,3.2,3.2,9,1.55,'Bronze',4,.41)
    for mat,profile in [('Black',[(1.8,20.9),(2.85,20.9),(3.36,20.4),(6.9,16.8),(10.6,11.3),(13,6.8),(14.1,3.2)]),
                   ('Bronze',[(1.1,21.05),(1.9,21.18),(2.6,21.05)]),
                   ('PearlBeam',[(0.,12.4),(.37,16.75),(1.24,20.74)]),
                   ('PearlBeam',[(9.5,12.94),(9.93,12.4),(10.62,11.6)])]:
        loft(0,0,[(h,2*r,2*r,r) for h,r in profile],mat,8)
lamp()
emit(base/'Tailoring','TailoredFurniture.blend')
