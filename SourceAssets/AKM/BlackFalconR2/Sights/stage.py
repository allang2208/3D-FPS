"""Isolate the source asset family, author a new package, and read its saved LOD."""
import os
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
CONTENT=(PROJECT/"Content").resolve()
OUT=CONTENT.parent/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R2/Sights"
HOST=OUT/"Host"
ENGINE=Path("E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")


def dependency_files(start):
    pending=[start];done=set()
    while pending:
        name=pending.pop()
        if name in done:continue
        done.add(name)
        package=CONTENT/(name[6:]+".uasset")
        if not package.exists():continue
        yield package
        names=set(re.findall(rb"/Game/[A-Za-z0-9_/-]+",package.read_bytes()))
        pending.extend(k.decode() for k in names if k.decode() not in done)


def launch(phase):
    author=json.loads((OUT/"author.json").read_text())
    HOST.mkdir(exist_ok=True)
    sources=list(dependency_files(author["asset"].split(".",1)[0]))
    sources.extend(dependency_files("/Game/Weapons/PSO1Russian20260923/AKM/SM_PSO1_AKM"))
    for package in set(sources):
        for src in [package,*[package.with_suffix(e) for e in (".uexp",".ubulk",".uptnl") if package.with_suffix(e).exists()]]:
            dst=HOST/"Content"/src.relative_to(CONTENT)
            dst.parent.mkdir(parents=True,exist_ok=True)
            if not dst.exists():os.link(src,dst)
    descriptor=HOST/"IronArt.uproject"
    descriptor.write_text(json.dumps({"FileVersion":3,"Plugins":[{"Name":p,"Enabled":True} for p in
             ("PythonScriptPlugin","EditorScriptingUtilities","GeometryScripting","SkeletalMeshModelingTools")]}),encoding="utf8")
    args=[ENGINE,descriptor,"/Engine/Maps/Entry","-run=pythonscript","-script="+str(HERE/"author.py"),
          "-unattended","-nullrhi","-nosound","-nosplash","-nop4","-NoAssetRegistryCacheWrite","-AssetGatherAll=false",
          "-NoZenAutoLaunch","-Multiprocess","-abslog="+str(OUT/(phase+".log"))]
    with (OUT/(phase+"-console.log")).open("wb") as f:
        code=subprocess.run(args,env={**os.environ,"BF_IRON_WORK":str(OUT),"BF_IRON_PHASE":phase,"UE_SKIP_UBT_SDK_SETUP":"1"},
                            stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW).returncode
    receipt=OUT/("saved.json" if phase=="save" else "readback.json")
    if code or not receipt.exists():raise RuntimeError(f"{phase} failed ({code}), see {OUT/(phase+'.log')}")
    print(receipt,flush=True)


if __name__=="__main__":launch(sys.argv[1])
