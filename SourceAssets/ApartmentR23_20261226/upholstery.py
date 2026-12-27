"""Cushion and joinery lofts in centimetres. +Y faces the TV in the local seated profile."""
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
def piping(x,y,z,w,d,r,m,rad=.3):
    loop=rounded(w,d,r,7);rings=[]
    for i,(u,v) in enumerate(loop):
        a=Vector(loop[i-1]);b=Vector(loop[(i+1)%len(loop)]);t=(b-a).normalized()
        rings.append([(x+u+rad*cos(j*pi/3)*t.y,y+v-rad*cos(j*pi/3)*t.x,z+rad*sin(j*pi/3)) for j in range(6)])
    for i,b in enumerate(rings):
        a=rings[i-1]
        for j in range(6):
            face([a[j-1],b[j-1],b[j],a[j]],m,True)
def cushion(x,y,z,w,d,h,r,m,tilt=0):
    e=min(w*.123,d*.124,h*.27)
    rings=[]
    for zz,reduce in [(0,1.3),(.04,.71),(.09,.38),(.17,.12),(.29,.025),(.5,0),(.68,.05),(.79,.14),(.865,.28),(.925,.5),(.97,.8),(1.,1.39)]:
        offset=reduce*e
        rings.append((z+zz*h,w-2*offset,d-2*offset,max(1.3,r-offset*.75)))
    loft(x,y,rings,m,7,tilt,.26)
    piping(x,y+tilt*.79*h,z+.79*h,w-e*.28,d-e*.28,r-e*.105,'Seam',.315)
def lounge(single=False):
    start('Club' if single else 'Settee')
    w=107 if single else 250
    for sign in (-1,1):
        for side in [-1,1]:
            stone(sign*(w*.5-12),side*36,0,8,7,10.3,2.4,'Black',3)
            stone(sign*(w*.5-12),side*36,1,8.55,7.55,1.2,2.4,'Bronze',3,.19)
    stone(0,0,7.4,w-10,84,7.9,7,'Black')
    stone(0,0,13.35,w-5,89,1.95,6.6,'Bronze',6,.31)
    stone(0,0,15.3,w,94,21.2,8.5,'Tweed',9,4)
    piping(0,0,31.3,w,94,8.5,'Seam')
    cushion(0,-39.4,32.85,w-11,17.2,66,7.9,'Tweed',-.05)
    for side in (-1,1):
        cushion(side*(w*.5-9.8),.5,26.5,19.6,95,57.3,8.6,'Tweed')
    for i in ([0] if single else [-1,0,1]):
        dx=i*70
        cushion(dx,8.35,35.5,67.25 if single else 69.8,77,29.5,8.25,'Boucle' if single else 'Tweed')
        cushion(dx,-18,54,68 if single else 70,28,63,8.2,'Boucle' if single else 'Tweed',-.18)
        # Twin lockstitch below the cushion welt, real raised edge paths.
        piping(dx,8.35,56.2,66.45 if single else 68.65,75.7,8.1,'Seam',.155)
        for side in (-1,1):
            x=dx+side*29.9
            beam((x,-5.5,65),(x,-12.95,106.8),.23,.23,'Seam',0)
if __name__=='__main__':
    lounge();lounge(True)
    start('Monolith')
    stone(0,0,0,118,47,7,14,'Black',9)
    stone(0,0,6.7,136,57,1.6,17,'Bronze',10,.22)
    stone(0,0,8.3,146,64,29.35,17.5,'Vein',14,1.1)
    stone(0,0,37.65,144,62,1.45,16.5,'Black',13,.25)
    stone(0,0,38.65,146,64,1.2,17.5,'Bronze',14,.21)
    stone(0,0,39.85,150,68,10.1,19.5,'Vein',14,1.2)
    # Veneer baseboard and slatted fascia flanking the operating storage leaves.
    start('MediaJoinery')
    for mid,width in [(-594.4,144),(-151.6,150)]:
        box((2072,mid,31),(44,width,52),'Oak',1.1)
        for j in range(9):box((2048.7,mid,9+5.25*j),(3.6,width-.9,3.4),'Black',.42)
        for side in [-1,1]:box((2047.8,mid+side*(width/2-.54),31),(2,1.1,49),'Bronze')
    box((2070,-373,60.6),(50,596,4),'Vein',.85)
    box((2045.2,-373,58.76),(1.6,592,.76),'Bronze')
    box((2067,-373,3),(25,589,5.5),'Black')
    box((2051,-373,5.9),(6.5,580,1.7),'Amber')
    # Bed-foot rugs with dark inset border. Geometry stays below the original lying surface.
    start('BedRug')
    stone(0,0,0,415,173,1.25,7,'Weave',7,.25)
    piping(0,0,1.29,409,167,5.8,'Seam',.28)
    piping(0,0,1.29,403,161,4.7,'Seam',.22)
    start('NicheDesk')
    for x in (-108,108):
        box((x,-3,134),(4,42,241),'Oak',.51)
        box((x,-24.4,146),(1.3,.95,211),'Bronze')
    box((0,-4,250),(221,43,5),'Oak',.64)
    box((0,-4,199),(221,41,4),'Oak',.48)
    box((0,12,224),(215,2.2,47),'Black')
    for x in [-72,-32,30,71]:
        box((x,-3,224),(2,38,47),'Oak')
    box((0,-21,196.5),(203,2,1.24),'Amber')
    start('VanityFrame')
    box((550,-1905,225),(24,136,4),'Vein',.48)
    for y in (-1968,-1842):box((547,y,167),(19,3,117),'Black',.25)
    for y in (-1963,-1847):box((556,y,167),(1.32,2.3,107),'Amber')
    box((556,-1905,222),(1.34,118,1.64),'Amber')
    emit(base/'Upholstery','LoungeAndMillwork.blend')
