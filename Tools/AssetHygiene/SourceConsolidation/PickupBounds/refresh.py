"""Re-read only the registered pickup meshes. Queue this script with Invoke-UEPython.ps1."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import unreal as ue

root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(root / "Tools/Build"))
from ue_python_queue import require_ue_ticket

require_ue_ticket(__file__, writes=False)
project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
if project != root:
    raise RuntimeError("Use the live FPSGAME project for measurements")
ticket = os.environ["FPSGAME_QUEUE_BATCH"]
source = root / "SourceAssets/ProductionMasters_20261228/PickupBounds/Measured.json"
payload = json.loads(source.read_bytes())
snapshot = {}
for key, row in sorted(payload["objects"].items()):
    if not key.startswith("/Game/") or ".." in key or row["path"] != key + "." + key.rsplit("/", 1)[1]:
        raise ValueError("Unexpected package " + key)
    package = root / "Content" / (key[6:] + ".uasset")
    stat = package.stat()
    asset = ue.load_asset(key)
    if not isinstance(asset, ue.StaticMesh) or asset.get_path_name() != row["path"]:
        raise ValueError("Missing or redirected mesh " + key)
    value = asset.get_bounds().box_extent
    half = [float(value.x), float(value.y), float(value.z)]
    if not all(math.isfinite(x) and x > 0.0 for x in half):
        raise ValueError("Invalid dimensions " + key)
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    now = package.stat()
    if (stat.st_size, stat.st_mtime_ns) != (now.st_size, now.st_mtime_ns):
        raise RuntimeError("Package changed during measurement " + key)
    snapshot[key] = dict(row, halfCm=half, sha256=digest)
candidate = root / "Work" / ("PickupBounds-" + ticket)
candidate.mkdir(exist_ok=False)
with (candidate / "Measured.json").open("x", encoding="utf8") as handle:
    json.dump(dict(schema=1, origin=ticket, objects=snapshot), handle, indent=2)
ue.log("Measured pickup boxes: " + str(candidate))
