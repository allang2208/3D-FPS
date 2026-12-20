"""Author a clean PBR material set from the transferred relief in linear space. Source convention is bottom-up UV."""
import cv2,numpy as np,sys
from pathlib import Path
from scipy.ndimage import distance_transform_edt
dst,tmp=[Path(p).resolve() for p in sys.argv[1:3]]
tex=dst/'Textures';tex.mkdir(exist_ok=True)
N=4096
cv2.setNumThreads(4)
S=np.load(tmp/'surface.npy',mmap_mode='r').reshape(N,N,12)
M=S[:,:,10].astype('uint8');M[3864:]=17
valid=M!=0
# The bottom strip accepts one fitted bearing at a time. It is a separate area of the same texture.
ij=distance_transform_edt(~valid,return_distances=False,return_indices=True)
ij=tuple(ij)
def blur(a,s):return cv2.GaussianBlur(a,(0,0),s)
def srgb(a):
    a=np.clip(a,0.,1.)
    return np.where(a<.0031308,a*12.92,1.055*a**(1/2.4)-.055)
def write(name,a,bits=8):
    vmax=65535 if bits==16 else 255
    out=(np.clip(a,0,1)*vmax+.5).astype('uint16' if bits==16 else 'uint8')
    if out.ndim==3:out=out[:,:,::-1]
    loc=tex/('T_RL01_'+name+'_4K.png')
    if not cv2.imwrite(str(loc),np.ascontiguousarray(out[::-1]),[cv2.IMWRITE_PNG_COMPRESSION,4]):raise OSError(loc)
    print(name,flush=True)
palette=np.array([
[0,0,0,0,.5,0],
[.030,.034,.037,1,.44,.009],[.016,.019,.023,1,.38,.007],[.071,.081,.090,1,.335,.006],
[.215,.232,.242,1,.28,.003],[.010,.012,.014,0,.69,.021],[.004,.0045,.005,0,.57,.011],
[.0022,.0025,.003,0,.81,.005],[.50,.007,.004,0,.38,.002],[.27,.009,.006,1,.31,.004],
[.48,.51,.49,0,.58,.005],[.21,.24,.24,0,.55,.005],[.015,.017,.019,0,.54,.009],
[.22,.002,.006,1,.118,.0003],[.052,.008,.018,1,.18,.001],[.8,.001,.004,0,.22,.0001],
[1,.09,.025,0,.25,.0001],[.022,.025,.029,1,.43,.009],
[.014,.016,.018,0,.61,.018]
],dtype='f')
rng=np.random.default_rng(719191)
raw=rng.standard_normal((N,N),dtype=np.float32)
mid=blur(raw,1.32)*4.5
fine=blur(raw,.49)
lobes=np.clip(.52*mid+.67*fine,-2.45,2.45)
# Local machining traces on dials & ferrules, dielectric grain on the moulded contact surfaces.
dist=np.hypot(S[:,:,1],S[:,:,2])
turned=np.isin(M,[3,4,9])
z=S[:,:,2];x=S[:,:,0];y=S[:,:,1]
lathe=np.where(z>14,np.hypot(np.abs(x-.995)-19.575,y),dist)
tool=np.sin(lathe*30.5+mid*.23)*turned
height=S[:,:,9].copy()
height[3864:]=0
marker=np.isin(M,[8,10,11])
height[marker]=np.clip(height[marker],-.03,.036)-.016
micro=(lobes*.37+tool*.22)*palette[M,5]
height+=micro
write('Height16',.50+height[ij]/1.64,16)
ao=np.load(tmp/'ao.npy')
ao[3864:]=1.
ao=np.clip(ao[ij],.07,1.)
metal=palette[M,3]
rough=palette[M,4]
rough+=(lobes*.023+tool*.011)*np.where(M==13,.12,1.)
# Restrict softening to the sub-texel transition, do not bake lighting into colour.
rough=blur(rough[ij],.38);metal=blur(metal[ij],.38)
write('AO',ao);write('Metallic',metal);write('Roughness',rough)
write('ORM',np.stack([ao,rough,metal],axis=2))
# A second material choice on the same atlas, used by the 715's non-metal body only.
shell=np.isin(M,[1,2,12])&(S[:,:,11]<54)
write('ShellMask',shell[ij].astype('f'))
rgb=palette[M,:3].copy()
glass=M==13
r=np.hypot(x[glass]+39.24,dist[glass])*.18
for k,values in enumerate([[.94,.78,.24,.048,.009,.36],[.016,.001,.0006,.0002,.0002,.004],[.005,.002,.002,.004,.002,.001]]):
    rgb[:,:,k][glass]=np.interp(r,[0,.20,.46,.75,.94,.99],values)
rgb*=1.+(np.minimum(palette[M,5],.012)*lobes*1.45+tool*.009)[:,:,None]
write('BaseColor',srgb(blur(rgb[ij],.40)))
emit=np.zeros_like(rgb)
emit[glass]=rgb[glass]*(.38/14.)
emit[M==15]=np.array([1,.002,.005])*3.8/14.
emit[M==16]=[1,.105,.04]
write('Emissive',srgb(emit[ij]))
write('MaterialID',M[ij].astype('f')/255.)
del emit,rgb
# MikkTSpace high-to-low transfer plus submillimetre microrelief and etched borders.
normal=S[:,:,6:9][ij].copy()
normal[3864:]=[0.,0.,1.]
grain=blur((micro-marker*.008).astype('f')[ij],.52)
normal[:,:,0]-=cv2.Sobel(grain,cv2.CV_32F,1,0,ksize=3,scale=2.24)
normal[:,:,1]-=cv2.Sobel(grain,cv2.CV_32F,0,1,ksize=3,scale=2.24)
normal=blur(normal,.39)
normal/=np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),.0001)
write('NormalGL',normal*.5+.5)
normal[:,:,1]*=-1
write('NormalDX',normal*.5+.5)
