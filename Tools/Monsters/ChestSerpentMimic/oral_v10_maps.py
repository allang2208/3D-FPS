"""2K mouth atlas. A = palate and floor, B = posterior wall, C = tongue."""
import numpy as np
from PIL import Image
from make_chest_serpent_textures import TEX_DIR,tileable_fbm,height_to_normal
from oral_v10_field import smooth as ss,wall

dest=TEX_DIR.parent/'V10_20261219'/'Textures'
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
# Bound the chart outside its guard band before evaluating the shared sculpt.
x=(np.clip((u-.012)/.635,0,1)-.5)*82
z=134+34*np.clip((v-.345)/.639,0,1)
_,core,recess,ridge=wall(x,z)
back=ss(.30,.33,v)
recess=recess*back
core=core*back
ridge=ridge*back
depth=ss(.035,.29,v)*(1-back)*.43+back*(.115+.62*recess+.38*core)
bc=mix([.414,.157,.142],[.104,.020,.036],np.clip(depth,0,1))
bc*=np.clip(.94+.34*a+.15*b+.092*pad+.081*c+.05*d-.13*cap+.06*ridge,.5,1.36)[...,None]
bc*=1-.61*core[...,None]
bc[:,:,1]*=1-.21*cap
bc[:,:,2]+=.009*branch
h=.097*a+.089*pad+.08*c+.061*d+.022*e+.037*cap+.025*pore
rough=.47+.164*recess+.132*core+.095*b+.07*c+.05*e-.033*ridge
ao=.89-.26*recess-.24*core+.03*ridge+.1*b
# The tongue uses object-space coordinates on both faces, without a longitudinal seam.
# Colour follows the tissue depth and reach, never a periodic stripe pattern.
travel=np.clip((v-.023)/.95,0,1)
tint=ss(.45,.995,travel+.07*a)
meat=mix([.49,.189,.192],[.251,.061,.096],tint)
lobe=ss(-.20,.24,.61*a+.6*b+.37*c)
meat*=np.clip(.935+.125*lobe+.132*a+.082*c+.055*d+.052*pore-.064*cap,.72,1.2)[...,None]
meat[:,:,1]*=1-.145*cap
meat[:,:,2]+=.009*branch
# Scattered low papillae and moist highlights; accent only the thicker proximal shaft.
base=1-ss(.44,.91,travel)
micro=.105*lobe+.095*c+.052*d+.026*e+(.027+.066*base)*pore+.031*cap
film=.353+.096*b+.058*c+.046*d-.046*pad+.048*tint+.035*pore
mask=ss(.661,.68,u)
bc=bc*(1-mask[...,None])+meat*mask[...,None]
h=h*(1-mask)+micro*mask
ao=ao*(1-mask)+(.905+.078*b-.051*cap)*mask
rough=rough*(1-mask)+film*mask
for suffix,pixels in [('BC',rgb(bc)),('N',height_to_normal(h,2.23)),('ORM',rgb(np.stack((ao,rough,np.zeros_like(ao)),axis=-1)))]:
    Image.fromarray(pixels).save(dest/('T_ChestSerpent_OralFlesh_'+suffix+'.png'))
