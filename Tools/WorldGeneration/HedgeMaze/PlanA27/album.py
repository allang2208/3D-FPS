from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA27")
src=base/"PlanA27"

root=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-PlanA27")
groups=[]
order="52_Profile 39_Bench 59_Corner 55_Slope 56_Garden 06_Court 37_StoneCurb 44_BenchFoot 57_Arrival 47_Joint 38_UrnFoot 48_BothFeet 10_ThreePaths 26_Bench 29_Nursery 35_West 41_Hedge 46_BedLip 49_Font 50_EastSoil 53_Gutter 54_Sill 58_Door 11_SplitInlay".split()
for tag in ("Warm","Day"):
    def frames(p):
        d=json.loads((root/p/"cameras.json").read_text(encoding="utf8"))
        return {f['id']:dict(f,seed=d['seed'],day=d['day']) for f in d["frames"]}
    previous=frames("Before"+tag)
    new=frames("Final"+tag)
    group=[]
    for k in order:
        if any(new[k][n]!=previous[k][n] for n in ["eye","target","seed","day","torch","fov"]):raise ValueError(k)
        group.append(dict(id=k,path="Final"+tag+"/"+k+".png",old="Before"+tag+"/"+k+".png"))
    groups.append(group)
    print(tag,len(group),"pairs")
(root/"index.html").write_text((here/"review.html").read_text(encoding="utf8").replace("__SETS__",json.dumps(groups)),encoding="utf8")
