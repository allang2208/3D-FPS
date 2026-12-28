from paths import *
from occlusion import raster
import numpy as np,cv2,json
from PIL import Image, ImageDraw, ImageFont
from form import SHEETS
def font(n):return ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',n)
board=Image.new('RGB',(3456,1420),'#131e22')
d=ImageDraw.Draw(board)
d.text((68,42),'秋林飞雉   /   R4     •     UV 0   /   4096 × 4096',font=font(49),fill='#f3eee5')
summary={}
for i,k in enumerate(SHEETS):
    t=np.load(WORK/f'layout{i}.npy')
    ids,ab,over=raster(t.astype('d')*4096-.5)
    u=t[:,1]-t[:,0];v=t[:,2]-t[:,0]
    item=dict(triangles=int(len(t)),coverage=float((ids>=0).mean()),
        summed_area=float(.5*np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0]).sum()),overlap_pixels=int(over),
        ao='32 azimuth height horizons' if i==2 else '24 hemisphere samples')
    print(k,item,flush=True);summary[k]=item
    if over:raise ValueError('UV overlap on '+k)
    col=np.array([[188,129,86],[124,162,176],[213,190,146]][i])
    mask=cv2.resize((ids[::-1]>=0).astype('f'),(1080,1080),interpolation=cv2.INTER_AREA)
    show=np.array([32,50,55])+(col-[32,50,55])*mask[:,:,None]
    x=72+i*1122
    board.paste(Image.fromarray(show.astype('u1')),(x,157))
    d.text((x,1280),['胡桃木','烤蓝与五金','双面微雕'][i],font=font(42),fill='#f9f5ed')
    d.text((x+1080,1295),f"{item['coverage']*100:.2f}%   /   {over} 重叠像素",font=font(34),anchor='ra',fill=tuple(col))
board.save(REVIEW/'UV.png')
(MASTER/'Charts.json').write_text(json.dumps(summary,indent=2))
