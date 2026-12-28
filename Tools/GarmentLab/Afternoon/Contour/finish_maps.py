"""Weave a finer twill, then bake separate conditioned calfskin and reproject the R8 display mesh."""
from pathlib import Path
import sys,os,runpy,numpy as np
from PIL import Image,ImageOps
kit=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(kit/'Nacre'),str(kit/'Shell')]
import bake as layers
from surfaces import output,noise,pbr,smooth,bell,unit,g,normal
base=layers.tex.bias
def bias(name,block):
    q=base(name,block).astype('f')
    dims=q.shape[:2]
    i,j=np.indices(dims,dtype='f')
    blue=name in ('Mantle','Shawl','Tunic')
    if blue or name.startswith(('Sleeve_','Turn_')) or name in ('Coat','Pocket','Welt','Scarf','Patch','Leg_l','Leg_r'):
        yarn=noise(dims,2.,.87)
        # Fine alternating chevrons with subdued variation between the picks.
        lift=np.abs(((j+1.25*yarn)/21.)%2-1)*21.
        twill=np.cos(1.38*i+1.22*lift+.41*yarn)
        rib=np.cos(i*2.63)*np.cos(j*2.07)
        H=.043*twill+.04*rib+.031*yarn
        c=q[:,:,:3]
        if blue:
            c*=np.array([.83,.91,.955])
            c+=((3.75*twill+1.4*rib)+.97*yarn)[:,:,None]
        else:
            c*=[.967,.986,1.015]
            c+=(2.8*twill+.63*yarn)[:,:,None]
        n=q[:,:,3:6]/127.5-1.
        n[:,:,:2]=n[:,:,:2]*.82+normal(H)[:,:,:2]
        q[:,:,3:6]=unit(n)*127.5+127.5
        q[:,:,7]=np.clip(q[:,:,7]-9.+4.6*twill,145,245)
    return np.clip(q,0,255).astype('B')
def boot():
    d=(1536,1536)
    dust=noise(d);grain=noise(d,3.64,.71);haze=noise(d,144.)
    wear=noise(d,29,1.24);hide=noise(d,7.8,.84)
    cells=bell((hide-.53*grain+.22*wear+.084*dust)/.135)
    pore=smooth((-grain-1.06)/1.05)
    pull=bell((noise(d,12.4,3.3)+.18*hide+.149*grain+.08*dust)/.084)
    softened=smooth((haze+wear*.54-.43)/1.86)
    tone=2.2*haze+2.4*wear+2.6*dust-7.6*pore+3.8*grain+6*softened-4.3*cells-4.4*pull
    base=np.array([64.,41.,30.])+tone[:,:,None]*[1,.82,.69]
    H=.029*dust+.082*grain+.096*hide-.162*cells-.14*pore-.097*pull
    R=np.clip(148+7*hide+6*wear+9*pore-18*softened+5*dust+6*cells,94,195)
    output(pbr(base,H,250-14*cells-13*pore,R,np.zeros_like(R)),'Calfskin')
    with Image.open(g/'Calfskin_NormalDX.png') as img:
        r,green,b=img.convert('RGB').split()
        Image.merge('RGB',(r,ImageOps.invert(green),b)).save(g/'Calfskin_NormalGL.png',compress_level=3)
layers.tex.bias=bias
if 'boot_only' not in sys.argv:
    sys.argv=['bake.py','cloth','scales']
    runpy.run_path(str(kit/'Nacre/bake.py'),run_name='__main__')
boot()
