"""Seamless cast bronze trim. RGB=sRGB copper/patina, A=linear roughness, N=DirectX."""
import numpy as np
import cv2
from pathlib import Path
from PIL import Image
import sys
out = Path(sys.argv[-1])
rng = np.random.default_rng(73109)
h,w=256,1024
y,x=np.mgrid[0:h,0:w].astype('f')
def field(rows,cols):
    s=rng.standard_normal((rows,cols)).astype('f')
    return cv2.remap(s,x*(cols/w),y*(rows/h),cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
def sat(v):
    return np.clip(v,0,1)
def blend(a,b,t):
    return a+(np.asarray(b)-a)*t[...,None]
coarse=field(5,10)*.55+field(11,30)*.31
fine=field(40,112)*.31+field(96,270)*.19
grain=rng.standard_normal((h,w))*.066
streaks=field(85,13)*.11
broad=coarse+fine+streaks+grain
v=np.abs((y+.5)/h-.5)
rim=np.exp(-((v-.31)*21)**2)
tarnish=sat((broad+.45*v-.59)*1.9)*(1-.8*rim)
pits=sat((fine+grain*4-.76)*3.)
rub=sat(.46+.32*broad+.39*rim-.30*streaks)
tone=blend(np.array([97.,51.,25.]),[210.,149.,80.],rub)
tone=blend(tone,[48.,93.,77.],tarnish*.86)
tone*=((1-.49*sat((v-.34)*8))*(1-pits*.47))[...,None]
rough=sat(.47+.10*fine+.23*tarnish+.14*pits-.16*rim)
Image.fromarray(np.uint8(np.clip(np.dstack([tone,255*rough]),0,255))).save(out/'T_TB_Trim.png')
z=.42*coarse+.18*fine+.06*streaks+.18*grain-.14*pits
dx=np.roll(z,1,1)-np.roll(z,-1,1)
dy=np.roll(z,1,0)-np.roll(z,-1,0)
n=np.dstack((dx,dy,np.ones_like(z)))
n/=np.linalg.norm(n,axis=2,keepdims=True)
Image.fromarray(np.uint8((n*.5+.5)*255)).save(out/'T_TB_Trim_N.png')
