"""Stage a complete R18 exterior/factory pair and publish only its two mesh packages."""
import argparse
from contextlib import contextmanager
import json
import msvcrt
import os
from pathlib import Path
import runpy
import subprocess
from uuid import uuid4


HERE = Path(__file__).resolve().parent
AKM, PROJECT = HERE.parents[1], HERE.parents[3]
PRODUCTION = Path("F:/FPSGAMEData/ArtProduction")
BATCH = PRODUCTION / "AKMIronSturgeon/R18_Game13_SeamContinuity"
ART = PRODUCTION / "SourceAssets/Weapons/AKMIronSturgeon/R18_SeamContinuity"
CONTENT = PROJECT / "Content"
PRIOR_BODY = AKM / "IronSturgeonR17/UEImport/import_receipt.json"
PRIOR_STOCK = BATCH.parent / "R17_FactoryFit/published.json"
COMMON = runpy.run_path(str(AKM / "IronSturgeonR8/UEImport/publish.py"))
digest, copy, write = [COMMON[name] for name in ("digest", "atomic_copy", "write_json")]
BODY = "Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior.uasset"
STOCK = "Weapons/AKMIronSturgeon/R15/SM_AKM_RedRidge_FactoryWoodStock.uasset"
PACKAGES = (BODY, STOCK)
BODY_FBX = "AKM_RedRidge_R18_Exterior.fbx"
STOCK_FBX = "FactoryStock/SM_AKM_RedRidge_FactoryWoodStock.fbx"
MARKERS = {"R18_SurfaceReady.json": BODY_FBX, "FactoryStock/factory_ready.json": STOCK_FBX}
BLENDER = "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe"
EDITOR = "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


@contextmanager
def publishing():
    BATCH.mkdir(parents=True, exist_ok=True)
    with (BATCH / "publish.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def require(file, expected):
    if not expected or digest(file) != expected:
        raise RuntimeError("Package or source changed independently: " + str(file))


def prepare():
    exterior, factory = read(PRIOR_BODY), read(PRIOR_STOCK)
    old = {BODY: exterior["isolated_package_sha256"][BODY], STOCK: factory["sha256"]}
    before = BATCH / "Before"
    for name in PACKAGES:
        if not (before / name).is_file():
            require(CONTENT / name, old[name])
            copy(CONTENT / name, before / name)
        require(before / name, old[name])
    for source, dest in ((PRIOR_BODY, "R17_exterior.json"), (PRIOR_STOCK, "R17_factory.json")):
        if not (before / dest).exists():
            copy(source, before / dest)
        require(before / dest, digest(source))
    return old


def source_hashes():
    inputs = {}
    for marker, fbx in MARKERS.items():
        ready, model = ART / marker, ART / fbx
        if read(ready)["fbx"] != model.name or ready.stat().st_mtime_ns < model.stat().st_mtime_ns:
            raise RuntimeError("Waiting for the completed authoring export: " + str(ready))
        inputs[marker], inputs[fbx] = digest(ready), digest(model)
    return inputs


def dependencies():
    finishes = read(BATCH / "Before/R17_exterior.json")["reused_finish"]
    wood = "Weapons/AKMIntegration/SovietFab/"
    wood_packages = [wood + "M_AKM_Soviet_PBR.uasset"]
    wood_packages.extend(wood + "Textures/T_AKM_" + n + ".uasset"
                         for n in ("Base_color", "Metallic", "Mixed_AO", "Normal_OpenGL", "Roughness"))
    return dict(finishes, **{n: digest(CONTENT / n) for n in wood_packages})


def stage():
    inputs = source_hashes()
    stage_id = uuid4().hex
    run = BATCH / "Runs" / stage_id
    host = run / "Host"
    (host / "Config").mkdir(parents=True)
    (run / "Factory").mkdir()
    surfaces = dependencies()
    for name, sha in surfaces.items():
        require(CONTENT / name, sha)
        copy(CONTENT / name, host / "Content" / name)
        require(host / "Content" / name, sha)
    descriptor = host / "RedRidgeSeam.uproject"
    write(descriptor, {"FileVersion": 3, "EngineAssociation": "5.8", "Plugins": [
        {"Name": n, "Enabled": True} for n in ("PythonScriptPlugin", "EditorScriptingUtilities")]})
    (host / "Config/DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\nr.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n", encoding="utf8")
    with (run / "geometry.log").open("w", encoding="utf8") as log:
        subprocess.run([BLENDER, "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
                        "--python", str(AKM / "IronSturgeonR6/UEImport/prepare_root_mesh.py"), "--",
                        str(ART / BODY_FBX), str(run), "--smoothing-groups"], stdout=log, stderr=subprocess.STDOUT, check=True)
    cache = (PROJECT.parent / "DerivedDataCache").resolve().as_posix()
    env = dict(os.environ, UE_SKIP_UBT_SDK_SETUP="1", RED_RIDGE_BATCH=str(run), RED_RIDGE_ART=str(ART),
               RR_FACTORY_ART=str(ART / "FactoryStock"), RR_FACTORY_BATCH=str(run / "Factory"), RR_FACTORY_STAGE=stage_id)
    with (run / "import-console.log").open("w", encoding="utf8") as log:
        subprocess.run([EDITOR, str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript",
                        "-script=" + str(HERE / "import_meshes.py"), "-unattended", "-nullrhi", "-nosound", "-nop4",
                        "-nosplash", "-NoZenAutoLaunch", "-NoAssetRegistryCacheWrite", "-AssetGatherAll=false",
                        "-LocalDataCachePath=" + cache, "-ZenDataPath=" + cache + "/Zen",
                        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=" + cache + "/VT",
                        "-abslog=" + str(run / "import.log")], env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    record = read(run / "saved_meshes.json")
    if record["stage_id"] != stage_id or source_hashes() != inputs:
        raise RuntimeError("Sources changed during the paired import")
    record.update(revision="R18_SeamContinuity", source_art=ART.as_posix(), source_sha256=inputs, reused_finish=surfaces,
                  isolated_package_sha256={n: digest(host / "Content" / n) for n in PACKAGES})
    write(run / "staged_import.json", record)
    return run


def editor_refresh(ue):
    if not ue:
        return lambda: None
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve() != PROJECT:
        raise RuntimeError("Bridge is attached to a different project")
    names = ["/Game/" + Path(n).with_suffix("").as_posix() for n in PACKAGES]
    dirty = {p.get_path_name() for p in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    if dirty.intersection(names) or ue.EditorLevelLibrary.get_pie_worlds(False):
        raise RuntimeError("An unsaved target or active PIE holds this pair; both packages remain staged")
    loaded = [n for n in names if ue.find_package(n)]
    if loaded:
        ue.EditorLoadingAndSavingUtils.fully_load_packages([ue.find_package(n) for n in loaded])

    def refresh():
        if loaded:
            ok, message = ue.EditorLoadingAndSavingUtils.reload_packages(
                [ue.find_package(n) for n in loaded], ue.ReloadPackagesInteractionMode.ASSUME_NEGATIVE)
            if not ok or str(message):
                raise RuntimeError("Could not reload cosmetic meshes: " + str(message))
        ue.AssetRegistryHelpers.get_asset_registry().scan_modified_asset_files([(CONTENT / n).as_posix() for n in PACKAGES])
    return refresh


def release_pair(run, ue=None):
    with publishing():
        baseline = prepare()
        refresh = editor_refresh(ue)
        live_receipt, pending = BATCH / "published.json", BATCH / "pending.json"
        latest = read(live_receipt) if live_receipt.is_file() else {}

        def rollback(plan):
            previous = BATCH / "Runs" / plan["stage_id"] / "Before"
            for n in PACKAGES:
                require(previous / n, plan["previous"][n])
            conflicts = []
            for n in reversed(PACKAGES):
                actual = digest(CONTENT / n)
                if actual == plan["staged"][n]:
                    copy(previous / n, CONTENT / n)
                elif actual != plan["previous"][n]:
                    conflicts.append(n)
            refresh()
            if conflicts:
                raise RuntimeError("Concurrent edits preserved during rollback: " + ", ".join(conflicts))
            pending.unlink()

        if pending.is_file():
            plan = read(pending)
            if plan["stage_id"] == latest.get("stage_id"):
                for n in PACKAGES:
                    require(CONTENT / n, plan["staged"][n])
                pending.unlink()
            else:
                rollback(plan)
        entry = read(run / "staged_import.json")
        if entry["stage_id"] != run.name or entry["source_sha256"] != source_hashes():
            raise RuntimeError("The stage no longer corresponds to the current sources")
        for n, checksum in entry["reused_finish"].items():
            require(CONTENT / n, checksum)
        current = latest.get("isolated_package_sha256", baseline)
        new = entry["isolated_package_sha256"]
        rows = []
        for n in PACKAGES:
            require(CONTENT / n, current[n])
            hosted = run / "Host/Content" / n
            require(hosted, new[n])
            rows.append(dict(path=n, before=current[n], after=new[n], bytes=hosted.stat().st_size,
                             r17_backup=(BATCH / "Before" / n).as_posix(), backup=(run / "Before" / n).as_posix()))
        if latest.get("stage_id") == run.name:
            copy(live_receipt, HERE / "import_receipt.json")
            return
        for n in PACKAGES:
            copy(CONTENT / n, run / "Before" / n)
            require(run / "Before" / n, current[n])
        plan = dict(stage_id=run.name, previous=current, staged=new)
        write(pending, plan)
        try:
            for n in PACKAGES:
                require(CONTENT / n, current[n])
                copy(run / "Host/Content" / n, CONTENT / n)
            for n in PACKAGES:
                require(CONTENT / n, new[n])
            refresh()
            entry.update(package_count=2, published_packages=rows, batch=BATCH.as_posix(), run=run.as_posix(),
                         gameplay_tested=False, rendered_by_import=False)
            write(run / "published.json", entry)
            write(live_receipt, entry)
        except BaseException:
            rollback(plan)
            raise
        pending.unlink()
        copy(live_receipt, HERE / "import_receipt.json")


def install(run):
    probe = ('if (Get-CimInstance Win32_Process -Filter "Name=\'UnrealEditor.exe\'" -ErrorAction Stop | '
             "Where-Object { $_.CommandLine -match 'FPSGAME\\.uproject' }) { exit 3 }")
    state = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", probe]).returncode
    if state == 0:
        release_pair(run)
        return
    if state != 3:
        raise RuntimeError("Cannot determine the production editor state")
    ticket = uuid4().hex
    script, done = run / ("install-" + ticket + ".py"), run / ("installed-" + ticket + ".json")
    script.write_text("import runpy, unreal\nfrom pathlib import Path\n"
                      f"runpy.run_path({str(Path(__file__).resolve())!r})['release_pair'](Path({str(run)!r}), unreal)\n"
                      f"Path({str(done)!r}).write_text('true', encoding='utf8')\n", encoding="utf8")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(PROJECT / "Tools/AssetPipeline/mcp_call_codex.ps1"), "-PythonScript", str(script),
                    "-QueueWaitSeconds", "300", "-OutputFile", str(run / ("bridge-" + ticket + ".log")),
                    "-MaxOutputChars", "2200"], check=True)
    if not done.exists():
        raise RuntimeError("Editor kept the pair staged; see " + str(run))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["prepare", "run", "publish"])
    cli.add_argument("--stage-id")
    args = cli.parse_args()
    with publishing():
        prepare()
    if args.action == "run":
        install(stage())
    elif args.action == "publish":
        if not args.stage_id or len(args.stage_id) != 32 or any(c not in "0123456789abcdef" for c in args.stage_id):
            cli.error("Provide the completed stage ID from Runs/ with --stage-id")
        install(BATCH / "Runs" / args.stage_id)
