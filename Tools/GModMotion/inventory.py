"""Read a GMA v3 SWEP inventory in place. No Lua evaluation, mounting or extraction."""
import argparse
import binascii
import collections
import hashlib
import json
from pathlib import Path
import re
import struct


def index(f):
    def scalar(fmt):
        return struct.unpack("<" + fmt, f.read(struct.calcsize("<" + fmt)))[0]

    def string():
        s = bytearray()
        while len(s) < 1048576:
            ch = f.read(1)
            if not ch:
                raise ValueError("Truncated GMA directory")
            if ch == b"\0":
                return s.decode("utf8", "replace")
            s.extend(ch)
        raise ValueError("Oversized string")

    if f.read(5) != b"GMAD\x03":
        raise ValueError("Expected uncompressed GMA v3")
    f.seek(21)
    required = []
    while entry := string():
        required.append(entry)
    title, _, author, version = string(), string(), string(), scalar("I")
    files, total = {}, 0
    while scalar("I"):
        name = string().replace("\\", "/").lower()
        size, crc = scalar("Q"), scalar("I")
        if name in files:
            raise ValueError("Ambiguous member " + name)
        files[name] = (total, size, crc)
        total += size
    start = f.tell()
    if start + total > f.seek(0, 2):
        raise ValueError("Truncated GMA payload")
    return dict(title=title, author_field=author, version=version, required=required,
                entries=len(files)), files, start


# Ignore quoted comment markers and Lua long comments. Only accept literal assignments.
COMMENTS = re.compile(r'''("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(?:--)?\[(=*)\[.*?\]\2\]|--[^\r\n]*|//[^\r\n]*|/\*.*?\*/''', re.S)
QUOTED = r"""["']([^"'\r\n]+)["']"""
CLASS = re.compile(r"lua/weapons/([^/]+)(?:/shared)?\.lua$")
SWITCH = re.compile(r"\bSetViewModel\s*\(\s*" + QUOTED + r"\s*\)", re.I)


def script(payload):
    text = payload.decode("utf-8-sig", "replace").replace("\r", "")
    return COMMENTS.sub(lambda m: m[1] if m[1] else " ", text)


def field(text, name, pattern=QUOTED):
    hit = re.search(r"(?im)^[ \t]*SWEP\." + re.escape(name) + r"\s*=\s*" +
                    pattern + r"[ \t]*;?[ \t]*$", text)
    return hit[1] if hit else None


def model_ref(text, keys):
    for key in keys:
        literal = field(text, key) or field(text, key, r"Model\s*\(\s*" + QUOTED + r"\s*\)")
        if literal:
            return literal.replace("\\", "/").lower()


def bindings(text):
    """Report literal aliases only. A key can select several sequence names."""
    result = {}
    for key, body in re.findall(r'''(?ms)^\s*\[\s*["']([^"']+)["']\s*\]\s*=\s*\{(.*?)(?=^\s*\[\s*["']|\Z)''', text):
        if match := re.search(r"\bSequences\s*=\s*\{([^{}]*)\}", body):
            result[key] = re.findall(QUOTED, match[1])
    return result


def inventory(f):
    meta, files, start = index(f)

    def member(path, limit):
        at, size, crc = files[path]
        if size > limit:
            raise ValueError("Oversized member " + path)
        f.seek(start + at)
        raw = f.read(size)
        if len(raw) != size or (crc and binascii.crc32(raw) != crc):
            raise ValueError("Bad member " + path)
        return raw

    models, classes, switches = {}, [], collections.defaultdict(list)
    for path in sorted(files):
        if not path.startswith("lua/") or not path.endswith(".lua"):
            continue
        src = script(member(path, 16 << 20))
        for target in SWITCH.findall(src):
            switches[target.replace("\\", "/").lower()].append(path)
        entry = CLASS.fullmatch(path)
        if not entry:
            continue
        key = entry[1]
        anim = "lua/weapons/" + key + "/animations.lua"
        if anim not in files:
            anim = path if "Sequences" in src else None
        raw = member(anim, 16 << 20) if anim else None
        vm = model_ref(src, ["VModel", "ViewModel"])
        wm = model_ref(src, ["WorldModel", "WModel"])
        cap = field(src, "Primary.ClipSize", r"(-?\d+)")
        literal = lambda k: {"true": True, "false": False}.get(
            (field(src, k, r"(true|false)") or "").lower())
        classes.append(dict(class_id=key, source=path, name=field(src, "PrintName"),
                            category=field(src, "SubCategory") or field(src, "Category"),
                            base=field(src, "Base"), spawnable=literal("Spawnable"),
                            hold_type=field(src, "HoldType"), automatic=literal("Primary.Automatic"),
                            capacity=int(cap) if cap is not None else None,
                            view_model=vm, world_model=wm, world_in_gma=wm in files if wm else None,
                            animations=anim, animations_sha256=hashlib.sha256(raw).hexdigest() if raw else None,
                            bindings=bindings(script(raw)) if raw else {}))
    defaults = {row["view_model"] for row in classes if row["view_model"]}
    for path in sorted(defaults | set(switches)):
        users = [row["class_id"] for row in classes if row["view_model"] == path]
        model = dict(in_gma=path in files, default_for=users, switches=switches.get(path, []))
        models[path] = model
        if path not in files:
            continue
        raw = member(path, 128 << 20)
        stem = path.rsplit(".", 1)[0]
        model.update(sha256=hashlib.sha256(raw).hexdigest(),
                     companions=[ext for ext in (".vvd", ".dx90.vtx", ".dx80.vtx", ".sw.vtx", ".vtx", ".ani")
                                 if stem + ext in files])
        if len(raw) < 196 or raw[:4] != b"IDST":
            model["unsupported_header"] = True
            continue
        version, = struct.unpack_from("<i", raw, 4)
        model["version"] = version
        if version in (48, 49):
            model["bones"], = struct.unpack_from("<i", raw, 156)
            model["local_sequences"], = struct.unpack_from("<i", raw, 188)
    other = sorted(p for p in files if re.search(r"/(?:v|vm)_[^/]+\.mdl$", p) and p not in models)
    audio = collections.Counter(Path(p).suffix for p in files if p.startswith("sound/"))
    meta.update(spawnable=sum(c["spawnable"] is True for c in classes),
                default_model_paths=len(defaults), sound_extensions=dict(audio))
    return dict(package=meta, classes=classes, models=models, other_viewmodel_candidates=other)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gma", type=Path, required=True)
    parser.add_argument("--out", type=Path, help="Directory for inventory.json")
    args = parser.parse_args()
    with args.gma.open("rb") as f:
        report = inventory(f)
    print(json.dumps(report["package"], ensure_ascii=False))
    for row in report["classes"]:
        vm = row["view_model"]
        model = report["models"].get(vm, {})
        print(row["class_id"], row["name"], row["spawnable"], row["capacity"],
              vm, model.get("version"), model.get("local_sequences"), sep="\t")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "inventory.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf8")


if __name__ == "__main__":
    main()
