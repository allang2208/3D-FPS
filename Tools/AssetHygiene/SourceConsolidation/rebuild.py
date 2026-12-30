"""Rebuild a packed Blender 5.1 authoring source from its local editable scene and texture library.
No lookup of old stages or of the NAS. A changed working scene fails the historical digest by design.
"""
import argparse, ctypes as ct, hashlib, json, os, struct, sys, zlib
from pathlib import Path

MIB = 1024**2
ROOT = Path(__file__).resolve().parents[3]
LIBRARY = "ProductionMasters_20261228"


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_codec():
    default = Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/native/git/ucrt64/bin/libzstd.dll"
    lib = ct.CDLL(str(Path(os.environ.get("FPS_ZSTD_DLL", default)).resolve(strict=True)))
    for name in ("ZSTD_compress", "ZSTD_decompress"):
        f = getattr(lib, name)
        f.argtypes = [ct.c_void_p, ct.c_size_t, ct.c_void_p, ct.c_size_t] + ([ct.c_int] if name == "ZSTD_compress" else [])
        f.restype = ct.c_size_t
    return lib


class Scene:
    """Read raw or seekable Zstandard into one bounded buffer."""
    def __init__(self, path):
        self.encoded = path.read_bytes()
        data = self.encoded
        self.frames = []
        if data[:17] == b"BLENDER17-01v0501":
            self.raw = memoryview(data)
            return
        n, flags, magic = struct.unpack_from("<IBI", data, len(data)-9)
        check(magic == 0x8f92eab1 and flags == 0 and 0 < n < 100000, "unsupported seek table")
        end = len(data)-17-8*n
        check(struct.unpack_from("<II", data, end) == (0x184d2a5e, n*8+9), "frame header")
        pairs = list(struct.iter_unpack("<II", data[end+8:-9]))
        size = sum(r for c,r in pairs)
        check(sum(c for c,r in pairs) == end and 0 < size < 2400*MIB, "frame bounds")
        codec = load_codec()
        self.raw = memoryview(bytearray(size))
        src = ct.cast(data, ct.c_void_p).value
        dst = ct.addressof(ct.c_char.from_buffer(self.raw))
        u = v = 0
        for clen, rlen in pairs:
            check(0 < rlen <= 16*MIB and 0 < clen <= 17*MIB, "block bounds")
            check(codec.ZSTD_decompress(dst+u, rlen, src+v, clen) == rlen, "ZSTD_decompress")
            self.frames.append((u, u+rlen, v, v+clen))
            u += rlen
            v += clen
        check(self.raw[:17] == b"BLENDER17-01v0501", "unsupported Blender format")


class Writer:
    def __init__(self, stream):
        self.stream = stream
        self.lengths = bytearray()
        self.codec = load_codec()
        self.buf = ct.create_string_buffer(3*MIB)

    def frame(self, data, rawsize):
        self.stream.write(data)
        self.lengths.extend(struct.pack("<II", len(data), rawsize))

    def encode(self, data):
        for i in range(0, len(data), 2*MIB):
            chunk = bytes(data[i:i+2*MIB])
            n = self.codec.ZSTD_compress(self.buf, len(self.buf), chunk, len(chunk), 4)
            check(0 < n <= len(self.buf), "ZSTD_compress")
            self.frame(memoryview(self.buf)[:n], len(chunk))

    def finish(self):
        self.stream.write(struct.pack("<II", 0x184d2a5e, len(self.lengths)+9))
        self.stream.write(self.lengths)
        self.stream.write(struct.pack("<IBI", len(self.lengths)//8, 0, 0x8f92eab1))


def regular(root, rel):
    path = (root/rel).absolute()
    check(path.is_relative_to(root) and path.resolve(strict=True) == path and path.is_file(), str(path))
    return path


def restore(root, recipe_path, destination=None):
    """Replay the saved image records and stream the complete packed scene into SHA-256."""
    meta = json.loads(zlib.decompress(recipe_path.read_bytes()))
    path = regular(root, meta["scene"])
    scene = Scene(path)
    check(digest(scene.encoded) == meta["editable"], "modified scene: "+str(path))
    out = hashlib.sha256()
    images = {}
    pos = 0
    def pieces():
        nonlocal pos
        for edit in meta["splices"]:
            at, length, before, payload, after = edit
            check(pos <= at <= at+length <= len(scene.raw), "invalid splice")
            yield scene.raw[pos:at]
            yield bytes.fromhex(before)
            if payload:
                im = regular(root, payload)
                if payload not in images:
                    data = im.read_bytes()
                    check(digest(data) == im.stem, "image checksum: "+payload)
                    images[payload] = data
                yield images[payload]
            yield bytes.fromhex(after)
            pos = at+length
        yield scene.raw[pos:]

    for part in pieces():
        out.update(part)
    check(out.hexdigest() == meta["original_stream"], "rebuild mismatch "+meta["scene"])
    if destination:
        pos = 0
        with destination.open("xb") as target:
            for part in pieces():
                target.write(part)
    return meta


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("recipe", type=Path)
    cli.add_argument("--root", type=Path, default=ROOT/"SourceAssets")
    cli.add_argument("--output", type=Path, help="New standalone packed .blend, never overwritten")
    args = cli.parse_args()
    if args.output:
        dest = args.output.resolve()
        check(dest.suffix.lower() == ".blend" and not dest.is_relative_to(args.root.resolve()), "choose an isolated .blend path")
    report = restore(args.root.resolve(), args.recipe, args.output)
    print(report["scene"], report["original_stream"])
