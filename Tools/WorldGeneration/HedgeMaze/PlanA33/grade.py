from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33")
src=base/"PlanA33"
import sys
sys.path.insert(0,str(here.parent/"PlanA29"))
from leaf_math import reference,summary,smooth,mix,L,np
def grade(data,rain,daylight):
    out=[]
    for packed,(c,r) in enumerate(data):
        y=np.maximum(.0001,L(c))
        hue=mix(y,c,.687+.036*daylight-.04*packed)*[1.009,1.,.983]
        t=y*(1.+.20*rain)
        mid=.064*smooth(.009,.070,t)+.0285*t/(t+.054)
        dusk=1.+(1.-daylight)*(.058+.103*smooth(.048,.091,mid))
        aim=.0305+mid*dusk*mix(1.,.717,packed)*(1.-.105*rain)
        aim-=np.minimum(.003+.004*packed,mid*.41)*(1.-smooth(.019,.047,mid))
        center=.739-.18*rain
        out.append((hue*(aim/np.maximum(.0001,L(hue))),np.clip(center+1.60*(r-center)+.035*(1.-rain),.395,.913)))
    return out
result={}
for label,wet in (("dry",0.),("wet",1.)):
    old=reference(wet)
    result[label]=dict(dusk=summary(grade(old,wet,0.)),day=summary(grade(old,wet,1.)))
    print(label,result[label]['day']['together'])
result['sampling']="Same 263914 surface samples and 2.2 transfer as V30. Linear material output only."
(batch/"leaf_levels.json").write_text(json.dumps(result,indent=2))
