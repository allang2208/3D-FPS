"""2K mouth atlas. Unwrapped throat lumen with a separate tongue island."""
import numpy as np
from PIL import Image
from make_chest_serpent_textures import TEX_DIR,tileable_fbm,height_to_normal
from oral_v10_field import smooth as ss

dest=TEX_DIR.parent/'V11_20261219'/'Textures'
dest.mkdir(parents=True,exist_ok=True)
n=2048
u=np.arange(n,dtype='f')[None,:]/n
v=1-np.arange(n,dtype='f')[:,None]/n
def noise(k,seed):
    return tileable_fbm(n,(k,k*2,k*4),(.44,.36,.2),seed)-.5

a,b,c,d,e=[noise(k,951+i) for i,k in enumerate((9,26,74,203,448))]
def mix(x,y,t):
    return np.array(x,'f')+(np.array(y,'f')-np.array(x,'f'))*t[...,None]
def rgb(x):
    return np.clip(x*255+.5,0,255).astype('uint8')

# Offset capillary networks, intermittent branches and softly padded mucosal lobules.
vessel=np.exp(-((a+.137*b+.05*c)/.018)**2)*ss(-.16,.25,b)
branch=np.exp(-((b+.117*c+.031*d)/.016)**2)*(1-ss(.04,.19,abs(a)))
cap=vessel+.52*branch
pad=ss(-.19,.21,b+.29*c)
pore=ss(.12,.36,e+.19*d)
# Crease the epithelium subtly along branching submucosal vessels. The primary
# shape, occlusion and overhang are modelled, not drawn over a surface.
import cv2
rng=np.random.default_rng(31722)
canal=np.zeros((n,n),np.uint8)
def branchlet(origin,heading,length,radius,generation):
    pt=np.array(origin,dtype=float)
    angle=heading
    count=max(5,round(length/8))
    for i in range(count):
        t=(i+.5)/count
        angle+=rng.uniform(-.24,.24)+.18*(heading-angle)
        end=pt+length/count*np.array([np.cos(angle),np.sin(angle)])
        cv2.line(canal,tuple(pt.round().astype(int)),tuple(end.round().astype(int)),
                 int(235*(1-t*.75)),max(1,round(radius*(1-.73*t))),cv2.LINE_AA)
        if generation and i in (count//4,count//2,3*count//4):
            fork=angle+rng.choice([-1.,1.])*rng.uniform(.42,1.14)
            branchlet(pt,fork,length*rng.uniform(.21,.41),radius*.53,generation-1)
        pt=end
for i in range(35):
    branchlet((rng.uniform(0,1335),rng.uniform(470,2048)),rng.uniform(-2.6,-.4),rng.uniform(97,352),rng.uniform(1.7,4.1),2)
vess=cv2.GaussianBlur(canal.astype('f')/255,(0,0),1.43)
flush=cv2.GaussianBlur(vess,(0,0),5)
t=np.clip((v-.025)/.912,0,1)
phi=(u-.013)/.633*2*np.pi-np.pi
ventral=ss(.45,.94,-np.sin(phi))
deep=ss(.47,.96,t+.049*a)
body=ss(.04,.81,t+.081*b)
saddle=ventral*np.exp(-((t-.47)/.218)**2)
shade=(1-.7*ss(.79,.98,t))
bloom=.95+.28*a+.21*b+.12*pad+.12*c+.072*d-.12*cap
bc=mix([.457,.176,.162],[.247,.045,.063],body)
bc=mix(bc,[.466,.161,.162],.69*saddle)
bc=mix(bc,[.073,.012,.024],deep)
bc*=np.clip(bloom,.55,1.36)[...,None]*shade[...,None]
bc[:,:,0]*=1-.19*vess-.066*flush
bc[:,:,1]*=1-.24*cap-.45*vess-.14*flush
bc[:,:,2]*=1-.15*vess
bc[:,:,2]+=.008*branch+.009*flush
h=.12*a+.099*pad+.105*c+.067*d+.028*e+.045*cap+.028*pore+.043*vess
rough=.469+.24*deep-.084*saddle+.106*b+.08*c+.046*e-.057*pad
ao=.929-.46*deep-.09*body+.10*b
# The tongue uses object-space coordinates on both faces, without a longitudinal seam.
# Colour follows the tissue depth and reach, never a periodic stripe pattern.
travel=np.clip((v-.032)/.934,0,1)
tint=ss(.45,.995,travel+.07*a)
meat=mix([.49,.189,.192],[.251,.061,.096],tint)
lobe=ss(-.20,.24,.61*a+.6*b+.37*c)
meat*=np.clip(.935+.125*lobe+.132*a+.082*c+.055*d+.052*pore-.064*cap,.72,1.2)[...,None]
meat[:,:,1]*=1-.145*cap
meat[:,:,2]+=.009*branch
# Scattered low papillae and moist highlights; accent only the thicker proximal shaft.
base=1-ss(.44,.91,travel)
micro=.105*lobe+.095*c+.052*d+.026*e+(.027+.066*base)*pore+.031*cap
film=.355+.096*b+.058*c+.046*d-.046*pad+.048*tint+.035*pore
root=1-ss(.04,.32,travel)
meat=mix(meat,[.407,.124,.132],.6*root)
film+=.054*root
mask=ss(.661,.68,u)
bc=bc*(1-mask[...,None])+meat*mask[...,None]
h=h*(1-mask)+micro*mask
ao=ao*(1-mask)+(.905+.078*b-.051*cap)*mask
rough=rough*(1-mask)+film*mask
for suffix,pixels in [('BC',rgb(bc)),('N',height_to_normal(h,2.23)),('ORM',rgb(np.stack((ao,rough,np.zeros_like(ao)),axis=-1)))]:
    Image.fromarray(pixels).save(dest/('T_ChestSerpent_OralFlesh_'+suffix+'.png'))
