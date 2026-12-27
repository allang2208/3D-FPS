from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from architecture import *
from math import exp
# Dual-track pocket trim sits entirely outboard of the 189 cm sliding opening.
start('PocketTracks')
for a,b in [(1211.25,1310.45),(1520.8,1620)]:
    for x in (a+2.4,b-2.4):
        box((x,-20.7,197),(5.15,4,394),'Black',.3)
        box((x,-23,198),(1.52,1.05,383),'Bronze',.12)
        box((x,20.9,197),(5.3,3.3,394),'Black')
    for z in (20,353):
        box(((a+b)*.5,-21,z),(b-a,5,4.8),'Black')
    box(((a+b)*.5,-22.8,21.85),(b-a,1,1.06),'Bronze')
    for x in [a+5,b-5]:
        box((x,-22,192),(1.4,1.5,331),'Rubber')
for x in (817.,1068.,1268.,1550.,1799.,2029.):
    box((x,-93,348),(8,10,51),'Black',.55)
    box((x,-97,349),(2,4,38),'Bronze',.3)
# Flush strip channels, with vent fins and foot-level reveal along the uninterrupted side.
start('OfficeHead')
box((50,-457,232),(43,249,12),'Black',.68)
box((72,-457,229),(2.24,242,2),'Amber')
for y in (-571,-345):
    box((54,y,164),(31,5,210),'Smoked',.41)
for i in range(18):
    box((43,-588+i*15,254),(26,7,22),'Black')
start('EntryMillwork')
box((2074,-1747,98),(55,199,4),'Nero',.7)
box((2046.2,-1747,97),(1.44,198,1.5),'Bronze')
for y in (-1844,-1651):
    box((2075,y,51),(50,5,93),'Smoked',.68)
for y in (-1966,-1445):
    for i in range(19):
        box((2101,y+i*5,133),(7.4,2.95,245),'Smoked',.41)
start('WardrobeSuite')
for y in [-696,-275]:
    for i in range(18):
        box((2968.5,y+4.25*i,145),(8.4,2.8,282),'Smoked',.31)
box((2938,-432,270),(73,257,6),'Black',.64)
box((2901,-432,270),(1.65,254,2.05),'Amber')
box((2365,-1083,269),(257,75,6),'Black',.62)
box((2365,-1121,269),(254,1.8,2.14),'Amber')
for x in [2226,2504]:
    for i in range(11):
        box((x+3.95*i,-1048,143),(2.35,6,280),'Smoked',.29)
# Pale satin, ribbed base trim and narrow counter lips; keep sink doors completely separate.
start('KitchenBands')
for x in [1156,1214,1274,1334,1394,1454,1514]:
    box((x,-1950,91),(.47,3.1,4.8),'Bronze')
box((1335,-1949.4,93.9),(360,.95,.95),'Bronze')
for x in [1038,1526]:
    for i in range(12):
        box((x+3.6*i,-2033.7,153),(2.4,7,286),'Smoked',.21)
for x in [1149,1388,1517]:
    box((x,-1996,212),(3.4,34,96),'Black',.3)
start('LobbyTrim')
for x0,x1 in [(30,265),(561,1208),(1841,2104)]:
    for z in [12,337]:
        box(((x0+x1)*.5,-1039.5,z),(x1-x0,5,6),'Smoked',.44)
    for j in range(1,round((x1-x0)/90)):
        x=x0+j*(x1-x0)/round((x1-x0)/90)
        box((x,-1041.4,173),(1.67,3.56,319),'Bronze',.33)
for x0,x1 in [(24,198),(540,596)]:
    box(((x0+x1)*.5,-1511,275),(x1-x0,13,6.1),'Black',.39)
    box(((x0+x1)*.5,-1504,274),(x1-x0-5,1,.83),'Amber')
# A stitched wool throw wraps the outside of the sofa arm, away from all three seats.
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
    y-=f*(.37+1.48*t);z+=f*.69
    return (x-37-t*1.5,y,z+2.)
nx,ny=74,52
for i in range(nx):
    for j in range(ny):
        u0=i/nx;u1=(i+1)/nx;t0=j/ny;t1=(j+1)/ny
        uv=[(u0,t0),(u0,t1),(u1,t1),(u1,t0)]
        top=[cloth(u,t) for u,t in uv]
        under=[(x,y+.42,z-.45) for x,y,z in top]
        m='Seam' if j in (46,48,49) or i in (0,nx-1) else 'Plaid'
        face(top,m,True,[(u*.62,t*1.08)for u,t in uv])
        face(under[::-1],'Plaid',True,[(u*.62,t*1.08) for u,t in uv[::-1]])
        for a,b,cond in [(0,1,i==0),(1,2,j==ny-1),(2,3,i==nx-1),(3,0,j==0)]:
            if cond:face([top[a],under[a],under[b],top[b]],'Seam')
for i in range(78):
    x,y,z=cloth((i+.5)/78,1.)
    beam((x,y,z),(x+.16*sin(i),y-.45,z-3.3-.71*sin(i*5)),.34,.43,'Plaid',0)
emit(base/'Detail','ProfilesAndTextiles.blend')
