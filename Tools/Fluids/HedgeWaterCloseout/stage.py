from paths import *

src.mkdir(exist_ok=True,parents=True)
batch.mkdir(exist_ok=True,parents=True)
if stage.exists():raise RuntimeError("Use a fresh private host")
stage.mkdir(parents=True)
for rel in ("Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp","Source/FPSGAME/WorldGeneration/RiverPilotFXSubsystem.cpp","Source/FPSGAME/WorldGeneration/RiverPilotFXSubsystem.h","Source/FPSGAME/WorldGeneration/RiverNativeOptics.cpp","Source/FPSGAME/WeatherSurfaceComponent.cpp","Source/FPSGAME/WeatherSurfaceComponent.h","Source/FPSGAME/FPSWeatherManager.cpp","Source/FPSGAME/FPSUDSWeatherAudio.cpp","Source/FPSGAME/FPSUDSWeatherExposure.cpp","Source/FPSGAME/Water/ClearwaterRain.cpp","Source/FPSGAME/Water/ClearwaterContactPatch.cpp","Source/FPSGAME/Water/GardenWeather.cpp","Source/FPSGAME/Water/GardenWeather.h","Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.h","Source/FPSGAME/Dungeons/HedgeMazeProgressionSubsystem.cpp","Source/FPSGAME/Water/ClearwaterReview.cpp","Content/ColdSteelData/hedgemaze_catalog.json","Config/DefaultGame.ini"):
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
exec((here/'isolate.py').read_text(encoding='utf8'))
# Keep editor-only indexing out of the non-interactive import host.
config=stage/'FPSGAME.uproject'
data=json.loads(config.read_text(encoding='utf-8-sig'))
for key in ('AllToolsets','SemanticSearchToolset','SemanticSearch'):
    data['Plugins']=[p for p in data['Plugins'] if p.get('Name')!=key]+[dict(Name=key,Enabled=False)]
config.write_text(json.dumps(data,indent=2),encoding='utf8')
sc=stage/"Config/DefaultScalability.ini"
if sc.is_file():
    import re
    sc.write_bytes(re.sub(rb'(?m)^r\.HairStrands\.[^\n]*\n?',b'',sc.read_bytes()))
shutil.copytree(project/"Shaders",stage/"Shaders")
junction(stage/"Plugins",project/"Plugins")
def mount(rel):
    dst=stage/rel
    dst.mkdir(exist_ok=True,parents=True)
    for f in (project/rel).iterdir():
        name=rel+"/"+f.name
        if f.is_dir():
            if name in ("Content/Dungeons/HedgeMaze","Content/Fluids/GardenWeather","Content/Fluids/ClearwaterV2","Content/Fluids/ClearwaterV2Rain"):
                shutil.copytree(f,dst/f.name)
            elif name in ("Content/ColdSteelData","Content/Fluids","Content/Dungeons"):
                mount(name)
            else:junction(dst/f.name,f)
        elif f.is_file() and (rel=="Content/ColdSteelData" or name=="Content/GameMaps/Design/L_HedgeMaze_Subject.umap" or f.suffix.lower() not in (".uasset",".umap")):
            shutil.copy2(f,dst/f.name)
mount("Content")
(stage/"Content/Fluids/GardenWeather").mkdir(exist_ok=True)
for part in ("CachedAssetRegistry","CachedAssetRegistryDiscovery.bin"):
    cache=project/"Intermediate"/part
    dest=stage/"Intermediate"/part
    dest.parent.mkdir(exist_ok=True)
    if cache.is_dir():shutil.copytree(cache,dest)
    elif cache.is_file():shutil.copy2(cache,dest)
hashes={}
for d in ('Dungeons/HedgeMaze','Fluids/GardenWeather','Fluids/ClearwaterV2','Fluids/ClearwaterV2Rain'):
    for f in (stage/'Content'/d).rglob('*.uasset'):
        hashes[str(f.relative_to(stage)).replace(chr(92),'/')]=hashlib.sha256(f.read_bytes()).hexdigest()
record('original',hashes)
print("Isolated asset snapshot",stage,len(hashes))
