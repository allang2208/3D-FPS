"""Offline Ritual V8 GLB reconstruction from the packed edit. Never publishes to UE."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory under project Work")
    parser.add_argument("--blender", default=os.environ.get("BLENDER_EXE") or "blender")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    root = next(p for p in here.parents if (p / "FPSGAME.uproject").is_file())
    index = here.parents[4] / "SourceAssets/ProductionMasters_20261228/RecoveryLinks/RC-CHEST8-R01/source.json"
    recipe = json.loads(index.read_bytes())
    blender = shutil.which(args.blender)
    if not blender:
        raise FileNotFoundError("Provide Blender 5.1.2 with --blender or BLENDER_EXE")
    out = args.output.absolute()
    if (not out.is_relative_to(root / "Work") or out == root / "Work" or
            out != out.resolve() or ".." in out.parts):
        raise ValueError("Choose an unused, physical directory below project Work")
    out.mkdir(exist_ok=False, parents=True)
    if out.resolve() != out or any(out.iterdir()):
        raise ValueError("Work destination changed")

    # Only the edit and two source tools enter the build. No reference GLB is staged.
    (out / ".ritual-v8-work").touch(exist_ok=False)
    for item in recipe["inputs"]:
        src = (root if item["kind"] == "edit" else here.parents[4]) / item["path"]
        if digest(src) != item["sha256"]:
            raise ValueError(f"Source drift: {src}")
        target = out / src.name
        with src.open("rb") as f, target.open("xb") as g:
            shutil.copyfileobj(f, g)
        if digest(target) != item["sha256"]:
            raise ValueError(f"Staged copy changed: {target}")

    env = dict(os.environ, TEMP=str(out), TMP=str(out), TMPDIR=str(out),
               BLENDER_USER_CONFIG=str(out / "config"),
               BLENDER_USER_SCRIPTS=str(out / "scripts"), PYTHONDONTWRITEBYTECODE="1")
    subprocess.run([blender, "--background", "--factory-startup", "--disable-autoexec",
                    "--threads", "4", "--python-exit-code", "1", "--python", "export_v8.py"],
                   cwd=out, check=True, env=env)
    subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "prepare_chest.py"],
                   cwd=out, check=True, env=env)

    # Full byte equality covers vertex data, UVs, indices, normals, joints, weights,
    # inverse bind matrices, embedded textures and all animation channels.
    actual = {name: digest(out / name) for name in recipe["outputs"]}
    if actual != recipe["outputs"]:
        raise ValueError(f"GLB drift: {actual}")
    contract = json.loads((out / "source_contract.json").read_bytes())
    contract["source"] = Path(contract["source"]).name
    if recipe["contract"] != contract:
        raise ValueError(f"Contract mismatch: {contract}")
    report = dict(indexSHA256=digest(index), inputs=recipe["inputs"], outputs=actual,
                  contract=contract, export=json.loads((out / "export.json").read_bytes()),
                  python=sys.version, emptyDirectory=True, fullBytesMatched=True)
    with (out / "rebuild.json").open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"Ritual V8 reconstruction complete: {out}")


if __name__ == "__main__":
    main()
