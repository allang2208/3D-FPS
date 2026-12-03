"""Stage a single R15 mesh, preserving the previous release for rollback."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
from uuid import uuid4


HERE = Path(__file__).resolve().parent
AKM = HERE.parents[1]
PROJECT = HERE.parents[3]
R14_RECEIPT = AKM / "IronSturgeonR14/UEImport/import_receipt.json"
PUBLISHER = AKM / "IronSturgeonR9/UEImport/publish.py"


def stage(batch, art, blender, editor):
    marker = art / "R15_SurfaceReady.json"
    model = json.loads(marker.read_text(encoding="utf8"))
    batch.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PUBLISHER, batch / "publish_mesh.py")
    ops = runpy.run_path(str(batch / "publish_mesh.py"))
    mesh_path = ops["MESH_PACKAGE"]
    live = PROJECT / "Content"
    host = batch / "Host"
    original = json.loads(R14_RECEIPT.read_text(encoding="utf8"))
    files = {r["path"]: r["after"] for r in original["published_packages"]}
    mesh_hash = files.pop(mesh_path.as_posix())
    if not (batch / "before.json").is_file():
        if ops["digest"](live / mesh_path) != mesh_hash:
            raise RuntimeError("FPSGAME exterior differs from the R14 release")
        ops["atomic_copy"](live / mesh_path, batch / "Before" / mesh_path)
        shutil.copy2(R14_RECEIPT, batch / "Before/R14_receipt.json")
        ops["write_json"](batch / "before.json", {"mesh": mesh_hash, "finish": files})
    for path in files:
        ops["atomic_copy"](live / path, host / "Content" / path)
    config = host / "Config"
    config.mkdir(parents=True, exist_ok=True)
    descriptor = host / "RedRidgeInlineMounts.uproject"
    ops["write_json"](descriptor, {"FileVersion": 3, "EngineAssociation": "5.8",
        "Plugins": [{"Name": p, "Enabled": True} for p in ("PythonScriptPlugin", "EditorScriptingUtilities")]})
    (config / "DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\n"
        "r.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n",
        encoding="utf8")
    with (batch / "geometry.log").open("w", encoding="utf8") as log:
        subprocess.run([blender, "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
                        "--python", str(AKM / "IronSturgeonR6/UEImport/prepare_root_mesh.py"), "--",
                        str(art / model["fbx"]), str(batch), "--smoothing-groups"],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    cache = (PROJECT.parent / "DerivedDataCache").resolve().as_posix()
    env = dict(os.environ, RED_RIDGE_BATCH=str(batch), RED_RIDGE_READY=str(marker), UE_SKIP_UBT_SDK_SETUP="1")
    with (batch / "console.log").open("w", encoding="utf8") as log:
        subprocess.run([editor, str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript",
                        "-script="+str(HERE / "import_mesh.py"), "-nullrhi", "-unattended", "-nop4",
                        "-nosplash", "-nosound", "-NoAssetRegistryCacheWrite", "-AssetGatherAll=false",
                        "-LocalDataCachePath="+cache, "-ZenDataPath="+cache+"/Zen",
                        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path="+cache+"/VT",
                        "-abslog="+str(batch / "import.log")], stdout=log, stderr=subprocess.STDOUT,
                       env=env, check=True)


def publish(batch, ue=None):
    runpy.run_path(str(batch / "publish_mesh.py"))["publish"](PROJECT, batch, ue)
    shutil.copy2(batch / "published.json", HERE / "import_receipt.json")


def install(batch):
    monitor = ('if (Get-CimInstance Win32_Process -Filter "Name=\'UnrealEditor.exe\'" -ErrorAction Stop | '
               "Where-Object { $_.CommandLine -match 'FPSGAME\\.uproject' }) { exit 3 }")
    process = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", monitor])
    if process.returncode == 0:
        publish(batch)
        return
    if process.returncode != 3:
        raise RuntimeError("Unable to identify the production editor")
    script = batch / "install.py"
    script.write_text("import runpy, traceback, unreal\nfrom pathlib import Path\n"
                      f"batch = Path({str(batch)!r})\ntry:\n"
                      f"    runpy.run_path({str(Path(__file__).resolve())!r})['publish'](batch, unreal)\n"
                      "except Exception:\n"
                      "    (batch/'publish_error.log').write_text(traceback.format_exc(),encoding='utf8')\n"
                      "    raise\n", encoding="utf8")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(PROJECT / "Tools/AssetPipeline/mcp_call_codex.ps1"),
                    "-PythonScript", str(script), "-QueueWaitSeconds", "300", "-OutputFile",
                    str(batch / ("bridge-" + uuid4().hex + ".log")), "-MaxOutputChars", "1500"], check=True)
    if not (batch / "published.json").is_file():
        raise RuntimeError("The production editor did not publish the staged mesh")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=["stage", "publish"])
    cli.add_argument("batch", type=Path)
    cli.add_argument("--art", type=Path)
    cli.add_argument("--blender")
    cli.add_argument("--editor")
    args = cli.parse_args()
    if args.action == "stage":
        stage(args.batch.resolve(), args.art.resolve(), args.blender, args.editor)
    else:
        install(args.batch.resolve())
