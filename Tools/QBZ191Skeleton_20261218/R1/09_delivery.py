"""A side-by-side layout of the source silhouette and upgraded Blender views."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,zipfile,shutil
tool=Path(__file__).resolve().parent
root=tool.parents[2];batch=Path(tool.parent.name)/tool.name
prod=Path('F:/FPSGAMEData/ArtProduction')/batch
review=Path('F:/FPSGAMEData/ArtReviews')/batch
w=root/'Work'/batch
def font(s):return ImageFont.truetype(str(root/'Content/UI/GunsmithWorkbench/Fonts/NotoSansSC-Medium.otf'),s)
sheet=Image.new('RGB',(2136,1244),'#14171b')
draw=ImageDraw.Draw(sheet)
for i,(key,title,col) in enumerate([('Original_Silhouette','原网格    /    中性材质','#d2d6dc'),('Side','精修版    /    4K PBR','#ffb06c')]):
 x=24+i*1056
 draw.text((x,12),title,font=font(28),fill=col)
 with Image.open(review/(key+'.png')) as im:
  sheet.paste(im.convert('RGB').resize((1032,533),Image.Resampling.LANCZOS),(x,66))
draw.text((24,618),'QBZ-191    /    骨架枪托 · 装配近景',font=font(29),fill='#e4e6e9')
for i,key in enumerate(('Junction','Inlay')):
 with Image.open(review/(key+'.png')) as im:
  im=im.convert('RGB')
  h=round(im.width*.524)
  top=(im.height-h)//2
  sheet.paste(im.crop((0,top,im.width,top+h)).resize((1032,541),Image.Resampling.LANCZOS),(24+1056*i,676))
sheet.save(review/'Comparison.png')
sheet.thumbnail((1280,880),Image.Resampling.LANCZOS);sheet.save(review/'Comparison.jpg',quality=96,subsampling=0)
for key in ['Hero','Junction','Game','Mounted']:
 with Image.open(review/(key+'.png')) as im:
  im=im.convert('RGB');im.thumbnail((1536,950),Image.Resampling.LANCZOS);im.save(review/(key+'.jpg'),quality=96,subsampling=0)
shutil.copy2(w/'AttachmentIcons20260913/FramedFirearms/ue_qbz191_stock_skeleton.png',review/'Workbench.png')
shutil.copy2(w/'README.md',prod/'README.md')
with zipfile.ZipFile(prod/'QBZ191_Skeleton_R2_Source.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
 for f in [prod/'QBZ191_Skeleton_R2.blend',prod/'SM_QBZ191_Skeleton_R2.fbx',prod/'geometry.json',prod/'README.md',prod/'Inputs/uv_audit.json']+list((prod/'PBR').glob('*.png')):
  z.write(f,'QBZ191_Skeleton_R2/'+f.relative_to(prod).as_posix())
 for f in ['Comparison.png','Junction.png','Game.png','Hero.png','Seat.png','Heel.png','Mounted.png','Workbench.png']:
  z.write(review/f,'QBZ191_Skeleton_R2/Review/'+f)
print('SOURCE PACKAGE',(prod/'QBZ191_Skeleton_R2_Source.zip').stat().st_size)
