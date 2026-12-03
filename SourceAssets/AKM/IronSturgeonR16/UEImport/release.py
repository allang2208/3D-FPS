"""Stage a reference-layer revision and publish its five dependencies and shell."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
from uuid import uuid4


HERE = Path(__file__).resolve().parent
AKM = HERE.parents[1]
PROJECT = HERE.parents[3]
ART_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R16_LayeredReturn")
BATCH_ROOT = Path("F:/FPSGAMEData/ArtProduction/AKMIronSturgeon/R16_Game11_LayeredReturn")
MESH = Path("Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior.uasset")
ROLES = ("BaseColor", "NormalGL", "ORM", "Coat")
ATLAS = MESH.parent / "ReferenceR16"
PACKAGES = [ATLAS / f"T_R16_{role}.uasset" for role in ROLES] + [ATLAS / "M_RR_ReferenceLayers_R16.uasset", MESH]
OPS = runpy.run_path(str(AKM / "IronSturgeonR8/UEImport/publish.py"))
digest, copy, write = (OPS[name] for name in ("digest", "atomic_copy", "write_json"))
R15 = AKM / "IronSturgeonR15/UEImport/import_receipt.json"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def prepare(batch):
    batch.mkdir(parents=True, exist_ok=True)
    previous = read(R15)
    mesh_row, = previous["published_packages"]
    if mesh_row["path"] != MESH.as_posix():
        raise RuntimeError("Unexpected R15 receipt")
    live = PROJECT / "Content"
    hosted = batch / "Host/Content"
    baseline = batch / "before.json"
    if not baseline.is_file():
        known = {path.as_posix(): None for path in PACKAGES}
        known[MESH.as_posix()] = mesh_row["after"]
        for path in PACKAGES:
            if digest(live / path) != known[path.as_posix()]:
                raise RuntimeError("The production package differs from the R15 baseline: " + str(path))
        copy(live / MESH, batch / "Before" / MESH)
        copy(R15, batch / "Before/R15_receipt.json")
        write(baseline, known)
    if digest(batch / "Before" / MESH) != mesh_row["after"]:
        raise RuntimeError("R15 rollback copy differs from the R15 receipt")
    for path, expected in previous["reused_finish"].items():
        if digest(live / path) != expected:
            raise RuntimeError("R14 reference changed independently: " + path)
        if digest(hosted / path) != expected:
            copy(live / path, hosted / path)
    host = batch / "Host"
    (host / "Config").mkdir(parents=True, exist_ok=True)
    descriptor = host / "RedRidgeLayeredReturn.uproject"
    write(descriptor, {"FileVersion": 3, "EngineAssociation": "5.8", "Plugins": [
        {"Name": name, "Enabled": True} for name in ("PythonScriptPlugin", "EditorScriptingUtilities")]})
    (host / "Config/DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\nr.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n", encoding="utf8")
    return descriptor


def source_hashes(art):
    inputs = ["R16_SurfaceReady.json", "AKM_RedRidge_R16_Exterior.fbx"] + ["Textures/RR_" + role + ".png" for role in ROLES]
    result = {name: digest(art / name) for name in inputs}
    absent = [name for name in inputs if not result[name]]
    if absent:
        raise RuntimeError("Waiting for source files: " + ", ".join(absent))
    return result


def stage(batch, art, blender, editor):
    descriptor = prepare(batch)
    hashes = source_hashes(art)
    converter = AKM / "IronSturgeonR6/UEImport/prepare_root_mesh.py"
    with (batch / "geometry.log").open("w", encoding="utf8") as log:
        subprocess.run([blender, "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
                        "--python", str(converter), "--", str(art / "AKM_RedRidge_R16_Exterior.fbx"),
                        str(batch), "--smoothing-groups"], stdout=log, stderr=subprocess.STDOUT, check=True)
    cache = (PROJECT.parent / "DerivedDataCache").resolve().as_posix()
    run = uuid4().hex
    for phase in ("import", "readback"):
        env = dict(os.environ, RED_RIDGE_ART=str(art), RED_RIDGE_BATCH=str(batch), RED_RIDGE_PHASE=phase,
                   RED_RIDGE_STAGE_ID=run, UE_SKIP_UBT_SDK_SETUP="1")
        with (batch / (phase + "-console.log")).open("w", encoding="utf8") as log:
            subprocess.run([editor, str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript",
                            "-script=" + str(HERE / "exterior.py"), "-unattended", "-nullrhi", "-nosound", "-nop4",
                            "-nosplash", "-NoZenAutoLaunch", "-NoAssetRegistryCacheWrite", "-AssetGatherAll=false", "-LocalDataCachePath=" + cache,
                            "-ZenDataPath=" + cache + "/Zen", "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=" + cache + "/VT",
                            "-abslog=" + str(batch / (phase + ".log"))],
                           env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        if read(batch / (phase + "_result.json"))["stage_id"] != run:
            raise RuntimeError("The commandlet did not finish " + phase + " for this revision")
    if source_hashes(art) != hashes:
        raise RuntimeError("Source art changed during staging. Stage the final artwork again.")
    stamp = read(batch / "readback_result.json")
    stamp["source_sha256"] = hashes
    stamp["isolated_package_sha256"] = {p.as_posix(): digest(batch / "Host/Content" / p) for p in PACKAGES}
    write(batch / "staged_import.json", stamp)


def publish(batch, ue=None):
    live, hosted = PROJECT / "Content", batch / "Host/Content"
    before = read(batch / "before.json")
    stamp = read(batch / "staged_import.json")
    if not stamp.get("fresh_commandlet_readback") or source_hashes(Path(stamp["source_art"])) != stamp["source_sha256"]:
        raise RuntimeError("The isolated package readback is missing or the artwork has changed")
    for path, expected in stamp["published_r14_finish_sha256"].items():
        if digest(live / path) != expected:
            raise RuntimeError("The production finish changed during staging: " + path)
    last = batch / "published.json"
    previous = {row["path"]: row["after"] for row in read(last)["published_packages"]} if last.exists() else {}
    records, changes, old_versions = [], [], {}
    for path in PACKAGES:
        name = path.as_posix()
        new, old = digest(hosted / path), digest(live / path)
        if not new or new != stamp["isolated_package_sha256"][name] or old not in (before[name], previous.get(name, before[name]), new):
            raise RuntimeError("Staged or production package changed independently: " + name)
        if old != new:
            changes.append(path)
            old_versions[path] = old
        records.append(dict(path=name, before=before[name], after=new, bytes=(hosted / path).stat().st_size,
                            backup=(batch / "Before" / path).as_posix() if before[name] else None))
    loaded = {}
    if ue:
        if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve() != PROJECT:
            raise RuntimeError("The bridge is attached to a different project")
        dirty = {p.get_path_name() for p in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
        for path in changes:
            pkg = "/Game/" + path.with_suffix("").as_posix()
            if pkg in dirty:
                raise RuntimeError("A target package has unsaved changes: " + pkg)
            loaded[path] = ue.find_package(pkg)
        if changes and ue.EditorLevelLibrary.get_pie_worlds(False):
            raise RuntimeError("Production PIE is active. The staged packages have been preserved.")
        if any(loaded.values()):
            ue.EditorLoadingAndSavingUtils.fully_load_packages([v for v in loaded.values() if v])

    def refresh(path):
        if not ue:
            return
        if loaded.get(path):
            pkg = ue.find_package("/Game/" + path.with_suffix("").as_posix())
            ok, message = ue.EditorLoadingAndSavingUtils.reload_packages([pkg], ue.ReloadPackagesInteractionMode.ASSUME_NEGATIVE)
            if not ok or str(message):
                raise RuntimeError("Could not reload " + str(path) + ": " + str(message))
        else:
            ue.AssetRegistryHelpers.get_asset_registry().scan_modified_asset_files([(live / path).as_posix()])

    rollback = batch / "PublishPrevious"
    for path in changes:
        if old_versions[path]:
            copy(live / path, rollback / path)
    applied = []
    try:
        for path in changes:
            copy(hosted / path, live / path)
            applied.append(path)
            refresh(path)
    except Exception:
        for path in reversed(applied):
            if old_versions[path]:
                copy(rollback / path, live / path)
            else:
                (live / path).unlink(missing_ok=True)
        for path in applied:
            if old_versions[path]:
                refresh(path)
        raise
    stamp.update(batch=batch.as_posix(), package_count=len(records), published_packages=records)
    write(batch / "published.json", stamp)
    write(HERE / "import_receipt.json", stamp)


def install(batch):
    probe = ('if (Get-CimInstance Win32_Process -Filter "Name=\'UnrealEditor.exe\'" -ErrorAction Stop | '
             "Where-Object { $_.CommandLine -match 'FPSGAME\\.uproject' }) { exit 3 }")
    state = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", probe]).returncode
    if state == 0:
        publish(batch)
        return
    if state != 3:
        raise RuntimeError("Could not identify production editor state")
    ticket = uuid4().hex
    script = batch / ("install-" + ticket + ".py")
    done = batch / ("install-" + ticket + ".json")
    script.write_text(
        "import runpy, traceback, unreal\nfrom pathlib import Path\n"
        f"batch = Path({str(batch)!r})\ntry:\n"
        f"    runpy.run_path({str(Path(__file__).resolve())!r})['publish'](batch, unreal)\n"
        f"    Path({str(done)!r}).write_text('true', encoding='utf8')\n"
        "except Exception:\n"
        "    (batch / 'publish_error.log').write_text(traceback.format_exc(), encoding='utf8')\n    raise\n", encoding="utf8")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(PROJECT / "Tools/AssetPipeline/mcp_call_codex.ps1"), "-PythonScript", str(script),
                    "-QueueWaitSeconds", "300", "-OutputFile", str(batch / ("bridge-" + ticket + ".log")),
                    "-MaxOutputChars", "1500"], check=True)
    if not done.is_file():
        raise RuntimeError("The editor did not publish. See " + str(batch / "publish_error.log"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=("prepare", "stage", "publish"))
    cli.add_argument("--batch", type=Path, default=BATCH_ROOT)
    cli.add_argument("--art", type=Path, default=ART_ROOT)
    cli.add_argument("--blender", default="E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
    cli.add_argument("--editor", default="E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
    args = cli.parse_args()
    batch = args.batch.resolve()
    if args.action == "prepare":
        prepare(batch)
    elif args.action == "stage":
        stage(batch, args.art.resolve(), args.blender, args.editor)
    else:
        install(batch)
