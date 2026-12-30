"""Pack the registered family from its master, or restore an independent writable copy."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

PROJECT = Path(__file__).resolve().parents[3]
SERIES = Path("ProductionMasters_20261228/Shared/Family20261229")
NAMES = ("Carry", "Road", "Court")


def require(ok, detail):
    if not ok:
        raise ValueError(str(detail))


def inside(root, rel):
    parts = PurePosixPath(rel).parts
    require(parts and all(p not in ("..", ".", "/") and not set(p) & set(':\\*?"<>|')
                          and not p.endswith((" ", ".")) and not Path(p).is_reserved()
                          for p in parts), rel)
    target = root.joinpath(*parts)
    require(target.is_relative_to(root) and target.resolve() == target, target)
    return target


def read_index(raw):
    index = json.loads(raw)
    require(index["schema"] == "FPSGAME.source-family/1" and index["name"] in NAMES, "schema")
    seen = set()
    for item in index["files"]:
        rel, digest = item["path"], item["sha256"]
        require(PurePosixPath(rel).as_posix() == rel and rel.casefold() not in seen, rel)
        seen.add(rel.casefold())
        require(re.fullmatch("[a-f0-9]{64}", digest) and item["bytes"] >= 0, rel)
    return index


def roots(art):
    return {"project": PROJECT, "art": Path(art).resolve(strict=True),
            "local": PROJECT.parent / "FPSGAMEData"}


def source(index, item, anchors):
    store = item.get("store")
    if store:
        base = anchors[store] / "SourceAssets" / SERIES / index["name"]
        h = item["sha256"]
        return inside(base, "objects/" + h[:2] + "/" + h)
    key, subdir = item["path"].split("/", 1)
    mount, rel = index["roots"][key]
    return inside(anchors[mount], rel + "/" + subdir)


def transfer(src, dst, item):
    h = hashlib.sha256()
    size = 0
    while chunk := src.read(1024 * 1024):
        h.update(chunk)
        size += len(chunk)
        if dst is not None:
            dst.write(chunk)
    require(size == item["bytes"] and h.hexdigest() == item["sha256"], item["path"])


def pack(name, art, output):
    raw = (PROJECT / "SourceAssets" / SERIES / name / "catalog.json").read_bytes()
    index = read_index(raw)
    require(index["name"] == name, name)
    mounts = roots(art)
    written = set()
    with zipfile.ZipFile(output, "x", allowZip64=True) as archive:
        archive.writestr("catalog.json", raw, compress_type=zipfile.ZIP_DEFLATED)
        # Never fall back to any historical projection of a pooled input.
        for item in sorted(index["files"], key=lambda x: not x.get("store")):
            h = item["sha256"]
            if h in written:
                continue
            path = source(index, item, mounts)
            member = zipfile.ZipInfo("objects/" + h)
            if path.stat().st_size > 4096 and Path(item["path"]).suffix.lower() in (
                    ".json", ".py", ".md", ".csv", ".log", ".txt", ".obj"):
                member.compress_type = zipfile.ZIP_DEFLATED
            with path.open("rb") as src, archive.open(member, "w", force_zip64=True) as dst:
                transfer(src, dst, item)
            written.add(h)
    return len(written)


def checkout(bundle, out, expected=None, pick=None):
    # A portable checkout uses only the supplied archive. Never write into an old tree.
    require(not out.exists() and out.resolve() == out.absolute(), out)
    with zipfile.ZipFile(bundle) as archive:
        raw = archive.read("catalog.json")
        if expected:
            require(hashlib.sha256(raw).hexdigest() == expected, "index digest")
        index = read_index(raw)
        entries = index["files"]
        unique = {"objects/" + x["sha256"] for x in entries}
        require(len(archive.namelist()) == len(unique) + 1 and
                set(archive.namelist()) == unique | {"catalog.json"}, "unexpected archive contents")
        if pick:
            entries = [x for x in entries if x["path"] == pick or x["path"].startswith(pick + "/")]
            require(entries, pick)
        out.mkdir(parents=True, exist_ok=False)
        for item in entries:
            dest = inside(out, item["path"])
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open("objects/" + item["sha256"]) as src, dest.open("xb") as dst:
                transfer(src, dst, item)
            with dest.open("rb") as src:
                transfer(src, None, item)
            require(dest.stat().st_nlink == 1, dest)
    return len(entries)


def bind_fit(out):
    """Bind the new capture tables locally. Keep source evidence unmodified in the pack."""
    base = out / "BackpackFit20261024"
    require(base.is_dir() and base.resolve() == base.absolute(), base)
    prefix = re.compile(r"(?i)^[a-z]:[\\/].*[\\/]BackpackFit20261024[\\/](.+)$")

    def mapped(val):
        if isinstance(val, str):
            m = prefix.fullmatch(val)
            if m:
                local = inside(base, m.group(1).replace("\\", "/"))
                require(local.exists(), local)
                return str(local)
        return val

    todo = []
    for f in base.glob("*/captured.json"):
        require(f.resolve() == f and f.stat().st_nlink == 1, f)
        records = json.loads(f.read_bytes())
        for row in records.values():
            for key in ("folder", "cargo_vertices"):
                if row.get(key):
                    row[key] = mapped(row[key])
            local = Path(row["folder"])
            require(local.is_relative_to(base) and (local / "positions.bin").is_file(), local)
            if row.get("cargo_vertices"):
                require(Path(row["cargo_vertices"]).is_relative_to(base), row["cargo_vertices"])
        todo.append((f, records))
    for f, records in todo:
        f.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    # Only the extracted author entry points. Importers and publishing tools are out of scope.
    scripts = ["BackpackHarness/author.py"]
    for bag in ("FarreachBackpack", "PathfinderBackpack", "SpecialDutyBackpack"):
        scripts.extend((bag + "/author.py", bag + "/author_r2.py"))
    for script in scripts:
        file = inside(out, script)
        require(file.stat().st_nlink == 1, file)
        text = file.read_text("utf-8-sig")
        text, count = re.subn(r"""Path\(['"][A-Za-z]:/FPS3D/FPSGAME['"]\)""",
                              "Path(__file__).resolve().parents[1]", text)
        require(count == 1, file)
        for prefix in ("Tools/", "SourceAssets/"):
            text = text.replace("'" + prefix, "'").replace('"' + prefix, '"')
        file.write_text(text, encoding="utf-8")
    return len(todo)


def bind_road(out):
    path = inside(out, "WorldGeneration/ForestVillage/prepare_road_mix_r48.py")
    require(path.stat().st_nlink == 1, path)
    source = path.read_text("utf-8-sig")
    source, count = re.subn(
        r'Path\("[A-Za-z]:/[^"]+/HillsForestPath/([^"]+)"\)',
        r'(Path(__file__).resolve().parents[2] / "HillsForestPath/\1")', source)
    require(count == 3, path)
    path.write_text(source, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="op", required=True)
    freeze = commands.add_parser("pack")
    freeze.add_argument("family", choices=NAMES)
    freeze.add_argument("--art", type=Path, required=True, help="ArtProduction directory")
    freeze.add_argument("--out", type=Path, required=True)
    get = commands.add_parser("checkout")
    get.add_argument("archive", type=Path)
    get.add_argument("--out", type=Path, required=True)
    get.add_argument("--catalog-sha256")
    opts = get.add_mutually_exclusive_group()
    opts.add_argument("--pick", help="exact catalog file or subdirectory, without other dependencies")
    opts.add_argument("--bind-fit", action="store_true", help="rebase Carry capture records in new copy")
    opts.add_argument("--bind-road", action="store_true", help="bind the R48 atlas inputs in new copy")
    args = parser.parse_args()
    if args.op == "pack":
        print("Unique inputs", pack(args.family, args.art, args.out))
    else:
        out = args.out.absolute()
        print("Writable files", checkout(args.archive, out, args.catalog_sha256, args.pick))
        if args.bind_fit:
            print("Local capture tables", bind_fit(out))
        if args.bind_road:
            bind_road(out)


if __name__ == "__main__":
    main()
