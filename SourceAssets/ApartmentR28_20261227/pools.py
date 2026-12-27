"""Bake low-frequency ground response beneath the walk and the street. No per-lamp LightComponent."""
from stage import *
import sys,struct,math
import numpy as np
from random import Random
sys.path.append(str(r.parent/'CyberpunkNearBank20261028'))
from design import frame
near=read(r.parent/'CyberpunkNearBank20261028/layout.json')
mask=np.zeros((1024,2048,3),dtype=np.float32)
x0=-320.;y0=-150.;scale=3.2
def dab(x,y,rx,ry,power,ch,a=0.):
    x=(x-x0)*scale;y=(y-y0)*scale
    radius=max(rx,ry)*2.55*scale
    x1=max(0,int(x-radius));x2=min(mask.shape[1],int(x+radius)+1)
    y1=max(0,int(y-radius));y2=min(mask.shape[0],int(y+radius)+1)
    if x1>=x2 or y1>=y2:return
    X=(np.arange(x1,x2,dtype='f')[None,:]+.5-x)/scale;Y=(np.arange(y1,y2,dtype='f')[:,None]+.5-y)/scale
    c=math.cos(a);s=math.sin(a)
    d=((c*X+s*Y)/rx)**2+((c*Y-s*X)/ry)**2
    buf=mask[y1:y2,x1:x2,ch]
    buf[:]=np.maximum(buf,power*np.exp(-d))
for v in near['plants']:
    x,y,z=v['p'];rad=v['radius']
    if y<-118 or abs(x)>329:continue
    dab(x,y,rad*1.16,rad*1.06,.852,2)
    if 'Tree'in v['mesh']:dab(x,y,.889,.853,1.,2)
for x in range(-299,310,23):
    a,b,_=frame(x,7.177);dab(a,b,4.14,3.60,.84,0)
    dab(a,b,2.67,2.55,.98,0)
for x in [-259.,-201.,-99.,-61.,-30.,-2.8,18.55,42.,66.7,91.,124.,175.,220.,267.,288.]:
    a,b,_=frame(x,9.868);dab(a,b,5.73,2.78,.98,1)
    dab(a,b-1.14,6.,2.5,.96,2)
for x in [-67.,-24.5,-20.73,24.52,72.14]:
    i,j,_=frame(x,10.18)
    dab(i,j,2.,2.,1.,2)
for item in read(r.parent/'ApartmentStreetCorner20261110Formal/placement_manifest.json'):
    tag=item['label'];x,y,_=item['transform']['p']
    if 'Lamp_' in tag:dab(x*.01,y*.01,5.35,5.37,.978,0)
    if 'Tree_' in tag:dab(x*.01,y*.01,3.22,3.07,.91,2)
    if 'ParkedCar' in tag:dab(x*.01,y*.01,3.7,1.5,.81,2)
for x,y in [(-73.7,-20.9),(-108,-94.1),(126,4),(-62,-9),(-62,-33),(-62,-53),(-43,-48),(-36,-30),(-48,-12),(-37,12),(-22,19),(59,28),(91,8),(103,-28),(118,13),(148,19)]:
    dab(x,y,4.1,4.7,.77,0);dab(x+.5,y+.36,2.1,2.6,.57,1)
for x in (-122,-94,-39,36,81,146,187,225):
    dab(x,-24,19,34,.52,2,.26)
for i in (-1,1):dab(15+14*i,10,6,4,1.,0)
for x,y in [(-46,-37),(-31,-21),(-29,-10),(-46,-7),(-30,10),(-23,16),(-39,24),(64,12),(70,8),(77,14),(96,-12),(115,-35),(109,-7),(130,8),(146,11),(156,16),(174,23)]:
    dab(x,y,3.49,3.49,.85,2)
edge=np.minimum(np.arange(2048),2047-np.arange(2048))
edgeY=np.minimum(np.arange(1024),1023-np.arange(1024))
mask*=np.clip(np.minimum(edge[None,:],edgeY[:,None])/46,0,1)[:,:,None]
file=base/'Surface/T_A28_Ground.tga'
file.write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,2048,1024,24,32)+np.rint(np.clip(mask,0.,1.)*255).astype('uint8')[:,:,::-1].tobytes())
print('Ground mask',file,sha(file))
