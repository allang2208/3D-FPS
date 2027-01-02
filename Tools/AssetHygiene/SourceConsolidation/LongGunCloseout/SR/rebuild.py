"""Use python -I -B rebuild.py SR01 EDIT_01 at the official Tools path.
Everything produced is a scratch copy under Work/LongGunCloseout-20270101/SR.
No imports into UE and no publication."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import numpy as np

TOOL = Path(__file__).resolve().parent
ROOT = TOOL.parents[4]
ART = Path("F:/FPSGAMEData")
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
SHARED = "Tools/Weapons/LMG201Upgrade_V3_20261221"
SSS = "SniperSkeletonStockV2_20261226"
SOURCE = "FData/ArtProduction/SourceAssets/Weapons/"
BASE = SOURCE + SSS + "/Model_R1/"
HERE = TOOL.relative_to(ROOT).as_posix()
WORK = ROOT / "Work/LongGunCloseout-20270101/SR"


def source(key):
    p = Path(key)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError(key)
    if p.parts[0] == "FData":
        return ART.joinpath(*p.parts[1:])
    return ROOT / p


def sha(path):
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, obj):
    with path.open("x", encoding="utf8") as fp:
        json.dump(obj, fp, ensure_ascii=False, indent=2)


def read_bin(path):
    with path.open("rb") as fh:
        head = json.loads(fh.readline())
        nv, nt = head["vertices"], head["triangles"]
        def grab(fmt, *shape):
            return np.fromfile(fh, fmt, count=np.prod(shape)).reshape(shape)
        arrays = dict(points=grab("<f4", nv, 3), faces=grab("<i4", nt, 3),
                      normals=grab("<f4", nt, 3, 3), uv=grab("<f4", nt, 3, 2),
                      uv1=grab("<f4", nt, 3, 2), slots=grab("<i4", nt))
        if fh.read() or head["uv_sets"] != 2:
            raise ValueError(path)
    return head, arrays


def receiver(path, out):
    # Only the independent receiver input from the accepted SSS stage.
    # Prohibit borrowing any of its assembled rear stock.
    head, arr = read_bin(path)
    keep = arr["slots"] == 0
    if not np.array_equal(keep, np.arange(len(keep)) < keep.sum()) or keep.all() or not keep.any():
        raise ValueError(head)
    f = arr["faces"][keep]
    end = int(arr["faces"][~keep].min())
    if f.max() >= end or not np.array_equal(arr["uv"][keep], arr["uv1"][keep]):
        raise ValueError("M24 receiver is no longer separable")
    np.savez(out, points=arr["points"][:end], faces=f, normals=arr["normals"][keep], uv=arr["uv"][keep])


def execute(cmd, stage, label):
    temp = stage / "tmp"
    temp.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "OS", "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA"}}
    env.update(PATH=os.pathsep.join([str(BLENDER.parent), str(Path(sys.executable).parent),
                                    str(Path(os.environ["SystemRoot"]) / "System32"), os.environ["SystemRoot"]]),
               PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               LOCALAPPDATA=str(temp), APPDATA=str(temp), USERPROFILE=str(temp), HOME=str(temp),
               TEMP=str(temp), TMP=str(temp), BLENDER_USER_RESOURCES=str(temp))
    with (stage.parent / (label + ".log")).open("xb") as log:
        process = subprocess.run(list(map(str, cmd)), cwd=stage, env=env, stdout=log, stderr=subprocess.STDOUT,
                                 creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if process.returncode:
        raise RuntimeError((label, (stage.parent / (label + ".log")).read_text(encoding="utf8", errors="replace")[-1300:]))
    print(label, "OK", flush=True)


def compare_fbx(doc, stage):
    # Same numeric policy as the prior firearm edition. FBX creation times,
    # object UIDs and texture paths are not geometry inputs.
    helper = source("Tools/AssetHygiene/SourceConsolidation/Round19/HG01/compare.py")
    spec = importlib.util.spec_from_file_location("numeric_arrays", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = {}
    for key in doc["fbxs"]:
        before, after = source(key), stage / Path(key).name
        ta, tb = {}, {}
        a, b = module.arrays(before, ta), module.arrays(after, tb)
        if set(a) != set(b) or set(ta) != set(tb):
            raise ValueError(key)
        delta = {}
        for name in a:
            if a[name] == b[name]:
                continue
            if name not in ta or [v.shape for v in ta[name]] != [v.shape for v in tb[name]]:
                raise ValueError((key, name))
            error = float(np.max(np.abs(np.concatenate(ta[name]) - np.concatenate(tb[name]))))
            if not error <= 4 * np.finfo(np.float32).eps:
                raise ValueError((key, name, error))
            delta[name] = error
        result[before.name] = dict(reference=sha(before), rebuilt=sha(after),
            arrays=sum(map(len, a.values())), tangent_max_abs=delta)
    return result


def detail(doc, folder, bl, py):
    report = dict()
    for group in ("models", "contacts"):
        stage = folder / group
        stage.mkdir()
        for key in doc[group]:
            if key not in doc["inputs"]:
                raise KeyError(key)
            dest = stage / Path(key).name
            if dest.exists():
                raise FileExistsError(dest)
            shutil.copyfile(source(key), dest)
            if sha(dest) != sha(source(key)):
                raise ValueError(key)
        write(folder / (group + "-allowed.json"), {p.name: sha(p) for p in stage.iterdir()})
        if group == "models":
            execute(bl + [stage / "models.py", "--", doc["id"]], stage, group)
            report["fbx"] = compare_fbx(doc, stage)
            if doc["id"] == "SR02":
                expected = read(source(SOURCE+"SVCH_MuzzleRefit_20261223/split_receipt.json"))
                actual = read(stage / "split_receipt.json")
                fields = [k for k in expected if k not in ("fbx", "fbx_sha256", "source_blend", "editable_blend")]
                if any(actual[k] != expected[k] for k in fields):
                    raise ValueError("SVCh split drift")
                report["split"] = {k: actual[k] for k in fields}
        else:
            execute(py + [stage / "mounts.py", doc["weapon"]], stage, group)
            binding = read(stage / "binding.json")
            report["bindings"] = sha(stage / "binding.json")
            report["clip_roles"] = len(binding["motion"]["clips_and_grips"])
            report["mounts"] = binding["mounts"]
            if doc["id"] == "SR01":
                hook = binding["motion"]["legacy_hook"]
                prior = read(ROOT / "SourceAssets/SVDHandRepair20260923/inputs.json")["hook"]
                err = float(np.max(np.abs(np.array(prior["hand_in_root"])-np.array(hook["hand_in_root"]))))
                if err > 1e-7 or hook["finger_basis"] != prior["finger_basis"]:
                    raise ValueError(("SVD hook drift", err))
                report["legacy_hook_delta"] = err
    if doc["id"] == "SR03":
        dest = folder / "Optics"
        opt = dest / "SourceAssets/M24CommonOptics20261028"
        opt.mkdir(parents=True)
        (dest / "Source/FPSGAME/Weapons").mkdir(parents=True)
        for key in ("author_fit.py", "interfaces.json", "sources.json"):
            shutil.copyfile(ROOT / "SourceAssets/M24CommonOptics20261028" / key, opt / key)
        execute(py + [opt / "author_fit.py"], dest, "optic")
        if read(opt / "fit_recipe.json") != read(ROOT / "SourceAssets/M24CommonOptics20261028/fit_recipe.json"):
            raise ValueError("Optics recipe changed")
        shutil.copyfile(TOOL / "optics.py", dest / "optics.py")
        write(dest / "upgrades.json", doc["optic_upgrades"])
        execute(py + [dest / "optics.py"], dest, "upgrade")
        coords = Path("Source/FPSGAME/Weapons/M24OpticCoordinates.h")
        adjusted = dest / "M24OpticCoordinates.current.h"
        if adjusted.read_text(encoding="utf-8-sig") != (ROOT / coords).read_text(encoding="utf-8-sig"):
            raise ValueError("Optics transforms changed")
        report["optic_transforms"] = sha(adjusted)
    write(folder / "details.json", report)


def run(code, tag, blender):
    if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", tag):
        raise ValueError("Use a fresh, single-component job name")
    doc = read(TOOL / (code + ".json"))
    folder = WORK / tag
    folder.mkdir(parents=True, exist_ok=False)
    if folder.resolve() != folder:
        raise ValueError(folder)
    stage = folder / "Author"
    stage.mkdir()
    for key in doc["build"]:
        if key not in doc["inputs"]:
            raise KeyError(key)
        dest = stage / Path(key).name
        if dest.exists():
            raise FileExistsError(dest)
        shutil.copyfile(source(key), dest)
        if sha(dest) != sha(source(key)):
            raise ValueError(key)
    for name in doc["fit"]["stocks"]:
        if name.startswith("SM_M24"):
            receiver(source(BASE + "Meshes/" + name + ".bin"), stage / (name + ".npz"))
    write(stage / "fit.json", doc["fit"])
    inventory = {p.name: sha(p) for p in stage.iterdir()}
    write(folder / "allowed.json", inventory)
    bl = [blender, "-b", "--factory-startup", "--disable-autoexec", "--offline-mode", "-t", "2",
          "--python-exit-code", "5", "-P"]
    py = [sys.executable, "-B", "-I", "-X", "utf8"]
    execute(bl + [stage / "stock.py", "--", "extract"], stage, "extract")
    execute(py + [stage / "stock.py", "pack"], stage, "pack")
    execute(bl + [stage / "lmg201_v3_mikk.py", "--", stage], stage, "mikk")
    execute(py + [stage / "stock.py", "build"], stage, "assemble")
    result = {}
    for name in doc["fit"]["stocks"]:
        path = stage / (name + ".bin")
        reference = source(BASE + "Meshes/" + name + ".bin")
        left, a = read_bin(path)
        right, b = read_bin(reference)
        if left != right:
            raise ValueError((left, right))
        delta = {k: float(np.abs(a[k].astype("d") - b[k]).max()) for k in a}
        result[name] = dict(topology=left, rebuilt=sha(path), reference=sha(reference), max_delta=delta)
    write(folder / "stock.json", result)
    if not all(r["reference"] == r["rebuilt"] for r in result.values()):
        raise ValueError(result)
    if any(sha(stage / name) != digest for name, digest in inventory.items()):
        raise ValueError("Input drift")
    print(code, "all stocks exact", flush=True)
    detail(doc, folder, bl, py)
    print(code, "author branches reconstructed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("gun", choices=["SR01", "SR02", "SR03"])
    parser.add_argument("job")
    parser.add_argument("--blender", default=BLENDER, type=Path)
    args = parser.parse_args()
    run(args.gun, args.job, args.blender)
