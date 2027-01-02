"""Two independent oil production routes. Run from the project root with Python 3.11."""
from __future__ import annotations
from pathlib import Path
import json
import hashlib
import os
import sys
import subprocess
import shutil
import argparse
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
JOB = ROOT / "Work/PotOil-01a2cd38"
ITEMS = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items")
FORMAL = ITEMS / "CalmingIncenseOil_20261221"
ART = ITEMS / "CalmingIncenseOil_Concept_20261221"
CONTENT = ROOT / "Content"
ICON = CONTENT / "ColdSteelData/Icons/calming_incense_oil.png"
AUTHOR = ROOT / "Tools/AlchemyWorkbench/author_calming_incense_v2.py"
AUTHOR_SHA = "ea0c970da0fa2d5bf7f46a4dcdb65f81f7e6af7500d86a5a43f5794a36d903b9"
IMPORTER = ROOT / "Tools/WorldGeneration/HedgeMaze/SunkenSpringIris/import_calming_and_iris_ue5.py"
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")
BLEND = "Potion_CalmingIncense_V2_editable.blend"
RAW = "calming_incense_oil_raw_1024x2048.png"
MANIFEST = "manifest_calming_incense.json"
TEX = "textures_manifest.json"
PARTS = ("Shell", "Liquid", "Stopper", "Closed")


def require(test, message):
    if not test:
        raise ValueError(message)


def load(p):
    return json.loads(p.read_bytes())


def write(p, data):
    with p.open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def snapshot(path, dest, inventory):
    require(path.is_file() and path.resolve() == path and not dest.exists(), str(path))
    dest.parent.mkdir(exist_ok=True, parents=True)
    before = sha(path)
    shutil.copyfile(path, dest)
    require(before == sha(dest) == sha(path), "Input changed " + str(path))
    inventory[path.as_posix()] = before


def private_script(script, output, mode):
    """Path-only staging. The delivery image routine ends before building the QA sheet."""
    require(sha(script) == AUTHOR_SHA, "Review changed authoring code before reuse")
    content = script.read_text(encoding="utf8")
    content = content[content.index("from __future__"):content.index("    # Compare directly against Purify")]
    for key, target in (("CONCEPT_DIR", output.parent / "Input"), ("OUT_ROOT", output),
                        ("OUT_ICON", output / ICON.name), ("QA_DIR", output)):
        content, count = re.subn(r"^" + key + r"\s*= Path\(.*\)$", lambda _: key + " = Path(" + repr(target.as_posix()) + ")",
                                 content, flags=re.MULTILINE)
        require(count == 1, key)
    start = content.index("    if not src_bc.exists():")
    end = content.index("    # Copy 2K masters", start)
    content = content[:start] + "    if not src_bc.is_file(): raise FileNotFoundError(src_bc)\n" + content[end:]
    content = content[:content.index("def render_icon():")] + content[content.index("def postprocess_icon_and_qa():"):]
    if mode == "master":
        # Execute the same export body on the freshly isolated editable master.
        start = content.index("    bpy.ops.wm.read_factory_settings")
        end = content.index("    # Export 4 FBX LODGroups", start)
        content = content[:start] + """    blend_out = OUT_ROOT / 'Potion_CalmingIncense_V2_editable.blend'
    bpy.ops.wm.open_mainfile(filepath=str(blend_out), load_ui=False, use_scripts=False)
    if bpy.data.libraries:
        raise RuntimeError('external libraries')
    for image in bpy.data.images:
        if image.source == 'FILE':
            local = Path(bpy.path.abspath(image.filepath)).resolve()
            if local != OUT_TEX_UE / 'T_PotionLabel_CalmingIncense_BC.png':
                raise RuntimeError('external image: ' + str(local))
    scene = bpy.context.scene
""" + content[end:]
    else:
        content = content.replace("    bpy.ops.wm.read_factory_settings(use_empty=True)",
                                  "    order = helpers['capture_order'](OUT_ROOT / 'order.blend')\n    bpy.ops.wm.read_factory_settings(use_empty=True)")
        content = content.replace("    # Save formal editable", "    helpers['restore_order'](order)\n    # Save formal editable")
    content = content.replace("    import bmesh", "    import bmesh, runpy\n    helpers = runpy.run_path(str(OUT_ROOT.parent / 'stabilize.py'))")
    content = content.replace("            cp = bpy.data.objects.new(name, me)",
        "            if o.name == 'Bottle_Glass_L0': helpers['apply_glass_uv'](me)\n            cp = bpy.data.objects.new(name, me)")
    require("F:/" not in content and "D:/FPS3D/FPSGAME/Content" not in content, "Unredirected path")
    return content


GUARD = '''from pathlib import Path
import sys, os, runpy
local = Path(__file__).resolve().parent
toolchain = [Path(d).resolve() for d in [sys.prefix,sys.base_prefix,Path(sys.executable).parent]]
if "bpy" in sys.modules:
    import bpy
    toolchain.append(Path(bpy.app.binary_path).resolve().parent)
def audit(action, args):
    if action == "open" and isinstance(args[0], (str, bytes)):
        path = Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(local) or str(path).upper() in ("NUL","\\\\\\\\.\\\\NUL"):
            return
        if not args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC) and any(path.is_relative_to(x) for x in toolchain):
            return
        raise PermissionError(str(path))
    if action in ("subprocess.Popen","socket.connect","os.system"):
        raise PermissionError(action)
sys.addaudithook(audit)
'''


def isolated(folder, mode, inventory):
    result = folder / "Output"
    result.mkdir(parents=True)
    snapshot(AUTHOR, folder / "author.source", inventory)
    for k in ("BC", "M", "R", "B"):
        name = f"T_CalmingIncense_Waist_{k}.png"
        snapshot(ART / name, folder / "Input" / name, inventory)
    snapshot(FORMAL / RAW, result / RAW, inventory)
    snapshot(FORMAL / BLEND, result / (BLEND if mode == "master" else "order.blend"), inventory)
    for name in ["glass_uv.json","stabilize.py"]:
        snapshot(HERE / name, folder / name, inventory)
    script = private_script(folder / "author.source", result, mode)
    (folder / "build.py").write_text(script, encoding="utf8")
    shutil.copyfile(HERE / "profile.py", folder / "profile.py")
    pre = GUARD + 'm = runpy.run_path(str(local / "build.py"))\n'
    execute(folder, "pixels", pre + "m['build_textures']()\nm['postprocess_icon_and_qa']()\n", False)
    execute(folder, "export", pre + "m['build_meshes']()\n" + capture(), True)
    return result


def capture():
    return 'runpy.run_path(str(local / "profile.py"))["capture"](local / "Output")\n'


def execute(folder, name, body, blender):
    runner = folder / (name + ".py")
    runner.write_text(body, encoding="utf8")
    tmp = folder / "Temp"
    tmp.mkdir(exist_ok=True)
    command = [str(BLENDER), "-b", "--factory-startup", "--disable-autoexec", "--offline-mode", "-t", "2",
               "--python-exit-code", "43", "--python", str(runner)] if blender else [sys.executable, "-I", "-B", str(runner)]
    env = dict(os.environ, TEMP=str(tmp), TMP=str(tmp), BLENDER_USER_CONFIG=str(tmp / "preferences"),
               BLENDER_USER_RESOURCES=str(tmp / "blender"), BLENDER_USER_EXTENSIONS=str(tmp / "extensions"),
               PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1")
    with (folder / (name + ".log")).open("xb") as log:
        run = subprocess.run(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=env,
                             creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if run.returncode:
        print((folder / (name + ".log")).read_text(encoding="utf8", errors="replace")[-1600:])
        raise RuntimeError(name + " failed with code " + str(run.returncode))


def reference(folder, inventory):
    output = folder / "Output"
    for rel in [BLEND, "TexturesUE/T_PotionLabel_CalmingIncense_BC.png",
                *[f"Export/SM_Potion_CalmingIncense_{part}_LODs.fbx" for part in PARTS]]:
        snapshot(FORMAL / rel, output / rel, inventory)
    shutil.copyfile(HERE / "profile.py", folder / "profile.py")
    execute(folder, "reference", GUARD + capture(), True)
    return output


def compare(result, ref):
    a, b = load(result / "profile.json"), load(ref / "profile.json")
    summary = {"profile": sha(result / "profile.json"), "reference": sha(ref / "profile.json"),
               "blender": a["version"], "scene_equal": a["blend"] == b["blend"], "parts": {}}
    summary["collections"] = {key: len(value["members"]) for key, value in a["blend"]["meshes"].items()}
    summary["image_links"] = a["blend"]["images"]
    summary["materials"] = sorted(a["blend"]["materials"])
    require(set(a["fbx"]) == set(b["fbx"]), "FBX member set")
    for key in a["fbx"]:
        current, official = a["fbx"][key], b["fbx"][key]
        diffs = [k for k in set(current["arrays"]) | set(official["arrays"])
                 if current["arrays"].get(k) != official["arrays"].get(k)]
        summary["parts"][key] = {
            "array_count": len(current["arrays"]), "changed_arrays": sorted(diffs),
            "structure_equal": current["structure"] == official["structure"] and current["version"] == official["version"],
            "sha256": sha(result / "Export" / key), "reference_sha256": sha(ref / "Export" / key),
        }
    for file in (TEX, MANIFEST):
        generated = load(result / file)
        require(json.loads(json.dumps(generated).replace(json.dumps(str(result))[1:-1],
                           json.dumps(str(FORMAL))[1:-1])) == load(FORMAL / file), "Manifest " + file)
    summary["files"] = {}
    from PIL import Image
    for root in ("Textures2K", "TexturesUE", ""):
        def names(p):
            return sorted(q.name for q in (p / root).glob("*.png"))
        if root:
            require(names(result) == names(FORMAL), root)
        for name in names(result) if root else [ICON.name]:
            left = result / root / name
            right = FORMAL / root / name if root else ICON
            with Image.open(left) as l, Image.open(right) as r:
                summary["files"][name] = dict(dimensions=l.size, sha256=sha(left), reference_sha256=sha(right),
                                             same_pixels=(l.size,l.mode,l.tobytes()) == (r.size,r.mode,r.tobytes()))
    summary["passed"] = summary["scene_equal"] and all(
        not row["changed_arrays"] and row["structure_equal"] for row in summary["parts"].values()
    ) and all(row["same_pixels"] for row in summary["files"].values())
    return summary


def run(stage, label):
    require(ROOT == Path.cwd().resolve() and re.fullmatch(r"[A-Za-z0-9_-]+", label), "Run under FPSGAME with a fresh label")
    area = JOB / label / stage
    require(area.resolve() == area and not area.exists(), "Choose a fresh, unlinked work area")
    area.mkdir(parents=True)
    record = {"stage": stage, "id": "IT-POT-OIL-R01", "inputs": {}, "script": sha(HERE / "recover_oil.py"),
              "profiler": sha(HERE / "profile.py"), "localArea": area.as_posix(),
              "icon_source": RAW, "method": "Four concept maps, PBR conversion and icon compositing. Fresh process for each FBX export route."}
    mode = "master" if stage == "official" else "parametric"
    print(mode, area, flush=True)
    result = isolated(area / "Production", mode, record["inputs"])
    ref = reference(area / "Judge", record.setdefault("verificationOnly", {}))
    record.update(compare(result, ref))
    record["geometry_route"] = mode
    record["part_definitions"] = load(FORMAL / MANIFEST)["parts"]
    record["formal_entry"] = str(AUTHOR)
    record["formal_importer"] = {str(IMPORTER): sha(IMPORTER)}
    for q, digest in {**record["inputs"], **record["verificationOnly"]}.items():
        require(sha(Path(q)) == digest, "Source drift " + q)
    write(area / "Report.json", record)
    print("Report", area / "Report.json", record["passed"], flush=True)
    require(record["passed"], "Review differences in Report.json")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["trial", "official"])
    ap.add_argument("batch")
    args = ap.parse_args()
    run(args.stage, args.batch)
