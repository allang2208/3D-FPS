"""Original paper stocks, ruling, silk, bronze and edge grain. The cover has its own UVs."""
from pathlib import Path
import cv2
import numpy as np
import sys
from PIL import ImageFont

out=Path(sys.argv[1])/'Textures'
afternoon='--afternoon' in sys.argv
out.mkdir(parents=True,exist_ok=True)
n=1024
generator=np.random.default_rng(121212)
y,x=np.indices((n,n),dtype=np.float32)
def fibre(w,h=None):
    noise=generator.standard_normal((int(n/(h or w)),int(n/w))).astype('f')
    return cv2.resize(noise,(n,n),interpolation=cv2.INTER_CUBIC)
def bell(t):
    return np.exp(-t*t)
def clamp(v):
    return np.clip(v,0,1)
mottle=fibre(57)
stain=fibre(13)
cotton=fibre(1.35,6.35)
grain=fibre(1)
h=.13*grain+.11*cotton+.4*stain+.87*mottle
d=np.minimum.reduce([x-14,704-x,y-17,1007-y])
worn=np.exp(-np.maximum(0,d+5*fibre(28)+1.6*fibre(3))/17)
age=.64*worn+.17*clamp((fibre(11)*.73+mottle-.87))
value=8*grain+4*cotton+5.7*stain+8*mottle
c=np.array([190,155,103],'f')+value[...,None]-age[...,None]*np.array([57,84,75],'f')
rough=.731+.044*grain+.047*stain
metal=np.zeros_like(x)
ao=.965-.12*worn+.03*cotton
# Ink studies of rosettes, pattern tracings and cartouches on the lower sheets.
ink=np.zeros_like(x)
def line(a,b,opacity=.77,thickness=1):
    cv2.line(ink,a,b,opacity,thickness)
def ring(a,r,opacity=.75,thickness=1):
    cv2.circle(ink,a,r,opacity,thickness)
for inset in (25,31,44):
    cv2.rectangle(ink,(inset+11,inset+17),(704-inset,1007-inset),.67,2 if inset==31 else 1)
for i in range(95):
    yy=59+i*9
    for u,direction in ((59,1),(657,-1)):
        line((u,yy),(u+direction*(17 if i%5==0 else 7),yy),.5)
for u,v,r in [(356,602,236),(153,153,68),(552,160,77),(558,881,81),(148,885,72)]:
    for ratio in (1,.9,.83,.6,.49,.22):
        ring((u,v),int(r*ratio),.71,2 if ratio==.9 else 1)
    for i in range(12):
        a=i*np.pi/6
        a0=int(u+r*.36*np.cos(a)),int(v+r*.36*np.sin(a))
        ring(a0,int(r*.35),.58)
        line((u,v),(int(u+r*1.09*np.cos(a)),int(v+r*1.09*np.sin(a))),.37)
for y0 in [93,264,387,733,901]:
    for j in range(6):
        xx=280
        for i in range(9):
            length=int(generator.integers(4,18))
            line((xx,y0+j*8),(xx+length,y0+j*8),.72)
            xx+=length+int(generator.integers(3,8))
for y0 in [177,402,703,950]:
    line((73,y0),(649,y0),.74)
    for xx in (90,625):
        ring((xx,y0),5,.64,2)
a=ink*clamp(.84+.09*grain+.06*stain)
c+=(np.array([59,44,30])+.59*value[...,None]-c)*a[...,None]
h-=.36*a
# Hammered warm bronze.
where=(x>=722)&(y<410)
patina=clamp(.19+.28*mottle+.22*stain+.13*grain)
rgb=np.array([179,126,56])+(11*grain+9*stain)[...,None]-patina[...,None]*np.array([92,57,12])
c[where]=rgb[where]
h[where]=(.16*stain+.075*grain)[where]
metal[where]=(.91-.48*patina)[where]
rough[where]=(.265+.232*patina+.041*grain)[where]
ao[where]=.96
# Woven double selvage in vermilion.
where=(x>=722)&(y>=410)&(y<840)
stripe=bell((abs(x-873)-94)/3.1)+bell((abs(x-873)-102)/2.1)
thread=np.sin(x*2.4)*np.cos(y*2.47)
silk=np.array([23,94,149] if afternoon else [119,32,22])+(5*stain+7*cotton+5*thread+6*grain)[...,None]
silk+=stripe[...,None]*np.array([73,96,37])
c[where]=silk[where]
h[where]=(.28*thread+.16*cotton+.54*stripe)[where]
rough[where]=(.58+.055*stain)[where]
where=(x>=722)&(y>=840)
c[where]=np.array([135,90,49])+value[where,None]
h[where]=.17*cotton[where]+.05*grain[where]
# The right atlas half is a continuous stamped leather board. Coordinates in
# this map are bottom-up throughout, so text can follow the board's world UVs.
fontfile=Path(__file__).resolve().parents[3]/'Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf'
def inscription(target,text,mid_x,mid_y,height,advance):
    face=ImageFont.truetype(str(fontfile),height)
    for i,ch in enumerate(text):
        if ch.isspace():
            continue
        glyph=face.getmask(ch,mode='L')
        w,ht=glyph.size
        left=int(mid_x+(i-.5*(len(text)-1))*advance-w*.5)
        base=int(mid_y-ht*.5)
        target[base:base+ht,left:left+w]=np.array(glyph,dtype='f').reshape(ht,w)[::-1]/255

note=np.zeros_like(x)
for index,words in enumerate(['梦','海','龙'] if afternoon else ['初稿','修订','定稿']):
    inscription(note,words,598,818-index*283,49,59)
c+=(np.array([48,37,21],'f')-c)*note[...,None]
maps=np.zeros((2048,2048,7),dtype='f')
maps[:n,:n]=np.dstack((c,h,ao,rough,metal))

def hide():
    pores=fibre(1.7)
    ridges=fibre(6,8)
    creases=bell((fibre(26,38)+.22*ridges+.09*pores)/.118)
    panel=np.array([30,51,66],'f')+(6*mottle+3*grain+4.5*pores+4*ridges+7*creases)[...,None]
    return np.dstack((panel,.37*ridges+.21*pores-.47*creases,.96+.042*pores,
                      .51+.055*ridges+.035*pores+.045*creases,np.zeros_like(x)))
overlay=hide()
overlay[:,:589,:3]*=.88
transverse=8*grain+6*stain+5*mottle+fibre(2,75)*18
overlay[:,595:802,:3]=np.array([188,151,104])+transverse[:,595:802,None]
overlay[:,595:802,3]=.38*fibre(1.6,50)[:,595:802]
overlay[:,595:802,5]=.76
strip=bell((abs(x-910)-69)/3.8)
overlay[:,803:,:3]=np.array([183,117,34])+(6*grain+5*thread+6*cotton+26*strip)[:,803:,None]
overlay[:,803:,3]=(.29*thread+.19*cotton)[:,803:]
maps[n:,:n]=overlay
board=np.vstack((hide(),hide()))
foil=np.zeros((2048,1024),dtype='f')
crease=np.zeros_like(foil)
for k in (58,70):
    cv2.rectangle(foil,(k,280+k),(1020-k,1744-k),.93,3 if k==58 else 2)
for k in (39,44,81):
    cv2.rectangle(crease,(k,280+k),(1020-k,1744-k),1,3)
for i in range(90,946,16):
    for j in (329,1695):
        cv2.line(foil,(i,j),(i+8,j),.76,2)
for i in range(353,1688,16):
    for j in (49,971):
        cv2.line(foil,(j,i),(j,i+8),.76,2)
if afternoon:
    inscription(foil,'午后的笔记本',516,1577,94,108)
    inscription(foil,'白纸 · 蓝海',516,1489,41,47)
else:
    inscription(foil,'设计图册',516,1577,114,139)
    inscription(foil,'装备 · 武器',516,1489,41,47)
for i in [147,880]:
    cv2.polylines(foil,[np.array([[i-27,1577],[i,1585],[i+27,1577],[i,1569]],np.int32)],True,1,3)
for y0 in (364,1660):
    cv2.line(foil,(134,y0),(886,y0),.75,2)
for a,b in [(143,353),(859,883)]:
    cv2.line(foil,(a,1489),(b,1489),.83,2)
gr=np.tile(grain,(2,1))
foil=clamp(foil*(.989+.088*gr))
board[:,:,:3]+=(np.array([210,162,78],'f')+gr[...,None]*6-board[:,:,:3])*foil[...,None]
board[:,:,3]+=cv2.GaussianBlur(1.35*foil-1.42*crease,(5,5),1.)
board[:,:,5]-=.18*foil
board[:,:,6]=.63*foil
maps[:,n:]=board
c=np.clip(maps[:,:,:3],8,215)
h,ao,rough,metal=(maps[:,:,idx] for idx in range(3,7))
dy,dx=np.gradient(h)
normal=np.stack((-dx,-dy,np.ones_like(dx)),axis=-1)
normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
for k,data in [('BC',c),('N',normal*127.+128),('ORM',clamp(np.stack((ao,rough,metal),axis=-1))*255)]:
    fp=out/f'T_EquipmentDraft_{k}.png'
    if not cv2.imwrite(str(fp),np.ascontiguousarray(data[::-1,:,::-1],dtype=np.uint8)):
        raise OSError(fp)
    print(fp)
