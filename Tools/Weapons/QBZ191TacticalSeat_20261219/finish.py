"""Shared 4K trim atlas for both rail sets. X = sliding brush direction, Y = finish family."""
from pathlib import Path
import sys,numpy as np,cv2
src=Path(sys.argv[1]);out=src/'Textures';out.mkdir(exist_ok=True)
rng=np.random.default_rng(19172)
N=4096
bc=np.empty((N,N,3),'uint8');orm=np.empty_like(bc);gl=np.empty_like(bc)
# Carbon black, satin gunmetal, silver titanium, socket steel, deep recess, heat-treated brass, accent, brushed edge.
codes=[((45,49,56),.88,.435),((84,90,99),.91,.387),((176,187,202),.965,.34),((111,116,121),.99,.309),((17,19,23),.35,.602),((188,119,57),.92,.323),((141,55,23),.75,.412),((143,151,162),.95,.29)]
for k,(rgb,mt,rough) in enumerate(codes):
    rows=slice(k*512,k*512+512)
    fine=rng.standard_normal((512,N),dtype='f')
    grain=cv2.resize(rng.standard_normal((490,86),dtype='f'),(N,512),interpolation=cv2.INTER_CUBIC)
    brush=cv2.resize(rng.standard_normal((136,17),dtype='f'),(N,512),interpolation=cv2.INTER_CUBIC)
    m=cv2.resize(rng.standard_normal((11,41),dtype='f'),(N,512),interpolation=cv2.INTER_CUBIC)
    h=.36*grain+.29*fine+.23*brush
    y,x=np.gradient(h)
    bc[rows]=np.clip(np.array(rgb)+(h*5.14+m*1.68)[:,:,None],0,255)
    orm[rows,:,0]=np.clip(252+fine*1.5,215,255)
    orm[rows,:,1]=np.clip(rough*255+grain*5.+brush*3.+fine*3.,0,255)
    orm[rows,:,2]=round(mt*255)
    n=np.stack([-x*.075,-y*.075,np.ones_like(y)],-1);n/=np.linalg.norm(n,axis=2,keepdims=True)
    gl[rows]=np.uint8(np.clip(n*127.5+128,0,255))
for tag,I in [('BC',bc),('ORM',orm),('N_OpenGL',gl),('N_DX',gl)]:
    if tag=='N_DX':I[:,:,1]=255-I[:,:,1]
    if not cv2.imwrite(str(out/f'T_Q191_Seat_{tag}.png'),np.ascontiguousarray(I[::-1,:,::-1]),[cv2.IMWRITE_PNG_COMPRESSION,2]):raise IOError(tag)
