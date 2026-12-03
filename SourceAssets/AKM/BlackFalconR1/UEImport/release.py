"""Save Black Falcon in a private editor commandlet and publish the new package family."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
DATA = (PROJECT/"Content").resolve().parent
ART = DATA/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R1"
BATCH = DATA/"ArtProduction/AKMBlackFalcon/R1_Release"
HOST = BATCH/"Host"
ENGINE = Path("E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
REL = Path("Weapons/AKMBlackFalcon/R1")


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n", encoding="utf8")
    tmp.replace(path)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def run_phase(phase):
    HOST.mkdir(parents=True, exist_ok=True)
    project = HOST/"BFMaterialHost.uproject"
    write(project, {"FileVersion":3, "EngineAssociation":"5.8",
           "Plugins":[{"Name":n,"Enabled":True} for n in ("PythonScriptPlugin","EditorScriptingUtilities")]})
    env = {**os.environ,"BF_PHASE":phase,"BF_SOURCE":str(ART),"BF_RUN":str(BATCH),"UE_SKIP_UBT_SDK_SETUP":"1"}
    cache = (DATA/"Caches/DerivedDataCache").as_posix()
    args = [str(ENGINE),str(project),"/Engine/Maps/Entry","-run=pythonscript",f"-script={HERE/'save_assets.py'}",
            "-unattended","-nullrhi","-nosound","-nop4","-nosplash","-NoZenAutoLaunch","-AssetGatherAll=false",
            "-NoAssetRegistryCacheWrite",f"-LocalDataCachePath={cache}",f"-ZenDataPath={cache}/Zen",
            f"-ini:Engine:[VirtualTextureChunkDDCCache]:Path={cache}/VT",f"-abslog={BATCH/(phase+'.log')}"]
    with (BATCH/(phase+"-console.log")).open("wb") as log:
        subprocess.run(args,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,check=True)


def publish():
    surface = json.loads((BATCH/"surface_saved.json").read_text(encoding="utf8"))
    meshes = json.loads((BATCH/"meshes_saved.json").read_text(encoding="utf8"))
    if not meshes:
        raise RuntimeError("No saved exterior mesh")
    stage = HOST/"Content"/REL
    target = DATA/"Content"/REL
    files = {p.relative_to(stage).as_posix():digest(p) for p in stage.rglob("*") if p.is_file()}
    packages = [e["package"] for e in meshes]+[v["material"] for v in surface.values()]
    packages += [p for v in surface.values() for p in v["textures"].values()]+["/Game/Weapons/AKMBlackFalcon/R1/Surface/M_BF_Finish"]
    for package in packages:
        file = package.split(".",1)[0].removeprefix("/Game/Weapons/AKMBlackFalcon/R1/")+".uasset"
        if file not in files:
            raise RuntimeError("A requested asset was not saved: "+package)
    # Move an entire new directory from the same F: volume, with no partial set
    # visible to the main project's content watcher.
    if target.exists():
        if files != {p.relative_to(target).as_posix():digest(p) for p in target.rglob("*") if p.is_file()}:
            raise FileExistsError("Different package family already exists: "+str(target))
    else:
        ready = BATCH/("PublishReady-"+uuid.uuid4().hex)
        shutil.copytree(stage, ready)
        target.parent.mkdir(parents=True,exist_ok=True)
        ready.rename(target)
    write(BATCH/"published.json",{"name":"玄隼","revision":"R1","production_source":str(ART),
          "official_folder":str(target),"packages":files,"meshes":meshes,"materials":surface,
          "source_manifest":str(ART/"Models/mesh.json"),"restore":str(stage),"runtime_checked":False})


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("phase",choices=("surface","meshes","publish"))
    parser.add_argument("--scale",type=float)
    parser.add_argument("--file",type=Path,action="append")
    cmd=parser.parse_args()
    if cmd.phase=="meshes":
        if cmd.scale is None or not cmd.file: parser.error("Provide the mesh file(s) and the producer's UE import scale")
        write(BATCH/"mesh_inputs.json",[{"source":str(f.resolve()),"scale":cmd.scale} for f in cmd.file])
    if cmd.phase=="publish":publish()
    else:run_phase(cmd.phase)
