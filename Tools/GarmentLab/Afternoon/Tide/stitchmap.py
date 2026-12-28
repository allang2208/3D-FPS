"""Bake the Tide cut into the two existing cloth islands. Distances below are centimetres."""
from pathlib import Path
import sys,os,json
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
kit=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(kit/'Atelier'),str(kit)]
from loom import a,root,g,charts,unit,output,mm
from weave import bake_panel,hashnoise,put
src=root.parent/'R8/Game'
rng=np.random.default_rng(409)
pieces=np.load(a/'tailored.npz')
def smooth(q):
    u=np.clip(q,0.,1.);return u*u*(3-2*u)
def bell(q):return np.exp(-q*q)
def band(q,c,w=.058):return smooth((w+.043-np.abs(q-c))/.079)
def cross(x,y,r):
    return smooth((1.-(np.sqrt(abs(x)/r)+np.sqrt(abs(y)/r)))*6.+.58)
def dye(color,target,mask):
    color+=(np.asarray(target,dtype='f')-color)*np.clip(mask,0.,1.)[:,:,None]
def make_panel(key):
    x0,y0,w,h=charts[key]
    cut=pieces[key]
    outer=key=='Coat'
    if not outer:cut=np.concatenate([cut,cut[:,:1]],1)
    rows,cols=cut.shape[:2]
    # Arc distance is measured along the sewn rows, including the forward point.
    across=np.c_[np.zeros(rows),np.cumsum(np.linalg.norm(np.diff(cut,axis=1),axis=2),axis=1)]
    below=np.vstack([np.zeros(cols),np.cumsum(np.linalg.norm(np.diff(cut,axis=0),axis=2),axis=0)])
    below=below[-1:]-below
    left=across
    edge=np.minimum(across,across[:,-1:]-across)
    transfer=bake_panel(key,w,h,2 if not outer else 0)
    old=atlas[y0:y0+h,x0:x0+w]
    start=.486 if outer else .654
    ti=hashnoise((h,w),rng,2.45,1.05)
    fading=hashnoise((h,w),rng,37,.79)
    fiber=hashnoise((h,w),rng,1.17,2.76)
    texture=mm('Linen' if outer else 'Twill')
    for first in range(int(h*start),h,128):
        low=max(0,first-2);end=min(first+130,h)
        sl=slice(low,end)
        i,j=np.meshgrid(np.arange(low,end,dtype='f'),np.arange(w,dtype='f'),indexing='ij')
        t=i/(h-1);s=j/(w-1)
        def interp(arr):return map_coordinates(arr,[t*(rows-1),s*(cols-1)],order=1).astype('f')
        d=interp(below)
        signed=interp(left) if outer else np.where(s<.5,interp(across),-interp(across[:,-1:]-across))
        side=interp(edge)
        # Correct for the bias angle at the meeting of the front and bottom bindings.
        if outer:
            off=interp(np.sum(unit(np.gradient(cut,axis=1))*unit(np.gradient(cut,axis=0)),axis=-1))
            side*=np.clip(np.sqrt(np.maximum(.18,1-off*off)),.72,1.)
            m=np.minimum(d,side)
            seam=m-.77*np.log1p(np.exp(-abs(d-side)/.77))
            seam=np.maximum(seam,0.)
        else:seam=d
        alpha=smooth((t-start)/(.105 if outer else .116))
        n=ti[sl];f=fiber[sl];patch=fading[sl]
        loft=(.5+.5*np.cos(2.52*i+1.8*abs((j%24)-12)+.39*n))
        weft=.48*np.cos(2.6*i+.5*n)*np.cos(j*2.7+.33*n)+.45*loft
        mat=texture[((d+.03*n)*39).astype(int)%1024,((signed+.025*n)*39).astype(int)%1024]
        tone=(np.mean(mat[:,:,:3].astype('f'),axis=-1)-np.mean(texture[::12,::12,:3]))*.39
        q=transfer[sl].astype('f')
        if outer:
            col=np.array([173.,149.,120.],dtype='f')+(.69*tone+3.15*patch+2.9*f+2.4*n+6.7*weft)[:,:,None]
            # Narrow indigo and warm woven tape. Carry both colours all the way around each corner.
            trim=1.-smooth((seam-2.46)/.14)
            dye(col,[38,56,83],trim)
            dye(col,[81,105,127],band(seam,1.38,.43)*.53)
            line=band(seam,.405,.064)+band(seam,2.12,.079)+.77*band(seam,2.76,.037)
            pearl=band(seam,.807,.035)+band(seam,1.9,.034)
            cord=band(seam,2.46,.065)+.71*band(seam,.68,.065)
            # Staggered knots running up the facings, a swept compass sprig at both corners.
            u=np.where(d<side,signed,d)
            knot=cross((u+1.76)%3.52-1.76,seam-1.345,.38)*.82
            seamstroke=band(seam,3.04,.057)*((u%.46)<.257)
            mx=(side-5.32)+.126*(d-6.3)
            my=d-6.3
            star=cross(mx,my,1.91)
            orbit=bell((np.hypot(mx,my*.87)-1.31)/.053)*.84
            arc=.0
            for k in range(3):
                path=4.16+.28*k+.72*np.sin(.39*(d-6.)+.6*k)
                arc+=band(side,path,.044)*smooth((d-7.81)/1.7)*(1.-smooth((d-20.+2.9*k)/4.))
            crest=np.maximum(star,orbit)+cross(mx+.25,my-3.27,.414)+cross(mx-1.09,my+2.08,.37)
            dye(col,[35,60,96],crest+arc*.85)
            dye(col,[204,165,95],knot+line+cross(mx,my,.52))
            dye(col,[213,197,164],pearl+seamstroke)
            patina=line+knot+pearl+seamstroke+crest+arc
            seam_shadow=.19*bell((seam-2.61)/.113)+.12*bell((seam-.19)/.11)
            col*=1.-seam_shadow[...,None]
            rough=209.-10*trim-37*np.clip(patina,0,1)
            relief=.22*cord+.23*patina-.15*seam_shadow
        else:
            # A compact deep indigo twill with a repeating surf and scale border.
            col=np.array([34.,52.,82.],dtype='f')+(tone*.51+2.35*patch+2.6*f+2.15*n+5.6*weft)[:,:,None]
            trim=1.-smooth((d-3.18)/.11)
            dye(col,[20,34,58],trim*.92)
            wave=1.71+.37*np.sin(1.22*signed+.24*np.cos(.57*signed))
            current=band(d,wave,.083)+.72*band(d,wave-.28,.041)+.47*band(d,1.93+.35*np.sin(signed*1.22+1.1),.071)
            gold=band(d,.42,.084)+band(d,3.02,.069)+band(d,2.76,.03)
            star=cross((signed+2.6)%5.2-2.6,d-1.72,.395)
            seamstroke=band(d,.81,.044)*((signed%.45)<.26)
            # Overshot warp stripes appear only on the fold ridges.
            reed=bell(np.sin(s*14*np.pi-.03)/.064)*smooth((d-3.29)/.26)
            dye(col,[89,122,157],current+reed*.48)
            dye(col,[220,190,137],gold+seamstroke*.66+star)
            ornament=current+gold+star+seamstroke+reed*.51
            relief=.209*ornament-.106*band(d,.61,.125)
            rough=204.-44.*np.minimum(1.,ornament)-6.*trim
        # Raise the stitches in tangent space, then retain the original high-to-low wrinkle normal.
        relief+=.056*weft+.036*f+.026*n
        col+=(1.86*f+2.3*n+2.6*weft)[:,:,None]
        dy,dx=np.gradient(relief)
        tangent=q[:,:,3:6]/127.5-1.
        tangent[:,:,0]=tangent[:,:,0]*.56-dx
        tangent[:,:,1]=tangent[:,:,1]*.56-dy
        q[:,:,3:6]=unit(tangent)*127.5+127.5
        q[:,:,:3]=col
        q[:,:,6]=np.clip(246-19*bell((seam-.27)/.125)-12*bell((seam-2.55)/.15)+4*n,152,255)
        q[:,:,7]=np.clip(rough+6*n+6*f+5*patch,127,237)
        q[:,:,8]=0.
        q=old[sl]*(1-alpha[...,None])+q*alpha[...,None]
        transfer[first:min(first+128,h)]=np.clip(q[first-low:min(first+128,h)-low],0,255).astype('B')
    transfer[:int(start*h)]=old[:int(start*h)]
    put(atlas,(x0,y0,w,h),transfer)
    print('Transferred',key,flush=True)
atlas=np.dstack([np.array(Image.open(src/('Cloth_'+name+'.png')))[:,:,:3] for name in ['BaseColor','NormalDX','ORM']])
for k in ('Tunic','Coat'):make_panel(k)
output(atlas,'Cloth')
rgb=atlas[:,:,3:6].copy();rgb[:,:,1]=255-rgb[:,:,1]
Image.fromarray(rgb).save(g/'Cloth_NormalGL.png',compress_level=3)
