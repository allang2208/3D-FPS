"""Build exact import inputs from local tier-one sources. No NAS, UE or simulation."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
SOURCE = PROJECT / "SourceAssets/FluidFoundation20260923"


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def require_file(path, expected):
    if not path.is_file() or path.resolve() != path or digest(path) != expected:
        raise RuntimeError(f"Unexpected or missing input: {path}")


def build(target, kinds=("fire", "liquid"), *, portable=True):
    """Materialize the frame sequence, rebase the Alembic and editable .blend inputs."""
    target = Path(target).absolute()
    if target.resolve() != target or not target.is_relative_to(PROJECT / "Work"):
        raise ValueError("Choose a new unlinked directory under project Work")
    target.mkdir(parents=True, exist_ok=False)
    index = read(HERE / "index.json")
    result = {}
    for kind in kinds:
        part = kind.capitalize()
        root = target / part
        root.mkdir()
        for item in ("bake-manifest.json", f"Mantaflow_{kind}.blend"):
            rel = f"{part}/{item}"
            require_file(SOURCE / rel, index["inputs"][rel])
        recipe = read(SOURCE / part / "bake-manifest.json")
        if (recipe["kind"], recipe["frames"], recipe["fps"]) != (kind, {"fire":72,"liquid":48}[kind], 24):
            raise ValueError("Changed foundation simulation")
        scene = SOURCE / part / f"Mantaflow_{kind}.blend"
        if portable:
            shutil.copyfile(scene, root / scene.name)
            scene = root / scene.name
        recipe["source"] = str(scene)
        if kind == "liquid":
            abc = SOURCE / "Liquid/LiquidDrop.abc"
            require_file(abc, index["inputs"]["Liquid/LiquidDrop.abc"])
            if portable:
                shutil.copyfile(abc, root / abc.name)
                abc = root / abc.name
            recipe["files"] = [str(abc)]
        else:
            require_file(HERE / "fire.json", index["sequence"])
            table = read(HERE / "fire.json")
            pack = HERE / "Fire.vdb.xz"
            require_file(pack, table["sha256"])
            if len(table["frames"]) != 72:
                raise ValueError("Incomplete sequence")
            (root / "cache/data").mkdir(parents=True)
            files = []
            with lzma.open(pack) as vdb:
                for n, row in enumerate(table["frames"], 1):
                    rel = f"Fire/cache/data/fluid_data_{n:04d}.vdb"
                    if row["rel"] != rel:
                        raise ValueError(f"frame {n}")
                    payload = vdb.read(row["bytes"])
                    if len(payload) != row["bytes"] or hashlib.sha256(payload).hexdigest() != row["sha256"]:
                        raise ValueError(rel)
                    with (target / rel).open("xb") as output:
                        output.write(payload)
                    files.append(str(target / rel))
                if vdb.read(1):
                    raise ValueError("Excess frame data")
            recipe["files"] = files
        (root / "bake-manifest.json").write_text(json.dumps(recipe, indent=2), encoding="utf-8")
        result[kind] = recipe
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target", type=Path, help="A new directory below Work")
    p.add_argument("--kind", choices=("fire","liquid","all"), default="all")
    a = p.parse_args()
    for key, recipe in build(a.target, ("fire","liquid") if a.kind == "all" else (a.kind,)).items():
        print(key, recipe["frames"], recipe["files"][0])
