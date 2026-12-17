"""Find continuous leaf islands on the project's Quixel English Ivy atlas for folded geometry."""
import os,json,cv2,numpy as np
from pathlib import Path
root=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=root/"PlanA20"
out.mkdir(parents=True,exist_ok=True)
path=root/"V10_DenseVineAndCampWood/Textures/T_HM_V10_HangingIvy_BO.png"
rgba=cv2.imdecode(np.fromfile(str(path),np.uint8),cv2.IMREAD_UNCHANGED)
h,w=rgba.shape[:2]
_,ids,rects,c=cv2.connectedComponentsWithStats((rgba[:,:,3]>106).astype("uint8"))
leaves=[]
for i,(x,y,dx,dy,area) in enumerate(rects):
    if i==0 or area<18300 or dx<.76*dy or dx>1.38*dy: continue
    neighbours=ids[y:y+dy,x:x+dx]
    if ((neighbours!=0)&(neighbours!=i)).sum()>.025*area: continue
    leaves.append([(x-1.5)/w,(y-1.5)/h,(x+dx+1.5)/w,(y+dy+1.5)/h])
(out/"leaf_islands.json").write_text(json.dumps(dict(source=path.relative_to(root).as_posix(),boxes=leaves),indent=2))
print("Quixel individual leaf islands",len(leaves))
