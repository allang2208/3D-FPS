"""Matched ray-free cloth transfer plus separate nacre and natural-size tanned leather."""
from pathlib import Path
import os,sys,json,numpy as np
from PIL import Image,ImageOps
kit=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(kit/'Shell'))
import surfaces as tex
from surfaces import grid,smooth,bell,pbr,output,noise,unit,g,a,rng
def textile():
    raw=tex.bias
    def recolour(name,layer):
        b=raw(name,layer).astype('f')
        if name in ('Coat','Turn_l','Turn_r','Welt','Patch','Pocket','Scarf') or name.startswith('Sleeve_'):
            # A sand-coloured heavy weave in both axes, without the long vertical highlights.
            c=b[:,:,:3]
            mean=np.mean(c,axis=(0,1))
            c[:]=.57*c+.43*mean
            c*=[.82,.86,.925]
            # Low contrast cross threads break up the longitudinal slubs of the original stock.
            dims=c.shape[:2]
            lint=noise(dims,2.4,1.28)
            i,j=np.indices(dims,dtype='f')
            weft=np.sin(i*2.21+.51*lint)*np.cos(j*2.17+.29*lint)
            thread=.48*noise(dims,1.1)+.58*noise(dims,1.61,4.3)+.85*weft
            c+=thread[:,:,None]*11.3
            b[:,:,3:5]=127.5+(b[:,:,3:5]-127.5)*.79
            b[:,:,3:5]+=tex.normal(thread*.089)[:,:,:2]*127.5
        elif name in ('Shawl','Mantle'):
            b[:,:,:3]*=[1.14,1.19,1.29]
        return np.clip(b,0,255).astype('B')
    tex.bias=recolour
    tex.textiles()
    tex.findings()
def nacre():
    out=np.empty((2048,2048,9),'B')
    # The UV lines follow the varying leaf contour, so each growth ring echoes its lip.
    for k in range(16):
        dims=512,512
        v,u=grid(dims);x=(u-.5)/.45;t=(v-.05)/.9
        dust=noise(dims);fleck=noise(dims,3)
        haze=noise(dims,46);stain=noise(dims,12,.64)
        y=t+.008*stain+.004*fleck+.011*haze
        bands=y+.15*x*x*(1-t)+.025*x
        rays=.5+.5*np.cos((x*(1.14-.54*t)+.023*haze+.006*stain)*84)
        crescents=bell(np.sin(27*bands+2*np.cos(bands*9)+k*.8)/.22)
        shell=.5+.5*np.cos(11*bands+1.28*haze+.75*stain+.24*rays)
        root=1-smooth((y-.095)/.57)
        worn=smooth((.036+np.maximum(y-1,(abs(x)-1)*.52)+.003*dust)/.029)
        rim=bell((y-.948)/.014)+.44*bell((abs(x)-.943)/.038)
        keel=bell((x+.043*np.sin(t*5+k))/.107)
        cloud=smooth((haze+.61*stain-.9)/1.3)
        luma=3.95*dust+3*fleck+5.8*haze+3.9*stain+5.7*rays+6.5*crescents+13*keel-32*root-13*cloud
        albedo=np.array([188,183,177])+rng.uniform(-10,11)+luma[:,:,None]
        albedo+=np.stack([9*shell+5,5*shell+10,20*(1-shell)+3],2)
        albedo+=np.array([5,1,-10])*root[:,:,None]+np.array([12,9,4])*rim[:,:,None]
        albedo+=(np.array([178,132,79])+2*dust[:,:,None]-albedo)*(.68*worn[:,:,None])
        R=np.clip(125+54*root-24*shell-16*keel-18*rim-16*worn+10*haze+8*stain+7*dust,65,221)
        A=np.clip(249-67*root-12*cloud+4*dust,133,255)
        H=.028*dust+.035*fleck+.075*rays+.173*crescents+.143*shell+.10*stain+.40*keel+.275*rim-.22*worn
        i,j=divmod(k,4)
        out[i*512:(i+1)*512,j*512:(j+1)*512]=pbr(albedo,H,A,R,np.zeros_like(y))
    output(out,'Keratin')
def hide():
    # Periodic 16 cm patch for straps and belt. The two axes have the same density.
    dims=1024,1024
    grain=noise(dims);pull=noise(dims,9,.48);pore=noise(dims,2.3)
    large=noise(dims,94);marble=noise(dims,23)
    split=bell((pull+.23*pore+.16*marble+.065*grain)/.138)
    dents=bell((pore-.38*pull+.14*grain)/.28)
    faded=smooth((large*.87+.56*marble+.42*pull-.74)/1.86)
    tone=5*large+6*marble+6*pull+4*pore+4*grain+15*faded-15*split-9*dents
    C=np.array([85,49,32])+tone[:,:,None]*[1,.84,.69]
    H=.047*grain+.156*pore+.236*pull-.31*split-.16*dents
    R=np.clip(151.+12*large+11*pore+6*pull+8*grain+21*split-16*faded,87,209)
    output(pbr(C,H,245-27*split-22*dents,R,np.zeros_like(R)),'Hide')
if __name__=='__main__':
    if 'cloth' in sys.argv:textile()
    if 'scales' in sys.argv:nacre();hide()
    for key in ('Cloth','Trims','Keratin','Findings','Hide'):
        f=g/(key+'_NormalDX.png')
        if not f.is_file():continue
        with Image.open(f) as img:
            r,green,b=img.convert('RGB').split()
            Image.merge('RGB',(r,ImageOps.invert(green),b)).save(g/(key+'_NormalGL.png'),compress_level=3)
    (a/'atlas.json').write_text(json.dumps(dict(Cloth=tex.charts,Trims=tex.extras|tex.patches,Findings=tex.swatches,Keratin=16,Hide_cm=16),indent=2))
