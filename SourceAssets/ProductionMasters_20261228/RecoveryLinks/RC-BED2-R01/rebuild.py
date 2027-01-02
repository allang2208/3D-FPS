"""Recreate the UV-fixed Blender master and three FBXs, entirely outside Content."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def put(path, value):
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, indent=2, ensure_ascii=False)


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def safe(path):
    require(".." not in path.parts, str(path))
    for part in [path, *path.parents]:
        if part.exists():
            require(not part.is_symlink() and not getattr(part.lstat(), "st_file_attributes", 0) & 1024, str(part))


def signature(row):
    result = {key:row[key] for key in (
        "triangles", "vertices", "polygons", "materials", "positions_sha256",
        "loop_vertex_indices_sha256", "corner_normals_sha256", "triangle_material_indices_sha256"
    )}
    result["uv"] = [{key:item[key] for key in ("name", "sha256", "zero_uv_triangles")}
                    for item in row["uv_layers"]]
    result["collision"] = row.get("ucx", [])
    return result


def rebuild(output, blender, inputs_root):
    index = read(HERE / "index.json")
    safe(output)
    require(not output.exists() and output.is_relative_to(inputs_root / "Work"), "Provide a fresh directory under project Work/")
    require(blender.is_file(), "Specify Blender 5.1 via --blender")
    output.mkdir(parents=True)
    inputs = []
    for group, root in (("source", inputs_root), ("tool", HERE.parents[3])):
        for item in index[group]:
            source = root / item["path"]
            target = output / item["local"]
            require(source.is_relative_to(root) and target.is_relative_to(output), item["path"])
            safe(source)
            safe(target)
            require(not target.exists() and digest(source) == item["sha256"], "Input mismatch " + str(source))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            require(digest(target) == item["sha256"], str(target))
            inputs.append(dict(local=item["local"], sha256=item["sha256"]))
    put(output / "inputs.json", inputs)
    env = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "BLENDER_USER_SCRIPTS", "BLENDER_SYSTEM_SCRIPTS"):
        env.pop(name, None)
    for name in ("TEMP", "TMP", "BLENDER_USER_CONFIG", "BLENDER_USER_EXTENSIONS", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
        location = output / name
        location.mkdir()
        env[name] = str(location)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for task in ("repair_source", "validate_exports", "read_blend"):
        script = output / (task + ".py")
        command = [str(blender), "--background", "--factory-startup", "--disable-autoexec",
                   "--threads", "4", "--python-exit-code", "1", "--python", str(script)]
        with (output / (task + ".log")).open("xb") as log:
            subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT, cwd=output, env=env)
    # Compare only after the isolated process exits. No released binaries are fed to Blender.
    lods = [signature(item) for item in read(output / "export-validation.json")]
    master = signature(read(output / "master-repair-details.json")["after"])
    saved = read(output / "saved-scene.json")
    require(lods == index["lods"], "FBX data differs from the approved UV repair")
    require(master == index["editable"] and signature(saved["mesh"]) == master, "Editable mesh differs")
    require(saved["slots"] == index["slots"], "Plant slot mismatch")
    revised = output / "RevisedSource"
    outputs = {}
    for item in revised.rglob("*"):
        if item.is_file():
            outputs[item.relative_to(revised).as_posix()] = digest(item)
    require(sorted(outputs) == index["expectedFiles"], "Missing or unexpected output")
    for local, sha in index["exact"].items():
        require(outputs[local] == sha, "Texture or document changed " + local)
    result = dict(id=index["id"], passed=True, recipeSha256=digest(HERE / "index.json"),
                  entrySha256=digest(HERE / "rebuild.py"), inputHashes=inputs, outputHashes=outputs,
                  rebuiltScene=master, lods=lods, plantSlots=saved["slots"], portableImages=saved["images"],
                  blender=saved["blender"], comparison="Exact mesh, UV, normal, material and collision fingerprints. Blender and FBX container bytes are not compared.",
                  engineLaunched=False, projectAssetWrites=0)
    put(output / "result.json", result)
    print("Restored", len(outputs), "source files at", revised)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--source-root", type=Path, default=HERE.parents[3])
    cli.add_argument("--blender", type=Path, default=Path(shutil.which("blender") or "blender.exe"))
    args = cli.parse_args()
    rebuild(args.destination.absolute(), args.blender.absolute(), args.source_root.absolute())
