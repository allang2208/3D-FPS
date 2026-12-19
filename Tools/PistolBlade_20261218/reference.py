"""Measure background motion only from the supplied capture; store numeric tracks."""
from pathlib import Path
import sys,cv2 as cv,numpy as np,json
tool=Path(__file__).resolve().parent
job=tool.parents[1]/'Work'/tool.name
cap=cv.VideoCapture(sys.argv[1])
# Bilibili gameplay rectangle, excluding black bars, UI, comments and weapon.
frames={}
for i in range(363):
    ok,f=cap.read()
    if not ok:raise EOFError(i)
    if i>=170:frames[i]=cv.resize(cv.cvtColor(f[305:1150,206:1899],cv.COLOR_BGR2GRAY),(852,426))
def track(start):
    base=frames[start]
    mask=np.zeros_like(base)
    mask[53:265,47:-35]=255
    mask[173:,330:620]=0
    mask[65:140,618:]=0
    pts=cv.goodFeaturesToTrack(base,450,.008,6,mask=mask)
    row=[]
    for dt in range(49):
        to,good,err=cv.calcOpticalFlowPyrLK(base,frames[start+dt],pts,None,winSize=(23,23),maxLevel=3)
        keep=(good[:,0]>0)&(err[:,0]<28)
        a=pts[keep].reshape(-1,2)-[426,213]
        b=to[keep].reshape(-1,2)-[426,213]
        mat,ins=cv.estimateAffinePartial2D(a,b,ransacReprojThreshold=2.2)
        sc=np.linalg.norm(mat[0,:2])
        focal=426/np.tan(np.radians(45.))
        angles=np.degrees(np.arctan2([mat[1,2],-mat[0,2]],focal))
        roll=-np.degrees(np.arctan2(mat[1,0],mat[0,0]))
        zoom=np.degrees(2*np.arctan(1/sc))-90
        row.append([*angles,roll,zoom])
    return np.array(row)
cycles={k:track(k) for k in (180,243,308)}
for k,v in cycles.items():
    print(k,'pitch / yaw / roll / zoom, every 3 frames',v[::3].round(1).tolist())
(job/'screen_motion.json').write_text(json.dumps({k:v.round(4).tolist() for k,v in cycles.items()}))
