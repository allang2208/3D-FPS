"""Generate flat typographic masks and directional wear seeds for the material baker."""
import os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np
import cv2
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).parent.name
font=ImageFont.truetype(os.path.join(os.environ['WINDIR'],'Fonts','arial.ttf'),108)
mask=np.zeros((256,2048),'uint8')
for x,y,w,label in [(160,297,96,'DESERT EAGLE  50 AE'),(160,309,66,'MOD. DE-50X'),(291,297,133,'MAGNUM RESEARCH INC.'),(291,309,121,'MIL-SPEC / HARD-SURFACE')]:
    left,top,right,bot=font.getbbox(label)
    alpha=Image.new('L',(right-left,bot-top))
    ImageDraw.Draw(alpha).text((-left,-top),label,fill=255,font=font)
    pixels=cv2.resize(np.array(alpha),(w*7,54),interpolation=cv2.INTER_AREA)
    sx,sy=(x-150)*7,(y-290)*7
    mask[sy:sy+54,sx:sx+w*7]=pixels
mask.tofile(out/'lettering.raw')
rng=np.random.default_rng(8417)
scratches=np.zeros((2700,4332),'uint8')
for i in range(1260):
    x,y=rng.integers([0,0],[4331,2699])
    theta=rng.uniform(0,6.28)
    leng=min(186,rng.exponential(27)+5)
    val=rng.integers(42,198)
    for j in range(1+(i%9==0)*3):
        a,b=x+rng.uniform(-9,9),y+rng.uniform(-11,11)
        u,v=np.cos(theta)*leng,np.sin(theta)*leng
        points=np.int32([[a,b],[a+.6*u+rng.uniform(-1.4,1.4),b+.6*v+rng.uniform(-1.4,1.4)],[a+u,b+v]])
        cv2.polylines(scratches,[points],False,int(val),1 if i%4 else 2,cv2.LINE_AA)
        theta+=rng.uniform(-.32,.32);leng*=.68
cv2.GaussianBlur(scratches,(3,3),.56).tofile(out/'wear.raw')
