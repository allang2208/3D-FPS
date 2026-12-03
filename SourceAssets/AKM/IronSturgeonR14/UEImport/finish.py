"""Stage the R14 surface atlas and install its dependencies before the live exterior."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
from uuid import uuid4


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
R8_IMPORT = HERE.parents[1] / "IronSturgeonR8" / "UEImport"
REVISION = "R14_Game09_LongExterior"
MESH_SOURCE = "AKM_RedRidge_R14_Exterior.fbx"
EDITOR_SCRIPT = "import_reference.py"
R13_RECEIPT = HERE.parents[1] / "IronSturgeonR13/UEImport/import_receipt.json"


def versioned_source(script):
    # The historical recipe embeds its package names directly in the graph and
    # publication code. Materialize it for this revision; leave its source intact.
    text = (R8_IMPORT / script).read_text(encoding="utf8").replace("R8", "R14")
    if script == EDITOR_SCRIPT:
        # Import the authored hard-surface shading basis together with the
        # cleaned UVs. UE may discard triangles collapsed in its own units.
        text = text.replace("data.generate_lightmap_u_vs = data.remove_degenerates = False",
                            "data.generate_lightmap_u_vs = False\n    data.remove_degenerates = True")
        text = text.replace('"remove_degenerates", False', '"remove_degenerates", True')
    return text


def prepare(batch):
    host = batch / "Host"
    config = host / "Config"
    config.mkdir(parents=True, exist_ok=True)
    (host / "Content").mkdir(exist_ok=True)
    descriptor = host / "RedRidgeLongExterior.uproject"
    descriptor.write_text(json.dumps({
        "FileVersion": 3, "EngineAssociation": "5.8",
        "Plugins": [{"Name": name, "Enabled": True} for name in
                    ("PythonScriptPlugin", "EditorScriptingUtilities")],
    }), encoding="utf8")
    (config / "DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\n"
        "r.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n",
        encoding="utf8")
    (batch / EDITOR_SCRIPT).write_text(
        versioned_source(EDITOR_SCRIPT).replace("R14_Game03", REVISION), encoding="utf8")
    # A frozen publisher keeps an isolated batch replayable, including the exact
    # package allowlist and the dirty/PIE guards in the production editor.
    publish_file = batch / "publish_finish.py"
    publish_file.write_text(versioned_source("publish.py"), encoding="utf8")
    publisher = runpy.run_path(str(publish_file))
    if not (batch / "before.json").exists():
        latest = HERE / "import_receipt.json"
        prior_path = latest if latest.is_file() else R13_RECEIPT
        previous = json.loads(prior_path.read_text(encoding="utf8"))
        mesh_record, = [record for record in previous["published_packages"]
                        if record["path"] == publisher["PACKAGES"][-1].as_posix()]
        mesh_file = PROJECT / "Content" / mesh_record["path"]
        if publisher["digest"](mesh_file) != mesh_record["after"]:
            raise RuntimeError("The live exterior differs from its previous publication receipt.")
        known = {row["path"]: row["after"] for row in previous["published_packages"]}
        for new_path in publisher["PACKAGES"][:-1]:
            if publisher["digest"](PROJECT / "Content" / new_path) != known.get(new_path.as_posix()):
                raise RuntimeError(f"The finish destination differs from its previous publication: {new_path}")
        publisher["atomic_copy"](mesh_file, batch / "Before" / mesh_record["path"])
        shutil.copyfile(prior_path, batch / "Before" / "import_receipt.json")
        publisher["record_initial"](PROJECT, batch)
    return descriptor


def stage(batch, art, blender, editor):
    marker = art / "R14_SurfaceReady.json"
    if not marker.is_file():
        raise RuntimeError(f"Waiting for the authored exterior and atlas: {marker}")
    descriptor = prepare(batch)
    converter = HERE.parents[1] / "IronSturgeonR6" / "UEImport" / "prepare_root_mesh.py"
    with (batch / "geometry.log").open("w", encoding="utf8") as log:
        subprocess.run([blender, "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
                        "--python", str(converter), "--", str(art / MESH_SOURCE), str(batch), "--smoothing-groups"],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    stamp = batch / "staged_import.json"
    previous = stamp.stat().st_mtime_ns if stamp.exists() else None
    env = dict(os.environ, RED_RIDGE_ART=str(art), RED_RIDGE_BATCH=str(batch), UE_SKIP_UBT_SDK_SETUP="1")
    cache = (PROJECT.parent / "DerivedDataCache").resolve().as_posix()
    args = [editor, str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript",
            "-script=" + str(batch / EDITOR_SCRIPT), "-nullrhi", "-unattended", "-nop4",
            "-nosound", "-nosplash", "-NoZenAutoLaunch", "-NoAssetRegistryCacheWrite", "-AssetGatherAll=false",
            "-LocalDataCachePath=" + cache, "-ZenDataPath=" + cache + "/Zen",
            "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=" + cache + "/VT",
            "-abslog=" + str(batch / "import.log")]
    with (batch / "console.log").open("w", encoding="utf8") as log:
        result = subprocess.run(args, env=env, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode or not stamp.is_file() or stamp.stat().st_mtime_ns == previous:
        raise RuntimeError(f"UE import did not finish (exit {result.returncode}). See {batch / 'import.log'}")
    record = json.loads(stamp.read_text(encoding="utf8"))
    with (art / "Textures" / "RR_BaseColor.png").open("rb") as atlas:
        atlas.seek(16)
        record["texture_resolution"] = list(struct.unpack(">II", atlas.read(8)))
    record["source_art"] = art.as_posix()
    record["art_receipt"] = marker.as_posix()
    if not (art / record["source_height"]).is_file():
        record.pop("source_height")
    stamp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")


def publish(batch, ue=None):
    publisher = runpy.run_path(str(batch / "publish_finish.py"))
    publisher["publish"](PROJECT, batch, ue)


def install(batch):
    # The bridge serializes work in an existing project editor. Its publisher
    # checks dirty packages and PIE on the editor thread before swapping files.
    probe = [
        "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
        "$editors = Get-CimInstance Win32_Process -Filter \"Name = 'UnrealEditor.exe'\" "
        "-ErrorAction Stop; "
        "if ($editors | Where-Object { $_.CommandLine -match 'FPSGAME\\.uproject' }) { exit 3 }",
    ]
    result = subprocess.run(probe, check=False)
    if result.returncode == 0:
        publish(batch)
        return
    if result.returncode != 3:
        raise RuntimeError("Cannot identify the process owning the production editor")
    script = batch / "install.py"
    script.write_text(
        "from pathlib import Path\nimport runpy\nimport traceback\nimport unreal\n"
        f"batch = Path({str(batch)!r})\n"
        "try:\n"
        f"    runpy.run_path({str(Path(__file__).resolve())!r})['publish'](batch, unreal)\n"
        "except Exception:\n"
        "    (batch / 'publish_error.log').write_text(traceback.format_exc(), encoding='utf8')\n"
        "    raise\n",
        encoding="utf8")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(PROJECT / "Tools/AssetPipeline/mcp_call_codex.ps1"),
                    "-PythonScript", str(script), "-QueueWaitSeconds", "300",
                    "-OutputFile", str(batch / ("bridge-" + uuid4().hex + ".log")),
                    "-MaxOutputChars", "3000"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("prepare", "stage", "publish"):
        command = commands.add_parser(name)
        command.add_argument("batch", type=Path)
        if name == "stage":
            command.add_argument("--art", type=Path, required=True)
            command.add_argument("--blender", required=True)
            command.add_argument("--editor", required=True)
    args = parser.parse_args()
    batch_dir = args.batch.resolve()
    if args.action == "prepare":
        prepare(batch_dir)
    elif args.action == "stage":
        stage(batch_dir, args.art.resolve(), args.blender, args.editor)
    else:
        install(batch_dir)
