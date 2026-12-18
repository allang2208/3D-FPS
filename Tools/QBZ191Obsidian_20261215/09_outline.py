# Reference comparison: resolution-normalized external silhouette only.
# No scaling of silhouettes to improve the score, and no texture projection.
from pathlib import Path
import numpy as np, cv2, json
tool=Path(__file__).resolve().parent
wk=tool.parents[1]/'Work'/tool.name
src=tool.parents[1]/'SourceAssets'/tool.name/'Reference'
out=Path('F:/FPSGAMEData/ArtReviews')/tool.name/'V3'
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
