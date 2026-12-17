from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA30")
src=base/"PlanA30"
import sys
sys.path.insert(0,str(here.parent/"PlanA29"))
from leaf_math import reference,summary,smooth,mix,L,np
def grade(data,rain,daylight):
    out=[]
    for c,r in data:
        y=np.maximum(.0001,L(c))
        hue=mix(y,c,.818+.037*daylight)*[1.016,.987+.009*daylight,.983]
        t=y*(1.+.27*rain)
        aim=.0305+.096*smooth(.016,.078,t)+.21*y
        aim=aim-daylight*(1.-.35*rain)*(.124+.126*smooth(.064,.155,aim))*np.maximum(0.,aim-.0305)
        center=.739-.18*rain
        out.append((hue*(aim/np.maximum(.0001,L(hue))),np.clip(center+1.72*(r-center),.385,.905)))
    return out
result={}
for label,wet in (("dry",0.),("wet",1.)):
    old=reference(wet)
    result[label]=dict(V29=summary(grade(old,wet,0.)),V30day=summary(grade(old,wet,1.)))
    print(label,result[label]["V29"]["together"],result[label]["V30day"]["together"])
result['sampling']="Area-weighted V28 LOD0, 16 kits. CPU material response estimate, source mip 0 and nominal view, no scene lighting or tonemapper. Rec709, 2.2 transfer."
(batch/"leaf_levels.json").write_text(json.dumps(result,indent=2))
