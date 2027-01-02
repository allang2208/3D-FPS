"""Recover one recorded layer of the pre-change archive into a new Work directory."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

from rebuild import digest, read, require, safe, put, HERE


def recover(archive, layer, destination):
    root = HERE.parents[3]
    safe(destination)
    require(destination.is_relative_to(root / "Work") and not destination.exists(), "Use a fresh project Work location")
    reference = read(HERE / "base.json")
    require(digest(archive) == reference["volume"]["sha256"], "Unexpected archive")
    successful = []
    with zipfile.ZipFile(archive) as source:
        record = source.read("archive.json")
        require(hashlib.sha256(record).hexdigest() == reference["index"]["sha256"], "Unexpected file map")
        index = json.loads(record)
        require(index["id"] == "RC-BED2-R01" and index["version"] == "base", "Unexpected archive id")
        selected = [item for item in index["files"] if item["path"].startswith(layer + "/")]
        require(selected, layer)
        destination.mkdir(parents=True)
        nested = None
        try:
            for item in selected:
                target = destination / item["path"]
                require(target.is_relative_to(destination), str(target))
                safe(target)
                if "nested" in item:
                    if nested is None:
                        nested = zipfile.ZipFile(io.BytesIO(source.read(item["member"])))
                    content = nested.read(item["nested"])
                else:
                    content = source.read(item["member"])
                require(len(content) == item["meta"]["bytes"] and hashlib.sha256(content).hexdigest() == item["sha256"], item["path"])
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as out:
                    out.write(content)
                require(digest(target) == item["sha256"], item["path"])
                successful.append(dict(path=item["path"], sha256=item["sha256"]))
        finally:
            if nested:
                nested.close()
    put(destination / "recovered.json", dict(id=index["id"], layer=layer, volumeSHA256=reference["volume"]["sha256"], files=successful))
    print("Read back", len(successful), "files. No project assets changed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("layer", choices=("project", "beforeUV", "afterUV", "beforeP1", "r5", "p1", "binding", "official"))
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    recover(args.archive.absolute(), args.layer, args.destination.absolute())
