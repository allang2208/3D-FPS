from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA29")
src=base/"PlanA29"

root=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA29")
def info(folder):
    meta=json.loads((root/folder/"cameras.json").read_text())
    return {f["id"]:dict(f,day=meta["day"],seed=meta["seed"]) for f in meta["frames"]}
before=info("Before")
sets=[]
for name in ('Evening','Final'):
    group=[]
    for key,now in info(name).items():
        row=dict(path=name+"/"+key+".png",id=key)
        if name=="Final":
            old=before[key]
            if any(old[k]!=now[k] for k in ("eye","fov","target","seed","day","torch")):raise ValueError(key)
            row["old"]="Before/"+key+".png"
        group.append(row)
    sets.append(group)
    print(name,len(group),"cameras")
(root/"index.html").write_text((here/"review.html").read_text(encoding='utf8').replace('__SETS__',json.dumps(sets)),encoding='utf8')
