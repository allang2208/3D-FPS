"""Trace each connected leaf separately. Only UV and botanical contours are exported."""
import cv2,numpy as np, json,os
from pathlib import Path
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=base/"PlanA22"
out.mkdir(parents=True,exist_ok=True)
path=base/"V10_DenseVineAndCampWood/Textures/T_HM_V10_HangingIvy_BO.png"
im=cv2.imdecode(np.fromfile(str(path),np.uint8),cv2.IMREAD_UNCHANGED)
h,w=im.shape[:2]
_,ids,rects,_=cv2.connectedComponentsWithStats((im[:,:,3]>156).astype("uint8"))
leaves=[]
for i,(x,y,dx,dy,pix) in enumerate(rects):
    if i==0 or pix<25500 or not .77*dy<dx<1.31*dy: continue
    mask=(ids==i).astype(np.uint8)
    dist=cv2.distanceTransform(mask,cv2.DIST_L2,5)
    cy,cx=np.unravel_index(np.argmax(dist),dist.shape)
    if abs(cx-x-dx*.5)>dx*.15: continue
    # The first ray follows the midrib back to its petiole. All outline
    # points are inset into this leaf's foreground; no other UV islands.
    rays=np.arange(32)*np.pi/16
    edge=[]
    for a in rays:
        d=np.arange(0,max(dx,dy),.5)
        u=np.clip(np.rint(cx+d*np.sin(a)).astype(int),0,w-1)
        v=np.clip(np.rint(cy+d*np.cos(a)).astype(int),0,h-1)
        j=np.nonzero(dist[v,u]<2.3)[0]
        k=max(1,(j[0] if len(j) else len(u))-2)
        edge.append([int(u[k]),int(v[k])])
    if edge[0][1]-cy<dy*.12:continue
    leaves.append(dict(center=[int(cx),int(cy)],edge=edge))
(out/"contours.json").write_text(json.dumps(dict(size=[w,h],leaves=leaves),indent=1))
print('Hedera outlines',len(leaves))
