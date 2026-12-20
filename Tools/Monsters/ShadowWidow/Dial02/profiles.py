"""Generate a 4x4 linear optical density atlas. Padding lives outside each sampled interval."""
import os,numpy as np
from pathlib import Path
from scipy.ndimage import map_coordinates
from PIL import Image
r=Path(os.environ['SW_DIR'])/'Maps';size=384;edge=8
Y,X=np.mgrid[:size,:size].astype(float)
X=np.clip((X+.5-edge)/(size-2*edge),0,1)*2-1;Y=np.clip((Y+.5-edge)/(size-2*edge),0,1)*2-1
D=np.hypot(X,Y)
def sat(a):return np.clip(a,0,1)
def ramp(a):v=sat(a);return v*v*(3-2*v)
def fbm(seed,x=X,y=Y,base=3):
 rng=np.random.RandomState(seed);out=0
 for j,k in enumerate([1,.58,.36,.23,.14,.078,.043]):
  a=rng.standard_normal((47,47));scale=base*(2**j)
  out+=k*map_coordinates(a,[y*scale,x*scale],order=3,mode='wrap')
 return out
def puff(seed):
 a=fbm(seed,base=1.9);b=fbm(123+seed,base=1.8)
 curl=fbm(251+seed,X+.11*b,Y+.15*a,3.)
 rho=np.hypot(X+.074*a,Y+.041*b)
 return np.power(ramp((.97-D)*2.17),1.24)*ramp(.85-.81*rho+.18*curl+.13*b)
fields=[np.ones_like(D),
 .16*np.exp(-4*X**2)+.84*np.exp(-36*X**2),
 np.power(sat(1-abs(X)**1.25),2.8),
 .18*np.exp(-6*X**2)+.61*np.exp(-52*X**2)+.21*np.exp(-320*X**2),
 (.72*np.exp(-80*D*D)+.2*np.exp(-15*D*D)+.08*np.exp(-4*D*D))*ramp((1-D)*4),
 ramp((1-D)*1.17)**2,
 np.exp(-5*X**2)*ramp((1-Y)*1.6)*ramp((1+Y)*.57),
 np.exp(-9*X**2)*ramp((1-Y)*.93)*ramp((1+Y)*.93)]
fields+=[puff(i*47+83) for i in range(4)]
fields+=[ramp((.68-D+.095*fbm(i+146,base=2))*13)*ramp((1-D)*5) for i in range(3)]
fields+=[ramp(.69+.22*fbm(77,X*1.77,Y*.37))*ramp((1-Y)*1.1)*ramp((1+Y)*1.1)*sat(1-X*X)**1.5]
atlas=np.block([fields[i:i+4] for i in range(0,16,4)])
im=Image.fromarray(np.round(255*sat(atlas)).astype('uint8')).convert('RGB')
im.save(r/'T_SW_Optics02.png')
print('Authored',im.size,r/'T_SW_Optics02.png')
