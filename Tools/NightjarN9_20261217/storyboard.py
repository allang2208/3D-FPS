from library import *
import cv2
from PIL import Image,ImageFont,ImageDraw
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',14)
for n,section in enumerate(groups):
    table=json.loads((reviews/(section+'.json')).read_text(encoding='utf8'))
    cap=cv2.VideoCapture(str(reviews/(section+'.mp4')))
    W,H,C=320,180,4 if len(table)>9 else 3
    jpg=Image.new('RGB',(W*C,(H+32)*((len(table)+C-1)//C)),(15,22,29));draw=ImageDraw.Draw(jpg)
    prev=0
    for i,a in enumerate(table):
        frac=.64 if 'draw'in a['key'] else .29 if 'holster'in a['key'] else .51 if n!=3 else .24
        target=a['startFrame']+int((a['frames']-1)*frac)
        while prev<=target:cap.grab();prev+=1
        ok,rgb=cap.retrieve()
        if not ok:raise ValueError(section)
        x=i%C*W;y=i//C*(H+32)
        jpg.paste(Image.fromarray(cv2.resize(rgb[:648],(W,H),interpolation=cv2.INTER_AREA)[:,:,::-1]),(x,y))
        draw.text((x+9,y+H+5),str(i+1).zfill(2)+'    '+a['title'],font=font,fill='#d9e8ed')
    cap.release()
    jpg.save(reviews/(section+'.jpg'),quality=94)
