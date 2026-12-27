"""Synthesize periodic material swatches from physical height profiles. Outputs sRGB BC, linear tangent DirectX Normal, and ORM."""
from stage import *
from palette import *
import numpy as np,struct
rng=np.random.default_rng(93428)
n=480;edge=16;full=4*(n+edge*2)
y,x=np.indices((n,n),dtype=np.float32)/n
def noise(a,b=None):
    b=b or a
    rows,cols=np.indices((n,n),dtype=np.float32)
    p=cols*(a/n);q=rows*(b/n)
    i=p.astype('int');j=q.astype('int');f=p-i;g=q-j
    f=f*f*(3-2*f);g=g*g*(3-2*g)
    r=rng.standard_normal((b+1,a+1),dtype=np.float32);r[b]=r[0];r[:,a]=r[:,0]
    return ((r[j,i]*(1.-f)+r[j,i+1]*f)*(1.-g)+(r[j+1,i]*(1.-f)+r[j+1,i+1]*f)*g).astype('f')
def saturate(v):return np.clip(v,0.,1.)
def ridge(v,k):
    return np.exp(-(((v+.5)%1-.5)*k)**2)
def author(i):
    f=noise(3)+.46*noise(9)+.21*noise(26)
    p=noise(81);g=noise(381);j=noise(159)
    wear=saturate((f+.36*j-.86)*1.1)
    grit=rng.standard_normal((n,n),dtype='f')
    streak=noise(9,246);fine=noise(21,430)
    scratch=saturate((streak+.34*fine-1.92)*2.2)
    h=.06*g+.035*p
    r=.52+.065*j+.038*p+.026*f
    ao=.963+.034*j
    m=0.;v=.98+.055*f+.044*p+.027*g
    if i==0:
        c=(.064,.069,.078)
        chips=saturate((noise(42)+.46*j+.31*p-2.4)*3)
        v+=chips*1.21+scratch*.43+.035*j;r=.376+.042*f+.085*g-.092*wear
        h+=.12*j+.054*noise(54)-.28*chips;m=.42+chips*.51
    elif i in (1,2):
        c=(.49,.52,.55) if i==1 else (.61,.398,.186)
        v=1.+.11*streak+.085*fine+.039*grit+.03*f-.09*wear+.42*scratch
        m=.94-.035*wear;r=(.258 if i==1 else .335)+.065*streak+.046*g+.09*wear-.11*scratch
        h=.067*fine+.085*streak-.24*scratch+.025*grit
    elif i==3:
        c=(.035,.035,.036);pit=saturate((p+.39*g-1.23)*2)
        h=.135*g+.12*j+.068*p-.276*pit;v+=.128*j-.28*pit;r=.72+.076*j+.053*f-.11*wear;ao-=.19*pit
    elif i==4:
        c=(.286,.305,.347);a=ridge((x+y)*24,5.4);b=ridge((x-y)*24,5.4)
        h+=1.31*(1.-a)*(1.-b);ao-=.239*(a+b);v+=.14*streak-.193*(a+b);m=.885;r=.324+.085*a+.077*b+.047*g
    elif i==5:
        c=(.083,.08,.076)
        grain=np.zeros_like(x)+100
        nxt=grain.copy()
        points=rng.random((71,71,2))
        for dx in [-1,0,1]:
            for dy in [-1,0,1]:
                u=np.floor(x*71).astype(int)+dx;t=np.floor(y*71).astype(int)+dy
                pt=points[t%71,u%71]
                d=(u+pt[:,:,0]-71*x)**2+(t+pt[:,:,1]-71*y)**2
                nxt=np.minimum(nxt,np.maximum(grain,d));grain=np.minimum(grain,d)
        cracks=np.exp(-8.*(nxt-grain))
        h=.136*p-.39*cracks+.082*g+.11*j;v+=.13*j-.145*cracks;ao-=.12*cracks;r=.486+.11*cracks-.108*wear+.034*g
    elif i in [6,12]:
        c=(.614,.612,.59)
        warp=np.cos(2*np.pi*(x*103+.033*j));weft=np.cos(2*np.pi*(y*104+.032*j))
        over=np.sin(np.pi*(np.floor(x*103+.5)+np.floor(y*104+.5)+.5))
        weave=(warp+weft)*.31+over*.26*(warp-weft)
        h=(.298 if i==6 else .42)*weave+.069*g+.03*grit
        v+=.19*weave+.05*grit
        if i==12:
            v+=.17*p+.116*g;h+=.21*g+.24*p
        else:
            cross=ridge(x*8+.006*f,43)+ridge(y*8+.007*f,43)
            v+=cross*.134;h+=cross*.134
        r=.74+.036*g+.028*f-.067*weave
    elif i==7:
        c=(.229,.126,.064);curve=.14*noise(4,3)+.062*f
        grain=np.sin(2*np.pi*(x*18+curve+noise(11,2)*.18))
        fibers=noise(182,7)+.66*noise(311,16)
        h=.115*fibers+.075*grain+.033*g;v+=.22*grain+.15*fibers+.151*f
        r=.362+.061*fibers-.07*wear+.021*g
    elif i==8:
        c=(.544,.53,.49)
        spots=saturate((grit+.43*p-2.58)*2.)
        throwing=np.cos(2*np.pi*y*34+.32*f)
        h=.042*throwing+.022*p+.01*g-.095*spots;v+=.019*throwing-.58*spots
        r=.249+.046*noise(18)+.027*g+.189*spots;ao-=.08*spots
    elif i==9:
        c=(.695,.672,.64);h=.032*g+.068*streak;v+=.029*streak;r=.733+.048*g+.032*p
    elif i==10:
        c=(.119,.262,.107)
        mid=ridge(y-.5,67);side=ridge(x*12.-np.abs(y-.5)*5.55+.04*f,11)
        h=.38*mid+.134*side+.04*j;v+=.45*mid+.22*side+.23*f-.77*abs(y-.5);r=.444+.05*f+.036*j-.081*mid
    elif i==11:
        c=(.063,.064,.067);channel=ridge(y*47,5.61)
        tile=ridge(x*17,11)
        v+=.101*p-.18*channel+.042*streak
        h=.18*g+.127*j-.58*channel-.16*tile
        ao-=.17*channel;r=.692+.046*p+.06*g-.09*wear
    elif i==13:
        c=(.088,.078,.071);fleck=saturate((p+g*.59-1.5)*3)
        v+=.43*fleck+.077*f+.088*noise(33)
        h+=.115*p+.215*fleck;r=.342+.036*f+.105*fleck
    elif i==14:
        c=(.075,.041,.024);v+=.35*p+.36*g+.23*j
        h+=.34*noise(61)+.28*j+.463*p+.274*noise(26);r=.88+.027*g;ao=.68+.2*h
    else:
        c=(.692,.339,.086);pit=saturate(1.25*j+.63*g-1.15)
        v+=.131*p-.212*pit+.038*g;h=.124*p-.179*pit;r=.467+.07*pit+.042*g
    dx=(np.roll(h,1,1)-np.roll(h,-1,1))*.64;dy=(np.roll(h,1,0)-np.roll(h,-1,0))*.64
    vec=np.stack([dx,dy,np.ones_like(dx)],2)
    vec/=np.linalg.norm(vec,axis=2,keepdims=True)
    bc=saturate(v[:,:,None]*np.array(c)[None,None,:])
    bc=np.where(bc>.0031308,1.055*bc**(1./2.4)-.055,12.92*bc)
    return [bc,vec*.5+.5,np.stack([saturate(ao),np.clip(r,.105,.99),saturate(m+0*x)],2)]
atlas=[np.empty((full,full,3),dtype=np.uint8) for _ in range(3)]
for i in range(16):
    for dest,val in zip(atlas,author(i)):
        a=i//4*512;b0=i%4*512
        dest[a:a+512,b0:b0+512]=np.pad(np.rint(255*val).astype(np.uint8),((edge,edge),(edge,edge),(0,0)),mode='wrap')
dst=base/'Swatches';dst.mkdir(exist_ok=True)
for k,data in zip(['BC','N','ORM'],atlas):
    (dst/('T_A25_Mill_'+k+'.tga')).write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,full,full,24,32)+data[:,:,::-1].tobytes())
write(dst/'physical.json',dict(seed=93428,layout=FIN,space='BC sRGB, DirectX normals, packed ambient occlusion/roughness/metallic',size=full,padding=edge))
print('R25 material atlas',full,len(FIN))
