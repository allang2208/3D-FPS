"""Tangent-transfer the sculpt at its matching cloth coordinates. Four-pixel UV bleed per edge."""
from pathlib import Path
import numpy as np,os,json
from PIL import Image
from scipy.ndimage import map_coordinates,gaussian_filter
from functools import lru_cache
root=Path(os.environ['DN_WORK']);a=root/'Author';g=root/'Game';maps=root/'Maps'
charts={
'Coat':(20,20,1976,2040),'Mantle':(2040,20,2016,868),'Tunic':(2040,928,1380,1130),
'Scarf':(3460,928,610,1100),'Sleeve_l':(22,2110,734,1090),'Sleeve_r':(800,2110,734,1090),
'Leg_l':(1586,2110,1194,1734),'Leg_r':(2828,2110,1194,1734)}
swatches=['Boot','Leather','Brass','Pearl','Ink','Stitch','Book','Sole']
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)
def basis(p):
    tu=unit(np.gradient(p,axis=1));n=unit(np.cross(tu,np.gradient(p,axis=0)))
    return tu,np.cross(n,tu),n
@lru_cache(None)
def mm(name):
    return np.dstack([np.array(Image.open(maps/(name+'_'+role+'.png')))[:,:,:3]for role in ('BaseColor','NormalDX','ORM')])
def output(m,base):
    for k,role in enumerate(['BaseColor','NormalDX','ORM']):
        Image.fromarray(np.ascontiguousarray(m[:,:,k*3:k*3+3])).save(g/(base+'_'+role+'.png'),compress_level=3)
def bake():
    atlas=np.zeros((4096,4096,9),np.uint8);atlas[:]=[36,44,62,128,128,255,255,210,0]
    low=np.load(a/'tailored.npz');sculpt=np.load(a/'high.npz')
    spec=json.loads((root/'Pattern/forms.json').read_bytes())
    for key,(x,y,w,h) in charts.items():
        p=low[key].astype('f');hi=sculpt[key].astype('f')
        if key!='Coat':
            p=np.concatenate([p,p[:,:1]],1);hi=np.concatenate([hi,hi[:,:1]],1)
        u,v,n=basis(p); hu,hv,hn=basis(hi)
        arc=np.linalg.norm(np.diff(p,axis=1),axis=2).sum(1)
        run=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=2).mean(1))]
        mat=mm(spec[key]['mat'])
        section=np.empty((h,w,9),np.uint8)
        for j in range(0,h,96):
            yy,xx=np.meshgrid(np.arange(j,min(j+96,h),dtype='f')/(h-1),np.arange(w,dtype='f')/(w-1),indexing='ij')
            def lift(q):
                coords=[yy*(q.shape[0]-1),xx*(q.shape[1]-1)]
                return np.dstack([map_coordinates(t,coords,order=1,mode='nearest') for t in q.transpose(2,0,1)])
            drop=np.interp(yy*(len(run)-1),np.arange(len(run)),run)
            around=xx*arc.mean()
            b=mat[(drop*64).astype(int)%1024,(around*64).astype(int)%1024].astype('f')
            high=unit(b[:,:,3:6]/127.5-1)
            # The high and low tangent bases use the same warp and weft direction, V downward.
            world=unit(lift(hu)*high[:,:,0:1]+lift(hv)*high[:,:,1:2]+lift(hn)*high[:,:,2:3])
            lowN=unit(np.stack([np.sum(world*lift(t),-1) for t in (u,v,n)],-1))
            b[:,:,3:6]=(lowN+1)*127.5
            side=np.minimum(xx,1-xx)*arc.mean()
            edge=np.minimum(drop,run[-1]-drop)
            if key=='Coat':edge=np.minimum(edge,side)
            thread=np.minimum(np.abs(edge-.75),np.abs(edge-1.08))<.068
            stitch=thread & ((np.where(side<1.2,drop,around)%.46)<.315)
            if key=='Mantle':b[:,:,:3]*=(1-.24*np.exp(-((edge-1.85)/.15)**2))[...,None]
            b[stitch,:3]=np.array([156,176,188]) if key=='Mantle' else [132,99,62]
            b[:,:,:3]*=(.92+.08*np.clip(edge/.4,0,1))[...,None]
            section[j:j+len(xx)]=np.clip(b,0,255).astype('B')
        atlas[y-10:y+h+10,x-10:x+w+10]=np.pad(section,((10,10),(10,10),(0,0)),mode='edge')
        print('Transferred high to low',key,flush=True)
    output(atlas,'Cloth')
    chips=np.zeros((1024,1024,9),'B')
    random=np.random.default_rng(2612)
    for i,(color,rough,metal) in enumerate([((72,46,34),137,0),((115,67,38),136,0),((188,135,67),90,230),((225,222,207),84,68),((22,42,75),185,0),((94,161,191),175,0),((203,183,140),179,0),((35,26,23),178,0)]):
        grain=random.normal(size=(512,256)).astype('f')
        pore=gaussian_filter(grain,1,mode='wrap')*3
        folds=gaussian_filter(grain,5,mode='wrap')*15
        roughness=grain*6+pore*5
        xy=np.dstack(np.gradient(pore))[...,::-1]
        depth=.24 if i in (0,1) else .055
        bump=unit(np.dstack((-depth*xy,np.ones_like(grain))))
        patch=np.dstack([np.array(color)+(roughness*.56+folds*4)[...,None],(bump+1)*127.5,
                        245+folds*4,rough+roughness,metal+folds*2])
        x=i%4*256;y=i//4*512
        chips[y:y+512,x:x+256]=np.clip(patch,0,255).astype('B')
    output(chips,'Findings')
    (a/'charts.json').write_text(json.dumps(dict(cloth=charts,hardware=swatches,space='normalDX',weave_cm=16),indent=2))
if __name__=='__main__':bake()
