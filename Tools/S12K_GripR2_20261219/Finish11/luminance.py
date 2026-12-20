"""Read existing same-view screenshots and record local brightness and gloss, without editing images."""
from pathlib import Path
from PIL import Image
import numpy as np, json,os
from scipy.ndimage import gaussian_filter
root=Path(os.environ['S12K_CAPTURE']).parent
out=Path(os.environ['S12K_BATCH'])
boxes=[
 ('Receiver','solid top-cover flank',(423,382,210,52)),
 ('Receiver','crown reflection',(678,274,450,55)),
 ('Receiver','coating below lever',(443,564,213,27)),
 ('Foreend','top cylinder glint',(649,310,327,73)),
 ('Foreend','forearm polymer',(553,440,270,20)),
 ('RightDetail','cover window side',(360,245,352,130))]
def collect(key):
 result={}
 for view,name,box in boxes:
  x,y,w,h=box;folder,label=key
  img=root/folder/('S12K_'+label+'_'+view+'.png')
  with Image.open(img) as f:
   a=np.asarray(f.convert('RGB'))[y:y+h,x:x+w,:]@np.array([.2126,.7152,.0722])
  result[name]=dict(view=view,region=box,mean=a.mean().round(2),p95=np.percentile(a,95).round(2),
         std=a.std().round(2),low_pass_std=gaussian_filter(a,2.).std().round(2),bright_fraction=(a>224).mean().round(4))
 return result
res={key[1]:collect(key) for key in [('Before','V9'),('Intermediate','F10'),('After','F11')]}
(out/'same_view.json').write_text(json.dumps(res,indent=2),'utf8')
for region in res['V9']:
 print(region,[(i,m[region]['std'],m[region]['p95']) for i,m in res.items()])
