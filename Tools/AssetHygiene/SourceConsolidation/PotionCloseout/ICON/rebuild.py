"""Rebuild the published icon set from the accepted V2 render masters.
No Cycles re-render, live Content input, backup, user profile or UE load is used in the worker.
Run Python 3.11 -I -B from FPSGAME. trial creates entry.json once, official uses that index.
"""
import argparse
import ast
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parents[4]
JOB = PROJECT / "Work/PotArt-01a2cd38"
ART = Path("F:/FPSGAMEData/ArtProduction")
RENDERS = ART / "PotionModelUpgrade20261220/FinalIconRenders"
MODELS = ART / "SourceAssets/Items/PotionTiersV2_20261220"
AUTHOR = PROJECT / "Tools/AlchemyWorkbench/render_potion_icons_v2_20261220.py"
RECIPES = "a2db3c7bdccd66f6e3dd7d6b70739a60f8788877ad66bcd096d6e6329959384d"
KEY = "IT-POT-ICON-R01"
ENTRY = BASE / "entry.json"
TRACK = "witchhut_elixirs.png"
TRIAD = "witchhut_elixirs_512.png"
BAG = Path("ColdSteelData/Icons")
HUT = Path("ColdSteelUI/OutpostUpgrades") / TRACK


def require(condition, message):
    if not condition:
        raise RuntimeError(str(message))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(p, data):
    with p.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def read(p):
    return json.loads(p.read_bytes())


def source_tree(data):
    require(sha(data) == RECIPES, "new icon renderer must first be reviewed")
    tree = ast.parse(data)
    specs, = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
              and getattr(n.targets[0], "id", "") == "POTION_SPECS"]
    triad, = [ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign)
              and getattr(n.targets[0], "id", "") == "triad_specs"]
    models = {item: model for item, _, model, *_ in specs}
    require(len(specs) == len(models) == 11 and len(set(models.values())) == 5, specs)
    require(len(triad) == 3 and all(models[item] == model for item, model, *_ in triad), triad)
    return tree, models, [s[0] for s in triad]


def sources():
    _, models, triad = source_tree(AUTHOR.read_bytes())
    source_paths = [TRIAD] + [item + ".png" for item in models]
    return dict(id=KEY, recipe=AUTHOR.relative_to(PROJECT).as_posix(), recipeSha256=RECIPES,
                masterRoot=RENDERS.as_posix(), models=models, track11=triad,
                masters={name: sha((RENDERS / name).read_bytes()) for name in source_paths})


def packet(tag, payload):
    return struct.pack("!I", len(payload)) + tag + payload + struct.pack("!I", zlib.crc32(tag + payload))


def encode_rgba(master, target):
    """Use Blender's PNG profile. Rebuild every scanline from RGBA samples.
    Keep color-space, density and author metadata. No original IDAT data is reused.
    """
    from PIL import Image
    import numpy as np

    with Image.open(master) as im:
        require(im.size == (512, 1024) and im.mode == "RGBA", master)
        samples = np.asarray(im, dtype=np.int16)
    header = b"\x89PNG\r\n\x1a\n"
    metadata = []
    with master.open("rb") as stream:
        require(stream.read(8) == header, master)
        while True:
            length, tag = struct.unpack("!I4s", stream.read(8))
            if tag == b"IDAT":
                stream.seek(length + 4, os.SEEK_CUR)
                continue
            value = stream.read(length)
            require(zlib.crc32(tag + value) == struct.unpack("!I", stream.read(4))[0], tag)
            if tag == b"IEND":
                break
            if tag == b"IHDR":
                require(struct.unpack("!IIBBBBB", value) == (512, 1024, 8, 6, 0, 0, 0), tag)
            metadata.append(packet(tag, value))

    # PNG adaptive filters. All predictions use original, unassociated RGBA.
    left = np.zeros_like(samples)
    above = np.zeros_like(samples)
    corner = np.zeros_like(samples)
    left[:, 1:] = samples[:, :-1]
    above[1:] = samples[:-1]
    corner[:, 1:] = above[:, :-1]
    pred = left + above - corner
    l, a, c = abs(pred - left), abs(pred - above), abs(pred - corner)
    paeth = np.where((l <= a) & (l <= c), left, np.where(a <= c, above, corner))
    filters = np.stack((samples, samples - left, samples - above,
                        samples - ((left + above) // 2), samples - paeth), axis=1)
    filters = filters.astype(np.uint8).reshape((samples.shape[0], 5, -1))
    cost = np.abs(filters.view(np.int8).astype(np.int16)).sum(axis=-1)
    chosen = np.argmin(cost, axis=1)
    rows = np.column_stack((chosen.astype(np.uint8), filters[np.arange(len(chosen)), chosen]))
    compressed = zlib.compress(rows.tobytes(), 1)
    with target.open("xb") as stream:
        stream.write(header)
        stream.writelines(metadata)
        for start in range(0, len(compressed), 8192):
            stream.write(packet(b"IDAT", compressed[start:start + 8192]))
        stream.write(packet(b"IEND", b""))
    return sha(samples.astype(np.uint8).tobytes())


def worker():
    from PIL import Image, PngImagePlugin
    import numpy as np
    root = Path.cwd().resolve()
    require(root.parent == JOB and root.name.startswith("ICON-"), root)
    src, dst = root / "input", root / "output"
    require(src.resolve() == src and dst.resolve() == dst, "reparse point")
    dst.mkdir()
    (dst / BAG).mkdir(parents=True)
    (dst / HUT).parent.mkdir(parents=True)
    trace = set()

    def audit(event, args):
        if event == "open" and not isinstance(args[0], int):
            p = Path(os.fsdecode(args[0])).resolve()
            writing = args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)
            if p.is_relative_to(dst):
                return
            if not writing and p.parent == src:
                trace.add(p.name)
                return
            if not writing and p.is_relative_to(Path(sys.base_prefix).resolve() / "Lib") and p.suffix in (".pyd", ".py", ".pyc"):
                return
            raise PermissionError(p)
        if event in ("subprocess.Popen", "os.system", "os.remove", "os.rename", "socket.connect"):
            raise PermissionError(event)

    sys.addaudithook(audit)
    renderer = src / AUTHOR.name
    tree, models, _ = source_tree(renderer.read_bytes())
    pixels = {}
    for item in models:
        name = item + ".png"
        pixels[name] = encode_rgba(src / name, dst / BAG / name)

    # Replay the formal 512 -> 256 Lanczos operation, omitting the QA sheet.
    compose, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "compose_qa"]
    steps = [n for n in compose.body if
             (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("triad_512", "triad_256"))
             or (isinstance(n, ast.Expr) and ast.unparse(n) == "triad_256.save(OUT_TRACK11)")]
    require(len(steps) == 3, "unexpected compositor")
    ns = dict(Image=Image, WORK_RENDERS=src, OUT_TRACK11=dst / HUT)
    exec(compile(ast.Module(steps, type_ignores=[]), str(renderer), "exec"), ns)
    pixels[TRACK] = sha(ns["triad_256"].tobytes())
    write(dst / "trace.json", dict(reads=sorted(trace), rawRGBA=pixels, python=sys.version,
                                   numpy=np.__version__, pillow=Image.__version__, zlib=zlib.ZLIB_RUNTIME_VERSION,
                                   compose=[ast.unparse(n) for n in steps]))


def verify(spec, dst, trace):
    # Parent process only, after isolated production is complete.
    from PIL import Image
    manifest = read(MODELS / "manifest_v2.json")
    models, textures, results = {}, {}, {}
    for item, model in spec["models"].items():
        p = MODELS / model
        require(sum(Path(x["blend"]) == p for x in manifest["tiers"].values()) == 1, p)
        models[model] = sha(p.read_bytes())
        for channel in ("BC", "M", "R", "B"):
            p = MODELS / "Textures2K" / f"T_WaistV2_{item}_{channel}.png"
            textures[p.name] = sha(p.read_bytes())

    outpost = PROJECT / "Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h"
    require(re.search(rb'case\s+11:\s+return\s+TEXT\("witchhut_elixirs.png"\)', outpost.read_bytes()), outpost)
    for name in spec["masters"]:
        with Image.open(RENDERS / name) as img:
            if name == TRIAD:
                require(img.info["Camera"] == "TriadCam" and img.size == (512, 512), name)
                relative = HUT
                size = (256, 256)
            else:
                blend = MODELS / spec["models"][Path(name).stem]
                require(Path(img.info["File"]) == blend and img.info["Camera"] == "IconCam", name)
                relative = BAG / name
                size = (512, 1024)
            require(img.info["cycles.ViewLayer.samples"] == "160", name)
        source, live = dst / relative, PROJECT / "Content" / relative
        require(not (RENDERS / name).samefile(live), "master is a live hard link")
        built, current = sha(source.read_bytes()), sha(live.read_bytes())
        require(built == current, f"PNG byte mismatch: {relative}")
        with Image.open(source) as pic:
            require(pic.size == size and pic.mode == "RGBA", relative)
            require(sha(pic.tobytes()) == trace["rawRGBA"][relative.name], relative)
            results[relative.as_posix()] = dict(master=name, size=size, bytes=source.stat().st_size,
                                                rebuilt=built, production=current, mode=pic.mode)
    require(len(results) == 12 and len(textures) == 44, "bad icon set")
    return dict(png=results, pngExact=len(results), modelSha256=models, texturesSha256=textures,
                track11Consumer=outpost.as_posix(), track11ConsumerHash=sha(outpost.read_bytes()))


def run(stage, batch):
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,48}", batch), batch)
    require(JOB.resolve() == JOB and PROJECT == Path.cwd().resolve(), JOB)
    spec = sources() if stage == "trial" else read(ENTRY)
    require(spec == sources(), "active definition changed")
    work = JOB / ("ICON-" + batch)
    work.mkdir(parents=True)
    src, dst = work / "input", work / "output"
    src.mkdir()
    files = {AUTHOR.name: AUTHOR, **{name: RENDERS / name for name in spec["masters"]}}
    for name, path in files.items():
        require(path.resolve() == path, path)
        with (src / name).open("xb") as f:
            f.write(path.read_bytes())
        require(sha((src / name).read_bytes()) == (RECIPES if path == AUTHOR else spec["masters"][name]), name)
    subprocess.run([sys.executable, "-B", "-I", "-X", "utf8", __file__, "worker"], cwd=work, check=True)
    trace = read(dst / "trace.json")
    require(sorted(files) == trace["reads"], trace)
    checked = verify(spec, dst, trace)
    require(spec == sources(), "input drift")
    if stage == "trial" and not ENTRY.exists():
        write(ENTRY, spec)
    require(read(ENTRY) == spec, ENTRY)
    result = dict(id=KEY, passed=True, stage=stage, at=dt.datetime.now().astimezone().isoformat(),
                  entry=ENTRY.as_posix(), entrySha256=sha(ENTRY.read_bytes()), directory=work.as_posix(),
                  scope="11 author render RGBA exports re-encoded and 1 triad downsampled. No Cycles render or UE load.",
                  allowlist=spec, execution=trace, **checked)
    write(work / "evidence.json", result)
    print(work / "evidence.json", result["pngExact"], "files matched")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=("trial", "official", "worker"))
    ap.add_argument("batch", nargs="?")
    cli = ap.parse_args()
    if cli.stage == "worker":
        worker()
    else:
        run(cli.stage, cli.batch or cli.stage)
