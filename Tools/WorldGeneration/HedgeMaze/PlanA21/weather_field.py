"""Build a seamless 3-channel scalar field, not a sky photograph. R mass, G fine erosion, B narrow filaments."""
from pathlib import Path
import numpy as np,os
from PIL import Image
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))/"PlanA21"
n=1024
y=np.fft.fftfreq(n)*n
x=np.fft.rfftfreq(n)*n
fx,fy=np.meshgrid(x,y)
rng=np.random.default_rng(210159)
def density(lo,hi,stretch):
    rad=np.hypot(fx*stretch,fy)
    spectrum=(1.-np.exp(-(rad/lo)**4))*np.exp(-(rad/hi)**2)/(1.+rad)**1.43
    a=np.fft.irfft2(spectrum*np.fft.rfft2(rng.normal(size=(n,n))))
    return np.clip(.50+.183*a/max(1e-8,a.std()),.0,1.)
planes=np.stack((density(3.,65.,1.35),density(13.,154.,.8),density(37.,315.,2.73)),axis=-1)
Image.fromarray(np.rint(planes*255).astype(np.uint8)).save(base/"T_HM_A21_CirrusField.png")
print("Wrote 1024 x 1024 density field")
