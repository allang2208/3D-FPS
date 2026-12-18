import cv2,numpy as np,json,sys
from pathlib import Path
tool=Path(__file__).resolve().parents[1]
root=tool.parents[1];name=tool.name
wk=root/'Work'/name/'V5';rev=Path('F:/FPSGAMEData/ArtReviews')/name
zones={'cheek':(137,306,233,338),'rear bar':(266,321,289,357),'rear dark':(63,328,92,467),'silver facet':(437,314,533,336),'upper grey':(442,310,533,351),'satin inlay':(575,323,646,342),'palm':(392,409,432,444),'palm carbon':(365,478,383,511),'lower panel':(446,367,503,394),'amber':(590,412,655,501),'front cf':(744,297,924,323),'lower cf':(695,362,754,381),'spiral':(789,327,908,356),'outer':(1071,329,1173,355),'end':(1235,328,1292,356)}
def photo(p):
 img=cv2.imread(str(p),cv2.IMREAD_GRAYSCALE)
 return cv2.resize(img,(1344,756),interpolation=cv2.INTER_AREA)
def metrics(a):
 return [int(z) for z in np.rint([np.mean(a),np.std(a),*np.percentile(a,[5,97])])]
def run(paths):
 imgs=[photo(p) for p in paths]
 result={}
 for label,(x,y,X,Y) in zones.items():
  z=[a[y:Y,x:X] for a in imgs]
  result[label]={'crop_xyxy':[x,y,X,Y],'mean_sd_p05_p97':[metrics(a) for a in z]}
  print('%-13s'%label,' '.join(str(metrics(a)) for a in z))
  if label in ['cheek','upper grey','satin inlay','amber','palm','rear bar']:
   for img in z:print('   ',np.int32(img.mean(1).round())[::(3 if label=='amber' else 1)].tolist())
 if 'publish' in sys.argv:
  d={'view':'Right 1344x756','grayscale_8bit':'mean, std, p05 and p97 in common crop. Chart values for illustration, not a fidelity score.','files':[p.name for p in paths],'zones':result}
  if (rev/'V5/V4-Matched.png').is_file():
   d['matched_file']='V4-Matched.png'
   matched=photo(rev/'V5/V4-Matched.png')
   for label,(x,y,X,Y) in zones.items():d['zones'][label]['matched_v4']=metrics(matched[y:Y,x:X])
  (wk/'highlights.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
target=rev/'V5/Right.png' if 'publish' in sys.argv else wk/'Right.png'
run([rev/'V4/View1.png',rev/'V4/Right.png']+([target] if target.exists() else []))
