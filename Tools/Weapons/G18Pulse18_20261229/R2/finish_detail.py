"""Analytic granular overmould, submillimetre milled edges and ceramic ink.
All samples are in object space so the material crosses UV island boundaries.
"""
import numpy as np
import cv2
from paths import REF
# Local high-frequency residual only. Do not substitute a flat photo for the model surface.
ref=cv2.imread(str(REF),cv2.IMREAD_GRAYSCALE).astype('f')
hf=np.clip(ref-cv2.GaussianBlur(ref,(0,0),1.35),-8,8)
def speckle(x,y):
    # Irregular pressed grains of three sizes, elliptical and aligned with the rake.
    a=(x-.39*y)/2.04;b=(y+.174*x)/1.87
    i=np.floor(a);j=np.floor(b)
    dist=np.full(len(a),2.,'f')
    for di in [-1,0,1]:
        for dj in [-1,0,1]:
            m=i+di;n=j+dj
            dx=m+.5+.87*(np.sin(m*35.24+n*9.16)*3781.07%1-.5)
            dy=n+.5+.87*(np.sin(m*91.13+n*1.27)*1638.76%1-.5)
            dist=np.minimum(dist,((a-dx)**2+(b-dy)**2)*(.88+.37*(np.sin(m*7.21+n*3.3)*29.1%1)))
    return (np.exp(-dist*4.45)-.5)*2
def brush(X,Y,D,rubber):
    # Straight brushing on exposed flats and the image's observed finish grain at the side.
    z=X*.04+np.sin(Y*.93)*.028
    hair=np.sin(Y*10.7+z)+.53*np.sin(Y*22.1+z*.5)+.38*np.sin(Y*15.39-X*.06)
    salt=hf[np.clip(np.rint(Y).astype('i'),0,hf.shape[0]-1),np.clip(np.rint(X).astype('i'),0,hf.shape[1]-1)]
    salt=salt*np.clip((abs(D)-30)/25,0,1)
    relief=np.zeros(len(X),'f')
    relief[rubber]=speckle(X[rubber],Y[rubber])
    return hair,salt,relief
