"""Belltail study: --B faster sweep, --C full encounter, --D slam and double bite."""
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(1, str(HERE.parent / "V2"))
import paths as rig

DOUBLE = "--D" in sys.argv
EXTENDED = "--C" in sys.argv or DOUBLE
FAST = "--B" in sys.argv or EXTENDED
LETTER = "D" if DOUBLE else "C" if EXTENDED else "B" if FAST else "A"
TAG = "V4"+LETTER
VERSION = f"Motion_V4_{LETTER}_20261224"
SOURCE = rig.BASE / VERSION
REVIEW = rig.DATA / "ArtReviews/BelltailSerpent" / VERSION
RECEIPT = rig.DATA / "ArtProduction/BelltailSerpent" / VERSION
WORK = rig.PROJECT / f"Work/BelltailSerpent/Motion_V4_{LETTER}"
ORIGINAL = rig.BASE / "Motion_V4_A_20261224/Samples/Belltail_Hunt.npz"
PREFIX_TAKE = rig.BASE / "Motion_V4_B_20261224/Samples/Belltail_Hunt.npz"
TAKE = SOURCE / "Samples/Belltail_Hunt.npz"
BLEND = SOURCE / "Rig/Belltail_Hunt.blend"
STEM = "Belltail_"+TAG
STRIKE = "A_Belltail_TailSlamDoubleBite"
STRIKE_FBX = SOURCE/"FBX"/(STRIKE+".fbx")
STRIKE_TAKE = SOURCE/"Samples"/(STRIKE+".npz")
os.environ["NUMBA_CACHE_DIR"] = str(WORK / "numba")
sys.path.append(str(WORK.parent / "Motion_V4_A/py"))


def record():
    def describe(path):
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        return dict(path=str(path), bytes=path.stat().st_size, sha256=digest)
    sources = [rig.RIG, rig.SAMPLES / "geometry.npz", *(rig.BASE / "Textures").glob("*.png")]
    tools = [*HERE.glob("*.py"), *HERE.glob("*.glsl"), HERE.parent/"README.md",
             *(HERE.parent/"V2"/f"{f}.py" for f in ("paths","solve","choreography","blender_io"))]
    outputs = [TAKE, BLEND, RECEIPT/"motion.json", *REVIEW.glob(f"{STEM}*")]
    if DOUBLE:
        sources += [PREFIX_TAKE, rig.BASE/"Motion_V3_20261224/Samples/A_Belltail_Idle.npz"]
        tools += [HERE.parent/"V3/attacks.py"]
        tools += [rig.PROJECT/"Source/FPSGAME/Monsters"/k for k in ("BelltailAttacks.cpp","BelltailSerpentLord.cpp")]
        tools += [rig.PROJECT/"Tools/MotionPipeline"/k for k in ("run_ue_import.ps1","import_motion_ue.py")]
        outputs += [STRIKE_FBX,STRIKE_TAKE,RECEIPT/"attack.json",RECEIPT/"import_spec.json"]
    elif EXTENDED:
        sources += [PREFIX_TAKE]
        tools += [HERE.parent/"V3/attacks.py"]
    elif FAST:
        sources.append(ORIGINAL)
        outputs.append(RECEIPT/"sweep.json")
    imported = DOUBLE and (RECEIPT/"import.json").exists()
    if imported:
        content = rig.PROJECT/"Content/Monsters/BelltailSerpent"
        outputs += [RECEIPT/"import.json",content/"Animations"/(STRIKE+".uasset"),
                    content/"SK_BelltailSerpent_Skeleton.uasset"]
    meta = dict(version=VERSION, fps=60, approval="pending", game_imported=imported, runtime_tested=False,
                game_version="V3 + "+STRIKE if imported else "Motion_V3_20261224", nas_snapshot=None,
                inputs=list(map(describe, sources+tools)), outputs=list(map(describe, outputs)))
    (RECEIPT / "manifest.json").write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding="utf8")
    print([(Path(x["path"]).name,x["bytes"]) for x in meta["outputs"]])


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    for folder in (TAKE.parent, BLEND.parent, REVIEW, WORK, RECEIPT):
        folder.mkdir(parents=True,exist_ok=True)
    mode = sys.argv[-1]
    if mode == "bake":
        import hunt
        hunt.bake()
    elif mode == "blend":
        import master
        master.write()
    elif mode == "clip" and DOUBLE:
        import master
        master.export_attack()
    elif mode == "record":
        record()
    else:
        raise SystemExit("Expected [--B|--C|--D] bake | blend | clip (D) | record")
