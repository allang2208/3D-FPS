"""Author V8 vascular tissue maps. Left 2/3 of oral atlas is the pharynx, right 1/3 the tongue."""
import numpy as np
from PIL import Image
from make_chest_serpent_textures import TEX_DIR, tileable_fbm, height_to_normal, smoothstep as ss

OUT=TEX_DIR.parent/'V8_20261219'/'Textures'
OUT.mkdir(parents=True,exist_ok=True)
N=2048
u=np.arange(N,dtype='f')[None,:]/N
v=1-np.arange(N,dtype='f')[:,None]/N
tau=np.float32(np.pi*2)

def noise(f,seed):
    return tileable_fbm(N,(f,2*f,4*f),(.53,.31,.16),seed)-.5

def mix(a,b,t):
    return np.array(a,dtype='f')+(np.array(b,dtype='f')-np.array(a,dtype='f'))*t[:,:,None]

def write(part,base,h,ao,r,strength):
    name='T_ChestSerpent_'+part+'_'
    def rgb(x):return np.clip(x*255+.5,0,255).astype('uint8')
    Image.fromarray(rgb(base)).save(OUT/(name+'BC.png'))
    Image.fromarray(height_to_normal(h,strength)).save(OUT/(name+'N.png'))
    Image.fromarray(rgb(np.stack((ao,r,np.zeros_like(r)),axis=-1))).save(OUT/(name+'ORM.png'))

a,b,c,d=[noise(f,i+836) for i,f in enumerate((6,21,88,360))]
def oral():
    # Fine branched vessels and soft irregular palatal ridges. No concentric specular bands.
    veins=np.exp(-((a+.23*b+.04*c)/.022)**2)*ss(-.22,.22,b)
    cap=np.exp(-((b+.12*c)/.018)**2)*(1-ss(.035,.13,abs(a)))
    ridges=.5+.5*np.sin(tau*(u*37+1.25*a+.45*b+.6*v))
    folds=.5+.5*np.sin(tau*(12*v+.64*a+.24*b+.23*np.sin(tau*u*4)))
    h=.16*ridges+.15*folds+.23*b+.18*c+.07*d+.074*veins+.031*cap
    depth=ss(.1,.95,v+.055*a)
    bc=mix([.455,.182,.167],[.072,.011,.021],depth)
    bc*=np.clip(.93+.3*h+.34*a+.11*d-.22*veins-.12*cap,.52,1.26)[:,:,None]
    ao=.91-.39*depth+.17*b+.08*h
    rough=.49+.19*depth-.06*h+.09*c+.038*d
    # Tongue tip darkens to mulberry, with a rose midrib and mottled papillae.
    x=(u-.69)/.30
    fibre=np.sin(tau*(x*17+.47*a+.25*b+.12*np.sin(11*v)))
    mid=np.exp(-((x-.5)/.059)**2)
    papilla=ss(.07,.29,d+.28*c)
    ht=.062*fibre+.1*papilla+.12*c+.06*d-.06*mid+.10*a
    tb=mix([.49,.20,.19],[.185,.038,.073],ss(.55,.995,v+.048*a))
    tb*=np.clip(.94+.16*fibre+.31*b+.17*papilla-.15*mid+.2*a-.15*veins,.64,1.3)[:,:,None]
    mask=ss(.655,.68,u)
    write('OralFlesh',bc*(1-mask[:,:,None])+tb*mask[:,:,None],h*(1-mask)+ht*mask,
          ao*(1-mask)+(.87+.09*b+.08*ht)*mask,
          rough*(1-mask)+(.374+.11*c+.055*d+.04*fibre)*mask,2.35)

def roots():
    warp=u+.052*a+.015*b+.007*np.sin(tau*(3*v+u*4))
    grain=.5+.5*np.sin(tau*(warp*31+.55*np.sin(tau*warp*5)+.21*c))
    long=.5+.5*np.sin(tau*(warp*9+.4*b))
    ridge=grain**2*(.35+.65*long)
    cap=np.exp(-((b+.21*c)/.024)**2)*ss(-.08,.24,a)
    h=.14*long+.23*ridge+.24*b+.22*c+.065*d+.055*cap
    bc=mix([.175,.061,.052],[.515,.247,.192],np.clip(.23+.47*h+.43*a+.19*long+.16*c-.13*cap,0,1))
    bc*=1-.18*ss(.74,1,v[:,:,None])
    write('ParasiticRoot',bc,h,.74+.18*h+.15*a,.625-.092*ridge+.10*b+.08*d,2.55)

oral()
roots()
