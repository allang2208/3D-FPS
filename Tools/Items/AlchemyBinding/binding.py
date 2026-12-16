"""Tool a narrow turned leather edge onto the original book's own flat UV pattern.
All original colours, artwork, maps and book geometry remain external inputs.
"""
import numpy as np
from pathlib import Path
import cv2,sys,json
root=Path(sys.argv[1])
triangles=np.asarray(json.loads((root/'cover_pattern.json').read_text(encoding='utf8')),dtype='f')
size=2048
surface=np.zeros((size,size,3),'f')
valid=np.zeros((size,size),np.uint8)
for tri in triangles:
    uv=tri[:,3:]*size-.5
    p,q,r=uv
    a,b=q-p,r-p
    det=a[0]*b[1]-a[1]*b[0]
    if abs(det)<1e-6:
        continue
    l,d=np.maximum(0,np.ceil(uv.min(axis=0)).astype(int))
    right,u=np.minimum(size-1,np.floor(uv.max(axis=0)).astype(int))
    xx=np.arange(l,right+1,dtype='f')[None,:]-p[0]
    yy=np.arange(d,u+1,dtype='f')[:,None]-p[1]
    w=(b[1]*xx-b[0]*yy)/det
    v=(a[0]*yy-a[1]*xx)/det
    j,i=np.nonzero((w>=0)&(v>=0)&(w+v<=1))
    A,B,C=tri[:,:3]
    surface[j+d,i+l]=A+(B-A)*w[j,i,None]+(C-A)*v[j,i,None]
    valid[j+d,i+l]=1
x,y,z=surface[valid>0].T
z=np.abs(z)
def sat(t):return np.clip(t,0,1)
def gauss(t):return np.exp(-t*t)
def inside(t,s=.042): return sat(.5+t/(2*s))
def line(t,w):return inside(w-np.abs(t),.033)
def grid(p,spacing):return (p+spacing*.5)%spacing-spacing*.5

# Front/back and the outer bevel of each board. No wrap on the inside pages.
w=15.519
h=12.093
v=h-abs(y)
dx=np.minimum(x-1.03,w-x)
d=np.minimum(dx,v)
t=np.where(dx<v,y,x)
safe=inside(z-2.435)*inside(x-.994)
# Leave the original foot imprint readable between the two corner pieces.
clearance=inside(-y-10.9)*inside(3.31-abs(x-8.35),.33)
turn=inside(.596-.414*clearance-d)*safe
# Double gold fillet over a plum morocco return, hand-stitches between two recessed channels.
gold=np.maximum(line(d-.104,.038),line(d-.512,.025))
seam=line(d-.31,.032)*inside(.116-np.abs(grid(t+.27*d,.338)),.023)
hole=gauss((d-.31)/.065)*gauss((np.abs(grid(t+.27*d,.338))-.112)/.035)
channel=gauss((d-.31)/.09)
rolled=gauss((d-.162)/.128)+.34*gauss((d-.50)/.074)
# Pierced triangular shoes, with short curled lobes and tiny bosses along the outer two edges.
bevel=np.minimum.reduce([1.89-dx,1.91-v,1.438-dx-v+.556*gauss((v-.265)/.218)+.556*gauss((dx-.265)/.218)])
edge=inside(bevel)*safe
stud=np.maximum.reduce([gauss(np.hypot(dx-a,v-b)/.109) for a,b in
                         ((.45,.45),(1.504,.225),(.229,1.496))])
boss=line(np.hypot(dx-.45,v-.45)-.196,.032)
carve=line(bevel-.117,.027)
rivet=stud-.58*boss
# Raised cuffs on the binding only. Allow the existing spine imprint to show through.
sx=inside(1.02-x)
rib=np.minimum.reduce([abs(abs(y)-10.49),abs(y-6.36),abs(y+3.93)])
cuff=inside(.313-rib)
spine=sx*np.maximum(cuff,inside(.447-v))
stripe=np.maximum(line(rib-.202,.038),np.maximum(line(rib,.027),line(v-.19,.051)))
gold=np.maximum(gold*turn,stripe*spine)
rng=np.random.default_rng(120918)
grain=rng.standard_normal(x.shape).astype('f')
wear=np.sin(34*x+17*y+2*z)*np.sin(19*x-23*y)
leather=np.array([57,45,72],'f')+(7.3*grain+5*wear-11*channel-23*hole+13*rolled)[:,None]
bronze=np.array([158,112,46],'f')+(11*wear+9.8*grain+37*rivet-48*carve)[:,None]
color=leather+(bronze-leather)*np.maximum(gold,edge)[:,None]
color+=(np.array([141,109,73],'f')-color)*(seam*turn*(1-edge))[:,None]
mask=np.maximum.reduce((turn,edge,spine))
height=turn*(.84*rolled-.55*channel+.66*seam-.53*hole+.32*gold)
height=height*(1-edge)+edge*(1.8+1.04*rivet-.48*carve)+spine*(.97*gauss(rib/.28)+.57*stripe)
height+=.076*grain
data=np.zeros((size,size,5),'f')
data[valid>0]=np.column_stack([np.maximum(color,6),mask,height])
# Extrude islands in texture space to avoid bleed into bevels.
for _ in range(6):
    m=cv2.dilate(valid,np.ones((3,3),np.uint8))
    grow=m>valid
    adjacent=cv2.boxFilter(valid.astype('f'),-1,(3,3),normalize=False)
    for k in range(5):
        layer=data[:,:,k]
        layer[grow]=cv2.boxFilter(layer,-1,(3,3),normalize=False)[grow]/adjacent[grow]
    valid=m
gy,gx=np.gradient(cv2.GaussianBlur(data[:,:,4],(3,3),.48))
vec=np.stack((-gx,-gy,np.ones_like(gx)),axis=-1)
unit=vec/np.linalg.norm(vec,axis=-1,keepdims=True)
rgba=data[:,:,:4].copy()
rgba[:,:,3]=1+254*sat(rgba[:,:,3])
for key,values,indices in [('Border',rgba,[2,1,0,3]),('N',128+127*unit,[2,1,0])]:
    path=root/('T_AlchemyEdge_'+key+'.png')
    if not cv2.imwrite(str(path),np.ascontiguousarray(np.clip(values[::-1,:,indices],0,255),dtype=np.uint8)):
        raise OSError(path)
    print(path)
