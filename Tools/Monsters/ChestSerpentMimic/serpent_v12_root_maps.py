"""Pack 35 separate root strips, retaining the existing V9 iron strip."""
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from make_chest_serpent_textures import TEX_DIR
from oral_v10_field import smooth as ss

root=TEX_DIR.parent
out=root/'V12_20261219'
paths=json.loads((out/'root_locations.json').read_text('utf8'))
def read(batch,part,kind):
    return np.array(Image.open(root/batch/'Textures'/('T_ChestSerpent_'+part+'_'+kind+'.png')).convert('RGB'))

u,v=np.meshgrid(np.clip((np.arange(170,dtype='f')-9.5)/149,0,1),np.clip((np.arange(512,dtype='f')-13.5)/484,0,1))
ends=1-ss(0,.205,v)*(1-ss(.69,1.,v))
tau=np.pi*2
for kind in ('BC','N','ORM'):
    src=read('V9_20261219','ParasiticRoot',kind)
    result=src.copy()
    scale=read('V5_20261219','Scale',kind)
    scale=cv2.GaussianBlur(scale,(0,0),5.4)
    for idx,locations in enumerate(paths):
        t,x,y=np.asarray(locations).T
        sx=np.interp(v,t,np.unwrap(x*2*np.pi)/tau)
        sy=np.interp(v,t,np.unwrap(y*tau)/tau)
        near=cv2.remap(scale,np.float32(sx*scale.shape[1]),np.float32((1-sy)*scale.shape[0]),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP).astype('f')
        # Local tangent-frame detail. Only sample the organic portion of the V9 texture.
        a=.16+.21*np.sin(1.7*idx)**2+.173*u+.031*np.sin(tau*(1.28*v+.21*idx))
        b=.085+.731*v+.051*np.cos(tau*(u+.17*idx))
        plant=cv2.remap(src,np.float32(a*2048),np.float32((1-b)*2048),cv2.INTER_LINEAR).astype('f')
        if kind=='N':
            near[:]=[127.5,127.5,255]
            plant[:,:,:2]=127.5+.58*(plant[:,:,:2]-127.5)
        if kind=='BC':
            plant*=1.025+.057*np.cos(idx*1.67)
            plant*=1-.13*np.cos(tau*u)[:,:,None]**4
        alpha=ends[:,:,None]**1.24
        patch=plant*(1-alpha)+near*alpha
        if kind=='N':
            vec=patch/127.5-1
            patch=127.5*(1+vec/np.maximum(.00001,np.linalg.norm(vec,axis=2,keepdims=True)))
        x0=(idx%9)*170
        y0=(idx//9)*512
        result[2048-y0-512:2048-y0,x0:x0+170]=np.uint8(np.clip(patch[::-1]+.5,0,255))
    Image.fromarray(result).save(out/'Textures'/('T_ChestSerpent_ParasiticRoot_'+kind+'.png'))
