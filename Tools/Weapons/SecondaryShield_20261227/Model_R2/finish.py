"""Turn Mikk/Embree surface samples into the 4K SD-01 PBR set. All coordinates in model mm."""
import cv2,sys,json
import numpy as np
from pathlib import Path
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
dst,tmp=[Path(p).resolve() for p in sys.argv[1:3]]
tex=dst/'Textures'
tex.mkdir(exist_ok=True)
cv2.setNumThreads(4)
N=4096
S=np.load(tmp/'surface.npy',mmap_mode='r').reshape(N,N,12)
M=S[:,:,10].astype('uint8')
ij=tuple(distance_transform_edt(M==0,return_distances=False,return_indices=True))
def blur(a,r):return cv2.GaussianBlur(a,(0,0),r)
def srgb(a):
    a=np.clip(a,0.,1.)
    return np.where(a<.0031308,a*12.92,1.055*a**(1/2.4)-.055)
def write(name,a,bits=8):
    q=(np.clip(a,0,1)*((1<<bits)-1)+.5).astype('uint16' if bits==16 else 'uint8')
    if q.ndim==3:q=q[:,:,::-1]
    path=tex/('T_SD01_'+name+'_4K.png')
    if not cv2.imwrite(str(path),np.ascontiguousarray(q[::-1]),[cv2.IMWRITE_PNG_COMPRESSION,4]):raise OSError(path)
    print(name,flush=True)

# Clear differences in luster between oxide, milled titanium, turned edges and EPDM.
palette=np.array([
[0,0,0,0,.5,0],[.036,.041,.048,.90,.392,.0051],[.012,.016,.022,.89,.338,.0039],
[.145,.16,.177,1,.295,.003],[.37,.395,.431,1,.229,.002],[.024,.028,.031,.79,.49,.011],
[.008,.009,.012,0,.655,.016],[.002,.003,.005,0,.66,.002],[.005,.006,.008,0,.52,.007],
[.46,.52,.56,.12,.445,.002],[.181,.21,.246,.28,.461,.002],[.009,.068,.205,.81,.265,.0018],
[.044,.236,.451,.24,.286,.001],[.091,.098,.106,.97,.329,.0032],
*[[.005,.046,.223,0,.155,.0003]]*6,[.035,.235,.47,0,.205,.0007]],np.float32)
rng=np.random.default_rng(122728)
def random_grid(h,w):
    return rng.standard_normal((h,w),dtype='f')
def turbulence(h,w):
    return cv2.resize(random_grid(h,w),(N,N),interpolation=cv2.INTER_CUBIC)
grain=np.clip(blur(random_grid(N,N),.485),-2.4,2.4)
cloud=.48*turbulence(38,33)+.32*turbulence(212,217)+.20*turbulence(720,690)
x,y,z=S[:,:,0],S[:,:,1],S[:,:,2]
glass=(M>=14)&(M<=19)
metal=palette[M,3]
milled=np.isin(M,[3,4,13]);rubber=M==6
names=json.loads((tmp/'low.json').read_text())
index=S[:,:,11].astype('i')
turned=np.array([a[0].startswith(('Lock cap','Tail |','Cobalt recess')) for a in names])[index]
phase=np.where(turned,np.hypot(z-20.45,y),np.where(np.abs(S[:,:,5])>.76,y,z))
feed=np.sin(phase*26.+.29*cloud+.18*grain)+.32*np.sin(phase*41.+cloud*.72)
brush=(feed*.39+.66*turbulence(2650,42))*milled
# Seam-independent machined breaks in the tangent-space high bake.
roll=np.clip((1.-S[:,:,8])*5.8,0.,1.)*np.isin(M,[1,2,3,4,13])
ao=np.load(tmp/'ao.npy')
edge=roll*np.clip((ao-.77)*4.2,0.,1.)*np.clip(.81+cloud*.32,.1,1.)
# Two sets of moulded incisions on the convex rubber pads.
u=np.where(x>37.,y,x)
w=np.where(x>37.,z,y)
cross=np.maximum(np.cos((u+w)*16.),np.cos((u-w)*16.))
knurl=(np.maximum((cross-.6)*2.5,0.)**1.6)*rubber
micro=(grain*.36+brush*.32-knurl*.41)*palette[M,5]
rough=palette[M,4]+(grain*.014+cloud*.020+brush*.027-edge*.074+knurl*.045)*np.where(glass,.15,1.).astype('f')
rough=np.clip(blur(rough[ij],.365),.104,.95)
metal=blur(metal[ij],.37)
ao=np.clip(ao[ij],.085,1.)
write('AO',ao);write('Roughness',rough);write('Metallic',metal)
write('ORM',np.stack([ao,rough,metal],axis=-1))
del ao,rough,metal,feed,roll,phase,knurl,cross,u,w,milled,rubber,turned
write('MaterialID',M[ij].astype('f')/255.)
write('ShellMask',np.isin(M,[1,2,3,4,11,13])[ij].astype('f'))
rgb=palette[M,:3].copy()
rgb*=1.+(cloud*.028+brush*.018+grain*.009)[:,:,None]
rgb+=edge[:,:,None]*np.array([.021,.023,.026],dtype='f')
del cloud,brush,edge,index
# Two incommensurate layers of refracted veins in object space. Fine fractures
# taper with the local light, avoiding a uniform white cellular grid.
pos=S[:,:,:3][glass]
a,b,c=pos.T
v=np.array([.48,1.03,1.29,.67,1.57,.92],dtype='f')[M[glass]-14]
def fractures(points,count,thickness):
    seeds=rng.uniform([-46,-22,4],[20,22,35],size=(count,3))
    d=cKDTree(seeds).query(points,k=2,workers=4)[0]
    return np.maximum(0,1-(d[:,1]-d[:,0])/thickness).astype('f')**1.65
warped=pos+.089*np.sin(pos[:,[2,0,1]]*2.4)+.029*np.sin(pos[:,[1,2,0]]*6.7)
vein=fractures(warped,1250,.085)
fine=fractures(warped+[.39,.21,-.26],3860,.062)
phase=.57+.2*np.sin(b*1.33-c*1.57+a*2.6)+.09*np.cos(c*4.1+a*.71)
spark=np.maximum(np.sin(c*2.5-b*2.7+np.cos(a*1.98)),0.)**13
r=np.where(a<-36.,np.hypot(b/7.,(c-20.72)/7.),np.abs(c-23.02)/2.15)
fade=np.clip(1.15-r*.51,.23,1.)
power=np.clip(v*(phase+.09*grain[glass])*fade,.06,1.42)
light=np.clip(.42*phase+.38*fade+.16*spark,0.,1.)*(vein+.44*fine)
rgb[glass]=np.stack([.002+.047*power**3,.015+.239*power**1.48,.067+.622*power],axis=1)+light[:,None]*np.array([.244,.495,.662])
write('BaseColor',srgb(blur(rgb[ij],.36)))
emit=np.zeros_like(rgb)
emit[glass]=rgb[glass]*(.137*v[:,None])+light[:,None]*np.array([.018,.078,.169])
emit[M==12]=[.004,.034,.108]
emit[M==20]=[.009,.069,.213]
write('Emissive',srgb(emit[ij]))
del emit,rgb
# R crystal, G accent enamel, B three progressively addressable charge windows.
charge=np.where((np.abs(y)>14.67)&(y<0)&(x>8.34)&(x<12.94)&(z>15.42)&(z<18.2)&np.isin(M,[2,20]),
                np.clip(np.rint((x-9.02)/1.61)+1,1,3)/3.,0).astype('f')
write('FieldMask',np.stack([glass,M==12,charge],axis=2)[ij])
normal=S[:,:,6:9][ij].copy()
etch=np.isin(M,[9,10])
grain=blur((micro-etch*.007).astype('f')[ij],.52)
write('Height16',.5+(S[:,:,9][ij]+grain)/1.64,16)
for i in range(2):normal[:,:,i]-=cv2.Sobel(grain,cv2.CV_32F,1-i,i,ksize=3,scale=1.62)
normal=blur(normal,.39)
normal/=np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),.0001)
write('NormalGL',normal*.5+.5)
normal[:,:,1]*=-1
write('NormalDX',normal*.5+.5)

# Standalone trim for all SD-01 variants. 8 bands, matching Direct R3 V coordinates.
# R3 UV and the non-SD assets continue to read their existing texture sheets.
bands=np.array([[.033,.040,.051,.388,.91],[.091,.104,.117,.336,.975],
 [.015,.020,.028,.429,.82],[.221,.239,.259,.278,1.],
 [.003,.004,.006,.56,.13],[.059,.067,.079,.298,.99],
 [.009,.095,.235,.28,.72],[.413,.455,.489,.378,.17]],dtype='f')
j=np.arange(N)
band=(j//512)[:,None]
v=((j%512+.5)/512.)[:,None].astype('f')
u=((j+.5)/4096.)[None,:].astype('f')
brush=turbulence(2410,54)*.45+turbulence(908,132)*.23
micro=blur(random_grid(N,N),.48)
stain=turbulence(87,46)*.016+turbulence(740,275)*.011
steel=np.isin(band,[1,3,5])
arc=(np.sin(np.hypot((u-.5)*1.00,(v-.5)*1.02)*690+micro*.06)*.30).astype('f')
lathe=np.where(band==5,arc,brush)
luma=1.+stain+.011*micro+np.where(steel,.049,.017).astype('f')*lathe
rgb=bands[band,:3]*luma[:,:,None]
write('Seat_BaseColor',srgb(rgb))
rough=bands[band,3]+.021*micro+stain+lathe*.037
metal=np.broadcast_to(bands[band,4],rough.shape)
ao=np.broadcast_to(1.-.18*np.exp(-((v-.073)/.057)**2)-.09*np.exp(-((v-.932)/.073)**2),rough.shape)
write('Seat_ORM',np.stack([ao,rough,metal],axis=2))
h=micro*.0042+lathe*.008
nx=-cv2.Sobel(h,cv2.CV_32F,1,0,scale=.88)
ny=-cv2.Sobel(h,cv2.CV_32F,0,1,scale=.88)
normal=np.stack([nx,ny,np.ones_like(h)],axis=-1)
normal/=np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),.0001)
write('Seat_NormalGL',normal*.5+.5)
normal[:,:,1]*=-1
write('Seat_NormalDX',normal*.5+.5)
