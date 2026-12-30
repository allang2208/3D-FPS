"""Reconstruct a Blender collection locally, verifying the complete original stream.
Only new, explicitly named work directories can be used for output.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib

from rebuild import ROOT, LIBRARY, check, regular, load_codec
import ctypes as ct


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def frames(path):
    with path.open("rb") as f:
        f.seek(-9, 2)
        n, flag, tag = struct.unpack("<IBI", f.read(9))
        check(0 < n < 100000 and flag == 0 and tag == 0x8f92eab1, "bad seek table")
        end = f.tell() - 8*n - 17
        f.seek(end)
        check(struct.unpack("<II", f.read(8)) == (0x184d2a5e, 8*n+9), "bad frame table")
        lengths = list(struct.iter_unpack("<II", f.read(8*n)))
        check(sum(c for c, _ in lengths) == end, "incorrect packed length")
        f.seek(0)
        codec = load_codec()
        for c, r in lengths:
            check(0 < r <= 16*1024**2 and 0 < c < 17*1024**2, "invalid frame length")
            compressed = f.read(c)
            buf = ct.create_string_buffer(r)
            check(len(compressed) == c and codec.ZSTD_decompress(buf, r, compressed, c) == r, "invalid frame")
            yield buf.raw


def rehydrate(root, scene, record, destination=None):
    recipe = regular(root, record["recipe"])
    check(sha(recipe) == record["recipe_sha256"], "recipe digest")
    spec = json.loads(zlib.decompress(recipe.read_bytes()))
    src = regular(root, scene)
    check(scene == spec["scene"] and sha(src) == spec["editable"] == record["sha256"], scene)
    stream = iter(frames(src))
    data = memoryview(b"")
    current = 0
    pieces = hashlib.sha256()
    writer = None
    if destination:
        check(destination.resolve() == destination and not destination.exists(), destination)
        destination.parent.mkdir(exist_ok=True, parents=True)
        writer = destination.open("xb")

    def send(raw):
        pieces.update(raw)
        if writer:
            writer.write(raw)

    def advance(count, emit):
        nonlocal current, data
        check(count >= 0, "out-of-order patch")
        while count:
            if not data:
                data = memoryview(next(stream))
            take = min(len(data), count)
            if emit:
                send(data[:take])
            current += take
            data = data[take:]
            count -= take

    try:
        for at, length, old, image, tail in spec["splices"]:
            advance(at-current, True)
            advance(length, False)
            send(bytes.fromhex(old))
            if image:
                source = regular(root, image)
                h = hashlib.sha256()
                with source.open("rb") as f:
                    while chunk := f.read(1048576):
                        h.update(chunk)
                        send(chunk)
                check(h.hexdigest() == source.stem, image)
            send(bytes.fromhex(tail))
        send(data)
        for block in stream:
            send(block)
    finally:
        if writer:
            writer.close()
    expected = spec["original_stream"]
    check(pieces.hexdigest() == expected == record["original_stream"], scene)
    if destination:
        check(sha(destination) == expected, destination)
    return expected


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("edition", help="edition stem, e.g. BenchCollection_20261229")
    cli.add_argument("--root", type=Path, default=ROOT/"SourceAssets")
    cli.add_argument("--out", type=Path, help="new directory under project Work; omit for stream verification")
    args = cli.parse_args()
    root = args.root.resolve(strict=True)
    check(Path(args.edition).name == args.edition, args.edition)
    index = regular(root, LIBRARY + "/Editions/" + args.edition + ".json")
    plan = json.loads(index.read_bytes())
    check(plan["project"] == args.edition and plan["sources"], "wrong collection")
    target = None
    if args.out:
        target = args.out.absolute()
        check(target.resolve() == target and target.is_relative_to((ROOT/"Work").resolve())
              and not target.is_relative_to(root) and not target.exists(), target)
        target.mkdir(parents=True)
        for rel, desc in plan["shared"].items():
            link = regular(root, rel) if (root/rel).is_file() and sha(root/rel) == desc["sha256"] else regular(root, desc["source"])
            dest = target/rel
            check(dest.resolve() == dest and dest.is_relative_to(target), dest)
            dest.parent.mkdir(exist_ok=True, parents=True)
            with link.open("rb") as src, dest.open("xb") as dst:
                while chunk := src.read(1048576):
                    dst.write(chunk)
            check(sha(dest) == desc["sha256"], dest)
    for name, row in plan["sources"].items():
        output = target/name if target else None
        if output:
            check(output.is_relative_to(target) and output.resolve() == output, output)
        print(name, rehydrate(root, name, row, output), flush=True)


if __name__ == "__main__":
    main()
