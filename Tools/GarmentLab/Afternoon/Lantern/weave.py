"""GarmentLab bake for the new cut, parameterised by the length of each row."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loom import mm,unit,root,a,g,output
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
data=np.load(a/'tailored.npz')
atlas=np.empty((2048,2048,9),np.uint8);atlas[:]=[26,31,50,128,128,255,206,215,0]
rng=np.random.default_rng(41295)
def bell(v):return np.exp(-v*v)
def field(h,w,sx,sy):
    q=gaussian_filter(rng.normal(size=(h,w)).astype('f'),(sy,sx),mode='wrap')
    return q/max(q.std(),.001)
wool=mm('Wool')
for key,X,Y,W,H in [('Crown',18,18,2010,1270),('Gorget',18,1330,2010,698)]:
    top=key=='Crown'
    q=data[key];q=np.concatenate([q,q[:,:1]],axis=1)
    length=np.r_[0.,np.linalg.norm(np.diff(q,axis=0),axis=2).mean(1).cumsum()]
    widths=np.linalg.norm(np.diff(q,axis=1),axis=2).sum(1)
    traverse=np.interp(np.linspace(0,1,H),np.linspace(0,1,len(q)),length).astype('f')[:,None]
    measure=np.interp(np.linspace(0,1,H),np.linspace(0,1,len(q)),widths).astype('f')[:,None]
    u=np.linspace(0,1,W,dtype='f')[None,:]
    # Keep the weave from spinning around the back dart.
    dist=(u-.5)*(.20*measure+.80*widths[0])
    thread=field(H,W,1.65,.46)
    dyed=field(H,W,9,12)
    down=field(H,W,.41,1.3)
    fiber=field(H,W,.48,.47)
    m=wool[(traverse*53.).astype(int)%1024,(dist*49).astype(int)%1024].astype('f')
    seam=abs(u-.5)*measure
    piping=bell((traverse-.28)/.072) if top else bell((length[-1]-traverse-.20)/.08)
    wear=.037*dyed+.139*thread+.138*down+.128*fiber+.075*piping
    base=m[:,:,:3]*[.94,.859,.799]+[4.,1.,.0]
    m[:,:,:3]=base*(1.+wear[:,:,None])
    relief=.146*fiber+.215*thread+.139*down+.27*piping-.25*bell(seam/.075)
    dy,dx=np.gradient(relief)
    m[:,:,3:6]=(unit(np.dstack([-.95*dx,-.95*dy,np.ones_like(dx)])+.33*(m[:,:,3:6]/127.5-1.))*127.5+127.5)
    m[:,:,6]=np.clip(m[:,:,6]*.26+191.+8.*dyed,180,254)
    m[:,:,7]=np.clip(224.+5.*down+7.*thread-8.*piping,193.,250.)
    atlas[Y-14:Y+H+14,X-14:X+W+14]=np.pad(np.clip(m,0,255).astype('B'),((14,14),(14,14),(0,0)),mode='edge')
# A reserve in the UV gutter for waxed thread.
atlas[1282:1317,88:147]=[160,143,124,128,128,255,247,202,0]
output(atlas,'Hood')
gl=atlas[:,:,3:6].copy();gl[:,:,1]=255-gl[:,:,1]
Image.fromarray(gl).save(g/'Hood_NormalGL.png',compress_level=3)
