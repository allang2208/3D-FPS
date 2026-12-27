"""Waterfront building kit. Dimensions are metres in the live level coordinate system."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from architecture import *
def cm(p):return tuple(v*100. for v in p)
def stick(p,q,w,d=None,m='Steelwork'):
    beam(cm(p),cm(q),w*100,(d or w)*100,m,0)
def slab(p,d,m='Steelwork'):
    box(cm(p),cm(d),m,0)
def tube(x,y,z,w,d,h,m='Glazing',cut=3.,scale=1):
    a=w/2;b=d/2;c=min(cut,.42*a,.42*b)
    poly=[(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]
    lo=[cm((x+u,y+v,z)) for u,v in poly];hi=[cm((x+scale*u,y+scale*v,z+h))for u,v in poly]
    face(lo[::-1],'Steelwork' if m=='Glazing' else m);face(hi,'Steelwork' if m=='Glazing' else m)
    for j in range(8):face([lo[j-1],lo[j],hi[j],hi[j-1]],m)
def step(x,y,z,w,d,h,light,tint,cut=4):
    # Corner fins, mechanical floors, roof recesses and maintenance belts are continuous solids.
    tube(x,y,z,w,d,h,tint,cut)
    for s in (-1,1):
        for t in (-1,1):
            for k in range(3):
                px=x+s*(w*.5-cut-1.1-k*1.6)
                py=y+t*(d*.5+.52)
                slab((px,py,z+h*.5),(.91,1.23,h),light if k==0 and t<0 else 'Steelwork')
            slab((x+s*(w*.5+.46),y+t*(d*.5-cut-1.1),z+h*.5),(1.3,1.22,h),'Steelwork')
        for k in range(1,max(2,round(w/11))):
            px=x+w*(k/round(w/11)-.5)
            slab((px,y+s*(d*.5+.27),z+h*.5),(.47,.85,h),'Steelwork')
    for f in range(1,int((h-3.)/25.5)+1):
        zz=z+25.5*f
        tube(x,y,zz,w+1.5,d+1.5,1.48,'Steelwork',cut+.41)
        if f%3==0:tube(x,y,zz+.88,w+1.62,d+1.62,.47,light,cut+.45)
    tube(x,y,z+h-1.9,w+1.9,d+1.9,1.93,'Steelwork',cut+.38)
    tube(x,y,z+h-.69,w+2.11,d+2.11,.65,light,cut+.42)
def skywalk(a,b,h=19.5):
    ax,ay,z=a;bx,by,_=b
    v=Vector((bx-ax,by-ay));length=v.length;v.normalize()
    def pt(along,across,up):return(ax+v.x*along-v.y*across,ay+v.y*along+v.x*across,z+up)
    for up in [0,h]:stick(pt(0,0,up),pt(length,0,up),21,1.6)
    stick(pt(0,0,h*.5),pt(length,0,h*.5),16.8,h-1.5,'Gallery')
    for side in [-1,1]:
        for off in [0,h]:
            stick(pt(0,10*side,off),pt(length,10*side,off),2.18,1.85)
            stick(pt(0,11.27*side,off+.05),pt(length,11.27*side,off+.05),.66,.93,'Azure' if off else 'Honey')
        count=round(length/16.)
        for i in range(count):
            x=i*length/count;y=(i+1)*length/count
            stick(pt(x,9.6*side,h*(i%2)),pt(y,9.6*side,h*(1-i%2)),1.38,1.62)
            stick(pt(x,10.28*side,h*(i%2)),pt(x,10.28*side,h*(i%2)+.58),2,1.95)
            for j in range(3):
                pos=x+(y-x)*j/3
                stick(pt(pos,8.55*side,0),pt(pos,8.55*side,h),.38,.42)
            stick(pt(x,-11,h+.14),pt(x,11,h+.14),.7,.91)
def lantern(x,y,z,w,d):
    def edge(t,shift=0):return (x+(w+shift)*cos(t),y+(d+shift)*sin(t))
    def roof(t):return z+55+16*cos(t-.25)+7*sin(2*t-.25)
    def band(t,i,j):return (*edge(t,i),j)
    count=80
    for k in range(count):
        a=k*pi*2/count;b=(k+1)*pi*2/count
        t=roof(a);tt=roof(b);cutout=48<=k<=65
        bottom=t-9. if cutout else z
        for h in [z+2,z+16,z+30]:
            stick(band(a,-8,h),band(b,-8,h),1.3,1.15,'Honey')
            stick(band(a,-8,h-1.8),band(b,-8,h-1.8),2.8,2.75)
        if k%4==0:stick(band(a,-8,z),band(a,-8,t-3.),1.2,1.2)
        face([cm(v) for v in [band(a,-9,z),band(b,-9,z),band(b,-9,tt-7),band(a,-9,t-7)]],'Gallery')
        for offset in [0.,-3.]:
            stick(band(a,offset,t-.6),band(b,offset,tt-.6),1.8,1.1,'Honey' if offset else 'Steelwork')
        stick(band(a,0,bottom),band(a,0,t),2.2,1.38)
        if not cutout:
            stick(band(a,.83,bottom+1),band(a,.83,t-.2),.94,.7,'Silver')
            if k%3==0:stick(band(a,-8,z+29),band(a,0,t-6),1.25,1.35)
        if k%4==0:stick(band(a,-9,t-7),band(b,0,tt-1),1.55,1.52)
    tube(x,y,z,w*1.21,d*1.27,34,'Gallery',8.)
