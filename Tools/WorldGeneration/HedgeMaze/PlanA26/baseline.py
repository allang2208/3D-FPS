from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA26")
src=base/"PlanA26"

src.mkdir(exist_ok=True,parents=True)
for rel in ("Source/FPSGAME/Dungeons/HedgeMazeLeafLitter.cpp","Content/Dungeons/HedgeMaze/PlanA25/Meshes/SM_HM_A25_Entry.uasset","Content/ColdSteelData/hedgemaze_catalog.json","Content/GameMaps/Design/L_HedgeMaze_Subject.umap"):
    p=batch/"Before"/rel
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():shutil.copy2(project/rel,p)
print("Before",batch)
