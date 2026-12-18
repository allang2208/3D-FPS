# Reference comparison: resolution-normalized external silhouette only.
# No scaling of silhouettes to improve the score, and no texture projection.
from pathlib import Path
import numpy as np, cv2, json
tool=Path(__file__).resolve().parents[1]
wk=tool.parents[1]/'Work'/tool.name/'V4'
src=tool.parents[1]/'SourceAssets'/tool.name/'Reference'
out=Path('F:/FPSGAMEData/ArtReviews')/tool.name/'V4'
def outline(f,lo,hi,k):
 im=cv2.imread(str(f),0)
 im=cv2.resize(im,(1344,756),interpolation=cv2.INTER_AREA)
 g=cv2.GaussianBlur(im,(3,3),.56)
 edges=cv2.Canny(g,lo,hi,L2gradient=True)
 link=cv2.morphologyEx(edges,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k)))
 contours,_=cv2.findContours(link,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
 hull=max(contours,key=cv2.contourArea)
 mask=np.zeros(edges.shape,np.uint8)
 cv2.drawContours(mask,[hull],-1,1,cv2.FILLED)
 return mask,cv2.boundingRect(hull)
results=[]
for i,key in enumerate(('Right','Top','Left'),1):
 for low,high,k in [(12,24,9),(15,36,11),(18,42,13),(12,30,15)]:
  ref,rb=outline(src/f'View{i}.png',low,high,k);pred,pb=outline(out/(key+'.png'),low,high,k)
  score=round(100*float((ref&pred).sum())/float((ref|pred).sum()),2)
  print(key,low,k,rb,pb,score)
  results.append(dict(view=key,reference=i,canny=[low,high],close=k,reference_box=rb,render_box=pb,outer_iou_pct=score))
(wk/'silhouettes.json').write_text(json.dumps(results,indent=2),encoding='utf-8')


# The comparison is a projected silhouette statistic, not an assessment of material fidelity.
from statistics import median
regions={'palm':[304,414,449,568],'mag':[547,400,760,661],'front':[683,284,1008,387]}
report={'view':'View1.png','source_size':[1344,756],'method':'Largest external contour filled, same camera, IoU in cropped masks, median of four edge thresholds','regions':{}}
for label,rect in regions.items():
 x,y,x1,y1=rect
 region=np.s_[y:y1,x:x1]
 row={'xyxy':rect}
 for ver,fn in [('V3','V3-Right.png'),('V4','Right.png')]:
  samples=[]
  for low,high,k in [(12,24,9),(15,36,11),(18,42,13),(12,30,15)]:
   ref,_=outline(src/'View1.png',low,high,k)
   pred,_=outline(out/fn,low,high,k)
   score=float((ref&pred)[region].sum())/(ref|pred)[region].sum()
   samples.append(round(100*float(score),3))
  row[ver]={'samples':samples,'median':round(median(samples),2)}
 report['regions'][label]=row
 print(label,row['V3']['median'],row['V4']['median'])
(wk/'regions.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
