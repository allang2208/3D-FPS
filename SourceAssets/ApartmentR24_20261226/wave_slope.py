"""Bake two periodic Fourier slope fields as linear scalar data. Not a color map."""
from stage import *
import numpy as np,struct
n=512
x,y=np.meshgrid(np.fft.fftfreq(n)*n,np.fft.fftfreq(n)*n)
rng=np.random.default_rng(17293)
def spatial(angle,spread,period):
    a,b=np.cos(angle),np.sin(angle)
    u=(x*a+y*b)/spread
    v=y*a-x*b
    r2=np.maximum((u*u+v*v),.01)
    H=np.fft.fft2(rng.normal(size=(n,n))) * (np.exp(-period*period/r2-r2/(187**2))*(v*v/r2+.21))**.5/r2
    H[0,0]=0
    values=[]
    for j in (x,y):
        z=np.real(np.fft.ifft2(H*(1j*j)))
        values.append(z/z.std())
    return values
data=np.stack(spatial(.22,.24,13.)+spatial(-.53,.56,19.),-1)
arr=np.clip(np.rint(127.5+33*data),0,255).astype('uint8')
dest=base/'Sea';dest.mkdir(exist_ok=True)
# Truecolor TGA, top-left origin, BGRA order. Signed slopes in RG and BA.
(dest/'T_A24_Chop.tga').write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,n,n,32,40)+arr[:,:,[2,1,0,3]].tobytes())
