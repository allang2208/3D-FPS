from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35")
src=base/"PlanA35"

import sys,re
info={}
original=project/"Work/HedgeMazeCamp/A35Stage"
catalog="Content/ColdSteelData/hedgemaze_catalog.json"
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
import subprocess
def junction(target,original):
    if target.exists():raise RuntimeError(str(target))
    subprocess.run(['cmd.exe','/d','/c','mklink','/J',str(target),str(original.resolve())],check=True,stdout=subprocess.DEVNULL)

for version in ("Current","Previous"):
    stage=project/("Work/HedgeMazeCamp/A35Review"+version)
    if stage.exists():raise RuntimeError("Existing review copy "+str(stage))
    stage.mkdir(parents=True)
    binaries=original if version=="Previous" else project
    for rel in ("FPSGAME.uproject","Binaries/Win64/UnrealEditor.modules","Binaries/Win64/UnrealEditor-FPSGAME.dll","Binaries/Win64/UnrealEditor-ResidentHairStencil.dll"):
        (stage/rel).parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(binaries/rel,stage/rel)
        if sha(binaries/rel)!=sha(stage/rel):raise RuntimeError("Concurrent rebuild")
    shutil.copytree(project/"Config",stage/"Config")
    shutil.copytree(project/"Shaders",stage/"Shaders")
    junction(stage/"Plugins",project/"Plugins")
    def mount(rel):
        dst=stage/rel
        dst.mkdir(exist_ok=True,parents=True)
        for f in (project/rel).iterdir():
            name=rel+"/"+f.name
            if f.is_dir():
                if name in ("Content/ColdSteelData","Content/GameMaps","Content/GameMaps/Design","Content/Dungeons","Content/Dungeons/HedgeMaze"):
                    mount(name)
                elif name!="Content/Dungeons/HedgeMaze/PlanA35":junction(dst/f.name,f)
            elif f.is_file() and (rel=="Content/ColdSteelData" or name=="Content/GameMaps/Design/L_HedgeMaze_Subject.umap" or f.suffix.lower() not in (".uasset",".umap")):
                shutil.copy2(f,dst/f.name)
    mount("Content")
    (stage/"Content/Dungeons/HedgeMaze/PlanA35").mkdir(exist_ok=True)
    for part in ("CachedAssetRegistry","CachedAssetRegistryDiscovery.bin"):
        cache=project/"Intermediate"/part
        dest=stage/"Intermediate"/part
        dest.parent.mkdir(exist_ok=True)
        if cache.is_dir():shutil.copytree(cache,dest)
        elif cache.is_file():shutil.copy2(cache,dest)

    if version=="Previous":shutil.copy2(batch/"Before"/catalog,stage/catalog)
    else:
        for rel,h in json.loads((batch/"published.json").read_text()).items():
            if rel.startswith('Content/Dungeons/HedgeMaze/PlanA35/'):
                (stage/rel).parent.mkdir(exist_ok=True,parents=True)
                shutil.copy2(project/rel,stage/rel)
                if sha(stage/rel)!=h:raise RuntimeError("Current package differs: "+rel)
    module=stage/"Binaries/Win64/UnrealEditor-FPSGAME.dll"
    data=json.loads((stage/catalog).read_text(encoding='utf-8-sig'))
    info[version]=dict(host=str(stage),catalog=data["version"],module_hash=sha(module),dll_time=module.stat().st_mtime,
         catalog_hash=sha(stage/catalog),models={k:v for k,v in data["meshes"].items() if k in ("ossuary_pavilion","ossuary_crypt_brazier","ossuary_candelabra")})
    print(version,info[version]['catalog'],info[version]['module_hash'])
compiler=Path(os.environ["LOCALAPPDATA"])/'UnrealBuildTool'
for logfile in sorted(compiler.glob('Log*.txt'),key=lambda p:-p.stat().st_mtime):
    if logfile.stat().st_mtime < (project/'Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp').stat().st_mtime:continue
    lines=logfile.read_text(encoding='utf-8',errors='replace').splitlines()
    rec=[line for line in lines if re.search(r'\[\d+/\d+\] (Compile.*HedgeMazeDungeonGenerator.cpp|Link.*UnrealEditor-FPSGAME.dll)$|^Result: Succeeded|^Total execution time:',line)]
    if len(rec)>=3 and any('HedgeMazeDungeonGenerator.cpp' in line for line in rec) and 'Result: Succeeded' in rec:
        info["compile"]={"source":str(logfile),"time":logfile.stat().st_mtime,"lines":rec}
        break
(batch/'review_inputs.json').write_text(json.dumps(info,indent=2))
