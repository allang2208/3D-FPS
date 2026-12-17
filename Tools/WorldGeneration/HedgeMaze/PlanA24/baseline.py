from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24")
src=base/"PlanA24"

src.mkdir(exist_ok=True,parents=True)
files=["Source/FPSGAME/Dungeons/"+f for f in ("HedgeMazeDungeonGenerator.cpp","HedgeMazeDungeonGenerator.h","HedgeMazeLeafLitter.cpp","HedgeMazeLeafLitter.h","HedgeMazeGardenArt.h")]
files+=["Content/GameMaps/Design/L_HedgeMaze_Subject.umap","Content/ColdSteelData/hedgemaze_catalog.json"]
files+=["Content/Dungeons/HedgeMaze/Materials/"+short+".uasset" for short in ("M_HM_V6_FlagstoneRelief","M_HM_V18_GardenBedSoil")]
for rel in files:
    p=batch/"Before"/rel
    p.parent.mkdir(exist_ok=True,parents=True)
    if not p.exists():shutil.copy2(project/rel,p)
print("Baseline",batch)
