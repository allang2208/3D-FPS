"""Run the scoped readback/import and publish just the new static mesh package."""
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
DATA=CONTENT.parent
OUT=DATA/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R2/Body"
HOST=DATA/"ArtProduction/AKMBlackFalcon/R2_BodyHost"
REL=Path("Weapons/AKMBlackFalcon/R2/SM_AKM_BlackFalcon_Exterior.uasset")

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def link(rel):
    dst=HOST/"Content"/rel
    dst.parent.mkdir(exist_ok=True,parents=True)
    if not dst.exists():subprocess.run(["cmd","/d","/c","mklink","/J",str(dst),str(CONTENT/rel)],check=True)

def run(phase):
    OUT.mkdir(exist_ok=True,parents=True)
    HOST.mkdir(exist_ok=True,parents=True)
    for p in ("Weapons/AKMBlackFalcon/R1","Weapons/TacticalTelescopicStock20260914","Weapons/StableAntiSlipRearGrip",
              "Weapons/AKMIntegration","Weapons/RearGripSurface20261007"):
        link(Path(p))
    project=HOST/"ExteriorReadback.uproject"
    project.write_text(json.dumps({"FileVersion":3,"Plugins":[{"Name":n,"Enabled":True} for n in (
        "PythonScriptPlugin","GeometryScripting","EditorScriptingUtilities")]}),encoding="utf8")
    editor="E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
    args=[editor,str(project),"/Engine/Maps/Entry","-run=pythonscript",f"-script={HERE/'ue_body.py'}",
          "-nullrhi","-unattended","-nop4","-nosound","-nosplash","-Multiprocess","-NoZenAutoLaunch","-AssetGatherAll=false",
          "-NoAssetRegistryCacheWrite",f"-abslog={OUT/(phase+'.log')}"]
    with (OUT/(phase+"-console.log")).open("wb") as log:
        subprocess.run(args,env={**os.environ,"BF_BODY_PHASE":phase,"UE_SKIP_UBT_SDK_SETUP":"1"},stdout=log,stderr=subprocess.STDOUT,check=True)

def publish():
    src=HOST/"Content"/REL
    dest=CONTENT/REL
    if not (OUT/"R2_UE_readback.json").exists():raise RuntimeError("R2 fresh UE readback missing")
    dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.exists() and digest(dest)!=digest(src):raise RuntimeError("Another R2 exterior is already present")
    if not dest.exists():
        tmp=dest.with_suffix("."+uuid.uuid4().hex+".tmp")
        shutil.copy2(src,tmp);tmp.rename(dest)
    receipt={"asset":"/Game/Weapons/AKMBlackFalcon/R2/SM_AKM_BlackFalcon_Exterior.SM_AKM_BlackFalcon_Exterior",
             "package":str(dest),"sha256":digest(dest),"geometry_source":str(OUT/"SM_AKM_BlackFalcon_Exterior.fbx"),
             "master":str(OUT/"AKM_BlackFalcon_R2_Master.blend"),"pbr_glb":str(OUT/"SM_AKM_BlackFalcon_Exterior.glb"),
             "previous_package":str(CONTENT/"Weapons/AKMBlackFalcon/R1/SM_AKM_BlackFalcon_Exterior.uasset"),
             "checks":str(OUT/"seam_studies.json"),"readback":str(OUT/"R2_UE_readback.json"),
             "material_review":str(DATA/"ArtReviews/AKMBlackFalcon/R2-FactoryFit/Body/BlackFalcon-body-R1-R2.jpg"),
             "native_reference_source":str(DATA/"ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R19_RailFit/NativeSightCheck/native_lod.json")}
    (OUT/"published.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")

if __name__=="__main__":
    if sys.argv[1]=="publish":publish()
    else:run(sys.argv[1])
