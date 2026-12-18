"""Layout-only contact sheets of the actual Cycles readbacks and a computed UV diagram."""
import json,pickle,sys,hashlib
from pathlib import Path
import numpy as np,cv2
from PIL import Image,ImageFont,ImageDraw
t=Path(__file__).resolve().parent
root=t.parents[1];wk=root/'Work'/t.name
prod=Path('F:/FPSGAMEData/ArtProduction')/t.name
review=Path('F:/FPSGAMEData/ArtReviews')/t.name
proof=review/'Review';proof.mkdir(exist_ok=True)
def font(n):return ImageFont.truetype(str(root/'Content/UI/GunsmithWorkbench/Fonts/NotoSansSC-Medium.otf'),n)
# Versioned comparisons, rendered with the same Cycles setup, no overlays on the model.
pair=Image.new('RGB',(1920,2000),'#17191b')
dr=ImageDraw.Draw(pair)
for x,tag,c in [(26,'R3    /    原稿','#c0c6cd'),(973,'R3.1    /    折角圆滑化','#ffad59')]:
 dr.text((x,20),tag,font=font(34),fill=c)
dr.text((1890,26),'ARGENT    /    191',font=font(24),fill='#bcc1c5',anchor='ra')
y=82
for key,label,box in [('Focus','红线位置    /    原图视角',(84,18,2084,1087)),('Under','斜下方    /    下片转折',(75,46,2075,1094)),('Blade','正侧面    /    分叉轮廓',(128,102,2048,944))]:
 dr.line((26,y,1894,y),fill='#4a4d51',width=1)
 dr.text((27,y+5),label,font=font(23),fill='#d7d8da')
 y+=44
 h=round(920*(box[3]-box[1])/(box[2]-box[0]))
 for x,folder in [(26,wk/'Baseline'),(973,review)]:
  with Image.open(folder/(key+'.png')) as im:
   pair.paste(im.convert('RGB').crop(box).resize((920,h),Image.Resampling.LANCZOS),(x,y))
 y+=h+18
pair=pair.crop((0,0,1920,y+10))
pair.save(review/'BeforeAfter.png')
pair.thumbnail((1190,1100),Image.Resampling.LANCZOS)
pair.save(proof/'BeforeAfter.jpg',quality=97,subsampling=0)
