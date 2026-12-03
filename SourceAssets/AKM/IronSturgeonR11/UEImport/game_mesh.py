"""Stage and publish the raised sight trim as one cosmetic game mesh."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
AKM_ART = HERE.parents[1]
R9 = AKM_ART / "IronSturgeonR9" / "UEImport"
R10_RECEIPT = AKM_ART / "IronSturgeonR10" / "UEImport" / "import_receipt.json"
MESH = Path("Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior.uasset")
SOURCE = "AKM_RedRidge_R11_Exterior.fbx"
READY = "R11_SurfaceReady.json"


def prepare(batch):
    config = batch / "Host" / "Config"
    config.mkdir(parents=True, exist_ok=True)
    publisher_file = batch / "publish_mesh.py"
    publisher_file.write_text((R9 / "publish.py").read_text(encoding="utf8")
                              .replace("RED_RIDGE_R9_", "RED_RIDGE_R11_"), encoding="utf8")
    previous = json.loads(R10_RECEIPT.read_text(encoding="utf8"))
    r10 = {row["path"]: row["after"] for row in previous["published_packages"]}
    publisher = runpy.run_path(str(publisher_file))
    digest, write = publisher["digest"], publisher["write_json"]
    before = batch / "before.json"
    if not before.exists():
        if digest(PROJECT / "Content" / MESH) != r10[MESH.as_posix()]:
            raise RuntimeError("The current exterior has diverged from the published R10 mesh.")
        backup = batch / "Before" / MESH
        backup.parent.mkdir(parents=True, exist_ok=True)
        publisher["atomic_copy"](PROJECT / "Content" / MESH, backup)
        shutil.copyfile(R10_RECEIPT, batch / "Before" / "import_receipt.json")
        write(before, {"mesh": r10[MESH.as_posix()],
                       "finish": {k: v for k, v in r10.items() if k != MESH.as_posix()}})
    for rel, expected_hash in json.loads(before.read_text(encoding="utf8"))["finish"].items():
        src, dst = PROJECT / "Content" / rel, batch / "Host/Content" / rel
        if digest(src) != expected_hash:
            raise RuntimeError(f"Production finish has changed since the R10 handoff: {rel}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    descriptor = batch / "Host/RedRidgeSightTrim.uproject"
    write(descriptor, {"FileVersion": 3, "EngineAssociation": "5.8",
                       "Plugins": [{"Name": p, "Enabled": True} for p in
                                   ("PythonScriptPlugin", "EditorScriptingUtilities")]})
    (config / "DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\n"
        "r.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n",
        encoding="utf8")
    return descriptor


def stage(batch, art, blender, editor):
    marker = art / READY
    if not marker.is_file():
        raise RuntimeError(f"R11 source export is still pending: {marker}")
    descriptor = prepare(batch)
    converter = AKM_ART / "IronSturgeonR6/UEImport/prepare_root_mesh.py"
    with (batch / "geometry.log").open("w", encoding="utf8") as log:
        subprocess.run([blender, "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
                        "--python", str(converter), "--", str(art / SOURCE), str(batch)],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    # The R9 one-slot importer expects R8 literals. Freeze it for this batch
    # with the production R10 material and the current trim revision.
    importer = batch / "import_mesh.py"
    template = (R9 / "import_mesh.py").read_text(encoding="utf8")
    importer.write_text(template.replace("R9_Game04", "R11_Game07_SightTrim")
                        .replace("R8", "R10").replace("R9", "R11"), encoding="utf8")
    env = dict(os.environ, RED_RIDGE_R11_BATCH=str(batch), UE_SKIP_UBT_SDK_SETUP="1")
    cache = (PROJECT.parent / "DerivedDataCache").resolve().as_posix()
    command = [editor, str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript",
               "-script=" + str(importer), "-nullrhi", "-unattended", "-nop4",
               "-nosound", "-nosplash", "-NoAssetRegistryCacheWrite", "-AssetGatherAll=false",
               "-LocalDataCachePath=" + cache, "-ZenDataPath=" + cache + "/Zen",
               "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=" + cache + "/VT",
               "-abslog=" + str(batch / "import.log")]
    stamp = batch / "staged_import.json"
    old = stamp.stat().st_mtime_ns if stamp.exists() else None
    with (batch / "console.log").open("w", encoding="utf8") as log:
        process = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT)
    if not stamp.exists() or stamp.stat().st_mtime_ns == old:
        raise RuntimeError(f"UE did not save the R11 mesh (exit {process.returncode}): {batch/'import.log'}")
    record = json.loads(stamp.read_text(encoding="utf8"))
    record.update(source_art=art.as_posix(), art_receipt=marker.as_posix(), rendered_by_import=False)
    runpy.run_path(str(batch / "publish_mesh.py"))["write_json"](stamp, record)


def publish(batch, ue=None):
    shared = runpy.run_path(str(batch / "publish_mesh.py"))
    shared["publish"](PROJECT, batch, ue)
    shutil.copyfile(batch / "published.json", HERE / "import_receipt.json")


def install(batch):
    # Any attached main editor must participate in the swap, including its
    # dirty-content and active-PIE checks in the shared publisher.
    detect = (
        "$editors = Get-CimInstance Win32_Process -Filter \"Name = 'UnrealEditor.exe'\" -ErrorAction Stop; "
        "if ($editors | Where-Object { $_.CommandLine -match 'FPSGAME\\.uproject' }) { exit 3 }"
    )
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", detect])
    if result.returncode == 0:
        publish(batch)
    elif result.returncode == 3:
        script = batch / "install.py"
        script.write_text("from pathlib import Path\nimport runpy\nimport unreal\n"
                          f"runpy.run_path({str(Path(__file__).resolve())!r})"
                          f"['publish'](Path({str(batch)!r}), unreal)\n", encoding="utf8")
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                        str(PROJECT / "Tools/AssetPipeline/mcp_call_codex.ps1"),
                        "-PythonScript", str(script)], check=True)
    else:
        raise RuntimeError("Could not determine which editor owns the production project.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    commands = cli.add_subparsers(dest="action", required=True)
    for name in ("prepare", "stage", "publish"):
        command = commands.add_parser(name)
        command.add_argument("batch", type=Path)
        if name == "stage":
            command.add_argument("--art", required=True, type=Path)
            command.add_argument("--blender", required=True)
            command.add_argument("--editor", required=True)
    args = cli.parse_args()
    batch_dir = args.batch.resolve()
    if args.action == "prepare":
        prepare(batch_dir)
    elif args.action == "stage":
        stage(batch_dir, args.art.resolve(), args.blender, args.editor)
    else:
        install(batch_dir)
