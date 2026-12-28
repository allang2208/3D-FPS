"""GarmentLab weave and relief, per-corner normal projection with a seam-safe border."""
from surface import *
from loom import basis
atlas=np.empty((2048,2048,9),dtype='B');atlas[:]=[25,32,54,128,128,255,255,213,0]
low=np.load(a/'tailored.npz');high=np.load(a/'high.npz')
for key,(x,y,w,h) in chart.items():
    p=ring(low[key]);hp=ring(high[key]);reverse=-1 if key=='Crown' else 1
    tu,tv,tn=basis(p);hu,hv,hn=basis(hp)
    tn*=reverse;hn*=reverse
    TILE=mm('Wool' if key=='Crown' else 'Twill')
    meridian=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=-1).mean(1))]
    width=np.linalg.norm(np.diff(p,axis=1),axis=-1).sum(axis=1)
    panels=8 if key=='Crown' else 6
    part=np.empty((h,w,9),'B')
    for start in range(0,h,96):
        v,u=np.meshgrid(np.arange(start,min(start+96,h),dtype='f')/(h-1),np.arange(w,dtype='f')/(w-1),indexing='ij')
        def lift(grid):
            coords=[v*(len(grid)-1),u*(grid.shape[1]-1)]
            return np.stack([map_coordinates(c,coords,order=1,mode='nearest')for c in grid.transpose(2,0,1)],-1)
        # Keep warp length tied to the cloth rather than to the projected camera; align each gore to the crown axis.
        length=np.interp(v*(len(p)-1),np.arange(len(p)),meridian)
        distance=(u*panels%1-.5)*np.interp(v*(len(p)-1),np.arange(len(p)),width)/panels
        base=TILE[(length*64).astype(int)%1024,(distance*64).astype(int)%1024].astype('f')
        yarn=unit(base[:,:,3:6]/127.5-1)
        nrm=unit(lift(hu)*yarn[:,:,0:1]+lift(hv)*yarn[:,:,1:2]+lift(hn)*yarn[:,:,2:3])
        outn=unit(np.stack([np.sum(nrm*lift(z),-1) for z in [tu,tv,tn]],-1))
        base[:,:,3:6]=(outn+1)*127.5
        seam=np.abs((u*panels+.5)%1-.5)*width.mean()/panels
        stitch=((abs(seam-.218)<.053)&(length%.39<.257))|((abs(length-.53)<.049)&((u*width[0])%.38<.24))
        base[:,:,:3]*=(1.-.16*np.exp(-np.square(seam/.078))+.115*np.exp(-np.square(length/.6)))[...,None]
        base[stitch,:3]=base[stitch,:3]*.63+np.array([60,55,44])
        base[stitch,7]=177
        part[start:start+len(u)]=np.clip(base,0,255).astype('B')
    if 'hood_finish' in globals():part=hood_finish(key,part)
    atlas[y-14:y+h+14,x-14:x+w+14]=np.pad(part,((14,14),(14,14),(0,0)),mode='edge')
    print('High to low',key,hp.shape,p.shape)
output(atlas,'Hood')
