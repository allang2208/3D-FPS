"""Recreate fit and grip inputs from unchanged production donors. No UE package writes."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "Tools/Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=False)
import unreal

donors = json.loads((HERE / "donors.json").read_bytes())
hashes = json.loads((HERE / "source_hashes.json").read_bytes())
expected = json.loads((HERE / "surface_hashes.json").read_bytes())
folder = ROOT / "Work/MinerDetailR1_20270101/Corners"
folder.mkdir(parents=True, exist_ok=True)
node = shutil.which("node") or "C:/Program Files/nodejs/node.exe"
unreal.AssetRegistryHelpers.get_asset_registry().wait_for_completion()


def require_hash(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise RuntimeError(f"Unexpected revision of {path}")


for key in ("Artisan", "Carpenter", "Smith", "Pick", "Ore"):
    package = donors[key]
    relative = package.replace("/Game/", "Content/") + ".uasset"
    require_hash(ROOT / relative, hashes[relative])
    name = package.rsplit("/", 1)[1]
    source = folder / (name + ".src")
    index = folder / (name + ".idx")
    if not source.exists():
        donor = unreal.load_asset(package)
        if not donor or not unreal.MinerMeshAuthoring.export_miner_surface(donor):
            raise RuntimeError(f"Failed to extract {package}")
    require_hash(source, expected[source.name])
    if not index.exists():
        subprocess.run([node, str(HERE / "reduce.mjs"), str(folder), name],
                       cwd=HERE, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    require_hash(index, expected[index.name])
