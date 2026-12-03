"""Stage and publish the dedicated factory-wood artwork while keeping the R15 rollback."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
from uuid import uuid4


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
PACKAGE = Path("Weapons/AKMIronSturgeon/R15/SM_AKM_RedRidge_FactoryWoodStock.uasset")
WOOD = Path("Weapons/AKMIntegration/SovietFab")
FINISH = Path("Weapons/AKMIronSturgeon/R6/ReferenceR16")
DEFAULT_BATCH = Path("F:/FPSGAMEData/ArtProduction/AKMIronSturgeon/R17_FactoryFit")
DEFAULT_ART = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R17_ReferenceFinishInline/FactoryStock")
OPS = runpy.run_path(str(HERE.parent/"IronSturgeonR8/UEImport/publish.py"))
digest, copy, write = [OPS[name] for name in ("digest", "atomic_copy", "write_json")]


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def stage(batch, art, editor):
    live = PROJECT/"Content"
    host = batch/"Host"
    archive = batch/"Before"/PACKAGE
    old_receipt = batch.parent/"R15_StockFit/published.json"
    old = read(old_receipt)["sha256"].lower()
    if not archive.exists():
        if digest(live/PACKAGE) != old:
            raise RuntimeError("Cannot preserve the published R15 factory baseline from this production package")
        copy(live/PACKAGE, archive)
        copy(old_receipt, batch/"Before/R15_factory.json")
    if digest(archive) != old:
        raise RuntimeError("The factory wood rollback differs from its R15 release receipt")

    deps = [WOOD/"M_AKM_Soviet_PBR.uasset", FINISH/"M_RR_ReferenceLayers_R16.uasset"]
    deps += [WOOD/"Textures"/f"T_AKM_{s}.uasset" for s in ("Base_color", "Metallic", "Mixed_AO", "Normal_OpenGL", "Roughness")]
    deps += [FINISH/f"T_R16_{s}.uasset" for s in ("BaseColor", "NormalGL", "ORM", "Coat")]
    for path in deps:
        copy(live/path, host/"Content"/path)
    (host/"Config").mkdir(parents=True, exist_ok=True)
    descriptor = host/"RedRidgeFactorySculpt.uproject"
    write(descriptor, {"FileVersion": 3, "EngineAssociation": "5.8", "Plugins": [
        {"Name": name, "Enabled": True} for name in ("PythonScriptPlugin", "EditorScriptingUtilities")]})
    (host/"Config/DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\nr.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n", encoding="utf8")
    uid = uuid4().hex
    cache = (PROJECT.parent/"DerivedDataCache").resolve().as_posix()
    with (batch/"import-console.log").open("w", encoding="utf8") as log:
        subprocess.run([str(editor), str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript",
                        "-script="+str(HERE/"factory_import.py"), "-unattended", "-nullrhi", "-nosound", "-nop4",
                        "-nosplash", "-NoZenAutoLaunch", "-NoAssetRegistryCacheWrite", "-AssetGatherAll=false",
                        "-LocalDataCachePath="+cache, "-ZenDataPath="+cache+"/Zen",
                        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path="+cache+"/VT",
                        "-abslog="+str(batch/"import.log")], stdout=log, stderr=subprocess.STDOUT,
                       env=dict(os.environ, RR_FACTORY_ART=str(art), RR_FACTORY_BATCH=str(batch),
                                RR_FACTORY_STAGE=uid, UE_SKIP_UBT_SDK_SETUP="1"), check=True)
    stamp = read(batch/"staged_import.json")
    if stamp["stage_id"] != uid or not (host/"Content"/PACKAGE).is_file():
        raise RuntimeError("The factory import did not complete")
    stamp.update(sha256=digest(host/"Content"/PACKAGE), before_sha256=old, rollback=archive.as_posix())
    write(batch/"staged_import.json", stamp)


def publish(batch, ue=None):
    stamp = read(batch/"staged_import.json")
    hosted, live = batch/"Host/Content"/PACKAGE, PROJECT/"Content"/PACKAGE
    new, old, original = digest(hosted), digest(live), stamp["before_sha256"]
    previous = batch/"published.json"
    known = {original, new}
    if previous.is_file():
        known.add(read(previous)["sha256"])
    if not new or new != stamp["sha256"] or old not in known or digest(Path(stamp["rollback"])) != original:
        raise RuntimeError("Staged artwork, production wood, or its rollback changed independently")
    pkg = "/Game/"+PACKAGE.with_suffix("").as_posix()
    loaded = None
    if ue:
        if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve() != PROJECT:
            raise RuntimeError("The bridge is attached to a different project")
        dirty = {p.get_path_name() for p in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
        if pkg in dirty or ue.EditorLevelLibrary.get_pie_worlds(False):
            raise RuntimeError("Production holds unsaved edits or an active PIE session. Factory art remains staged.")
        loaded = ue.find_package(pkg)
        if loaded:
            ue.EditorLoadingAndSavingUtils.fully_load_packages([loaded])

    def refresh():
        if loaded:
            ok, msg = ue.EditorLoadingAndSavingUtils.reload_packages(
                [ue.find_package(pkg)], ue.ReloadPackagesInteractionMode.ASSUME_NEGATIVE)
            if not ok or str(msg):
                raise RuntimeError(str(msg))
        elif ue:
            ue.AssetRegistryHelpers.get_asset_registry().scan_modified_asset_files([live.as_posix()])

    if old != new:
        rollback = batch/"PublishPrevious"/PACKAGE
        copy(live, rollback)
        copy(hosted, live)
        try:
            refresh()
        except Exception:
            copy(rollback, live)
            refresh()
            raise
    stamp.update(published=live.resolve().as_posix(), bytes=hosted.stat().st_size,
                 render_tested=False, gameplay_tested=False)
    write(previous, stamp)


def install(batch):
    query = ('if (Get-CimInstance Win32_Process -Filter "Name=\'UnrealEditor.exe\'" -ErrorAction Stop | '
             "Where-Object { $_.CommandLine -match 'FPSGAME\\.uproject' }) { exit 3 }")
    code = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", query]).returncode
    if not code:
        publish(batch)
        return
    if code != 3:
        raise RuntimeError("Could not determine production editor state")
    uid = uuid4().hex
    script, done = batch/("install-"+uid+".py"), batch/("install-"+uid+".json")
    script.write_text(
        "import runpy, traceback, unreal\nfrom pathlib import Path\n"
        f"batch=Path({str(batch)!r})\ntry:\n"
        f"    runpy.run_path({str(Path(__file__).resolve())!r})['publish'](batch, unreal)\n"
        f"    Path({str(done)!r}).write_text('true', encoding='utf8')\n"
        "except Exception:\n    (batch/'publish_error.log').write_text(traceback.format_exc(), encoding='utf8')\n    raise\n",
        encoding="utf8")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(PROJECT/"Tools/AssetPipeline/mcp_call_codex.ps1"), "-PythonScript", str(script),
                    "-QueueWaitSeconds", "300", "-OutputFile", str(batch/("bridge-"+uid+".log")),
                    "-MaxOutputChars", "1500"], check=True)
    if not done.exists():
        raise RuntimeError("See factory staging receipt and publish_error.log")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("stage", "publish"))
    parser.add_argument("--batch", type=Path, default=DEFAULT_BATCH)
    parser.add_argument("--art", type=Path, default=DEFAULT_ART)
    parser.add_argument("--editor", type=Path, default=Path("E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"))
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.batch.resolve(), args.art.resolve(), args.editor)
    else:
        install(args.batch.resolve())
