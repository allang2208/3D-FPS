"""Import and install the Black Falcon R4 visual exterior at the game's established package."""
import argparse
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import uuid


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
CONTENT = (PROJECT / "Content").resolve()
DATA = CONTENT.parent
ART = DATA / "ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
BODY = ART / "R4/Body"
PROFILE = ART / "R4/Surface/finish-profile.json"
BATCH = DATA / "ArtProduction/AKMBlackFalcon/R4_Release"
R3 = BATCH.parent / "R3_Release"
BEFORE = BATCH / "Before"
NAME = "SM_AKM_BlackFalcon_Exterior"
BASE = "Weapons/AKMBlackFalcon/"
MODEL = BASE + "R3/" + NAME + ".uasset"
GAME = "/Game/" + MODEL.removesuffix(".uasset")
R19 = HERE.parents[1] / "IronSturgeonR19/UEImport/release.py"
legacy = runpy.run_path(str(R19))
sha, copy, write, read = [legacy[k] for k in ("digest", "copy", "write", "read")]
EDITOR = legacy["LEGACY"]["EDITOR"]
BLENDER = legacy["LEGACY"]["BLENDER"]


def require(p, checksum):
    if not checksum or sha(p) != checksum:
        raise ValueError("Asset differs from its recorded identity: " + str(p))


def save_baseline():
    BEFORE.mkdir(parents=True, exist_ok=True)
    receipt = BEFORE / "R3-published.json"
    if not receipt.exists():
        old = read(R3 / "published.json")
        require(CONTENT / MODEL, old["sha256"])
        copy(CONTENT / MODEL, BEFORE / MODEL)
        for src, target in ((R3 / "render-lod.json", "R3-render-lod.json"),
                            (R3 / "mesh-check.json", "R3-mesh-check.json"),
                            (ART / "R2/Finish/published.json", "R2-finish-published.json")):
            copy(src, BEFORE / target)
        copy(R3 / "published.json", receipt)
    require(BEFORE / MODEL, read(receipt)["sha256"])
    return read(receipt)


def export_hashes():
    art = read(BODY / "mesh.json")
    profile = read(PROFILE)
    if art.get("finish_revision") != profile["finish_revision"]:
        raise ValueError("Awaiting matching DCC finish export: " + profile["finish_revision"])
    checksums = art["sha256"]
    result = {}
    for role in ("master", "fbx", "glb"):
        name = Path(art[role]).name
        expected = checksums.get(role) or checksums.get(name)
        require(BODY / name, expected)
        result[name] = expected
    result["mesh.json"] = sha(BODY / "mesh.json")
    result[PROFILE.name] = sha(PROFILE)
    for slot in profile["slots"].values():
        for role, expected in slot["sha256"].items():
            path = Path(slot[role])
            require(path, expected)
            result[path.name] = expected
    return result


def assigned_slots(glb):
    with glb.open("rb") as f:
        prefix = f.read(20)
        _, version, _, chunk, kind = struct.unpack("<4sIII4s", prefix)
        if version != 2 or kind != b"JSON":
            raise ValueError("Invalid GLB")
        scene = json.loads(f.read(chunk))
    return {scene["materials"][p["material"]]["name"] for mesh in scene["meshes"]
            for p in mesh["primitives"]}


def stage():
    baseline = save_baseline()
    hashes = export_hashes()
    art = read(BODY / "mesh.json")
    slots = assigned_slots(BODY / art["glb"])
    standard = {s["name"]: s["binding"] for s in baseline["materials"]}
    if not set(standard).issubset(slots):
        raise RuntimeError("The new export lost one of the saved receiver finishes: " + str(slots))
    optional = sorted(slots.difference(standard))
    profile = read(PROFILE)
    finish = profile["slots"]
    if set(optional).difference(finish) or set(finish).difference(slots):
        raise RuntimeError("Unmapped art finishes: " + str(optional))
    run = BATCH / "Runs" / uuid.uuid4().hex
    host = run / "Host"
    (host / "Config").mkdir(parents=True)
    plan = dict(asset=GAME, import_scale=art.get("ue_fbx_uniform_scale", art.get("import_uniform_scale", 1)),
                base_bindings=standard, finish=finish)
    write(run / "inputs.json", plan)
    dependencies = {}
    for folder in ("R1/Surface", "R2/Finish"):
        for package in (CONTENT / BASE / folder).glob("*.uasset"):
            rel = package.relative_to(CONTENT).as_posix()
            dependencies[rel] = sha(package)
            copy(package, host / "Content" / rel)
    descriptor = host / "BlackFalconR4.uproject"
    write(descriptor, {"FileVersion": 3, "Plugins": [{"Name": n, "Enabled": True} for n in
                       ("EditorScriptingUtilities", "GeometryScripting", "PythonScriptPlugin")]})
    (host / "Config/DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\nr.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n", encoding="utf8")
    cache = (PROJECT.parent / "DerivedDataCache").resolve().as_posix()
    for phase in ("import", "read"):
        with (run / (phase + "-console.log")).open("wb") as log:
            subprocess.run([EDITOR, str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript", "-script=" + str(HERE / "ue_stage.py"),
                            "-nullrhi", "-unattended", "-Multiprocess", "-nosound", "-nosplash", "-nop4", "-AssetGatherAll=false",
                            "-NoAssetRegistryCacheWrite", "-NoZenAutoLaunch", "-LocalDataCachePath=" + cache, "-ZenDataPath=" + cache + "/Zen",
                            "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=" + cache + "/VT", "-abslog=" + str(run / (phase + ".log"))],
                           stdout=log, stderr=subprocess.STDOUT, check=True,
                           env={**os.environ, "BF_RUN": str(run), "BF_SOURCE": str(BODY), "BF_PHASE": phase, "UE_SKIP_UBT_SDK_SETUP": "1"})
    if export_hashes() != hashes:
        raise ValueError("Art changed during import")
    lod = read(run / "render-lod.json")
    if lod["triangles"] != read(run / "imported.json")["triangles"]:
        raise ValueError("Fresh LOD0 triangle count differs from import")
    packages = [BASE + "R4/Surface/" + Path(files[role]).stem + ".uasset" for files in finish.values()
                for role in ("BaseColor", "NormalGL", "ORM")]
    packages += [BASE + "R4/Surface/MI_" + key + "_R4.uasset" for key in finish]
    packages.append(MODEL)
    contents = host / "Content"
    isolated = {p: sha(contents / p) for p in packages}
    if not all(isolated.values()):
        raise RuntimeError("A staged package is missing: " + str(isolated))
    record = dict(revision="Black Falcon R4", finish_revision=profile["finish_revision"], stage_id=run.name, content=contents.as_posix(), run=str(run), package=str(CONTENT / MODEL),
                  asset=lod["asset"], sha256=isolated[MODEL], triangles=lod["triangles"], materials=lod["slots"],
                  source_sha256=hashes, reused_finish=dependencies, isolated_package_sha256=isolated,
                  staged_mesh=str(contents / MODEL), readback=str(run / "render-lod.json"), receipt=str(run / "staged_import.json"),
                  finish=finish, previous_receipt=str(BEFORE / "R3-published.json"), previous_package=str(BEFORE / MODEL),
                  master=str(BODY / art["master"]), geometry_source=str(BODY / art["fbx"]), pbr_glb=str(BODY / art["glb"]))
    write(run / "staged_import.json", record)
    write(BATCH / "staged.json", record)
    print("SAVED", record["staged_mesh"], record["sha256"], flush=True)
    return run


def check(run):
    with (run / "inspection.log").open("wb") as out:
        subprocess.run([BLENDER, "-b", "--factory-startup", "-t", "2", "--python-exit-code", "1",
                        "--python", str(HERE / "check_lod.py"), "--", str(run)], stdout=out, stderr=subprocess.STDOUT, check=True)
    record = read(run / "staged_import.json")
    checks = read(run / "mesh-check.json")
    if not checks["passed"] or checks["source_package_sha256"] != record["sha256"]:
        raise ValueError("The inspected mesh does not match the stage")
    record["checks"] = str(run / "mesh-check.json")
    write(run / "staged_import.json", record)
    write(BATCH / "staged.json", record)
    copy(run / "mesh-check.json", BATCH / "mesh-check.json")


def publishing_api(run):
    record = read(run / "staged_import.json")
    packages = list(record["isolated_package_sha256"])
    scope = legacy["publish"].__globals__.copy()
    # Reuse the project's journaled package swap, bridge mutex and live-package refresh.
    scope.update(__file__=str(R19))
    exec(compile(R19.read_text(encoding="utf-8-sig"), str(R19), "exec"), scope)
    scope.update(__file__=str(Path(__file__).resolve()), PROJECT=PROJECT, CONTENT=CONTENT, BATCH=BATCH,
                 BEFORE=BEFORE, HERE=HERE, PACKAGES=packages, inputs=export_hashes,
                 prepare=lambda: {p: save_baseline()["sha256"] if p == MODEL else None for p in packages})
    return scope


def publish(run, ue=None):
    record = read(run / "staged_import.json")
    result = read(run / "mesh-check.json")
    if not result["passed"] or result["source_package_sha256"] != record["sha256"]:
        raise RuntimeError("Inspection incomplete for this stage")
    publishing_api(run)["publish"](run, ue)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("baseline", "stage", "check", "publish", "run"))
    opts = parser.parse_args()
    if opts.action == "baseline":
        save_baseline()
    else:
        run = stage() if opts.action in ("stage", "run") else Path(read(BATCH / "staged.json")["run"])
        if opts.action in ("check", "run"):
            check(run)
        if opts.action in ("publish", "run"):
            check_result = read(run / "mesh-check.json")
            if not check_result["passed"] or check_result["source_package_sha256"] != read(run / "staged_import.json")["sha256"]:
                raise RuntimeError("Completed geometry inspection required before package publication")
            publishing_api(run)["install"](run)
