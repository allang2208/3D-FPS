from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA29")
src=base/"PlanA29"
from leaf_math import *
def grade(data,rain):
    out=[]
    for c,r in data:
        y=np.maximum(.0001,L(c))
        hue=mix(y,c,.818)*[1.016,.987,.983]
        t=y*(1.+.27*rain)
        aim=.0305+.096*smooth(.016,.078,t)+.21*y
        center=.739-.18*rain
        out.append((hue*(aim/np.maximum(.0001,L(hue))),np.clip(center+1.72*(r-center),.385,.905)))
    return out
result={}
for label,wet in (("dry",0.),("wet",1.)):
    old=reference(wet)
    result[label]=dict(V28=summary(old),V29=summary(grade(old,wet)))
    print(label,result[label]["V29"])
result['sampling']="Area-weighted V28 LOD0, 16 kits. CPU material response estimate, source mip 0 and nominal view, no scene lighting or tonemapper. Rec709, 2.2 transfer."
(batch/"leaf_levels.json").write_text(json.dumps(result,indent=2))
