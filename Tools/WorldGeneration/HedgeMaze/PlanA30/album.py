from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA30")
src=base/"PlanA30"


root=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA30")
previous=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA29")
groups=[]
def read(folder):
    meta=json.loads((folder/"cameras.json").read_text())
    return {f["id"]:dict(f,day=meta["day"],seed=meta["seed"]) for f in meta["frames"]}
for name,prev,lead in [('Evening','Evening',["62_Close","36_NearBed","60_Torch","56_Garden"]),('Noon','Final',["37_StoneCurb","54_Sill","39_Bench","60_Torch","38_UrnFoot","29_Nursery"])]:
    before=read(previous/prev)
    after=read(root/name)
    group=[]
    backup=root/("Before"+name)
    backup.mkdir(exist_ok=True)
    keys=lead+[k for k in after if k not in lead]
    for k in keys:
        if any(after[k][q]!=before[k][q] for q in ("seed","day","eye","target","fov","torch")):raise ValueError(k)
        file=k+".png"
        shutil.copy2(previous/prev/file,backup/file)
        group.append(dict(id=k,path=name+"/"+file,old=backup.name+"/"+file))
    groups.append(group)
    print(name,len(group),"matched pairs")
(root/"index.html").write_text((here/"review.html").read_text(encoding="utf8").replace("__SETS__",json.dumps(groups)),encoding="utf8")
