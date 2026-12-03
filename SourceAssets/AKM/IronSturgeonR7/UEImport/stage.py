"""Create the isolated UE 5.8 host and import the R7 source artwork."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from publish import record_initial


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]


def prepare(batch):
    host=batch/"Host"
    (host/"Config").mkdir(parents=True,exist_ok=True)
    (host/"Content").mkdir(exist_ok=True)
    descriptor=host/"RedRidgeReference.uproject"
    descriptor.write_text(json.dumps({
        "FileVersion":3, "EngineAssociation":"5.8",
        "Plugins":[{"Name":name,"Enabled":True} for name in ("PythonScriptPlugin","EditorScriptingUtilities")]}),
        encoding="utf8")
    (host/"Config/DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\nr.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n", encoding="utf8")
    record_initial(PROJECT,batch)
    return descriptor


def stage(batch,art,blender,editor):
    descriptor=prepare(batch)
    prep=PROJECT/"SourceAssets/AKM/IronSturgeonR6/UEImport/prepare_root_mesh.py"
    with (batch/"geometry.log").open("w",encoding="utf8") as sink:
        subprocess.run([blender,"-b","-t","4","--python-exit-code","1","--python",str(prep),"--",
                        str(art/"AKM_RedRidge_R7_Exterior.fbx"),str(batch)],stdout=sink,stderr=subprocess.STDOUT,check=True)
    stamp=batch/"staged_import.json"
    previous=stamp.stat().st_mtime_ns if stamp.exists() else 0
    env=dict(os.environ,RED_RIDGE_ART=str(art),RED_RIDGE_BATCH=str(batch))
    with (batch/"console.log").open("w",encoding="utf8") as sink:
        cmd=[editor,str(descriptor),"/Engine/Maps/Entry","-run=pythonscript","-script="+str(HERE/"import_reference.py"),
             "-nullrhi","-unattended","-nop4","-nosound","-nosplash","-NoAssetRegistryCacheWrite","-AssetGatherAll=false",
             "-abslog="+str(batch/"import.log")]
        result=subprocess.run(cmd,env=env,stdout=sink,stderr=subprocess.STDOUT)
    if not stamp.exists() or stamp.stat().st_mtime_ns==previous:
        raise RuntimeError(f"UE import did not finish, exit {result.returncode}; see {batch/'import.log'}")
    print("RED_RIDGE_REFERENCE_R7_STAGED",batch)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("batch",type=Path)
    parser.add_argument("--art",type=Path)
    parser.add_argument("--blender")
    parser.add_argument("--editor")
    args=parser.parse_args()
    if args.art:
        stage(args.batch.resolve(),args.art.resolve(),args.blender,args.editor)
    else:
        prepare(args.batch.resolve())
