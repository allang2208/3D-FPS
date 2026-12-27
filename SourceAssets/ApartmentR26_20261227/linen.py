"""Woven interior textiles. Hanging volume derived from the actual armrest and mattress; preserve all seat/bed transforms."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rework import *
start('Throw')
def cloth(u,t):
    f=.87*sin(8*pi*u+.6*sin(3*t))+.51*sin(14*pi*u+1.2*t)+.23*sin(25*pi*u-1.8*t)
    x=1124+u*62
    y=-502.5
    if t<.18:
        y-=122+8.6*t/.18
        z=70+16.3*sin(t/.18*pi*.5)
    elif t<.49:
        y-=130.6+20.7*(t-.18)/.31;z=86.3+1.31*sin((t-.18)/.31*pi)
    else:
        a=(t-.49)/.51
        y-=151.3+4.54*sin(min(a*5,1.)*pi/2)+.9*sin(5*a)
        z=86.3-60*a+2.72*sin(7*u)*a+sin(24*u)*a
    tension=exp(-((u-.69-.11*t)/.107)**2)
    gather=sin(u*28.9+1.81*sin(5.46*t)+3*t)*(.65+.45*sin(3.88*u))
    ripple=cos(u*61.-7.35*t)*exp(-((t-.47)/.29)**2)
    x+=1.45*sin(6.1*t+u*2.6)*t
    y-=f*(.37+1.48*t)+t*(2.43*gather+1.3*tension+.75*ripple)+.64
    z+=f*.69+.82*gather+.58*ripple+1.24*tension+sin(7.18*u)*2.41*t*t+1.39
    return (x-37-t*1.5,y,z+2.)
nx,ny=58,37
for i in range(nx):
    for j in range(ny):
        u0=i/nx;u1=(i+1)/nx;t0=j/ny;t1=(j+1)/ny
        uv=[(u0,t0),(u0,t1),(u1,t1),(u1,t0)]
        top=[cloth(u,t) for u,t in uv]
        under=[(x,y+.42,z-.45) for x,y,z in top]
        m='Seam' if j in (32,34,35) or i in (0,nx-1) else 'Heather'
        face(top,m,True,[(u*.62,t*1.08)for u,t in uv])
        face(under[::-1],'Heather',True,[(u*.62,t*1.08) for u,t in uv[::-1]])
        for a,b,cond in [(0,1,i==0),(1,2,j==ny-1),(2,3,i==nx-1),(3,0,j==0)]:
            if cond:face([top[a],under[a],under[b],top[b]],'Seam')
for i in range(78):
    x,y,z=cloth((i+.5)/78,1.)
    beam((x,y,z),(x+.16*sin(i),y-.45,z-3.3-.71*sin(i*5)),.34,.43,'Heather',0)

def blanket(name,m,phase):
    start(name)
    old=None
    n=27
    for i in range(91):
        t=(i-45)/45.
        a=abs(t);g=max(0.,(a-.713)/.287)
        x=(1 if t>0 else -1)*(min(.713,a)*101+17.3*sin(g*pi*.5)+g*g*1.8)
        row=[]
        for j in range(n+1):
            v=j/n
            y=27+v*55+1.91*sin(t*5+phase)+2.2*t+1.38*cos(8*t-1.84*v)*v
            drape=30*(1.-cos(g*1.57))
            ripple=sin(.338*x+.12*y+phase)+.31*sin(.76*x-.52*y)+.61*cos(x*.117+y*.324)
            fold=v-.169-.052*sin(x*.084+phase)
            billow=2.82*exp(-(fold/.121)**2)
            wrinkle=cos(.298*x+.317*y+sin(.133*x)+phase)*exp(-((v-.7)/.43)**2)
            pull=exp(-((x+26.-33.*v+19.*sin(phase))*.047)**2)
            stretch=2.15*exp(-((v-.47-.283*sin(t*3.11+phase))/.11)**2)*pull
            z=68.79-drape+.41*ripple+billow+.61*cos(.18*x+.14*y)*sin(pi*v)+.53*wrinkle+stretch
            row.append((x+g*(1.21*ripple+1.19*wrinkle),y,z))
        if old:
            for j in range(n):
                p,q,u,v=old[j],row[j],row[j+1],old[j+1]
                uv=[((ix-45)*.032,(jy/n)*.776)for ix,jy in [(i-1,j),(i,j),(i,j+1),(i-1,j+1)]]
                face([p,q,u,v],'Stitch' if j in (1,3,24,25) else m,True,uv)
                if j in (0,n-1):
                    st,end=(p,q) if not j else (u,v)
                    face([st,(*st[:2],st[2]-.84),(*end[:2],end[2]-.84),end],m)
                if i in [1,90]:
                    st,end=(v,p) if i==1 else (q,u)
                    face([st,(*st[:2],st[2]-.86),(*end[:2],end[2]-.86),end],'Stitch')
                    for r in [.15,.48,.82]:
                        P=Vector(st).lerp(Vector(end),r)
                        beam(P,(P.x+.26*sin(j*5.),P.y+.11*sin(3*j),P.z-3.41-.82*cos(j*4.33+r)),.19,.25,m,0)
        old=row
blanket('WinterLinen','Heather',0.)
blanket('SummerLinen','Baltic',1.85)
emit(base/'LinenMaster','TextileDrape.blend')
pack('Soft','Upholstery')
