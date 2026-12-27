from stage import *
from palette import *
import struct,math
dst=base/'Swatches'
rgba=[]
for key,(tile,col,scale) in FIN.items():
    r,g,b=[round(math.sqrt(min(1.,v/4.))*255) for v in col]
    rgba.extend([b,g,r,round((tile+.5)/16.*255)])
rgba.extend([0]*(256-len(rgba)))
(dst/'T_A25_Palette.tga').write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,64,4,32,40)+bytes(rgba)*4)
print('Palette',len(FIN))
