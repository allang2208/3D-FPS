"""Stage and publish a new R3 package with the currently published Black Falcon finishes."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
CONTENT=(PROJECT/"Content").resolve()
ROOT=CONTENT.parent
ART=ROOT/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
BODY=ART/"R3/Body"
BATCH=ROOT/"ArtProduction/AKMBlackFalcon/R3_Release"
HOST=BATCH/"Host"
NAME="SM_AKM_BlackFalcon_Exterior"
REL=Path("Weapons/AKMBlackFalcon/R3")/(NAME+".uasset")


def read(path):return json.loads(path.read_text(encoding="utf-8-sig"))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    if not (ART/"R2/Finish/published.json").is_file():
        raise RuntimeError("The refined R2 finish has not been published")
    if not (BODY/"mesh.json").is_file() or not (BODY/(NAME+".fbx")).is_file():
        raise RuntimeError("The R3 geometry producer has not finished")
    finish=read(ART/"R2/Finish/published.json")
    r2=CONTENT/"Weapons/AKMBlackFalcon/R2"/(NAME+".uasset")
    if sha(r2)!=finish["mesh_sha256"]:
        raise RuntimeError("The R2 package and its revised finish receipt disagree")
    BATCH.mkdir(exist_ok=True,parents=True)
    for version in ("R1","R2"):
        rel=Path("Weapons/AKMBlackFalcon")/version
        dest=HOST/"Content"/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        if not dest.exists():
            subprocess.run(["cmd","/d","/c","mklink","/J",str(dest),str(CONTENT/rel)],check=True,stdout=subprocess.DEVNULL)
    project=HOST/"BlackFalconR3.uproject"
    project.write_text(json.dumps({"FileVersion":3,"Plugins":[{"Name":p,"Enabled":True} for p in
                           ("PythonScriptPlugin","EditorScriptingUtilities","GeometryScripting")]}),encoding="utf8")
    return project


def run(phase):
    project=prepare()
    editor=Path("E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
    args=[editor,project,"/Engine/Maps/Entry","-run=pythonscript",f"-script={HERE/'ue_exterior.py'}",
          "-nullrhi","-unattended","-Multiprocess","-nosound","-nosplash","-nop4","-AssetGatherAll=false",
          "-NoAssetRegistryCacheWrite","-NoZenAutoLaunch",f"-abslog={BATCH/(phase+'.log')}"]
    with (BATCH/(phase+"-console.log")).open("wb") as out:
        subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,env={**os.environ,
            "BLACK_FALCON_R3_PHASE":phase,"UE_SKIP_UBT_SDK_SETUP":"1"},check=True)


def publish():
    geom=read(BODY/"mesh.json")
    lod=read(BATCH/"render-lod.json")
    check=read(BATCH/"mesh-check.json")
    source=HOST/"Content"/REL
    dest=CONTENT/REL
    if check["source_package_sha256"]!=sha(source) or not check["passed"]:
        raise RuntimeError("The readback and the package to publish do not agree")
    dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.exists() and sha(dest)!=sha(source):
        raise RuntimeError("A different R3 package is already active; retain the stage")
    if not dest.exists():
        tmp=dest.with_suffix("."+uuid.uuid4().hex+".tmp")
        shutil.copy2(source,tmp)
        tmp.rename(dest)
    master=geom.get("master")
    if not master:
        master=next(BODY.glob("*.blend")).name
    result={"revision":"Black Falcon R3","asset":lod["asset"],"package":str(dest),"sha256":sha(dest),
        "triangles":lod["triangles"],"materials":lod["slots"],"readback":str(BATCH/"render-lod.json"),
        "reused_finish":str(ART/"R2/Finish/published.json"),
        "checks":str(BATCH/"mesh-check.json"),"master":str(BODY/master),"geometry_source":str(BODY/(NAME+".fbx")),
        "pbr_glb":str(BODY/(NAME+".glb")),"authoring":str(BODY/"mesh.json"),
        "previous_package":str(CONTENT/"Weapons/AKMBlackFalcon/R2"/(NAME+".uasset")),
        "restore":str(source),"reference":str(ART/"R3/Reference/ForeReference.png")}
    for path in (BATCH/"published.json",BODY/"published.json"):
        tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf8");tmp.replace(path)
    print(dest)


if __name__=="__main__":
    if sys.argv[1]=="publish":publish()
    else:run(sys.argv[1])
