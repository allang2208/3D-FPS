from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA30")
src=base/"PlanA30"

stage=project/"Work/HedgeMazeCamp/A30Stage"
src.mkdir(exist_ok=True,parents=True)
if stage.exists():raise RuntimeError("Use a fresh private host")
stage.mkdir(parents=True)
for rel in ("Content/ColdSteelData/hedgemaze_catalog.json","Content/GameMaps/Design/L_HedgeMaze_Subject.umap","Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp","Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.h","Content/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf.uasset","Content/Dungeons/HedgeMaze/PlanA29/Materials/M_HM_A29_Undergrowth.uasset","Content/Dungeons/HedgeMaze/PlanA24/Materials/M_HM_A24_Nursery.uasset"):
    p=batch/"Before"/rel
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():shutil.copy2(project/rel,p)
import subprocess
def junction(target,original):
    if target.exists():raise RuntimeError(str(target))
    subprocess.run(['cmd.exe','/d','/c','mklink','/J',str(target),str(original.resolve())],check=True,stdout=subprocess.DEVNULL)
for rel in ("FPSGAME.uproject","Binaries/Win64/UnrealEditor.modules","Binaries/Win64/UnrealEditor-FPSGAME.dll","Binaries/Win64/UnrealEditor-ResidentHairStencil.dll"):
    (stage/rel).parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(project/rel,stage/rel)
shutil.copytree(project/"Config",stage/"Config")
shutil.copytree(project/"Shaders",stage/"Shaders")
junction(stage/"Plugins",project/"Plugins")
def mount(rel):
    dst=stage/rel
    dst.mkdir(exist_ok=True,parents=True)
    for f in (project/rel).iterdir():
        name=rel+"/"+f.name
        if f.is_dir():
            if name in ("Content/ColdSteelData","Content/GameMaps","Content/GameMaps/Design","Content/Dungeons","Content/Dungeons/HedgeMaze","Content/Dungeons/HedgeMaze/PlanA28","Content/Dungeons/HedgeMaze/PlanA28/Materials","Content/Dungeons/HedgeMaze/PlanA29","Content/Dungeons/HedgeMaze/PlanA29/Materials","Content/Dungeons/HedgeMaze/PlanA24","Content/Dungeons/HedgeMaze/PlanA24/Materials"):
                mount(name)
            elif name!="Content/Dungeons/HedgeMaze/PlanA30":junction(dst/f.name,f)
        elif f.is_file() and (rel in ("Content/ColdSteelData","Content/Dungeons/HedgeMaze/PlanA28/Materials","Content/Dungeons/HedgeMaze/PlanA29/Materials","Content/Dungeons/HedgeMaze/PlanA24/Materials") or name=="Content/GameMaps/Design/L_HedgeMaze_Subject.umap" or f.suffix.lower() not in (".uasset",".umap")):
            shutil.copy2(f,dst/f.name)
mount("Content")
(stage/"Content/Dungeons/HedgeMaze/PlanA30").mkdir(exist_ok=True)
for part in ("CachedAssetRegistry","CachedAssetRegistryDiscovery.bin"):
    cache=project/"Intermediate"/part
    dest=stage/"Intermediate"/part
    dest.parent.mkdir(exist_ok=True)
    if cache.is_dir():shutil.copytree(cache,dest)
    elif cache.is_file():shutil.copy2(cache,dest)
print("Private V29 host",stage)
