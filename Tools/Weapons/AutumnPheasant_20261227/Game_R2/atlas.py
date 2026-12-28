from paths import *
import numpy as np
import cv2
N=4096
rng=np.random.default_rng(725)
bc=np.empty((N,N,3),np.uint8);normal=bc.copy();orm=bc.copy()
for i,(_,col,metal,rough) in enumerate(METALS):
    h=BANDS[i+1]-BANDS[i]
    t=slice(N-BANDS[i+1],N-BANDS[i])
    a=rng.standard_normal((h,N),dtype='f')
    satin=cv2.GaussianBlur(a,(37,1),7)*5
    variation=cv2.resize(rng.standard_normal((16,32),dtype='f'),(N,h),interpolation=cv2.INTER_CUBIC)
    scale=(1+satin*.024+variation*.022+a*.008)
    linear=np.array(col,dtype='f')[None,None,:]*scale[:,:,None]
    bc[t]=(255*np.where(linear<=.0031308,12.92*linear,1.055*linear**(1/2.4)-.055)).clip(0,255)
    orm[t,:,0]=255;orm[t,:,1]=((rough+satin*.015+variation*.019+a*.009)*255).clip(14,230);orm[t,:,2]=round(metal*255)
    gy,gx=np.gradient(satin*.033+a*.006)
    v=np.stack([-gx,gy,np.ones_like(gx)],axis=2)
    normal[t]=((v/np.linalg.norm(v,axis=2,keepdims=True)*.5+.5)*255).clip(0,255)
for k,v in [('BaseColor',bc),('NormalDX',normal),('ORM',orm)]:
    cv2.imwrite(str(SOURCE/('T_725_Seat_'+k+'.png')),v[:,:,::-1])
