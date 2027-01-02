"""Rebuild one editable furnace or stream model from a pinned, isolated production recipe."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
WORK = ROOT / "Work/SmeltFurnace-01a2cd38"
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
FURNACE = Path("SourceAssets/BlastFurnace20260923")
FLOW = Path("SourceAssets/FurnaceCasting20260926")
DEPS = HERE.parents[1] / "WeaponCloseout"
RACK = HERE.parents[1] / "CampfireFoodCloseout/RACK"
sys.path[:0] = list(map(str, (HERE, DEPS, RACK)))


def need(value, detail):
    if not value:
        raise ValueError(detail)


def sha(p):
    with p.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def save(p, value):
    with p.open("x", encoding="utf-8") as fp:
        json.dump(value, fp, ensure_ascii=False, indent=2)


def get_spec(tag):
    if tag == "FURNACE":
        author = (HERE / "export_master.py").relative_to(ROOT)
        maps = [ROOT / FURNACE / "Authored/BlastFurnace.blend"]
    elif tag == "FLOW":
        author = Path("Tools/Fluids/build_furnace_casting_mesh.py")
        maps = []
    else:
        raise ValueError(tag)
    files = {}
    for src in [ROOT / author, *maps]:
        need(src.resolve(strict=True) == src, src)
        files[src.relative_to(ROOT).as_posix()] = sha(src)
    return {"id": "SMT-"+tag+"-R01", "author": author.as_posix(), "files": files, "blender": sha(BLENDER)}


def produce(spec, job):
    box = job / "isolated"
    for folder in ["tmp", "settings"]:
        (box / folder).mkdir(parents=True)
    for rel, digest in spec["files"].items():
        copy = box / rel if spec["id"] == "SMT-FLOW-R01" else box / FURNACE / "Authored" / Path(rel).name
        need(copy.is_relative_to(box) and copy.resolve() == copy and not copy.exists(), rel)
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, copy)
        need(sha(copy) == digest, copy)
    script = box / spec["author"] if spec["id"] == "SMT-FLOW-R01" else box / FURNACE / "Authored/export_master.py"
    cmd = [str(BLENDER), "-b", "--factory-startup", "--offline-mode", "--disable-autoexec",
           "-t", "2", "--python-exit-code", "13", "--python", str(script)]
    env = dict(os.environ, TEMP=str(box/"tmp"), TMP=str(box/"tmp"),
               BLENDER_USER_RESOURCES=str(box/"settings"), PYTHONDONTWRITEBYTECODE="1")
    with (job / "production.log").open("xb") as log:
        proc = subprocess.run(cmd, cwd=box, stdout=log, stderr=subprocess.STDOUT, env=env,
                              creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    need(proc.returncode == 0, job / "production.log")
    save(job/"execution.json", dict(command=cmd, result=proc.returncode, recipe=spec, logSHA256=sha(job/"production.log")))
    return box


def run(tag, stage, batch):
    need(stage in ("trial", "official") and re.fullmatch(r"[A-Za-z0-9_-]{1,40}", batch), batch)
    need(ROOT == Path.cwd(), ROOT)
    job = WORK / (tag + "-" + batch)
    need(job.resolve() == job and not job.exists(), job)
    entry = HERE.parent / tag / "inputs.json"
    spec = get_spec(tag)
    if stage == "official" or entry.exists():
        need(spec == json.loads(entry.read_bytes()), "Baseline drift in "+str(entry))
    box = produce(spec, job)
    # Open the approved files only after the background producer has exited.
    from contracts import validate
    record = validate(tag, box)
    need(get_spec(tag) == spec, "Sources changed during reconstruction")
    if stage == "trial" and not entry.exists():
        save(entry, spec)
    need(spec == json.loads(entry.read_bytes()), entry)
    helpers = [DEPS/"blocks.py", DEPS/"mesh_layers.py", RACK/"compare.py",
               HERE/"rebuild.py", HERE/"contracts.py", entry, entry.parent/"rebuild.py"]
    if tag == "FURNACE":
        helpers.append(HERE/"export_master.py")
    tools = {p.relative_to(ROOT).as_posix(): sha(p) for p in helpers}
    inputs = {(ROOT/p).as_posix(): h for p, h in spec["files"].items()}
    inputs.update(record.pop("additionalInputs"))
    need(all(sha(Path(p)) == h for p, h in inputs.items()), "Changed input")
    result = dict(id=spec["id"], stage=stage, passed=True, at=datetime.datetime.now().astimezone().isoformat(),
                  tools=tools, inputs=dict(files=inputs), production=json.loads((job/"execution.json").read_bytes()),
                  comparison=record, ueRun=False, runtimeTested=False, rendered=False)
    save(job/"evidence.json", result)
    print(spec["id"], stage, job/"evidence.json")


if __name__ == "__main__":
    run("FURNACE", *sys.argv[1:])
