"""Prepare the R17 private host and publish its one cosmetic mesh over R16."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
from uuid import uuid4


HERE = Path(__file__).resolve().parent
AKM, PROJECT = HERE.parents[1], HERE.parents[3]
PRODUCTION = Path("F:/FPSGAMEData/ArtProduction")
ART = PRODUCTION / "SourceAssets/Weapons/AKMIronSturgeon/R17_ReferenceFinishInline"
BATCH = PRODUCTION / "AKMIronSturgeon/R17_Game12_ForeEnd"
FBX, READY = "AKM_RedRidge_R17_Exterior.fbx", "R17_SurfaceReady.json"
PRIOR = AKM / "IronSturgeonR16/UEImport/import_receipt.json"
COMMON = AKM / "IronSturgeonR9/UEImport/publish.py"
OPS = runpy.run_path(str(COMMON))
digest, copy, write = (OPS[k] for k in ("digest", "atomic_copy", "write_json"))
MESH = OPS["MESH_PACKAGE"]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def prepare(batch):
    live, hosted = PROJECT / "Content", batch / "Host/Content"
    prior = read(PRIOR)
    dependencies = {row["path"]: row["after"] for row in prior["published_packages"]}
    previous = dependencies.pop(MESH.as_posix())
    dependencies.update(prior["published_r14_finish_sha256"])
    baseline = {"mesh": previous, "finish": dependencies}
    before = batch / "before.json"
    if not before.is_file():
        if digest(live / MESH) != previous:
            raise RuntimeError("The exterior changed since R16; preserving the production version")
        copy(live / MESH, batch / "Before" / MESH)
        copy(PRIOR, batch / "Before/R16_receipt.json")
        write(before, baseline)
    if read(before) != baseline or digest(batch / "Before" / MESH) != previous:
        raise RuntimeError("The R16 rollback copy and receipt do not agree")
    for relative, expected in dependencies.items():
        src, dest = live / relative, hosted / relative
        if digest(src) != expected:
            raise RuntimeError("Published finish differs from R16: " + relative)
        if not dest.is_file() or digest(dest) != expected:
            copy(src, dest)
    copy(COMMON, batch / "publish_mesh.py")
    host = batch / "Host"
    (host / "Config").mkdir(parents=True, exist_ok=True)
    descriptor = host / "RedRidgeForeEnd.uproject"
    write(descriptor, {"FileVersion": 3, "EngineAssociation": "5.8", "Plugins": [
        {"Name": name, "Enabled": True} for name in ("PythonScriptPlugin", "EditorScriptingUtilities")]})
    (host / "Config/DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\nr.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n", encoding="utf8")
    return descriptor


def sources(art):
    return {name: digest(art / name) for name in (READY, FBX)}


def stage(batch, art, blender, editor):
    descriptor = prepare(batch)
    inputs = sources(art)
    converter = AKM / "IronSturgeonR6/UEImport/prepare_root_mesh.py"
    with (batch / "geometry.log").open("w", encoding="utf8") as log:
        subprocess.run([blender, "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
                        "--python", str(converter), "--", str(art / FBX), str(batch), "--smoothing-groups"],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    cache = (PROJECT.parent / "DerivedDataCache").resolve().as_posix()
    ticket = uuid4().hex
    env = dict(os.environ, RED_RIDGE_BATCH=str(batch), RED_RIDGE_ART=str(art),
               RED_RIDGE_STAGE_ID=ticket, UE_SKIP_UBT_SDK_SETUP="1")
    with (batch / "import-console.log").open("w", encoding="utf8") as log:
        subprocess.run([editor, str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript",
                        "-script=" + str(HERE / "exterior.py"), "-unattended", "-nullrhi", "-nosound",
                        "-nop4", "-nosplash", "-NoZenAutoLaunch", "-NoAssetRegistryCacheWrite",
                        "-AssetGatherAll=false", "-LocalDataCachePath=" + cache, "-ZenDataPath=" + cache + "/Zen",
                        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=" + cache + "/VT",
                        "-abslog=" + str(batch / "import.log")], env=env,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    record = read(batch / "import_result.json")
    if record["stage_id"] != ticket or sources(art) != inputs:
        raise RuntimeError("The import receipt differs from the current source revision")
    record["source_sha256"] = inputs
    record["isolated_package_sha256"] = {MESH.as_posix(): digest(batch / "Host/Content" / MESH)}
    write(batch / "staged_import.json", record)


def publish(batch, ue=None):
    staged = read(batch / "staged_import.json")
    before = read(batch / "before.json")
    if sources(Path(staged["source_art"])) != staged["source_sha256"]:
        raise RuntimeError("The R17 source changed during staging")
    if digest(batch / "Host/Content" / MESH) != staged["isolated_package_sha256"][MESH.as_posix()]:
        raise RuntimeError("The staged mesh differs from the import receipt")
    if digest(batch / "Before" / MESH) != before["mesh"]:
        raise RuntimeError("The R16 rollback mesh differs from its recorded version")
    for relative, expected in before["finish"].items():
        if digest(PROJECT / "Content" / relative) != expected:
            raise RuntimeError("A reused production finish changed: " + relative)
    if ue and ue.EditorLevelLibrary.get_pie_worlds(False):
        raise RuntimeError("Production PIE is active; the staged mesh has been preserved")
    runpy.run_path(str(batch / "publish_mesh.py"))["publish"](PROJECT, batch, ue)
    copy(batch / "published.json", HERE / "import_receipt.json")


def install(batch):
    probe = ('if (Get-CimInstance Win32_Process -Filter "Name=\'UnrealEditor.exe\'" -ErrorAction Stop | '
             "Where-Object { $_.CommandLine -match 'FPSGAME\\.uproject' }) { exit 3 }")
    state = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", probe]).returncode
    if state == 0:
        publish(batch)
        return
    if state != 3:
        raise RuntimeError("Cannot identify the production editor")
    ticket = uuid4().hex
    script, done = (batch / ("install-" + ticket + ext) for ext in (".py", ".json"))
    script.write_text(
        "from pathlib import Path\nimport runpy, traceback, unreal\n"
        f"batch = Path({str(batch)!r})\ntry:\n"
        f"    runpy.run_path({str(Path(__file__).resolve())!r})['publish'](batch, unreal)\n"
        f"    Path({str(done)!r}).write_text('true', encoding='utf8')\n"
        "except Exception:\n    (batch / 'publish_error.log').write_text(traceback.format_exc(), encoding='utf8')\n    raise\n",
        encoding="utf8")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(PROJECT / "Tools/AssetPipeline/mcp_call_codex.ps1"), "-PythonScript", str(script),
                    "-QueueWaitSeconds", "300", "-OutputFile", str(batch / ("bridge-" + ticket + ".log")),
                    "-MaxOutputChars", "1500"], check=True)
    if not done.is_file():
        raise RuntimeError("The editor did not publish; see " + str(batch / "publish_error.log"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=("prepare", "stage", "publish"))
    cli.add_argument("--batch", type=Path, default=BATCH)
    cli.add_argument("--art", type=Path, default=ART)
    cli.add_argument("--blender", default="E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
    cli.add_argument("--editor", default="E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
    args = cli.parse_args()
    if args.action == "prepare":
        prepare(args.batch.resolve())
    elif args.action == "stage":
        stage(args.batch.resolve(), args.art.resolve(), args.blender, args.editor)
    else:
        install(args.batch.resolve())
