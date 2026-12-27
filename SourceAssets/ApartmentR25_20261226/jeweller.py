"""Precision pressings, sweep profiles and cloth. Measurements in UE centimetres."""
from home_forms import *
from math import atan2,sqrt
from encode import pack
def sweep(points,r,m,n=10,closed=False,up=(0.,0.,1.)):
    pts=list(map(Vector,points));section=[];travel=[0.]
    for i in range(len(pts)-1):travel.append(travel[-1]+(pts[i+1]-pts[i]).length)
    for i,p in enumerate(pts):
        t=(pts[(i+1)%len(pts) if closed else min(i+1,len(pts)-1)]-pts[i-1 if i or closed else 0]).normalized()
        ref=Vector(up) if not i else e
        if abs(ref.dot(t))>.97:ref=Vector((1.,0.,0.)) if abs(t.x)<.91 else Vector((0.,1.,0.))
        e=(ref-t*t.dot(ref)).normalized()
        f=t.cross(e)
        radius=r[i] if isinstance(r,(tuple,list)) else r
        section.append([p+(e*cos(j*2*pi/n)+f*sin(j*2*pi/n))*radius for j in range(n)])
    if not closed:
        face(section[0][::-1],m);face(section[-1],m)
    for i in range(len(pts) if closed else len(pts)-1):
        a=section[i];b=section[(i+1)%len(pts)]
        length=(pts[(i+1)%len(pts)]-pts[i]).length
        R=r[i] if isinstance(r,(tuple,list)) else r
        for j in range(n):
            q=(j+1)%n
            face([a[j],a[q],b[q],b[j]],m,True,[(2*pi*R*k/(n*100.),v*.01)for k,v in [(j,travel[i]),(j+1,travel[i]),(j+1,travel[i]+length),(j,travel[i]+length)]])
def loop(p,normal,R,r,m,N=28,s=7,ry=None):
    v=Vector(normal).normalized()
    a=Vector((1.,0.,0.)) if abs(v.x)<.9 else Vector((0.,1.,0.))
    a=(a-v*a.dot(v)).normalized()
    b=v.cross(a)
    sweep([Vector(p)+a*(cos(t*2*pi/N)*R)+b*(sin(t*2*pi/N)*(ry if ry else R))for t in range(N)],r,m,s,True,v)
def spindle(p,axis,rs,m,N=24,section=None):
    v=Vector(axis).normalized()
    a=Vector((1.,0.,0.)) if abs(v.x)<.9 else Vector((0.,1.,0.))
    a=(a-v*a.dot(v)).normalized();b=v.cross(a)
    d=0.;p=Vector(p)
    for i,(h,r) in enumerate(rs):
        row=[]
        for j in range(N):
            t=2*pi*j/N
            R=r if not section else r*section(i,t)
            row.append(p+v*h+a*(R*cos(t))+b*(R*sin(t)))
        if not i:face(row[::-1],m)
        else:
            L=math.dist(rs[i-1],rs[i]);C=pi*(rs[i-1][1]+r)/N
            for j in range(N):
                q=(j+1)%N
                face([last[j],last[q],row[q],row[j]],m,True,[(C*k*.01,V*.01)for k,V in [(j,d),(j+1,d),(j+1,d+L),(j,d+L)]])
            d+=L
        last=row
    face(last,m)
def pin(p,q,r,m,n=14):
    length=(Vector(q)-Vector(p)).length;edge=min(.15*r,length*.21)
    spindle(p,Vector(q)-Vector(p),[(0,r*.88),(edge,r),(length-edge,r),(length,r*.88)],m,n)
def hexhead(p,d,r=.69):
    a=Vector(p);axis=Vector(d)
    spindle(p,d,[(-.12,r),(0,1.21*r),(.084*r,1.17*r),(.13*r,r*.87),(.36*r,.76*r)],'Titanium',14)
    spindle(a+axis*.354*r,d,[(0,.41*r),(.005*r,.386*r)],'Black',6)
def jog(x,y,z,w,d,r0,m,rad=.095):
    sweep([(x+u,y+v,z)for u,v in rounded(w,d,r0,6)],rad,m,6,True)
def twig(x,y,z,H,R,seed=17,branches=11):
    roll=Random(seed)
    def point(t):
        return Vector((x+R*.15*(sin(4*t+.2)-.198)+t*t*R*.24,y+R*.15*sin(t*5.),z+t*H))
    sweep([point(i/10.)for i in range(11)],[(.010-.0078*i*.1)*H for i in range(11)],'Walnut',7)
    for i in range(branches):
        u=(i+.45)/branches;t=.17+u*.785;ang=i*2.399+seed
        d=Vector((cos(ang),sin(ang),0))
        L=R*(.4+.34*sin(t*pi)+.21*roll.random())
        line=[point(t)+d*L*(i1/4.)+Vector((0,0,H*.144*sin(i1*.447))) for i1 in range(5)]
        sweep(line,[H*.0035,H*.003,H*.0024,H*.0018,H*.0015],'Forest',5)
        for k in range(3):
            root=line[2+k];theta=ang+(k-1)*.996+roll.uniform(-.26,.26)
            sp=Vector((cos(theta),sin(theta),roll.uniform(-.53,.62)))
            tilt=roll.uniform(-.61,.61)
            normal=Vector((-sin(theta),cos(theta),tilt))
            length=R*roll.uniform(.36,.75)
            axis=[];mat=['Jade','Fern','Forest'][roll.randrange(3)]
            for a in range(8):
                f=a/7.;width=length*(.005+.226*sin(pi*f)**.72)*(1.11-.24*f)
                mid=root+sp*length*f+Vector((0,0,length*(.24*sin(f*pi)-.08*f*f)))
                mid+=normal*(length*.047*sin(f*2*pi))
                axis.append(mid+Vector((0,0,.018)))
                row=[mid+normal*width*side+Vector((0,0,-.36*width*abs(side)+.024*length*side*sin(4*pi*f)))for side in [-1.,0.,1.]]
                if a:
                    for j in range(2):
                        face([prev[j],row[j],row[j+1],prev[j+1]],mat,True,[(s*.18,t*.18) for s,t in [((a-1)/7,j*.5),(a/7,j*.5),(a/7,(j+1)*.5),((a-1)/7,(j+1)*.5)]])
                prev=row
            if k==2:sweep(axis[:6],max(.033,.0024*length),'Jade',4)
def vase(x,y,z,r,h,m):
    turn(x,y,z,[(r*f,h*v) for v,f in [(0,.685),(.03,.712),(.055,.707),(.087,.79),(.32,.892),(.88,1),(.93,1.026),(.991,1.015),(1,.99),(1,.93),(.974,.918),(.907,.917),(.16,.701)]],m,40)
    turn(x,y,z,[(.765*r,.025*h),(.812*r,.025*h),(.853*r,.077*h),(.788*r,.077*h),(.757*r,.051*h)],'Bronze',32)
    loop((x,y,z+h*.93),(0,0,1),r*1.018,r*.015,'Bronze')
    cylinder(x,y,z+.872*h,r*.904,.045*h,'Soil',32)
    rand=Random(int(x*4))
    for i in range(21):
        t=rand.random()*pi*2;d=r*.807*sqrt(rand.random())
        turn(x+cos(t)*d,y+sin(t)*d,z+.916*h,[(r*.024,0),(r*.043,r*.017),(r*.026,r*.046)],'Cork' if i%4==0 else 'Soil',6)
def ceramic2(x,y,z,r,h,m,flute=False):
    lathe=[(0,.57),(.026,.628),(.053,.631),(.093,.768),(.16,.86),(.23,.967),(.34,1),(.457,.972),(.566,.894),(.661,.771),(.74,.536),(.794,.425),(.862,.393),(.949,.392),(.965,.421),(.988,.432),(1,.421),(1,.35),(.977,.342),(.836,.351)]
    spindle((x,y,z),(0,0,1),[(a*h,b*r)for a,b in lathe],m,54 if flute else 32,lambda i,t:1.+(.026*cos(18*t) if flute and 3<=i<=11 else 0.))
    loop((x,y,z+.949*h),(0,0,1),r*.398,r*.018,'Bronze')
    cylinder(x,y,z+.838*h,r*.35,.02,'Black',20)
def jar(x,y,z,r,h,m='Celadon',cap='Black',n=22):
    turn(x,y,z,[(r*rf,h*hf)for rf,hf in [(.72,0),(.89,.01),(.974,.033),(1.,.069),(1.,.64),(.987,.695),(.914,.733),(.66,.78),(.451,.821),(.39,.85),(.39,.926)]],m,max(n,24))
    turn(x,y,z,[(.47*r,.867*h),(.469*r,.886*h),(.405*r,.892*h),(.402*r,.914*h)],'Bronze',24)
    turn(x,y,z,[(.463*r,.902*h),(.502*r,.912*h),(.51*r,.988*h),(.431*r,h)],cap,32,flutes=.025)
    for j in range(2):loop((x,y,z+(.141+j*.037)*h),(0,0,1),r*1.001,min(.092,.015*r),'Bronze',24,5)
def cup(x,y,z,r,h,m):
    turn(x,y,z,[(r*.644,0),(r*.71,.11),(r*.728,.37),(r*.849,.56),(r*.931,1.03),(r*.978,h*.86),(r,h-.19),(r*.965,h),(r*.909,h),(r*.884,h-.18),(r*.826,h*.17),(.674*r,h*.116)],m,32)
    cylinder(x,y,z+h*.806,r*.879,.12,'Walnut',28)
    path=[(x+r*(.916+.68*sin(t*pi)**.74),y,z+h*(.549+.29*cos(t*pi))) for t in [j/18 for j in range(19)]]
    sweep(path,r*.118,m,9)
    loop((x,y,z+h*.885),(0,0,1),r*.981,r*.017,'Bronze',28,5)
