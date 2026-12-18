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
# Coordinates preserve the source view scale. No projection or tracing into the output.
layout=Image.new('RGB',(3456,2592),(60,61,62))
for n,cy,line in [('Top',132,124),('Left',352,292),('Right',661,292)]:
 im=Image.open(review/(n+'.png')).convert('RGB')
 h=int(round(im.width*line/1116));offset=(im.height-h)//2
 layout.paste(im.crop((0,offset,im.width,offset+h)).resize((3348,line*3),Image.Resampling.LANCZOS),(54,int((cy-line/2)*3)))
layout.save(review/'ThreeViews.png')
layout.resize((1536,1152),Image.Resampling.LANCZOS).save(proof/'ThreeViews.jpg',quality=96,subsampling=0)
for file in ('Focus','Under','Blade','Obverse','Crest','Hero','Left','Right','Top','Front','Detail','Palm','Yoke','Node','Split','Mix','Alternative'):
 im=Image.open(review/(file+'.png')).convert('RGB');im.thumbnail((1600,980),Image.Resampling.LANCZOS)
 im.save(proof/(file+'.jpg'),quality=96,subsampling=0)
def font(n):return ImageFont.truetype(str(root/'Content/UI/GunsmithWorkbench/Fonts/NotoSansSC-Medium.otf'),n)
pk,ch,labels,pal,groups=pickle.load((wk/'uv.pkl').open('rb'))
stats=json.loads((wk/'uv_audit.json').read_text(encoding='utf8'))
board=Image.new('RGB',(3152,1218),'#11151a');dr=ImageDraw.Draw(board)
dr.text((34,24),'ARGENT   /   191     ·     三套独立 UV 图集',fill='#eeeeee',font=font(38))
for g,k in enumerate('ABC'):
 canvas=np.zeros((4096,4096,3),dtype=np.uint8);canvas[:]=[24,27,31]
 hues=np.array([[143,161,182],[197,177,148],[216,139,71],[110,132,144],[201,211,215],[156,161,161],[165,128,101]],dtype='uint8')
 for o in pk:
  if groups[o['part']]!=g:continue
  uv=np.int32(np.rint(o['packed']*4096))
  for idx in np.unique(o['ch']):
   subset=uv[o['ch']==idx]
   color=list(map(int,hues[idx%len(hues)]))
   for poly in subset:cv2.fillConvexPoly(canvas,poly,color)
   cv2.polylines(canvas,list(subset),True,(47,52,59),1)
 temp=Image.fromarray(canvas)
 temp.save(proof/f'UV_{k}.png')
 x=24+1040*g
 board.paste(temp.resize((1024,1024),Image.Resampling.LANCZOS),(x,105))
 data=stats['atlases'][str(g)]
 dr.text((x+7,1147),k+'    '+['机匣与瞄具','前端与叠甲','握把与后托'][g],font=font(31),fill='#f0f2f4')
 dr.text((x+1017,1148),f"{data['charts']} 岛   /   {data['coverage']:.2f}%",font=font(29),fill='#ffb968',anchor='ra')
board.save(review/'UV.png')
board.resize((1576,609),Image.Resampling.LANCZOS).save(proof/'UV.jpg',quality=96)
fileinfo={}
for file in sorted((prod/'PBR').glob('*.png')):
 im=Image.open(file)
 assert im.size==(4096,4096)
 fileinfo[file.name]=dict(size=list(im.size),mode=im.mode,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
assert len(fileinfo)==30
(prod/'PBR/maps.json').write_text(json.dumps(fileinfo,indent=2))
print('SHEETS 3 orthographic views, 3 x UV and',len(fileinfo),'4K files')



import runpy
runpy.run_path(str(t/'09_compare.py'))
