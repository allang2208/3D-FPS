"""Restore the selected wheel tier icons in an empty Work directory, without overwriting game assets."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os

ROOT = Path(__file__).resolve().parents[4]
MASTER = ROOT / "SourceAssets/ProductionMasters_20261228/AmmoWheelEditions"
SETS = {"556": "Ammo55620260921", "58": "Ammo5820260922", "762": "Ammo76220260921"}


def link_safe(path):
    return path.resolve() == path.absolute() and ".." not in path.parts


def restore(caliber, destination):
    code = "AW-" + caliber + "-R01"
    out = destination.absolute()
    if (not link_safe(out) or os.path.lexists(out) or not out.is_relative_to(ROOT / "Work")
            or out == ROOT / "Work"):
        raise ValueError("Provide an unused subdirectory of the project's Work directory")
    spec = json.loads((MASTER / (code + ".json")).read_bytes())
    if spec["id"] != code or len(spec["tiers"]) != 3:
        raise ValueError("Incomplete tier mapping")
    channel = Path("Content/ColdSteelData/Icons") / SETS[caliber]
    pending = {}
    for row in spec["tiers"]:
        output = Path(row["wheel"])
        if output.parent != channel or output.suffix != ".png" or output in pending:
            raise ValueError("Unexpected wheel target")
        source = (MASTER / "Source762" / output.name if caliber == "762"
                  else ROOT / channel.parent / ("ammo_" + caliber + ".png"))
        if source != ROOT / row["source"] or not source.is_file():
            raise ValueError("Missing registered input: " + str(source))
        raw = source.read_bytes()
        if len(raw) != row["bytes"] or sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("Source changed for " + row["item"])
        pending[output] = raw
    out.mkdir(parents=True, exist_ok=False)
    records = {}
    for path, data in pending.items():
        candidate = out / path
        candidate.parent.mkdir(parents=True, exist_ok=True)
        if not link_safe(candidate):
            raise ValueError("Redirected output")
        with candidate.open("xb") as stream:
            stream.write(data)
        copy = candidate.read_bytes()
        if copy != data:
            raise OSError("Incomplete recovery: " + str(candidate))
        records[path.as_posix()] = sha256(copy).hexdigest()
    with (out / "recovered.json").open("x", encoding="utf8") as stream:
        json.dump(dict(id=code, files=records, livePublished=False), stream, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caliber", choices=SETS)
    parser.add_argument("destination", type=Path)
    entry = parser.parse_args()
    restore(entry.caliber, entry.destination)
