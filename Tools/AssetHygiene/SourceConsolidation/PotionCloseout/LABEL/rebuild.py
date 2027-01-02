"""V2 waistbands. Run with Python 3.11 -B -I, from the FPSGAME root.
Use trial, then official (each with a unique destination name).
No import of the in-place author script, which creates production directories at import.
"""
import argparse
import ast
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parents[4]
JOB = PROJECT / "Work/PotArt-01a2cd38"
ART = Path("F:/FPSGAMEData/ArtProduction")
UPGRADE = ART / "PotionModelUpgrade20261220"
MASTERS = ART / "SourceAssets/Items/PotionTiersV2_20261220"
TOOLS = PROJECT / "Tools/AlchemyWorkbench"
AUTHOR = TOOLS / "author_potion_waistband_v2.py"
SOURCE = UPGRADE / "LabelsAI_R2"
PUBLISHED = PROJECT / "Content"
KEY = "IT-POT-LABEL-R01"
VERSION = "V2_WaistBand_20261220"
RECIPE = "e9ad0987454cb8a10040e97779373a3219f586c5b5e96f7ea4d4416e705eca21"
ENTRY = BASE / "entry.json"


def require(ok, message):
    if not ok:
        raise RuntimeError(str(message))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def write(p, value):
    with p.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)


def inputs():
    tree = ast.parse(AUTHOR.read_bytes())
    require(sha(AUTHOR.read_bytes()) == RECIPE, "New authoring script requires review")
    specs, = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
              and getattr(n.targets[0], "id", "") == "LABEL_SPECS"]
    require(len(specs) == len({x[0] for x in specs}) == len({x[1] for x in specs}) == 11, specs)
    return {"id": KEY, "revision": VERSION, "author": AUTHOR.relative_to(PROJECT).as_posix(),
            "recipeSha256": RECIPE, "root": SOURCE.as_posix(), "specs": [list(x) for x in specs],
            "raw": {item + "_raw.jpg": sha((SOURCE / (item + "_raw.jpg")).read_bytes())
                    for item, *_ in specs}}


def worker():
    # Preload only the normal Python toolchain. From here on, file access during
    # recipe execution is limited to this run's private inputs and results.
    import numpy as np
    from PIL import Image, ImageFilter, JpegImagePlugin, PngImagePlugin
    work = Path.cwd().resolve()
    require(work.parent == JOB and work.name.startswith("LABEL-"), "wrong work dir")
    src, dst = work / "input", work / "output"
    require(src.resolve() == src and dst.resolve() == dst, "reparse point")
    dst.mkdir()
    for d in ("Textures2K", "TexturesUE"):
        (dst / d).mkdir()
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
    path = src / AUTHOR.name
    raw = path.read_bytes()
    require(sha(raw) == RECIPE, path)
    tree = ast.parse(raw)
    selected = [n for n in tree.body if
                (isinstance(n, ast.FunctionDef) and n.name in {"height_to_normal_dx", "build_all_textures"})
                or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LABEL_SPECS")]
    require(len(selected) == 3, "unexpected recipe")
    ns = dict(RAW_AI_DIR=src, OUT_ROOT=dst, OUT_TEX_2K=dst / "Textures2K",
              OUT_TEX_UE=dst / "TexturesUE", math=math, json=json)
    exec(compile(ast.Module(selected, type_ignores=[]), str(path), "exec"), ns)
    ns["build_all_textures"]()
    write(dst / "trace.json", dict(reads=sorted(trace), python=sys.version, numpy=np.__version__,
                                   pillow=Image.__version__, recipe="build_all_textures"))


def verify(spec, data):
    from PIL import Image
    mapping = read(PUBLISHED / "ColdSteelData/potion_visuals.json")
    target = read(MASTERS / "textures_manifest.json")
    generated = read(data / "textures_manifest.json")
    receipt = read(UPGRADE / "ue_import_receipt.json")
    require(receipt["revision"] == VERSION and receipt["saved"] is True, "UE receipt")
    require(set(target) == set(generated) == {x[1] for x in spec["specs"]}, "label list mismatch")
    table, pngs, packages = {}, {}, {}

    def package(name, group):
        folder = "Materials" if group == "materials" else "Textures"
        path = "/Game/Items/Consumables/PotionTiersV1/" + folder + "/" + name
        require(receipt[group][name] == path + "." + name, name)
        p = PUBLISHED / (path[6:] + ".uasset")
        raw = p.read_bytes()
        packages[path] = sha(raw)
        return raw

    package("M_Potion_Label", "materials")
    for item, key, profile, crop in spec["specs"]:
        m = "MI_Potion_Label_" + key
        mat = package(m, "materials")
        row, = [tier for tier in mapping["tiers"] if item in tier["definitions"]]
        require(row["label_material"] == receipt["materials"][m], item)
        require(b"/Game/Items/Consumables/PotionTiersV1/Materials/M_Potion_Label" in mat, m)
        for record, root in [(generated[key], data), (target[key], MASTERS)]:
            require(record["item_id"] == item and record["profile"] == profile, key)
            for slot, chan in [("bc", "BC"), ("orm", "ORM"), ("normal", "N")]:
                require(Path(record[slot]) == root / "TexturesUE" / f"T_PotionLabel_{key}_{chan}.png", key)
        refs = [f"Textures2K/T_WaistV2_{item}_{s}.png" for s in ("BC", "M", "R", "B")]
        for chan in ("BC", "ORM", "N"):
            n = f"T_PotionLabel_{key}_{chan}"
            package(n, "textures")
            require(receipt["textures"][n].split(".")[0].encode() in mat, n)
            refs.append(f"TexturesUE/{n}.png")
        table[item] = dict(tier=row["tier"], label=key, material=row["label_material"],
                           profile=profile, crop=crop, textures=refs)
        for ref in refs:
            p = data / ref
            with Image.open(p) as im:
                im.load()
                require(im.size == ((2048, 512) if ref.startswith("Textures2K/") else (1024, 256)), ref)
                size, mode = im.size, im.mode
            built, production = sha(p.read_bytes()), sha((MASTERS / ref).read_bytes())
            pngs[ref] = dict(bytes=p.stat().st_size, size=size, mode=mode, rebuilt=built, production=production)
            require(built == production, "PNG mismatch " + ref)
    for root in (data, MASTERS):
        require({p.relative_to(root).as_posix() for d in ("Textures2K", "TexturesUE")
                 for p in (root / d).glob("*.png")} == set(pngs), "unexpected PNG list")
    return dict(items=table, png=pngs, uePackageHashes=packages, pngExact=len(pngs),
                checks="Manifest relative paths, imported names, package strings and SHA-256. No UE launch.",
                consumers={p.name: sha(p.read_bytes()) for p in
                           [TOOLS / "import_potion_waistband_v2_ue5.py", TOOLS / "render_potion_icons_v2_20261220.py",
                            PUBLISHED / "ColdSteelData/potion_visuals.json", UPGRADE / "ue_import_receipt.json",
                            MASTERS / "textures_manifest.json"]})


def run(stage, batch):
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,48}", batch), batch)
    require(JOB.resolve() == JOB and PROJECT == Path.cwd().resolve(), JOB)
    spec = inputs() if stage == "trial" else read(ENTRY)
    require(spec == inputs(), "active definition changed")
    work = JOB / ("LABEL-" + batch)
    work.mkdir(parents=True)
    src, dst = work / "input", work / "output"
    src.mkdir()
    files = {AUTHOR.name: AUTHOR, **{n: SOURCE / n for n in spec["raw"]}}
    for name, path in files.items():
        require(path.resolve() == path, path)
        with (src / name).open("xb") as f:
            f.write(path.read_bytes())
        require(sha((src / name).read_bytes()) == (RECIPE if path == AUTHOR else spec["raw"][name]), name)
    subprocess.run([sys.executable, "-B", "-I", "-X", "utf8", __file__, "worker"], cwd=work, check=True)
    trace = read(dst / "trace.json")
    require(sorted(files) == trace["reads"], trace)
    checked = verify(spec, dst)
    require(spec == inputs(), "input drift")
    if stage == "trial" and not ENTRY.exists():
        write(ENTRY, spec)
    require(read(ENTRY) == spec, ENTRY)
    result = dict(id=KEY, passed=True, stage=stage, at=dt.datetime.now().astimezone().isoformat(),
                  entry=ENTRY.as_posix(), entrySha256=sha(ENTRY.read_bytes()), directory=work.as_posix(),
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
