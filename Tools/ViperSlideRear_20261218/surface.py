"""Procedural 4K PBR authoring in the assembled object coordinate system, with WS1 relief data."""
from pathlib import Path
import math,os,json,sys,time
os.environ['NUMBA_NUM_THREADS']='8'
os.environ['OPENBLAS_NUM_THREADS']='1'
import cv2,numpy as np
from PIL import ImageFont
from numba import njit,prange
cv2.setNumThreads(6)
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name;geo=job
out=job/'Export'/'Maps';out.mkdir(exist_ok=True,parents=True)
layout=json.loads((geo/'layout.json').read_text())
parts=layout['parts']
# Physical slots: DLC, compensator, copper titanium finish, hammer, frame, machined steel,
# magazine catch, brushed shell, floorplate, high traction overmould, phosphor, cartridge brass.
palette=np.array([[35,36,40,.6,0],[57,62,69,.316,.89],[47,51,56,.37,.88],[204,132,72,.258,.985],
 [185,111,58,.281,.97],[46,50,56,.378,.81],[93,97,103,.296,.945],[65,69,74,.39,.86],
 [91,99,106,.332,.954],[39,42,46,.473,.012],[38,40,44,.551,.0],[146,225,174,.29,.01],[190,137,55,.238,1]],np.float32)
rng=np.random.default_rng(122018)
grain=rng.uniform(-1,1,(1024,1024)).astype('f')
def make_scratches():
    # Fine local abrasion interrupted by oil and protected zones.
    img=np.zeros((3072,3072),np.uint8)
    for j in range(2850):
        x,y=rng.integers(0,3072,2);angle=rng.normal(.17,.54)+(math.pi*.44 if j%6==0 else 0)
        length=4+rng.exponential(17)
        a=int(x+math.cos(angle)*length);b=int(y+math.sin(angle)*length)
        cv2.line(img,(int(x),int(y)),(a,b),int(rng.uniform(43,218)),1 if j%33 else 2,cv2.LINE_AA)
    return cv2.GaussianBlur(img,(3,3),.56).astype('f')/255.
def stamp():
    # Original roll marks and engraved inspection marks. Glyph masks are sampled by the material pass.
    maps=np.zeros((4,2176,6400),np.uint8)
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
    def line(k,a,b,weight=4):
        xy=lambda p:(round((p[0]+160)*24),round((52-p[1])*24))
        cv2.line(maps[k],xy(a),xy(b),255,weight,cv2.LINE_AA)
    # Designed in mm on the two different recessed lands. The ejection opening occupies the upper reverse.
    lettering(0,-44.0,27.35,23.6,4.28,'VIPER','bahnschrift',46)
    lettering(0,-15.1,27.07,10.1,3.73,'2011','bahnschrift',19)
    lettering(0,-43.85,21.87,28.2,1.74,'P V   /   S E R I E S   0 2','bahnschrift',4)
    line(0,(-18.75,22.9),(-17.24,27.5),6)
    line(0,(-12.72,21.03),(-5.1,21.03),4)
    # Two broken, tapered strokes of a split V.
    for pts in [[(-54.2,27.6),(-52.45,27.6),(-50.1,21.3),(-50.86,20.1)],
                [(-49.82,22.68),(-48.3,27.6),(-46.68,27.6),(-49.62,21.32)]]:
        cv2.fillPoly(maps[0],[np.rint([[(x+160)*24,(52-y)*24]for x,y in pts]).astype('i')],255,lineType=cv2.LINE_AA)
    lettering(1,3.5,21.72,24.9,2.18,'PV  02   -   0718','consolab',13)
    line(1,(31,20.55),(39,20.55),4)
    lettering(1,41.1,21.72,10.5,2.18,'9 mm','bahnschrift',17)
    lettering(2,-48,10.13,16.5,1.74,'P V - 0 7 1 8','consolab',1)
    lettering(3,-51.,33.82,12.5,1.87,'9 x 19','bahnschrift',24)
    return np.stack([cv2.GaussianBlur(t,(5,5),.82) for t in maps])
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

@njit(parallel=True,cache=True,fastmath=True)
def paint(g,t,occ,base,orm,dep,ws,Q,wears,T,pal,identity):
    for j in prange(g.shape[0]):
        for i in range(g.shape[1]):
            k=t[j,i,0]
            if not k:continue
            m=t[j,i,1];obj=identity[k];x,y,z,nx,ny,nz,conv,cave=g[j,i]
            r,gr,b,rough,met=pal[m];covered=sat(occ[j,i]);free=1.-covered
            side=1 if x>0 else -1
            ax=abs(x);ay=abs(y)
            u=y+.13*x+.06*z;v=z+.61*x-.06*y
            macro=noise(Q,.053*u,.082*v)*.65+noise(Q,.167*v,.109*u)*.35
            grain=noise(Q,u*7.51+10,v*7.18+98)
            grit=noise(Q,u*3.6+v*.5,v*4.83-.82*u)
            mott=noise(Q,.56*u,.62*v)
            # Two directional fields tied to the surface in model space so islands join across seams.
            zt=math.sqrt(x*x+(z-26.092)*(z-26.092))
            if m==3:
                # Lathe / circumferential tool finish and an intermittent oil sheen.
                brush=noise(Q,y*7.25,math.atan2(z-26.092,x)*3.4)*.57+math.sin(y*28.4)*.43
            elif m==8:
                brush=noise(Q,(y+.289*z)*6.34,z*.22)
            else:
                tr=z if abs(nx)>.65 else x if abs(nz)>.6 else z+.25*x
                brush=noise(Q,.21*u,tr*8.5+.056*u)
            pat=sat(.35+.62*macro+.36*mott+.32*grain)
            gloss=0.
            if m==1:gloss=.70*fade(5,18,y)*fade(62,39,y)+.33*fade(-64,-82,y)
            if m in (5,6,7):gloss=.46*fade(8,21,z)+.37*fade(20,36,y)
            if m==8:gloss=.69*fade(-40,-15,z)+.35*fade(-80,-97,z)
            if m==3 or m==4:gloss=.44
            if m==10:gloss=.45*fade(-1,-38,z)*fade(-100,-66,z)
            gloss=sat(gloss)*free
            metal=m not in (9,10,11)
            # Recesses are protected. Highlight wear is intermittent, never a continuous painted outline.
            edge=sat(conv*(.61+.43*pat+.19*mott)*(.44+.56*free))
            pit=sat(cave*.85+covered*.21)
            sc=wears[int((v+side*22)*13.4)%3072,int((u+side*53)*13.4)%3072]
            abrasion=sc*free*(.09+.79*pat)
            wear=fade(.23,.83,edge)*(.37+.62*pat)
            if metal:
                tint=1+.065*macro+.03*mott+.021*grain+.027*brush-.08*pit+.067*gloss
                rough+=.032*macro+.015*mott+.017*grain+.026*brush+.064*pit-.072*gloss
                amount=.00057*grain+.00031*grit+.00104*brush-.0075*abrasion
                pale=(76*wear+38*abrasion)*(.4 if m in (3,4,12) else 1.)
                rough-=.105*wear+.06*abrasion
                met=sat(met+.075*wear-.018*pit)
            else:
                tint=1.+.076*grain+.055*grit+.052*macro-.05*covered
                rough+=.031*grit+.021*grain+.018*macro-.038*gloss
                pale=8.6*wear+6.*abrasion
                amount=.0053*grit+.0041*grain-.004*abrasion
            if m==10:
                # Double-border traction panel in the native, inclined palm frame.
                a=(y+.302*z-24.9)
                region=min(12.9-abs(a),z+86.,-z-9.,(z+86.+12.9-abs(a))*.72-3.,(-z-9.+12.9-abs(a))*.72-2.4)
                coverage=fade(14.75,15.45,ax)*fade(.69,.95,abs(nx))
                motif=pyramid((a+z*.47)/1.36,(a-z*.47)/1.36)
                knurl=coverage*fade(.2,1.04,region)
                groove=(math.exp(-((region-.05)/.135)**2)+.6*math.exp(-((region+.49)/.102)**2))*coverage
                amount+=.066*(motif-.55)*knurl-.027*groove
                rough+=knurl*(.076-.092*motif)+groove*.048
                tint*=1.-.38*groove+knurl*(.27*motif-.155)
                if z<-90:
                    amount+=.009*math.sin((y+z*.28)*9.2)*fade(-90,-94,z)*abs(nx)
            if obj==4:
                cap=fade(13.96,14.4,ax)*fade(.75,.99,abs(nx))
                grip=pyramid((y+z)*1.43,(y-z)*1.43)
                amount+=cap*(grip-.47)*.046
                rough+=cap*(.06-.11*grip)
            if obj==6:
                # Anti-glare score lines across rear sight and flat top strip.
                h=fade(.77,.94,ny)*fade(52,56,y)*fade(32,34,z)
                top=fade(34,36,z)*fade(.79,.99,nz)*fade(5.54,4.95,ax)*fade(-98,-93,y)*fade(10,6,y)
                lines=fade(.60,.96,math.cos(14.7*z))
                deck=fade(.52,.965,math.cos(12.3*x))
                amount-=.023*h*lines+.009*top*deck
                tint*=1.-.26*h*lines-.072*top*deck
                rough+=.09*h+.045*top
            if obj==10:
                # Slightly warmer and less reflective at the inner lip.
                depth=fade(-116.,-130.,y)*fade(11.8,5.25,zt)
                tint*=1.-.25*depth;rough+=.085*depth
            if obj==9:
                heat=fade(-72,-118,y)
                b+=heat*9.;gr-=heat*6.;tint*=1.-heat*.075
            if obj==23:
                # Rub on the long feed rails follows the insertion vector.
                run=fade(.68,.99,abs(nx))*fade(-98,-92,z)*fade(-5,-19,z)
                witness=run*(.50+.5*noise(Q,(y+.295*z)*1.3,z*.036))
                rough-=.082*witness;tint+=.095*witness
            engraving=0.
            if obj==6 and abs(ax-10.982)<.19 and abs(nx)>.86:
                engraving=mark(T,0 if side==1 else 1,side*y,z)
            elif obj==36 and side<0 and abs(ax-11.94)<.22 and abs(nx)>.9:
                engraving=mark(T,2,y,z)
            elif obj==9 and abs(nx)>.45:
                engraving=mark(T,3,y,z)
            if engraving>0:
                amount-=.063*engraving
                rough+=.123*engraving
                pale+=engraving*(77 if m==1 else -45 if m==3 else 54)
                met-=engraving*.25
            if m==11:
                amount=0.;tint=1.;pale=0.
            dep[j,i]=amount
            base[j,i,0]=min(255.,max(1.,r*tint+pale))
            base[j,i,1]=min(255.,max(1.,gr*tint+pale))
            base[j,i,2]=min(255.,max(1.,b*tint+pale*.976))
            orm[j,i,0]=255*sat(1.-covered*.86-.145*cave)
            orm[j,i,1]=255*sat(rough);orm[j,i,2]=255*sat(met)
            ws[j,i,0]=255*edge;ws[j,i,1]=255*pit;ws[j,i,2]=orm[j,i,0];ws[j,i,3]=255*gloss
