"""Stage, read back and publish the paired R19 cosmetic poses."""
import argparse
from contextlib import contextmanager
import json
import msvcrt
import os
from pathlib import Path
import runpy
import subprocess
from uuid import UUID, uuid4


HERE = Path(__file__).resolve().parent
AKM, PROJECT = HERE.parents[1], HERE.parents[3]
CONTENT = PROJECT / "Content"
BASE = Path(os.environ.get("FPSGAME_ART_PRODUCTION", CONTENT.resolve().parent / "ArtProduction"))
ART = BASE / "SourceAssets/Weapons/AKMIronSturgeon/R19_RailFit"
BATCH = BASE / "AKMIronSturgeon/R19_RailFit"
BEFORE = BATCH / "Before"
PRIOR = AKM / "IronSturgeonR18/UEImport/import_receipt.json"
POSES = {
    "exterior": ("AKM_RedRidge_R19_Exterior.fbx", "Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior.uasset"),
    "optic_clear": ("AKM_RedRidge_R19_OpticClear.fbx", "Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear.uasset"),
}
PACKAGES = [entry[1] for entry in POSES.values()]
SURFACE = "R19_SurfaceReady.json"
LEGACY = runpy.run_path(str(AKM / "IronSturgeonR18/UEImport/release.py"))
digest, copy, write, read = [LEGACY[k] for k in ("digest", "copy", "write", "read")]


@contextmanager
def publication_lock():
    BATCH.mkdir(parents=True, exist_ok=True)
    with (BATCH / "publish.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def match(path, expected):
    if digest(path) != expected:
        raise RuntimeError("File changed independently: " + str(path))


def prepare():
    if not (BEFORE / "R18.json").is_file():
        copy(PRIOR, BEFORE / "R18.json")
    prior = read(BEFORE / "R18.json")
    baseline = {PACKAGES[0]: prior["isolated_package_sha256"][PACKAGES[0]], PACKAGES[1]: None}
    for p, checksum in baseline.items():
        if checksum and not (BEFORE / p).is_file():
            match(CONTENT / p, checksum)
            copy(CONTENT / p, BEFORE / p)
        match(BEFORE / p, checksum)
    return baseline


def inputs():
    names = [entry[0] for entry in POSES.values()]
    marker = ART / SURFACE
    if marker.stat().st_mtime_ns < max((ART / n).stat().st_mtime_ns for n in names):
        raise RuntimeError("Authoring export is still writing " + str(ART))
    return {p: digest(ART / p) for p in [SURFACE, *names]}


def socket_layout(art, before):
    sockets = dict(before)
    for key in ["RR_VisualOpticSeat", "RR_VisualLowerRail"]:
        point = art["sockets_mesh_local_cm"][key]
        if len(point) != 3:
            raise ValueError("Invalid cosmetic marker " + key)
        sockets[key] = dict(translation_cm=point, rotation_pitch_yaw_roll=[0., 0., 0.], scale=[1., 1., 1.])
    return sockets


def stage():
    hashes = inputs()
    prior = read(BEFORE / "R18.json")
    art = read(ART / SURFACE)
    run = BATCH / "Runs" / uuid4().hex
    host = run / "Host"
    (host / "Config").mkdir(parents=True)
    dependencies = {p: v for p, v in prior["reused_finish"].items() if p.startswith("Weapons/AKMIronSturgeon/")}
    for p, checksum in dependencies.items():
        match(CONTENT / p, checksum)
        copy(CONTENT / p, host / "Content" / p)
    descriptor = host / "RedRidgeRail.uproject"
    write(descriptor, dict(FileVersion=3, EngineAssociation="5.8", Plugins=[
        dict(Name=i, Enabled=True) for i in ("PythonScriptPlugin", "EditorScriptingUtilities")]))
    (host / "Config/DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\nr.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n", encoding="utf8")
    expected = dict(materials=prior["exterior"]["saved_materials"], sockets=socket_layout(art, prior["exterior"]["socket_transforms"]),
                    packages={k: "/Game/" + p.removesuffix(".uasset") for k, (_, p) in POSES.items()})
    write(run / "expected.json", expected)
    for key, (source, package) in POSES.items():
        with (run / (key + "-geometry.log")).open("w", encoding="utf8") as log:
            subprocess.run([LEGACY["BLENDER"], "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
                            "--python", str(AKM / "IronSturgeonR6/UEImport/prepare_root_mesh.py"), "--",
                            str(ART / source), str(run / key), "--smoothing-groups"], stdout=log, stderr=subprocess.STDOUT, check=True)
        root = run / key / "root_transform.json"
        cooked = read(root)
        staged_name = Path(package).stem + ".fbx"
        if cooked["root_local_fbx"] != staged_name:
            (run / key / cooked["root_local_fbx"]).rename(run / key / staged_name)
        cooked.update(asset=expected["packages"][key], root_local_fbx=staged_name)
        write(root, cooked)
    cache = (PROJECT.parent / "DerivedDataCache").resolve().as_posix()
    env = dict(os.environ, UE_SKIP_UBT_SDK_SETUP="1", RED_RIDGE_BATCH=str(run), RED_RIDGE_ART=str(ART))
    for phase in ["import", "readback"]:
        with (run / (phase + "-console.log")).open("w", encoding="utf8") as log:
            subprocess.run([LEGACY["EDITOR"], str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript",
                            "-script=" + str(HERE / "import_meshes.py"), "-unattended", "-nullrhi", "-nosound",
                            "-nop4", "-nosplash", "-NoZenAutoLaunch", "-NoAssetRegistryCacheWrite", "-AssetGatherAll=false",
                            "-LocalDataCachePath=" + cache, "-ZenDataPath=" + cache + "/Zen",
                            "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=" + cache + "/VT",
                            "-abslog=" + str(run / (phase + ".log"))], stdout=log, stderr=subprocess.STDOUT,
                           env=dict(env, RR_R19_READBACK="1" if phase == "readback" else "0"), check=True)
    if inputs() != hashes:
        raise RuntimeError("Model sources changed during import")
    record = read(run / "saved_meshes.json")
    record.update(revision="R19_RailFit", stage_id=run.name, source_art=ART.as_posix(), source_sha256=hashes,
                  reused_finish=dependencies, isolated_package_sha256={p: digest(host / "Content" / p) for p in PACKAGES},
                  saved_pair_readback="fresh UE 5.8 headless process")
    if not all(record["isolated_package_sha256"].values()):
        raise RuntimeError("The isolated host is missing a saved pose")
    write(run / "staged_import.json", record)
    write(BATCH / "staged.json", dict(stage_id=run.name, receipt=(run / "staged_import.json").as_posix(),
                                      content=(host / "Content").as_posix(), source_sha256=hashes))
    return run


def editor_refresh(ue):
    if not ue:
        return lambda: None
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve() != PROJECT:
        raise RuntimeError("The asset bridge is attached to a different project")
    names = ["/Game/" + p.removesuffix(".uasset") for p in PACKAGES]
    dirty = {p.get_path_name() for p in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    if dirty.intersection(names):
        raise RuntimeError("Unsaved target packages in the current editor: " + str(sorted(dirty.intersection(names))))
    loaded = [n for n in names if ue.find_package(n)]
    if loaded:
        worlds = ue.EditorLevelLibrary.get_pie_worlds(False)
        if worlds:
            raise RuntimeError("Active PIE holds loaded exterior packages: " + str(loaded))
        ue.EditorLoadingAndSavingUtils.fully_load_packages([ue.find_package(n) for n in loaded])

    def refresh():
        if loaded:
            ok, warning = ue.EditorLoadingAndSavingUtils.reload_packages(
                [ue.find_package(n) for n in loaded], ue.ReloadPackagesInteractionMode.ASSUME_NEGATIVE)
            if not ok or str(warning):
                raise RuntimeError("Could not refresh saved R19 meshes: " + str(warning))
        registry = ue.AssetRegistryHelpers.get_asset_registry()
        files = [(CONTENT / p).as_posix() for p in PACKAGES if (CONTENT / p).is_file()]
        registry.scan_files_synchronous(files, True)
    return refresh


def publish(run, ue=None):
    with publication_lock():
        baseline = prepare()
        refresh = editor_refresh(ue)
        receipt, journal = BATCH / "published.json", BATCH / "pending.json"
        latest = read(receipt) if receipt.exists() else {}

        def rollback(plan):
            for p in reversed(PACKAGES):
                target = CONTENT / p
                prior = plan["previous"][p]
                current = digest(target)
                if current == prior:
                    continue
                if current != plan["staged"][p]:
                    raise RuntimeError("Parallel edit retained during R19 rollback: " + p)
                if prior:
                    backup = BATCH / "Runs" / plan["stage_id"] / "Before" / p
                    match(backup, prior)
                    copy(backup, target)
                else:
                    target.unlink()
            refresh()
            journal.unlink()

        if journal.exists():
            interrupted = read(journal)
            if interrupted["stage_id"] != latest.get("stage_id"):
                rollback(interrupted)
            else:
                for p in PACKAGES:
                    match(CONTENT / p, interrupted["staged"][p])
                journal.unlink()
        staged = read(run / "staged_import.json")
        if staged["stage_id"] != run.name or staged["source_sha256"] != inputs():
            raise RuntimeError("The art export and import stage do not match")
        for p, sha in staged["reused_finish"].items():
            match(CONTENT / p, sha)
        previous = latest.get("isolated_package_sha256", baseline)
        new = staged["isolated_package_sha256"]
        for p in PACKAGES:
            match(CONTENT / p, previous[p])
            match(run / "Host/Content" / p, new[p])
        if latest.get("stage_id") == run.name:
            copy(receipt, HERE / "import_receipt.json")
            return
        for p in PACKAGES:
            if previous[p]:
                copy(CONTENT / p, run / "Before" / p)
                match(run / "Before" / p, previous[p])
        plan = dict(stage_id=run.name, previous=previous, staged=new)
        write(journal, plan)
        try:
            for p in PACKAGES:
                match(CONTENT / p, previous[p])
                copy(run / "Host/Content" / p, CONTENT / p)
            refresh()
            for p in PACKAGES:
                match(CONTENT / p, new[p])
            staged.update(package_count=len(PACKAGES), batch=BATCH.as_posix(), run=run.as_posix(),
                          gameplay_tested=False, rendered_by_import=False,
                          published_packages=[dict(path=p, before=previous[p], after=new[p], bytes=(CONTENT / p).stat().st_size,
                                                   backup=(run / "Before" / p).as_posix() if previous[p] else None) for p in PACKAGES])
            write(run / "published.json", staged)
            write(receipt, staged)
        except BaseException:
            rollback(plan)
            raise
        journal.unlink()
        copy(receipt, HERE / "import_receipt.json")


def install(run):
    probe = ('if (Get-CimInstance Win32_Process -Filter "Name=\'UnrealEditor.exe\'" -ErrorAction Stop | '
             "Where-Object { $_.CommandLine -match 'FPSGAME\\.uproject' }) { exit 3 }")
    code = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", probe]).returncode
    if code == 0:
        publish(run)
        return
    if code != 3:
        raise RuntimeError("Cannot determine whether the main editor holds either mesh")
    ticket = uuid4().hex
    script, done = run / ("install-" + ticket + ".py"), run / ("installed-" + ticket + ".json")
    script.write_text("import runpy, unreal\nfrom pathlib import Path\n"
                      f"runpy.run_path({str(Path(__file__).resolve())!r})['publish'](Path({str(run)!r}), unreal)\n"
                      f"Path({str(done)!r}).write_text('true', encoding='utf8')\n", encoding="utf8")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(PROJECT / "Tools/AssetPipeline/mcp_call_codex.ps1"), "-PythonScript", str(script),
                    "-QueueWaitSeconds", "300", "-OutputFile", str(run / ("bridge-" + ticket + ".log")),
                    "-MaxOutputChars", "1800"], check=True)
    if not done.is_file():
        raise RuntimeError("R19 remains in the isolated stage " + str(run))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["prepare", "run", "stage", "publish"])
    cli.add_argument("--stage-id", type=lambda value: UUID(value).hex)
    args = cli.parse_args()
    with publication_lock():
        prepare()
    if args.action == "run":
        install(stage())
    elif args.action == "stage":
        print(stage())
    elif args.action == "publish":
        if not args.stage_id:
            cli.error("Supply --stage-id for the existing staged import")
        install(BATCH / "Runs" / args.stage_id)
