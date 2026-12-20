"""Texture exports for the paired glass windows and per-atlas surface IDs. The RGB channels are in linear light before file encoding."""
import numpy as np, cv2,sys,json,math,numba
from pathlib import Path
dest,tmp=map(lambda a:Path(a).resolve(),sys.argv[1:3])
N=4096
folder=dest/'Textures_4K'
def save(path,img):
    if img.ndim==3:img=img[:,:,::-1]
    if not cv2.imwrite(str(path),np.ascontiguousarray(img[::-1]),[cv2.IMWRITE_PNG_COMPRESSION,3]):raise IOError(path)
def srgb(a):
    return np.where(a<.0031308,12.92*a,1.055*np.maximum(0.,a)**(1./2.4)-.055)
def u8(a):return (np.clip(a,0,1)*255+.5).astype('uint8')
@numba.njit(cache=True)
def raster(t,mat):
    ids=np.zeros((N,N),np.uint8)
    total=0
    for i in range(len(t)):
        x,y=t[i,0];u,v=t[i,1,0]-x,t[i,1,1]-y;a,b=t[i,2,0]-x,t[i,2,1]-y
        det=u*b-v*a
        if abs(det)<1.e-11:continue
        for iy in range(max(0,int(t[i,:,1].min())),min(N,int(t[i,:,1].max())+1)):
            for ix in range(max(0,int(t[i,:,0].min())),min(N,int(t[i,:,0].max())+1)):
                r=((ix-x)*b-(iy-y)*a)/det;s=((iy-y)*u-(ix-x)*v)/det
                if min(r,s,1-r-s)>1e-6:
                    if ids[iy,ix]:total+=1
                    ids[iy,ix]=mat[i]
    return ids,total
cv2.setNumThreads(4)
def run():
    record={}
    for key in ('Guard','Receiver','Emitter'):
        a=np.load(tmp/(key+'.npz'))
        m=a['m']
        idx,over=raster(a['uv'].astype('d')*N-.5,m)
        valid=idx>0
        stats={'covered_percent':round(100*valid.mean(),4),'duplicate_interior_pixel_hits':int(over)}
        d,p=cv2.distanceTransformWithLabels((~valid).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        lut=np.zeros(p.max()+1,'uint8');lut[p[valid]]=idx[valid]
        im=lut[p];im[d>6]=0
        save(folder/key/('T_EA_'+key+'_MaterialID.png'),im)
        record[key]=stats
        print(key,stats,flush=True)
    (dest/'R5_coverage.json').write_text(json.dumps(record,indent=2),encoding='utf8')
    # Keep the two luminous wells independent. The main guide runs along local Z.
    emissive=np.zeros((N,N,3),'uint8');mask=np.zeros((N,N),'uint8')
    for i in range(4):
        x=((np.arange(1024,dtype='f')+.5-512)/612.)[None,:]
        y=((np.arange(N,dtype='f')+.5-2048)/297.)[:,None]
        # Edge rolloff, a fine directional film, and smooth fade at the ends.
        end=np.clip((6.51-abs(y))/.806,0.,1.)
        end=end*end*(3-2*end)
        yWeight=.895+.07*np.cos(y*.335)+.03*y/6.5
        grain=np.random.default_rng(514+i).normal(0.,.011,(N,1024)).astype('f')
        seed=.04*(-1 if i>=2 else 1)
        core=np.exp(-((x-seed)/.212)**2)
        edge=np.exp(-(x/.46)**4)
        line=np.exp(-((x+.275)/.052)**2)
        glare=np.exp(-((x-.398)/.035)**2)
        body=(edge*.30+core*.69+line*.127+glare*.062)
        val=(yWeight+grain+np.sin(x*161.)*.008)*end*body
        color=np.stack([.402*core+.026,.631+.263*core,.794+.206*core],axis=2)
        img=(val[:,:,None]*color)
        sl=slice(i*1024,(i+1)*1024)
        emissive[:,sl]=u8(srgb(img))
        mask[:,sl]=u8(val)
    save(folder/'Receiver'/'T_EA_Status_Emissive.png',emissive)
    save(folder/'Receiver'/'T_EA_Status_EmissionMask.png',mask)
run()
