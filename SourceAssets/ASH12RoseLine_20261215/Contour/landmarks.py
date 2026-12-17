"""Read-only registration of the art crops against the original unmarked side plate."""
from pathlib import Path
import numpy as np, cv2, json
D=Path(__file__).resolve().parent
W=D.parents[2]/'Work/ASH12RoseLine_20261215_R3'
def inp(name):return cv2.imread(str(D/'References'/(name+'.png')),cv2.IMREAD_COLOR)
scene=inp('Side')
regs={}
for label in ('Tail','Grip'):
 img=inp(label)
 cv2.setRNGSeed(131)
 feat=cv2.SIFT_create()
 a,b=feat.detectAndCompute(img,None);k,d=feat.detectAndCompute(scene,None)
 pairs=[m for m,n in cv2.BFMatcher().knnMatch(b,d,k=2) if m.distance<.72*n.distance]
 M,inliers=cv2.estimateAffine2D(np.float32([a[m.queryIdx].pt for m in pairs]),np.float32([k[m.trainIdx].pt for m in pairs]),ransacReprojThreshold=1.)
 regs[label]=np.rint(M[:,2]).astype(int).tolist()
 print(label,img.shape,'inliers',inliers.sum(),regs[label])
ref=scene.astype(float)
print('tail')
for y in [282,284,286,290,293,300,310,320,330,340,350,360,370,380,390,400,410,420,430,440,450,460,470,476,480,483,485]:
 l=ref[y,1306:1324,:].mean(1);g=np.abs(np.diff(l))
 print(y,np.argmax(g)+1306, list(l.round().astype(int).tolist()))
print('Grip region, prominent edges in each row')
for y in range(401,528,4):
 l=ref[y,805:900,:].mean(1);g=np.abs(np.diff(l))
 pts=[k for k in range(len(g)) if g[k]>4 and g[k]==max(g[max(k-2,0):k+3])]
 print(y,','.join(str(k+805)+'/'+str(round(g[k])) for k in pts))
(W/'registration.json').write_text(json.dumps(regs))
