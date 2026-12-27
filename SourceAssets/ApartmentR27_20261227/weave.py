"""R27 contact finishes. Bake eight periodic profiles to two GPU-compressed linear maps.
RG tangent slopes in a normal map; RGB = fibre lightness, roughness modulation, exposed crown.
"""
from stage import *
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
import struct
n=480
v,u=np.indices((n,n),dtype='f')/n
tau=2*np.pi
rng=np.random.default_rng(278630)
def grain(y,x):
    a=gaussian_filter(rng.standard_normal((n,n),dtype='f'),(y,x),mode='wrap')
    return (a-a.mean())/(a.std()+1e-6)
def peak(d,f=4.):
    return np.exp(-(((d+.5)%1.-.5)*f)**2)
def rand(a,b,c):
    return rng.uniform(a,b,c).astype('f')
def bake(i):
    patch=grain(17,20);pore=grain(.68,.68);fuzz=grain(.31,.27);marble=grain(6,4)
    soft=.72*patch+.39*marble
    if i in (0,4):
        # A continuous twisted plain weave or a chunkier broken twill.
        a=u*(63 if i==0 else 39)+.06*grain(31,12)+.063*patch
        b=v*(64 if i==0 else 42)+.048*grain(9,24)+.083*patch
        warp=peak(a,3.23);weft=peak(b,3.53)
        shift=np.tanh(3.9*np.cos(tau*((np.floor(a+.5)+np.floor(b+.5))%(2 if i==0 else 3))/(2 if i==0 else 3)))
        gx=warp*(1+.15*np.sin(tau*(3*a+.62*b)+patch))
        gy=weft*(1+.18*np.cos(tau*(a*.61-3*b)+marble))
        h=.44*(gx+gy)+.18*shift*(gx-gy)+.087*pore+.07*soft
        cord=(peak(a/(7 if i==0 else 13),18)+peak(b/(8 if i==0 else 14),22))
        h+=cord*(.22 if i==0 else .062)
        shade=.25*soft+.12*fuzz+.52*(h-.43)+.128*cord
        scatter=.28*pore-.61*(h-.43)+.16*patch
        crown=.24+.65*h
    elif i==1:
        # Different-length closed cotton loops, gathered in pairs. Bake both rim and recessed centres.
        h=np.zeros_like(u)
        for k in range(2):
            a=u*35+.17*grain(11,10)+.072*pore+.46*k
            b=v*29+.17*grain(7,18)+.102*marble+.47*k
            x=(a+.5)%1-.5;y=(b+.5)%1-.5
            d=np.sqrt(((x+.29*y)*1.34)**2+(y*.92)**2)
            z=np.exp(-((d-(.256+.043*soft))/.125)**2)
            h=np.maximum(h,z*(.81+.087*marble+.091*pore))
        h+=.088*fuzz+.13*soft+.072*pore
        shade=.51*(h-.45)+.092*pore+.106*soft
        scatter=.19*fuzz+.108*marble-.27*(h-.46)
        crown=.099+h*.84
    elif i==2:
        # Grained upholstery with compressed cells and forked valleys.
        count=3400
        tree=cKDTree(rand(0,1,(count,2)),boxsize=1)
        q=np.stack([(u+.0041*patch+.00083*pore)%1,(v+.0036*marble+.0009*pore)%1],axis=-1)
        d=tree.query(q,k=2)[0]
        ridge=np.exp(-(d[:,:,1]-d[:,:,0])*571.)
        pits=np.maximum(0.,grain(.97,.78)-1.38)
        crease=np.exp(-((grain(11,46)+.15*marble+.021*pore)*9.8)**2)
        h=.31-.519*ridge+.052*marble+.034*pore-.069*pits-.156*crease
        shade=.365*(h-.2)+.229*soft+.04*pore
        scatter=.37*ridge-.129+.062*pore+.15*soft+.14*crease
        crown=.55-.397*ridge+.1*soft
    elif i in (3,5):
        # Rolling mill and turned hardware use a common direction with two scales of scoring.
        brushed=grain(.51,25)+.43*grain(.19,5)
        ribbon=grain(2.2,67)
        cut=np.maximum(0.,grain(.63,16)-1.87)
        q=grain(.41,1.8)
        cloud=.74*patch+.33*grain(5,25)
        sweep=np.sin(tau*(v*37.+.16*np.sin(tau*u)+.05*cloud))
        h=.083*brushed+.036*pore-.26*cut+.033*ribbon
        shade=.087*brushed+.109*ribbon+.155*cloud+.11*cut+.021*sweep
        scatter=.23*brushed+.109*ribbon-.28*cut-.18*cloud
        if i==5:
            h=h*.57+.094*q;shade=shade*.66+.036*q;scatter=scatter*.81+.134*pore
        crown=.47+.273*cloud+.095*ribbon+.092*cut
    elif i==6:
        # Fine diagonal grip channels with worn cross-stops.
        tread=peak(46*u+15*v+.012*soft,4.3)
        slots=peak(28*v-11*u,4.1)
        h=.185*tread+.14*slots+.037*pore-.056*marble
        shade=.32*(h-.1)+.149*soft+.055*fuzz
        scatter=.12*pore+.095*soft+.13*tread
        crown=.48+.32*tread+.11*marble
    else:
        h=.062*pore+.036*fuzz+.04*soft
        shade=.062*pore+.16*soft
        scatter=.105*marble+.096*fuzz
        crown=.55+.117*soft
    def delta(axis):
        return np.roll(h,1,axis)-np.roll(h,-1,axis)
    normal=np.stack((delta(1),delta(0),np.ones_like(u)*1.24),axis=-1)
    normal=.5+.5*normal/np.linalg.norm(normal,axis=-1,keepdims=True)
    surf=np.stack((.5+.49*shade,.5+.46*scatter,crown),axis=-1)
    return normal,surf
atlas=[np.zeros((1024,2048,3),dtype=np.uint8) for _ in range(2)]
for i in range(8):
    x=(i%4)*512;y=(i//4)*512
    for target,swatch in zip(atlas,bake(i)):
        target[y:y+512,x:x+512]=np.pad(np.rint(np.clip(swatch,0.,1.)*255).astype('uint8'),((16,16),(16,16),(0,0)),mode='wrap')
dst=base/'Surface';dst.mkdir(exist_ok=True)
for tag,a in zip(['N','Masks'],atlas):
    dest=dst/('T_A27_Yarn_'+tag+'.tga')
    dest.write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,2048,1024,24,32)+a[:,:,::-1].tobytes())
    print(dest,sha(dest))
write(dst/'layout.json',dict(extent=[2048,1024],core=480,gutter=16,channels=['albedo variation','roughness variation','fibre crown / machining polish'],tiles=['ripstop','looped cotton','full grain leather','brushed steel','herringbone','satin alloy','grip','ceramic']))
