"""Prepare UV islands and exposure coefficients. Scan pixels stay in original Fab files."""
from pathlib import Path
import cv2, json, numpy as np, os
source=Path(os.getenv("HM_SOURCE", "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
dest=source/"PlanA19"
record={}
for key,folder in dict(Litter=dest/"Fab/leaf_litter/extracted",Vine=dest/"Fab/vine/extracted",
                       Stone=dest/"Fab/stone/extracted",Tips=source/"FabV3/sprig_boxwood").items():
    files={p.stem.split("_")[-1]:p for p in folder.glob("*.jpg")}
    def channel(name):
        return cv2.imdecode(np.fromfile(str(files[name]),np.uint8),cv2.IMREAD_COLOR)[:,:,::-1]
    rgb=channel("BaseColor").astype(np.float32)/255.
    rgb=np.where(rgb<.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    y=rgb@np.array([.2126,.7152,.0722],np.float32)
    mask=channel("Opacity")[:,:,0]>128 if "Opacity" in files else np.ones(y.shape,dtype=bool)
    stats=np.quantile(y[mask],[.08,.50,.95])
    h,w=mask.shape
    boxes=[]
    if key in ("Litter","Tips","Vine"):
        count,label,components,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8))
        for i,(x,z,dx,dz,pix) in enumerate(components):
            if not i or pix<8500 or dz<90 or dx>1.75*dz: continue
            # Do not capture unrelated disconnected foliage at the edges of rectangular atlas islands.
            sub=label[z:z+dz,x:x+dx]
            if ((sub!=0)&(sub!=i)).sum()>pix*.035: continue
            boxes.append([max(0,(x-2)/w),max(0,(z-2)/h),min(1,(x+dx+2)/w),min(1,(z+dz+2)/h)])
    record[key]=dict(textures={n:p.relative_to(source).as_posix() for n,p in files.items()
                 if n in ("BaseColor","Opacity","Normal","Roughness")},luma=stats.tolist(),boxes=boxes)
    print(key,"calibration input",stats,"UV islands",len(boxes))
(dest/"scan.json").write_text(json.dumps(record,indent=2),encoding="utf8")
