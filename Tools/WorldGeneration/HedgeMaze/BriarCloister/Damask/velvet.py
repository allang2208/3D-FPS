"""Packed tangent micro-slope, pigment streak, petal rim wear. No extra colour atlas."""
import os
from pathlib import Path
import numpy as np,cv2
out=Path(os.environ['BC_SOURCE'])
y,x=np.mgrid[:512,:512].astype('f')/511
rng=np.random.default_rng(718)
def noise(w,h):
 return cv2.resize(rng.standard_normal((h,w)).astype('f'),(512,512),interpolation=cv2.INTER_CUBIC)
k=x+.033*(x-.5)*np.sin(5*y)+.0036*noise(13,5)
major=np.sin(k*83+noise(9,3)*.6)
crest=np.maximum(major,0)**10
minor=noise(91,6)*.45+noise(146,18)*.21
rim=np.clip((y-.72)*3.4,0,1)
fold=.23*major+.14*crest+.21*minor+.027*noise(394,203)+.16*noise(12,6)
gy,gx=np.gradient(fold)
pig=.50+.115*minor+.064*major+.037*noise(36,14)+.079*noise(8,5)+.105*rim
tex=np.dstack([.5-gx*.84,.5-gy*.72,pig])
cv2.imwrite(str(out/'T_BC2_Velvet.png'),np.uint8(np.clip(tex[...,::-1],0,1)*255))
