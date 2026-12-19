"""Procedural 4K PBR authoring in the assembled object coordinate system, with WS1 relief data."""
from pathlib import Path
import math,os,json,sys,time
os.environ['NUMBA_NUM_THREADS']='8'
os.environ['OPENBLAS_NUM_THREADS']='1'
import cv2,numpy as np
from PIL import ImageFont
from numba import njit,prange
cv2.setNumThreads(6)
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name;geo=job/'Tight'
out=job/'Model_R1_1'/'Maps';out.mkdir(exist_ok=True,parents=True)
layout=json.loads((geo/'layout.json').read_text())
parts=layout['parts']
def pid(n):return parts[n]['id']+1
SLIDE=pid('Slide');FRAME=pid('Frame');BARREL=pid('Barrel_Rebuilt');HOOD=pid('ChamberHood')
TRIGGER=pid('Trigger');BACK=pid('MainspringHousing');SHOE=pid('Magazine shoe');SHELL=pid('MagazineShell')
PLUG=pid('RecoilPlug');CATCH=pid('MagRelease');SIGHT=pid('Rear sight blade');HAMMER=pid('Hammer')
STOP=pid('SlideStop');SAFE=pid('ThumbSafety')
# sRGB, perceptual roughness and physically separate metals / dielectrics.
palette=np.array([[30,33,37,.6,0],[68,76,86,.315,1],[55,62,69,.375,1],[162,165,164,.268,1],
    [79,84,88,.318,1],[143,146,145,.31,1],[56,63,70,.368,1],[21,23,27,.806,0],
    [200,158,95,.258,1],[222,221,198,.355,0],[115,60,32,.368,0],[39,43,48,.486,1],
    [32,35,40,.521,0],[100,106,111,.329,1],[204,151,83,.252,1],[193,109,74,.296,1],[244,119,35,.328,0]],np.float32)
rng=np.random.default_rng(191109)
grain=rng.uniform(-1,1,(1024,1024)).astype('f')
def make_scratches():
    # Fine local abrasion interrupted by oil and protected zones.
    img=np.zeros((3072,3072),np.uint8)
    for j in range(4900):
        x,y=rng.integers(0,3072,2);angle=rng.normal(.17,.54)+(math.pi*.44 if j%6==0 else 0)
        length=4+rng.exponential(17)
        a=int(x+math.cos(angle)*length);b=int(y+math.sin(angle)*length)
        cv2.line(img,(int(x),int(y)),(a,b),int(rng.uniform(43,218)),1 if j%33 else 2,cv2.LINE_AA)
    return cv2.GaussianBlur(img,(3,3),.56).astype('f')/255.
def stamp():
    # Original roll marks and engraved inspection marks. Glyph masks are sampled by the material pass.
    maps=np.zeros((4,1440,4752),np.uint8)
    def lettering(page,u,v,w,h,s,font='bahnschrift',track=12):
        face=ImageFont.truetype('C:/Windows/Fonts/'+font+'.ttf',144)
        masks=[]
        for ch in s:
            m=face.getmask(ch,mode='L')
            if not m.size[1]:
                masks.append(np.zeros((122,48),np.uint8));continue
            b=np.array(m,dtype='uint8').reshape(m.size[::-1])
            masks.append(cv2.resize(b,(b.shape[1],122),interpolation=cv2.INTER_CUBIC))
        buf=[]
        for i,t in enumerate(masks):
            if i:buf.append(np.zeros((122,track),np.uint8))
            buf.append(t)
        x=int((u+160)*24);y=int((52-v)*24);width=round(24*w);height=round(24*h)
        maps[page,y:y+height,x:x+width]=cv2.resize(np.hstack(buf),(width,height),interpolation=cv2.INTER_AREA)
    def rule(page,a,b):
        def pt(v):return (int((160+v[0])*24),int((52-v[1])*24))
        cv2.line(maps[page],pt(a),pt(b),205,4,cv2.LINE_AA)
    lettering(0,-97.2,29.14,34.2,4.68,'DAEMON','bahnschrift',37)
    lettering(0,-96.98,22.92,33.65,1.40,'SERIES   D9   /   CUSTOM','bahnschrift',17)
    lettering(0,-46.3,28.19,16.15,2.67,'9 mm','consolab',4)
    lettering(0,-46.1,23.94,15.91,1.59,'MODEL 1911','bahnschrift',10)
    rule(0,(-54.9,29.3),(-56.3,21.65))
    for a,b in [((-54.4,25.4),(-50.97,25.4)),((-61.6,25.4),(-57.6,25.4)),((-101.2,25.43),(-107.8,25.43)),((-28.15,25.4),(-14.7,25.4))]:rule(0,a,b)
    lettering(1,-75,27.5,31.8,2.5,'D9    /    1911  SERIES','bahnschrift',10)
    lettering(1,-75,23.89,31.8,1.56,'CUSTOM   AUTOMATIC   PISTOL','bahnschrift',7)
    lettering(1,-112,22.6,19.64,2.19,'N  090171','consolab',9)
    lettering(2,-86.4,10,21.05,1.95,'D9-0171','consolab',18)
    lettering(3,-32,3.0,13.82,2.5,'9 MM','bahnschrift',21)
    return np.stack([cv2.GaussianBlur(t,(5,5),.92) for t in maps])
@njit(inline='always')
def sat(a):
    return max(0.,min(1.,a))
@njit(inline='always')
def fade(a,b,x):
    s=sat((x-a)/(b-a));return s*s*(3.-2.*s)
@njit(inline='always')
def fract(x):return x-math.floor(x)
@njit(inline='always')
def noise(Q,x,y):
    i=math.floor(x);j=math.floor(y);u=x-i;v=y-j
    u=u*u*(3.-2*u);v=v*v*(3.-2*v)
    return (Q[j&1023,i&1023]*(1-u)+Q[j&1023,(i+1)&1023]*u)*(1-v)+(Q[(j+1)&1023,i&1023]*(1-u)+Q[(j+1)&1023,(i+1)&1023]*u)*v
@njit(inline='always')
def mark(T,side,y,z):
    u=(y+160)*24;v=(52-z)*24
    if u<0 or v<0 or int(u)+1>=T.shape[2] or int(v)+1>=T.shape[1]:return 0.
    i=int(u);j=int(v);u-=i;v-=j
    return ((1-u)*((1-v)*T[side,j,i]+v*T[side,j+1,i])+u*((1-v)*T[side,j,i+1]+v*T[side,j+1,i+1]))/255.
@njit(inline='always')
def pyramid(u,v):
    # Two families of incised V-grooves leave raised lozenges with small flat tops.
    return sat((min(abs(fract(u)-.5),abs(fract(v)-.5))-.035)*2.80)
# Part IDs depend on the final set of objects. Do not freeze them across bakes.
@njit(parallel=True,cache=False,fastmath=True)
def paint(g,t,occ,base,rough,dep,Q,wears,T,pal):
    for j in prange(g.shape[0]):
        for i in range(g.shape[1]):
            k=t[j,i,0]
            if not k:continue
            m=t[j,i,1];x,y,z,nx,ny,nz,conv,cave=g[j,i]
            ao=occ[j,i];openair=sat(1.-ao)
            r,gr,b,roughness,metal=pal[m]
            u=y+x*.236+z*.073;v=z+x*.661-y*.105
            seed=14.5*(1 if x<0 else -1)
            cloud=noise(Q,u*.088+seed,v*.089)
            stain=noise(Q,u*.251,v*.225)
            mid=noise(Q,u*1.7,v*1.7)
            fine=noise(Q,u*6.7,v*7.5)
            mist=noise(Q,17.4*u+seed,17.2*v)
            hair=noise(Q,y*.235+x*.54,(z+x*.82)*11+.54*stain)
            if k==SHELL:hair=noise(Q,(y+.25*z)*12.2,z*.315)
            patina=.62*cloud+.29*stain+.09*mid
            dirt=sat(.61*ao+.32*cave)*(.86+.31*stain)
            rub=sat(conv**.74*(.50+.22*stain+.22*mid+.32*cloud+.17*fine))*openair
            scuff=wears[int((v+8.4*seed)*15)%3072,int(u*15)%3072]*sat(.34+.42*cloud+.36*conv+.46*stain)*openair
            h=.0012*mist+.0015*fine+.0015*hair+.0017*mid-.015*scuff-.003*cave
            light=1+.081*patina+.025*fine+.023*hair+.008*mist-.31*dirt
            roughness+=.055*patina+.026*mid+.017*fine+.016*mist+.026*hair+.13*dirt-.082*rub
            wear=rub*.48+scuff*.45
            etch=0.
            if k==SLIDE:
                # Directional satin flats contrast with a low-glare crown.
                flank=fade(11.84,12.77,abs(x))*fade(14.,18.,z)
                light*=.965+.17*flank
                roughness+=.092*(1-flank)-.024*flank
                if abs(x)>12.59 and abs(nx)>.86:
                    etch=mark(T,0 if x>0 else 1,y if x>0 else -134.-y,z)
                if y< -49 and y> -137 and abs(x)<3.96 and z>40.9:
                    w=fade(3.96,3.21,abs(x))*fade(-137,-132,y)*fade(-49,-54,y)
                    lines=(.5+.5*math.cos(13.55*x))**2
                    h-=.043*w*lines;light-=.12*w*lines;roughness+=.06*w
                if y>1 and y<36 and z>15:
                    roughness+=.06*openair
            if k==FRAME and x<-11.3 and abs(nx)>.81:etch=mark(T,2,-142.-y,z)
            if k==FRAME and x>11.3 and abs(nx)>.81:etch=mark(T,2,y,z)
            if k==BACK and ny>.6 and -84.<z< -45 and abs(x)<6.9:
                w=fade(6.9,6.26,abs(x))*fade(-45,-47,z)*fade(-84,-82,z)
                check=pyramid(.84*x+.905*z,.84*x-.905*z)
                h+=w*(check-.52)*.206;light+=w*(check-.55)*.29;roughness+=.037*w
            if k==CATCH and x>12.48:
                check=pyramid(1.43*y+1.13*z,1.43*y-1.13*z)
                h+=.128*(check-.5);light+=.25*(check-.5)
            if k==TRIGGER and ny<-.72:
                h-=.047*(.5+.5*math.cos(12.3*x))**2
            if k==SIGHT and ny>.82:
                serr=(.5+.5*math.cos(19.77*z))**2
                h-=.035*serr;light-=.15*serr
            if k==PLUG and y< -154.62:
                h+=.102*(pyramid(x+z,x-z)-.5)
            if k==BARREL:
                a=math.hypot(x,z-28.98)
                if a<6.0:
                    light*=.20;roughness=.75;wear*=.12
                else:
                    band=math.sin(48.8*(y+.02*cloud))
                    light+=.021*band
                    roughness+=.037*band
            if k==HOOD and z>39.82:
                h+=.002*math.sin(y*44);roughness+=.026*hair
            if k==SHELL:
                strip=y+.25*z-14.6
                streak=noise(Q,strip*7.,z*.043)
                light+=.063*streak;roughness+=.045*streak
                if abs(x)>6.92 and abs(nx)>.91:
                    etch=mark(T,3,(strip if x>0 else -strip)-25,z+70)
                    rib=fade(1.26,.65,abs(strip-4.7))*fade(-11,-16,z)*fade(-78,-72,z)
                    h+=.106*rib;light-=rib*.075
            if k==SHOE:
                if abs(x)>7.45:
                    ramp=fade(22,24,y)*fade(57,55,y)
                    h-=.094*ramp*max(0,math.cos(y*4.55))**2
                if nz<-.85:
                    h-=.028*(.5+.5*math.cos(y*6.2))**2
            if m==10:
                # Long grain with cathedrals, medullary rays, two uncut diamonds and a smooth rosette seat.
                u=(y+.354*z-17.12)*.9426
                v=(z-.354*(y-17.12))*.9426
                p=u+seed
                dw=noise(Q,p*.115,v*.032)
                drift=p+3.22*dw+1.82*math.sin(v*.058+p*.064)+.43*noise(Q,p*.42,v*.052)
                ridge=math.hypot(drift*.86+2.,(v+36.)*.28)
                line=ridge*4.2+.73*noise(Q,drift*.54,v*.14)+.17*noise(Q,drift*2.43,v*.28)
                fire=(.5+.5*math.sin(line))**5
                fleck=noise(Q,drift*6.6,v*.46)
                pore=fade(.49,.91,fleck)*sat(.8+.5*mid)
                long=noise(Q,drift*1.38,v*.118)
                figure=noise(Q,drift*.27,v*.064)
                hue=1.02+.205*figure+.087*long+.066*fleck-.146*fire+.036*fine+.041*cloud
                r=112*hue+12*figure;gr=61*hue+6*long;b=33*hue+3.4*dw
                light=1.-.28*dirt-.15*pore
                roughness=.352+.047*figure+.028*fleck+.105*pore-.033*fire
                h=.004*long+.003*fleck-.021*pore-.004*fire+.0015*fine
                wear=.05*rub
                if abs(x)>11.8:
                    border=14.45-abs(u)
                    upper=abs(u)*1.6+abs(v+3.72)-14.48
                    lower=abs(u)*1.6+abs(v+88.17)-14.48
                    seat=math.hypot(u,v+45.74)-7.37
                    edge=min(border,upper,lower,seat,2.85-v,95.34+v)
                    sel=fade(.18,.60,edge)*fade(11.8,13.3,abs(x))
                    chisel=fade(.20,.02,abs(edge+.20))*fade(11.8,13.3,abs(x))
                    d=pyramid(u*.735+v*.493,u*.735-v*.493)
                    h+=sel*(d-.66)*.238-.066*chisel
                    light+=sel*(d-.65)*.415-.27*chisel
                    roughness+=.067*sel+.042*chisel
            if m==7 or m==9 or m==16:wear=0
            if m==8:wear*=.35
            if m==12:wear*=.12
            # Negative depth and a partly burnished interior give a stamped mark independent of color.
            light*=1.-.13*etch
            h-=.062*etch;roughness+=.103*etch
            aa=sat(1.-.75*ao-.28*cave-.19*etch)
            for c,bc in enumerate((r,gr,b)):
                result=bc*light
                result+=wear*(190.-result)
                result+=etch*(148.-result)*(.79+.08*fine)
                base[j,i,c]=min(255,max(0,int(result+.5)))
            rough[j,i,0]=round(255*aa)
            rough[j,i,1]=round(255*min(.93,max(.18,roughness)))
            rough[j,i,2]=round(255*metal)
            dep[j,i]=h
